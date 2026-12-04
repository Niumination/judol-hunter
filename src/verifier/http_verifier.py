"""Ultra-fast async read-only HTTP verifier + Recursive Link Alternatif / AMP Harvester.

Strictly passive & legal:
- Read-only HTTP GET with size cap (350 KB) and strict timeout.
- Never submits forms, never logs in, never scans ports, never fuzzes endpoints.
- Uses Indonesian Accept-Language header to match how panitia accesses pages.
- Automatically harvests external mirror domains from confirmed illegal sites & bio aggregators!
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional, Tuple

import httpx

from src.database import HunterDB
from src.extractor import extract_page_metadata_and_pivots
from src.normalizer import NormalizedURL, try_normalize_url
from src.rules_id import (
    compute_priority_tier,
    is_aggregator_url,
    is_safe_domain,
    score_domain_candidate,
    score_page_content,
)

logger = logging.getLogger(__name__)

MAX_HTML_BYTES = 350_000

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
    "Cache-Control": "no-cache",
}


async def _fetch_html_safe(
    client: httpx.AsyncClient,
    url: str,
    *,
    timeout: float = 12.0,
) -> Tuple[Optional[int], str, str, str]:
    """Fetch URL safely with size cap and automatic https->http fallback on TLS failure.
    Returns (http_status, final_url, html_text, error_msg).
    """
    candidates = [url]
    if url.startswith("https://"):
        candidates.append("http://" + url[len("https://"):])

    last_err = ""
    for attempt_url in candidates:
        try:
            async with client.stream("GET", attempt_url, timeout=timeout, follow_redirects=True) as resp:
                content_type = (resp.headers.get("content-type") or "").lower()
                final_url = str(resp.url)
                status = resp.status_code

                # Only read HTML/text responses (skip binary APKs, videos, giant images!)
                if content_type and not any(
                    ct in content_type for ct in ("text/", "html", "xml", "json", "xhtml")
                ):
                    return status, final_url, "", f"non_html:{content_type[:40]}"

                chunks: List[bytes] = []
                total = 0
                async for chunk in resp.aiter_bytes():
                    chunks.append(chunk)
                    total += len(chunk)
                    if total >= MAX_HTML_BYTES:
                        break
                raw_bytes = b"".join(chunks)
                encoding = resp.encoding or "utf-8"
                try:
                    html = raw_bytes.decode(encoding, errors="replace")
                except LookupError:
                    html = raw_bytes.decode("utf-8", errors="replace")
                return status, final_url, html, ""
        except (httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout, httpx.RemoteProtocolError, httpx.TooManyRedirects) as exc:
            last_err = type(exc).__name__
            # Only retry HTTP fallback if first attempt was HTTPS
            continue
        except Exception as exc:
            last_err = f"{type(exc).__name__}:{str(exc)[:60]}"
            break

    return None, url, "", last_err or "network_error"


async def verify_batch(
    db: HunterDB,
    *,
    limit: int = 200,
    concurrency: int = 25,
    timeout: float = 12.0,
    auto_approve_score: int = 82,
    max_pivot_depth: int = 2,
    reverify_ready: bool = False,
) -> Dict[str, Any]:
    """Verify up to `limit` pending (or already-ready for re-check) URLs concurrently."""
    rows = db.get_pending_for_verification(limit=limit, reverify_ready=reverify_ready)
    mode_label = "reverify_ready" if reverify_ready else "verify_pending"
    job_id = db.start_job(mode_label, f"Memverifikasi {len(rows)} URL ({mode_label})")

    metrics: Dict[str, int] = {
        "processed": 0,
        "verified_ready": 0,
        "live_candidate": 0,
        "needs_review": 0,
        "rejected_local": 0,
        "dead": 0,
        "parked": 0,
        "blocked_komdigi": 0,
        "pivots_discovered": 0,
    }

    if not rows:
        db.finish_job(job_id, status="completed", summary="Tidak ada URL antrean untuk diverifikasi", metrics=metrics)
        return {"job_id": job_id, "metrics": metrics}

    sem = asyncio.Semaphore(max(1, min(60, concurrency)))

    async with httpx.AsyncClient(
        headers=DEFAULT_HEADERS,
        verify=False,  # Many fresh judol/phishing domains have self-signed or misconfigured TLS chains
        limits=httpx.Limits(max_connections=concurrency + 10, max_keepalive_connections=concurrency),
    ) as client:

        async def _worker(row: Dict[str, Any]) -> None:
            async with sem:
                url_id = row["id"]
                submit_url = row["submit_url"]
                norm = try_normalize_url(submit_url)
                if not norm:
                    db.set_url_status(url_id, "rejected_local", reject_reason="invalid_url")
                    metrics["rejected_local"] += 1
                    metrics["processed"] += 1
                    return

                if is_safe_domain(norm):
                    db.set_url_status(url_id, "rejected_local", reject_reason="safe_domain")
                    metrics["rejected_local"] += 1
                    metrics["processed"] += 1
                    return

                is_agg = is_aggregator_url(norm) or row["category"] == "aggregator"
                status_code, final_url, html, err = await _fetch_html_safe(client, submit_url, timeout=timeout)

                if status_code is None:
                    db.update_verification_result(
                        url_id,
                        status="dead",
                        category=row["category"],
                        tier=3,
                        heuristic_score=0,
                        http_status=None,
                        final_url=final_url,
                        page_title="",
                        page_snippet="",
                        evidence_tags=[f"net:{err}"],
                        ai_reason_fallback=f"Tidak dapat diakses ({err})",
                    )
                    metrics["dead"] += 1
                    metrics["processed"] += 1
                    return

                # Update submit_url scheme to http:// ONLY if https failed and http succeeded on same host
                submit_override = None
                if submit_url.startswith("https://") and final_url.startswith("http://"):
                    fn = try_normalize_url(final_url)
                    if fn and fn.canonical_key == norm.canonical_key:
                        submit_override = fn.submit_url

                title, meta_desc, body_text, pivots = extract_page_metadata_and_pivots(
                    html,
                    final_url or submit_url,
                    parent_root_domain=norm.root_domain,
                    is_aggregator_page=is_agg,
                )

                # Also capture cross-domain HTTP redirect target as a high-value pivot!
                if final_url:
                    fn = try_normalize_url(final_url)
                    if fn and fn.canonical_key != norm.canonical_key and not is_safe_domain(fn):
                        pivots.insert(0, (fn, "redirect_pivot"))

                # Special handling for bio-aggregators (heylink.me, linktr.ee, lynk.id, s.id)
                if is_agg:
                    if row["pivot_depth"] < max_pivot_depth and pivots:
                        pivot_batch = []
                        for pnorm, psrc in pivots:
                            if is_aggregator_url(pnorm):
                                continue
                            passess = score_domain_candidate(pnorm)
                            cat = passess.category if passess.category != "unknown" else "judol"
                            pivot_batch.append((pnorm, psrc, max(passess.score, 60), cat, url_id, row["pivot_depth"] + 1))
                        if pivot_batch:
                            ins, _ = db.bulk_insert_candidates(pivot_batch)
                            metrics["pivots_discovered"] += ins

                    db.update_verification_result(
                        url_id,
                        status="rejected_local",
                        category="aggregator",
                        tier=3,
                        heuristic_score=0,
                        http_status=status_code,
                        final_url=final_url,
                        page_title=title,
                        page_snippet=body_text[:600],
                        evidence_tags=["aggregator_harvested"],
                        ai_reason_fallback=f"Bio/shortener dipanen ({len(pivots)} target link)",
                    )
                    metrics["rejected_local"] += 1
                    metrics["processed"] += 1
                    return

                # Deep Indonesian illegal content scoring
                page_assess = score_page_content(
                    norm,
                    final_url=final_url,
                    http_status=status_code,
                    title=title,
                    meta_desc=meta_desc,
                    body_text=body_text,
                    raw_html_snippet=html[:5000],
                    domain_score=row.get("domain_score", 0),
                    domain_category=row.get("category", "unknown"),
                )

                if page_assess.status_hint == "blocked_komdigi":
                    new_status = "blocked_komdigi"
                    metrics["blocked_komdigi"] += 1
                elif page_assess.status_hint == "parked":
                    new_status = "parked"
                    metrics["parked"] += 1
                elif page_assess.status_hint == "illegal":
                    if page_assess.score >= auto_approve_score and page_assess.category != "judol_injected":
                        new_status = "verified_ready"
                        metrics["verified_ready"] += 1
                    else:
                        new_status = "live_candidate"
                        metrics["live_candidate"] += 1
                elif page_assess.status_hint == "review":
                    new_status = "needs_review"
                    metrics["needs_review"] += 1
                else:
                    new_status = "rejected_local"
                    metrics["rejected_local"] += 1

                tier = compute_priority_tier(
                    category=page_assess.category,
                    source=row["source"],
                    heuristic_score=page_assess.score,
                )

                db.update_verification_result(
                    url_id,
                    status=new_status,
                    category=page_assess.category,
                    tier=tier,
                    heuristic_score=page_assess.score,
                    http_status=status_code,
                    final_url=final_url,
                    page_title=title,
                    page_snippet=f"{meta_desc}\n{body_text}".strip()[:1500],
                    evidence_tags=page_assess.evidence_tags,
                    ai_reason_fallback=page_assess.summary_id,
                    submit_url_override=submit_override,
                )

                # RECURSIVE MULTIPLIER: if this site is confirmed illegal (score >= 60),
                # harvest all its AMP mirrors & Link Alternatif domains into the queue!
                if page_assess.score >= 60 and row["pivot_depth"] < max_pivot_depth and pivots:
                    pivot_batch = []
                    for pnorm, psrc in pivots:
                        passess = score_domain_candidate(pnorm)
                        pcat = passess.category if passess.category != "unknown" else page_assess.category
                        pscore = max(passess.score, 58)
                        pivot_batch.append(
                            (pnorm, psrc, pscore, pcat, url_id, row["pivot_depth"] + 1)
                        )
                    if pivot_batch:
                        ins, _ = db.bulk_insert_candidates(pivot_batch)
                        metrics["pivots_discovered"] += ins

                metrics["processed"] += 1

        await asyncio.gather(*(_worker(r) for r in rows))

    summary = (
        f"Verifikasi selesai: {metrics['verified_ready']} Siap Submit, "
        f"{metrics['live_candidate']} Kandidat AI, {metrics['needs_review']} Perlu Review, "
        f"+{metrics['pivots_discovered']} mirror/alternatif baru dipanen!"
    )
    db.finish_job(job_id, status="completed", summary=summary, metrics=metrics)
    return {"job_id": job_id, "metrics": metrics}

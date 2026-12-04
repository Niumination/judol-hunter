"""enrich.py — passive, read-only enrichment for Hackathon 303 dossiers.

For each seed domain we fetch the public homepage, its favicon, and the public
deposit page; probe the handful of paths the handbook explicitly allows
(.git/config, .env, log, sitemap) with GET/HEAD only. No writes, no auth, no
brute force, no rate-limit evasion: one request per path per host, global
concurrency cap, per-host delay.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse

import httpx

from . import signals

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
MAX_BODY = 600_000
DEEP_PATHS = ["/.git/config", "/.env", "/storage/logs/laravel.log", "/sitemap.xml"]


class Enricher:
    def __init__(self, concurrency: int = 24, timeout: float = 8.0, host_delay: float = 0.25):
        self.concurrency = concurrency
        self.timeout = timeout
        self.host_delay = host_delay
        self._sem = asyncio.Semaphore(concurrency)
        self._host_last: dict[str, float] = {}

    async def _throttle(self, host: str) -> None:
        last = self._host_last.get(host, 0.0)
        wait = self.host_delay - (time.monotonic() - last)
        if wait > 0:
            await asyncio.sleep(wait)
        self._host_last[host] = time.monotonic()

    async def _get(self, client: httpx.AsyncClient, url: str, *, limit: int = MAX_BODY,
                   allow_redirects: bool = True) -> tuple[int, dict[str, str], bytes, str]:
        host = urlparse(url).netloc.lower()
        async with self._sem:
            await self._throttle(host)
            try:
                async with client.stream("GET", url, follow_redirects=allow_redirects,
                                         timeout=self.timeout) as r:
                    chunks, total = [], 0
                    async for chunk in r.aiter_bytes():
                        chunks.append(chunk)
                        total += len(chunk)
                        if total >= limit:
                            break
                    return r.status_code, dict(r.headers), b"".join(chunks), str(r.url)
            except Exception as exc:  # DNS, TLS, timeout — recorded, not raised
                return 0, {}, b"", f"{type(exc).__name__}: {exc}"

    async def enrich_one(self, client: httpx.AsyncClient, url: str) -> signals.PageSignals:
        sig = signals.PageSignals(url=url)
        status, headers, body, final = await self._get(client, url)
        sig.status = status
        sig.server = headers.get("server", "")
        sig.asn = headers.get("cf-ray", "")[-16:] and f"cf-ray:{headers.get('cf-ray','')}" or ""
        sig.ip = headers.get("x-real-ip", "") or headers.get("x-served-by", "")
        if status == 0:
            sig.error = final
            return sig
        html = body.decode("utf-8", "replace")
        sig.title = signals.extract_title(html)
        sig.trackers = signals.extract_trackers(html)
        sig.scripts = signals.extract_scripts(html)
        text = signals.strip_tags(html)
        sig.judol_terms = signals.extract_judol_terms(text)
        sig.legal_claims = signals.extract_legal(html)
        deposits, mirror_links = signals.extract_links(html, final)
        sig.deposit_links = deposits
        sig.mirrors = signals.extract_mirror_domains(html, urlparse(final).netloc.lower())

        fav = signals.extract_favicon(html, final)
        sig.favicon_url = fav
        fs, fh, fb, ffinal = await self._get(client, fav, limit=200_000)
        if fs == 200 and fb:
            sig.favicon_mmh3 = signals.murmur3_32(fb)
            sig.favicon_sha256 = signals.sha256_bytes(fb)

        # Deposit page: prefer a link on the homepage; only guess /deposit when
        # the page text itself mentions deposit/withdraw. Saves two requests on
        # parked or shell pages.
        pay_urls = list(dict.fromkeys(deposits))[:2]
        if not pay_urls and ("deposit" in text.lower() or "withdraw" in text.lower()):
            pay_urls = [signals.urljoin(final, "/deposit")]
        merged = dict(sig.payments)
        for purl in pay_urls:
            ps, ph, pb, pfinal = await self._get(client, purl, limit=400_000)
            if ps == 200 and pb:
                ptext = signals.strip_tags(pb.decode("utf-8", "replace"))
                found = signals.extract_payments(ptext)
                for k, v in found.items():
                    merged.setdefault(k, [])
                    for item in v:
                        if item not in merged[k]:
                            merged[k].append(item)
                if merged["banks"] or merged["ewallets"] or merged["qris"] or merged["va"]:
                    merged["source_url"] = pfinal
                    break
        sig.payments = merged

        # Read-only deep probes, only for paths the handbook names.
        # A 200 alone proves nothing: SPA hosts (pages.dev, Vercel) return the app
        # shell for every path. Validate the body shape before recording a hit.
        for path in DEEP_PATHS:
            probe = signals.urljoin(final, path)
            ps, ph, pb, pfinal = await self._get(client, probe, limit=64_000)
            entry: dict[str, Any] = {"path": path, "status": ps, "url": probe}
            ctype = (ph.get("content-type") or "").lower()
            head = pb.decode("utf-8", "replace")[:20000] if pb else ""
            real = False
            if ps == 200 and head:
                if path == "/.env":
                    real = bool(re.search(r"(?m)^[A-Z][A-Z0-9_]{2,}\s*=", head))
                elif path == "/.git/config":
                    real = "[core]" in head and "repositoryformatversion" in head
                elif path == "/storage/logs/laravel.log":
                    real = bool(re.search(r"^\[\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}", head, re.M))
                elif path == "/sitemap.xml":
                    real = "<loc>" in head and ("xml" in ctype or head.lstrip().startswith("<?xml"))
            if real:
                entry["size"] = len(pb)
                if path == "/.env":
                    entry["variables"] = [l.strip() for l in head.splitlines() if "=" in l][:40]
                elif path == "/.git/config":
                    entry["config"] = head[:2000]
                elif path == "/storage/logs/laravel.log":
                    entry["tail"] = head[-2000:]
                elif path == "/sitemap.xml":
                    entry["urls"] = len(re.findall(r"<loc>", head))
                entry["snippet"] = head[:600]
                sig.deep[path] = entry
            else:
                entry["rejected"] = "bukan isi nyata (SPA/soft-200)"
                sig.deep[path] = entry
        return sig

    async def enrich_many(self, urls: Iterable[str], out_path: Path,
                          done: set[str] | None = None) -> int:
        done = done or set()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        n = 0
        async with httpx.AsyncClient(
            headers={"User-Agent": UA, "Accept-Language": "id-ID,id;q=0.9,en;q=0.8"},
            verify=False, http2=False, limits=httpx.Limits(max_connections=self.concurrency * 2),
        ) as client:
            pending: list[asyncio.Task] = []
            with out_path.open("a", encoding="utf-8") as fh:
                async def run(u: str) -> None:
                    nonlocal n
                    if u in done:
                        return
                    sig = await self.enrich_one(client, u)
                    fh.write(json.dumps(sig.as_json(), ensure_ascii=False) + "\n")
                    fh.flush()
                    n += 1

                for u in urls:
                    pending.append(asyncio.create_task(run(u)))
                    if len(pending) >= self.concurrency * 2:
                        await asyncio.gather(*pending)
                        pending.clear()
                if pending:
                    await asyncio.gather(*pending)
        return n


def load_done(path: Path) -> set[str]:
    if not path.exists():
        return set()
    urls = set()
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                urls.add(json.loads(line)["url"])
            except Exception:
                continue
    return urls

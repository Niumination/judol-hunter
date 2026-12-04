"""Passive URLScan.io Search Miner targeting Indonesian illegal websites.

Works WITHOUT an API key (public search), and even faster/larger quotas with a free API key!
"""

from __future__ import annotations

import asyncio
import logging
from typing import Dict, List, Optional

import httpx

from src.database import HunterDB
from src.normalizer import try_normalize_url
from src.rules_id import is_aggregator_url, is_safe_domain, score_domain_candidate

logger = logging.getLogger(__name__)

DEFAULT_URLSCAN_QUERIES = [
    # Judol Indonesia (by page title & recent date)
    'page.title:"slot gacor" AND date:>now-14d',
    'page.title:"link alternatif" AND date:>now-14d',
    'page.title:"togel online" AND date:>now-14d',
    'page.title:"toto macau" AND date:>now-14d',
    'page.title:"rtp live" AND date:>now-14d',
    'page.title:"maxwin" AND date:>now-14d',
    'page.title:"bandar togel" AND date:>now-14d',
    'page.title:"situs slot" AND date:>now-14d',
    'page.title:"pragmatic play" AND page.country:ID AND date:>now-30d',
    # Phishing Indonesia (bank, e-wallet, bansos, gov)
    'page.title:"BRImo" AND NOT page.domain:bri.co.id AND date:>now-14d',
    'page.title:"Gebyar" AND (page.title:"BRI" OR page.title:"BCA" OR page.title:"Mandiri" OR page.title:"BNI") AND date:>now-21d',
    'page.title:"DANA Kaget" AND NOT page.domain:dana.id AND date:>now-14d',
    'page.title:"Bansos" AND NOT page.domain:go.id AND date:>now-21d',
    'page.title:"Tarif" AND (page.title:"BRI" OR page.title:"BCA" OR page.title:"BNI") AND date:>now-21d',
    'page.title:"Livin" AND NOT page.domain:bankmandiri.co.id AND date:>now-21d',
    'page.title:"myBCA" AND NOT page.domain:bca.co.id AND date:>now-21d',
    # Pinjol ilegal & scam Indonesia
    'page.title:"Pinjaman Online" AND NOT page.domain:ojk.go.id AND date:>now-21d',
    'page.title:"Lelang Bea Cukai" AND NOT page.domain:go.id AND date:>now-30d',
]


async def run_urlscan_miner(
    db: HunterDB,
    *,
    api_key: str = "",
    queries: Optional[List[str]] = None,
    size_per_query: int = 100,
) -> Dict[str, int]:
    """Query URLScan.io passive search API and ingest live Indonesian illegal candidates."""
    selected = queries or DEFAULT_URLSCAN_QUERIES
    headers = {
        "User-Agent": "JudolHunter-OSINT-Research/1.0",
        "Accept": "application/json",
    }
    if api_key.strip():
        headers["API-Key"] = api_key.strip()

    metrics = {
        "queries_run": 0,
        "results_seen": 0,
        "inserted": 0,
        "duplicates": 0,
        "errors": 0,
    }

    async with httpx.AsyncClient(headers=headers, timeout=20.0) as client:
        for q in selected:
            metrics["queries_run"] += 1
            try:
                resp = await client.get(
                    "https://urlscan.io/api/v1/search/",
                    params={"q": q, "size": min(100, size_per_query)},
                )
                if resp.status_code == 429:
                    # Rate-limited: pause briefly and continue
                    await asyncio.sleep(5.0)
                    metrics["errors"] += 1
                    continue
                if resp.status_code != 200:
                    metrics["errors"] += 1
                    continue
                payload = resp.json()
            except Exception as exc:
                logger.debug("URLScan query error (%s): %s", q, exc)
                metrics["errors"] += 1
                continue

            results = payload.get("results") or []
            metrics["results_seen"] += len(results)

            batch = []
            for item in results:
                page = item.get("page") or {}
                task = item.get("task") or {}
                raw_url = page.get("url") or task.get("url") or ""
                if not raw_url:
                    continue
                norm = try_normalize_url(raw_url)
                if not norm or is_safe_domain(norm):
                    continue
                # For standard non-injected domains without meaningful deep path, prefer root domain
                # unless it's an aggregator (heylink.me/xxx) or specific phishing subpath
                assess = score_domain_candidate(norm)
                title = str(page.get("title") or "").lower()
                # URLScan already matched Indonesian illegal title, so boost minimum score
                cat = assess.category
                if cat == "unknown":
                    if any(k in title for k in ("brimo", "gebyar", "dana kaget", "bansos", "tarif", "livin", "mybca")):
                        cat = "phishing_id"
                    elif any(k in title for k in ("pinjam", "pinjol")):
                        cat = "pinjol_ilegal"
                    elif any(k in title for k in ("lelang",)):
                        cat = "scam_id"
                    else:
                        cat = "judol"
                score = max(assess.score, 62 if not is_aggregator_url(norm) else 60)
                batch.append((norm, "urlscan", score, cat, None, 0))

            if batch:
                ins, dup = db.bulk_insert_candidates(batch)
                metrics["inserted"] += ins
                metrics["duplicates"] += dup

            await asyncio.sleep(1.5 if api_key.strip() else 2.5)

    return metrics

"""Passive Public Threat Intelligence Feeds Miner (filtered for Indonesian illegal web).

Sources (100% public, passive, read-only):
- OpenPhish public feed
- URLhaus recent URLs
- Phishing.Database active domains & links
- Optional custom feed URLs (e.g. daily NRD lists)
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple

import httpx

from src.database import HunterDB
from src.normalizer import try_normalize_url
from src.rules_id import is_safe_domain, score_domain_candidate

logger = logging.getLogger(__name__)

PUBLIC_FEEDS: List[Tuple[str, str]] = [
    ("openphish", "https://openphish.com/feed.txt"),
    ("urlhaus", "https://urlhaus.abuse.ch/downloads/text_recent/"),
    (
        "phishing_db",
        "https://raw.githubusercontent.com/Phishing-Database/Phishing.Database/master/phishing-domains-ACTIVE.txt",
    ),
]


async def run_feeds_miner(
    db: HunterDB,
    *,
    extra_feeds: Optional[List[Tuple[str, str]]] = None,
    min_score: int = 38,
    include_all_id_tld: bool = True,
) -> Dict[str, int]:
    """Download public threat feeds and keep Indonesian-relevant illegal candidates."""
    feeds = list(PUBLIC_FEEDS) + list(extra_feeds or [])
    metrics = {
        "feeds_fetched": 0,
        "lines_scanned": 0,
        "inserted": 0,
        "duplicates": 0,
        "errors": 0,
    }

    headers = {"User-Agent": "JudolHunter-OSINT-Research/1.0"}
    async with httpx.AsyncClient(headers=headers, timeout=30.0, follow_redirects=True) as client:
        for feed_name, feed_url in feeds:
            try:
                resp = await client.get(feed_url)
                if resp.status_code != 200:
                    metrics["errors"] += 1
                    continue
                text = resp.text
                metrics["feeds_fetched"] += 1
            except Exception as exc:
                logger.warning("Feed fetch failed (%s): %s", feed_name, exc)
                metrics["errors"] += 1
                continue

            batch = []
            for line in text.splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                metrics["lines_scanned"] += 1
                norm = try_normalize_url(line, allow_wildcard_strip=True)
                if not norm or is_safe_domain(norm):
                    continue

                assess = score_domain_candidate(norm)
                is_id_tld = norm.host.endswith(".id")

                if assess.score >= min_score:
                    batch.append((norm, feed_name, assess.score, assess.category, None, 0))
                elif include_all_id_tld and is_id_tld and feed_name in ("openphish", "urlhaus", "phishing_db"):
                    # Any active phishing/malware feed entry on .id TLD is worth verifying!
                    batch.append((norm, feed_name, 50, "phishing_id", None, 0))

            if batch:
                ins, dup = db.bulk_insert_candidates(batch)
                metrics["inserted"] += ins
                metrics["duplicates"] += dup

    return metrics

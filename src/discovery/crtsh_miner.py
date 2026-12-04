"""Passive crt.sh Certificate Transparency Miner + Brand-Stem Mirror Pivoter."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

import httpx

from src.database import HunterDB
from src.extractor import extract_brand_stem
from src.normalizer import try_normalize_url
from src.rules_id import is_safe_domain, score_domain_candidate

logger = logging.getLogger(__name__)

# High-yield Indonesian illegal domain keywords for crt.sh passive queries
DEFAULT_CRTSH_PATTERNS = [
    # Judol core
    "slotgacor", "gacor88", "gacor77", "gacor777", "maxwin88", "maxwin77",
    "togel88", "togel4d", "totomacau", "toto4d", "rtpslot", "rtplive",
    "linkalternatif", "slotqris", "slotdana", "depoqris", "judol",
    "zeus88", "olympus88", "mahjong88", "scatter88", "mposlot", "idnslot",
    "pay4d", "infini88", "sbobet88", "bola88", "bandartogel", "situsslot",
    "hoki88", "cuan88", "jp88", "rajagacor", "dewaslot", "bossslot",
    # Phishing Indonesia (bank, e-wallet, bansos, gov)
    "brimo", "gebyarundian", "gebyarhadiah", "danakaget", "cekbansos",
    "bansos", "prakerja", "tarifbaru", "tariftransaksi", "livinmandiri",
    "mybca", "wondrbni", "bsimobile", "etlepolri", "coretax",
    # Pinjol ilegal & scam
    "pinjamanonline", "danacepat", "tunaicepat", "kreditcepat", "caircepat",
    "lelangbeacukai",
]


async def _query_crtsh_pattern(
    client: httpx.AsyncClient,
    pattern: str,
    *,
    recent_days: int = 30,
) -> List[str]:
    """Query crt.sh JSON endpoint politely for a single wildcard pattern."""
    url = f"https://crt.sh/?q=%25{pattern}%25&output=json"
    try:
        resp = await client.get(url, timeout=25.0)
        if resp.status_code != 200:
            return []
        data = resp.json()
        if not isinstance(data, list):
            return []
    except Exception as exc:
        logger.debug("crt.sh query failed for %s: %s", pattern, exc)
        return []

    cutoff = datetime.now(timezone.utc) - timedelta(days=recent_days)
    domains: List[str] = []
    seen = set()

    for entry in data:
        not_before = entry.get("not_before") or entry.get("entry_timestamp") or ""
        if not_before:
            try:
                dt = datetime.fromisoformat(not_before.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                if dt < cutoff:
                    continue
            except ValueError:
                pass

        name_val = entry.get("name_value") or entry.get("common_name") or ""
        for line in str(name_val).splitlines():
            dom = line.strip().lower()
            if dom and dom not in seen:
                seen.add(dom)
                domains.append(dom)

    return domains


async def run_crtsh_miner(
    db: HunterDB,
    *,
    patterns: Optional[List[str]] = None,
    recent_days: int = 21,
    include_brand_pivots: bool = True,
    max_patterns: int = 25,
) -> Dict[str, int]:
    """Mine fresh CT certificates from crt.sh + pivot on confirmed brand stems."""
    selected_patterns = list(patterns or DEFAULT_CRTSH_PATTERNS)[:max_patterns]
    source_map: Dict[str, str] = {p: "crtsh" for p in selected_patterns}

    if include_brand_pivots:
        for root_dom in db.get_top_brand_stems(limit=15):
            stem = extract_brand_stem(root_dom)
            if stem and stem not in source_map:
                selected_patterns.append(stem)
                source_map[stem] = "crtsh_brand_pivot"

    metrics = {
        "patterns_queried": 0,
        "raw_domains_found": 0,
        "inserted": 0,
        "duplicates": 0,
    }

    headers = {
        "User-Agent": "JudolHunter-OSINT-Research/1.0 (+https://imphnen.dev/hackaton-anti-judol)",
        "Accept": "application/json",
    }

    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
        for pat in selected_patterns:
            metrics["patterns_queried"] += 1
            raw_domains = await _query_crtsh_pattern(client, pat, recent_days=recent_days)
            metrics["raw_domains_found"] += len(raw_domains)

            batch = []
            src = source_map.get(pat, "crtsh")
            for raw_dom in raw_domains:
                norm = try_normalize_url(raw_dom, allow_wildcard_strip=True)
                if not norm or is_safe_domain(norm):
                    continue
                assess = score_domain_candidate(norm)
                # Brand pivots inherit medium score even if mirror name lacks generic keywords
                if src == "crtsh_brand_pivot":
                    score = max(assess.score, 52)
                    cat = assess.category if assess.category != "unknown" else "judol"
                    batch.append((norm, src, score, cat, None, 1))
                elif assess.score >= 40:
                    batch.append((norm, src, assess.score, assess.category, None, 0))

            if batch:
                ins, dup = db.bulk_insert_candidates(batch)
                metrics["inserted"] += ins
                metrics["duplicates"] += dup

            # Polite delay so crt.sh doesn't rate-limit us
            await asyncio.sleep(1.2)

    return metrics

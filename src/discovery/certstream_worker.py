"""Real-time Certificate Transparency (CertStream) listener + SAN Co-Hosting Pivoter.

Runs continuously in the background (ideal for 24/7 execution on a 20GB VPS).
When ANY domain in a newly issued TLS certificate strongly matches Indonesian
Judol / Phishing / Pinjol patterns, ALL sibling domains on the same certificate
(Subject Alternative Names) are also harvested as high-value 'certstream_san' pivots!
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Callable, Dict, List, Optional

import websockets

from src.database import HunterDB
from src.normalizer import try_normalize_url
from src.rules_id import is_safe_domain, score_domain_candidate

logger = logging.getLogger(__name__)

CERTSTREAM_URLS = [
    "wss://certstream.calidog.io/",
]


class CertStreamWorker:
    """Async background worker listening to live CT logs."""

    def __init__(self, db: HunterDB, *, min_domain_score: int = 45, max_san_siblings: int = 30) -> None:
        self.db = db
        self.min_domain_score = min_domain_score
        self.max_san_siblings = max_san_siblings
        self._stop_event = asyncio.Event()
        self.running = False
        self.stats: Dict[str, int] = {
            "certs_seen": 0,
            "domains_checked": 0,
            "matches_inserted": 0,
            "san_pivots_inserted": 0,
            "reconnects": 0,
        }
        self.last_match: str = ""
        self.last_error: str = ""

    def stop(self) -> None:
        self._stop_event.set()

    def _process_cert_domains(self, all_domains: List[str]) -> None:
        if not all_domains:
            return
        self.stats["certs_seen"] += 1

        matched_high_confidence = False
        matched_category = "judol"
        to_insert = []
        valid_norms = []

        for raw_dom in all_domains[:100]:
            self.stats["domains_checked"] += 1
            norm = try_normalize_url(raw_dom, allow_wildcard_strip=True)
            if not norm or is_safe_domain(norm):
                continue
            valid_norms.append(norm)
            assessment = score_domain_candidate(norm)
            if assessment.score >= self.min_domain_score:
                to_insert.append((norm, "certstream", assessment.score, assessment.category, None, 0))
                if assessment.score >= 55 and assessment.category in ("judol", "phishing_id", "pinjol_ilegal", "scam_id"):
                    matched_high_confidence = True
                    matched_category = assessment.category

        if to_insert:
            inserted, _ = self.db.bulk_insert_candidates(to_insert)
            if inserted > 0:
                self.stats["matches_inserted"] += inserted
                self.last_match = to_insert[0][0].canonical_key

        # SAN Co-Hosting Pivot! Operators often bundle 5-50 mirror domains onto 1 SSL cert
        if matched_high_confidence and len(valid_norms) > 1 and len(valid_norms) <= 60:
            matched_keys = {item[0].canonical_key for item in to_insert}
            san_items = []
            for norm in valid_norms:
                if norm.canonical_key in matched_keys:
                    continue
                if len(san_items) >= self.max_san_siblings:
                    break
                san_items.append((norm, "certstream_san", 48, matched_category, None, 1))
            if san_items:
                san_ins, _ = self.db.bulk_insert_candidates(san_items)
                self.stats["san_pivots_inserted"] += san_ins

    async def run(self, duration_seconds: Optional[int] = None) -> Dict[str, int]:
        """Listen to CertStream until stopped or duration_seconds elapses."""
        self._stop_event.clear()
        self.running = True
        self.last_error = ""
        backoff = 3
        deadline = (asyncio.get_event_loop().time() + duration_seconds) if duration_seconds else None

        try:
            while not self._stop_event.is_set():
                if deadline and asyncio.get_event_loop().time() >= deadline:
                    break
                url = CERTSTREAM_URLS[0]
                try:
                    async with websockets.connect(
                        url,
                        ping_interval=20,
                        ping_timeout=20,
                        max_size=2 * 1024 * 1024,
                    ) as ws:
                        backoff = 3
                        while not self._stop_event.is_set():
                            remaining = (deadline - asyncio.get_event_loop().time()) if deadline else 5.0
                            if remaining <= 0:
                                break
                            try:
                                raw_msg = await asyncio.wait_for(ws.recv(), timeout=min(5.0, remaining))
                            except asyncio.TimeoutError:
                                continue

                            try:
                                payload = json.loads(raw_msg)
                            except json.JSONDecodeError:
                                continue
                            if payload.get("message_type") != "certificate_update":
                                continue
                            all_domains = (
                                payload.get("data", {})
                                .get("leaf_cert", {})
                                .get("all_domains", [])
                            )
                            if isinstance(all_domains, list):
                                self._process_cert_domains(all_domains)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    self.last_error = str(exc)[:200]
                    self.stats["reconnects"] += 1
                    logger.warning("CertStream reconnecting in %ss: %s", backoff, exc)
                    try:
                        await asyncio.wait_for(self._stop_event.wait(), timeout=backoff)
                    except asyncio.TimeoutError:
                        pass
                    backoff = min(60, backoff * 2)
        finally:
            self.running = False
        return dict(self.stats)

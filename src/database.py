"""Lightweight SQLite WAL database engine (optimized for 20GB VPS & high-speed Day-0 Blitz)."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.normalizer import NormalizedURL


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA temp_store=MEMORY;
PRAGMA journal_size_limit=16777216;
PRAGMA busy_timeout=10000;

CREATE TABLE IF NOT EXISTS urls (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_key   TEXT UNIQUE NOT NULL,
    submit_url      TEXT NOT NULL,
    raw_url         TEXT NOT NULL,
    host            TEXT NOT NULL,
    root_domain     TEXT NOT NULL,
    path            TEXT NOT NULL DEFAULT '',
    source          TEXT NOT NULL DEFAULT 'manual_import',
    parent_id       INTEGER,
    pivot_depth     INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL DEFAULT 'pending',
    category        TEXT NOT NULL DEFAULT 'unknown',
    tier            INTEGER NOT NULL DEFAULT 2,
    domain_score    INTEGER NOT NULL DEFAULT 0,
    heuristic_score INTEGER NOT NULL DEFAULT 0,
    ai_verdict      TEXT,
    ai_confidence   INTEGER,
    ai_category     TEXT,
    ai_reason       TEXT,
    http_status     INTEGER,
    final_url       TEXT,
    page_title      TEXT,
    page_snippet    TEXT,
    evidence_tags   TEXT DEFAULT '[]',
    batch_id        INTEGER,
    reject_reason   TEXT,
    discovered_at   TEXT NOT NULL,
    verified_at     TEXT,
    submitted_at    TEXT
);

CREATE INDEX IF NOT EXISTS idx_urls_status_tier ON urls(status, tier, heuristic_score DESC);
CREATE INDEX IF NOT EXISTS idx_urls_root_domain ON urls(root_domain);
CREATE INDEX IF NOT EXISTS idx_urls_source ON urls(source);
CREATE INDEX IF NOT EXISTS idx_urls_category ON urls(category);
CREATE INDEX IF NOT EXISTS idx_urls_batch ON urls(batch_id);
CREATE INDEX IF NOT EXISTS idx_urls_ai_pending ON urls(status, ai_verdict);

CREATE TABLE IF NOT EXISTS batches (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,
    url_count   INTEGER NOT NULL,
    status      TEXT NOT NULL DEFAULT 'exported',
    tier_filter TEXT,
    notes       TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS jobs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    job_type    TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'running',
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    summary     TEXT DEFAULT '',
    metrics     TEXT DEFAULT '{}'
);
"""


class HunterDB:
    """Thread-safe SQLite repository with atomic dedupe & Day-0 Blitz batch claiming."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(SCHEMA_SQL)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ------------------------------------------------------------------
    # URL Insertion & Deduplication
    # ------------------------------------------------------------------
    def insert_candidate(
        self,
        norm: NormalizedURL,
        *,
        source: str,
        domain_score: int = 0,
        category: str = "unknown",
        parent_id: Optional[int] = None,
        pivot_depth: int = 0,
        status: str = "pending",
    ) -> Tuple[bool, Optional[int]]:
        """Insert normalized URL if its canonical_key doesn't exist.
        Returns (inserted: bool, row_id: Optional[int]).
        """
        now = utc_now_iso()
        with self._lock:
            cur = self._conn.execute(
                """
                INSERT OR IGNORE INTO urls (
                    canonical_key, submit_url, raw_url, host, root_domain, path,
                    source, parent_id, pivot_depth, status, category, domain_score, discovered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    norm.canonical_key,
                    norm.submit_url,
                    norm.raw_input[:300],
                    norm.host,
                    norm.root_domain,
                    norm.path,
                    source,
                    parent_id,
                    pivot_depth,
                    status,
                    category,
                    domain_score,
                    now,
                ),
            )
            self._conn.commit()
            if cur.rowcount > 0:
                return True, cur.lastrowid
            return False, None

    def bulk_insert_candidates(
        self,
        items: List[Tuple[NormalizedURL, str, int, str, Optional[int], int]],
    ) -> Tuple[int, int]:
        """Fast batch insert. Each tuple: (norm, source, domain_score, category, parent_id, pivot_depth).
        Returns (inserted_count, duplicate_count).
        """
        if not items:
            return 0, 0
        now = utc_now_iso()
        inserted = 0
        with self._lock:
            before = self._conn.total_changes
            self._conn.executemany(
                """
                INSERT OR IGNORE INTO urls (
                    canonical_key, submit_url, raw_url, host, root_domain, path,
                    source, parent_id, pivot_depth, status, category, domain_score, discovered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?)
                """,
                [
                    (
                        norm.canonical_key,
                        norm.submit_url,
                        norm.raw_input[:300],
                        norm.host,
                        norm.root_domain,
                        norm.path,
                        source,
                        parent_id,
                        pivot_depth,
                        category,
                        domain_score,
                        now,
                    )
                    for (norm, source, domain_score, category, parent_id, pivot_depth) in items
                ],
            )
            self._conn.commit()
            inserted = self._conn.total_changes - before
        return inserted, len(items) - inserted

    # ------------------------------------------------------------------
    # Verification & AI Updates
    # ------------------------------------------------------------------
    def get_pending_for_verification(self, limit: int = 200, *, reverify_ready: bool = False) -> List[Dict[str, Any]]:
        with self._lock:
            if reverify_ready:
                rows = self._conn.execute(
                    """
                    SELECT * FROM urls
                    WHERE status IN ('verified_ready', 'live_candidate', 'needs_review')
                    ORDER BY COALESCE(verified_at, '') ASC, tier ASC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    """
                    SELECT * FROM urls
                    WHERE status = 'pending'
                    ORDER BY domain_score DESC, id ASC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        return [dict(r) for r in rows]

    def update_verification_result(
        self,
        url_id: int,
        *,
        status: str,
        category: str,
        tier: int,
        heuristic_score: int,
        http_status: Optional[int],
        final_url: str,
        page_title: str,
        page_snippet: str,
        evidence_tags: List[str],
        ai_reason_fallback: str = "",
        submit_url_override: Optional[str] = None,
    ) -> None:
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                """
                UPDATE urls SET
                    status = ?,
                    category = ?,
                    tier = ?,
                    heuristic_score = ?,
                    http_status = ?,
                    final_url = ?,
                    page_title = ?,
                    page_snippet = ?,
                    evidence_tags = ?,
                    ai_reason = COALESCE(ai_reason, ?),
                    submit_url = COALESCE(?, submit_url),
                    verified_at = ?
                WHERE id = ?
                """,
                (
                    status,
                    category,
                    tier,
                    heuristic_score,
                    http_status,
                    (final_url or "")[:300],
                    (page_title or "")[:300],
                    (page_snippet or "")[:1500],
                    json.dumps(evidence_tags, ensure_ascii=False),
                    ai_reason_fallback[:140] if ai_reason_fallback else None,
                    submit_url_override,
                    now,
                    url_id,
                ),
            )
            self._conn.commit()

    def get_candidates_for_ai(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM urls
                WHERE status IN ('live_candidate', 'needs_review', 'verified_ready')
                  AND ai_verdict IS NULL
                ORDER BY
                    CASE status WHEN 'needs_review' THEN 0 WHEN 'live_candidate' THEN 1 ELSE 2 END,
                    heuristic_score DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def update_ai_result(
        self,
        url_id: int,
        *,
        verdict: str,
        confidence: int,
        category: str,
        reason: str,
        new_status: str,
        new_tier: int,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                UPDATE urls SET
                    ai_verdict = ?,
                    ai_confidence = ?,
                    ai_category = ?,
                    ai_reason = ?,
                    category = CASE WHEN ? != '' AND ? != 'unknown' THEN ? ELSE category END,
                    status = ?,
                    tier = ?
                WHERE id = ?
                """,
                (
                    verdict,
                    confidence,
                    category,
                    (reason or "")[:140],
                    category,
                    category,
                    category,
                    new_status,
                    new_tier,
                    url_id,
                ),
            )
            self._conn.commit()

    # ------------------------------------------------------------------
    # Triage & Day-0 Blitz Batch-20 Operations
    # ------------------------------------------------------------------
    def list_urls(
        self,
        *,
        status: Optional[str] = None,
        category: Optional[str] = None,
        tier: Optional[int] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        clauses = ["1=1"]
        params: List[Any] = []
        if status and status != "all":
            clauses.append("status = ?")
            params.append(status)
        if category and category != "all":
            clauses.append("category = ?")
            params.append(category)
        if tier is not None and tier > 0:
            clauses.append("tier = ?")
            params.append(tier)
        if search:
            clauses.append("(canonical_key LIKE ? OR page_title LIKE ? OR source LIKE ?)")
            like = f"%{search}%"
            params.extend([like, like, like])

        sql = f"""
            SELECT * FROM urls
            WHERE {' AND '.join(clauses)}
            ORDER BY tier ASC, heuristic_score DESC, COALESCE(ai_confidence, 0) DESC, id ASC
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def set_url_status(
        self,
        url_id: int,
        status: str,
        *,
        tier: Optional[int] = None,
        reject_reason: Optional[str] = None,
    ) -> bool:
        now = utc_now_iso()
        with self._lock:
            if status == "submitted":
                cur = self._conn.execute(
                    "UPDATE urls SET status = ?, submitted_at = ? WHERE id = ?",
                    (status, now, url_id),
                )
            elif tier is not None:
                cur = self._conn.execute(
                    "UPDATE urls SET status = ?, tier = ?, reject_reason = COALESCE(?, reject_reason) WHERE id = ?",
                    (status, tier, reject_reason, url_id),
                )
            else:
                cur = self._conn.execute(
                    "UPDATE urls SET status = ?, reject_reason = COALESCE(?, reject_reason) WHERE id = ?",
                    (status, reject_reason, url_id),
                )
            self._conn.commit()
            return cur.rowcount > 0

    def claim_next_batch(
        self,
        *,
        limit: int = 20,
        tier: Optional[int] = None,
        category: Optional[str] = None,
        exclude_injected: bool = True,
    ) -> Tuple[Optional[int], List[Dict[str, Any]]]:
        """Atomically claim the next <=20 verified_ready URLs as a batch for Day-0 Blitz submit."""
        limit = max(1, min(20, limit))
        clauses = ["status = 'verified_ready'", "batch_id IS NULL"]
        params: List[Any] = []
        if tier is not None and tier > 0:
            clauses.append("tier = ?")
            params.append(tier)
        if category and category != "all":
            clauses.append("category = ?")
            params.append(category)
        if exclude_injected and (not category or category == "all"):
            clauses.append("category != 'judol_injected'")

        with self._lock:
            rows = self._conn.execute(
                f"""
                SELECT * FROM urls
                WHERE {' AND '.join(clauses)}
                ORDER BY tier ASC, heuristic_score DESC, COALESCE(ai_confidence, 0) DESC, id ASC
                LIMIT ?
                """,
                params + [limit],
            ).fetchall()

            if not rows:
                return None, []

            now = utc_now_iso()
            cur = self._conn.execute(
                "INSERT INTO batches (created_at, url_count, status, tier_filter) VALUES (?, ?, 'claimed', ?)",
                (now, len(rows), str(tier or "all")),
            )
            batch_id = cur.lastrowid
            ids = [r["id"] for r in rows]
            placeholders = ",".join("?" for _ in ids)
            self._conn.execute(
                f"UPDATE urls SET batch_id = ? WHERE id IN ({placeholders})",
                [batch_id] + ids,
            )
            self._conn.commit()
            return batch_id, [dict(r) for r in rows]

    def mark_batch_submitted(self, batch_id: int) -> int:
        now = utc_now_iso()
        with self._lock:
            cur = self._conn.execute(
                "UPDATE urls SET status = 'submitted', submitted_at = ? WHERE batch_id = ? AND status = 'verified_ready'",
                (now, batch_id),
            )
            self._conn.execute(
                "UPDATE batches SET status = 'submitted' WHERE id = ?",
                (batch_id,),
            )
            self._conn.commit()
            return cur.rowcount

    def release_batch(self, batch_id: int) -> int:
        """Undo a claimed batch back to verified_ready queue (if user didn't submit it)."""
        with self._lock:
            cur = self._conn.execute(
                "UPDATE urls SET batch_id = NULL WHERE batch_id = ? AND status = 'verified_ready'",
                (batch_id,),
            )
            self._conn.execute("UPDATE batches SET status = 'released' WHERE id = ?", (batch_id,))
            self._conn.commit()
            return cur.rowcount

    def get_active_or_recent_batches(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            batches = self._conn.execute(
                "SELECT * FROM batches ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            out = []
            for b in batches:
                bd = dict(b)
                urls = self._conn.execute(
                    "SELECT id, canonical_key, submit_url, category, tier, status, heuristic_score, ai_reason FROM urls WHERE batch_id = ? ORDER BY id ASC",
                    (b["id"],),
                ).fetchall()
                bd["urls"] = [dict(u) for u in urls]
                out.append(bd)
            return out

    def get_top_brand_stems(self, limit: int = 30) -> List[str]:
        """Return confirmed/high-score root domains for crt.sh brand-mirror pivoting."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT DISTINCT root_domain FROM urls
                WHERE status IN ('verified_ready', 'submitted', 'valid_confirmed', 'live_candidate')
                  AND category IN ('judol', 'phishing_id', 'pinjol_ilegal')
                ORDER BY heuristic_score DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [r["root_domain"] for r in rows]

    # ------------------------------------------------------------------
    # Settings & Jobs
    # ------------------------------------------------------------------
    def get_settings(self) -> Dict[str, str]:
        with self._lock:
            rows = self._conn.execute("SELECT key, value FROM settings").fetchall()
        return {r["key"]: r["value"] for r in rows}

    def set_settings(self, updates: Dict[str, str]) -> None:
        now = utc_now_iso()
        with self._lock:
            for k, v in updates.items():
                self._conn.execute(
                    """
                    INSERT INTO settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (k, str(v), now),
                )
            self._conn.commit()

    def start_job(self, job_type: str, summary: str = "") -> int:
        now = utc_now_iso()
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO jobs (job_type, status, started_at, summary) VALUES (?, 'running', ?, ?)",
                (job_type, now, summary),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def finish_job(self, job_id: int, *, status: str = "completed", summary: str = "", metrics: Optional[Dict[str, Any]] = None) -> None:
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                "UPDATE jobs SET status = ?, finished_at = ?, summary = ?, metrics = ? WHERE id = ?",
                (status, now, summary, json.dumps(metrics or {}, ensure_ascii=False), job_id),
            )
            self._conn.commit()

    def recent_jobs(self, limit: int = 15) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d["metrics"] = json.loads(d["metrics"] or "{}")
            except Exception:
                d["metrics"] = {}
            result.append(d)
        return result

    # ------------------------------------------------------------------
    # Dashboard & Write-Up Analytics
    # ------------------------------------------------------------------
    def get_stats(self) -> Dict[str, Any]:
        with self._lock:
            total = self._conn.execute("SELECT COUNT(*) FROM urls").fetchone()[0]
            by_status = {
                r["status"]: r["cnt"]
                for r in self._conn.execute("SELECT status, COUNT(*) AS cnt FROM urls GROUP BY status").fetchall()
            }
            by_category = {
                r["category"]: r["cnt"]
                for r in self._conn.execute(
                    "SELECT category, COUNT(*) AS cnt FROM urls WHERE status IN ('verified_ready','submitted','valid_confirmed','needs_review','live_candidate') GROUP BY category"
                ).fetchall()
            }
            by_source = {
                r["source"]: r["cnt"]
                for r in self._conn.execute("SELECT source, COUNT(*) AS cnt FROM urls GROUP BY source ORDER BY cnt DESC").fetchall()
            }
            ready_by_tier = {
                str(r["tier"]): r["cnt"]
                for r in self._conn.execute(
                    "SELECT tier, COUNT(*) AS cnt FROM urls WHERE status = 'verified_ready' AND batch_id IS NULL GROUP BY tier"
                ).fetchall()
            }
            ai_pending = self._conn.execute(
                "SELECT COUNT(*) FROM urls WHERE status IN ('live_candidate','needs_review','verified_ready') AND ai_verdict IS NULL"
            ).fetchone()[0]
            unique_roots_ready = self._conn.execute(
                "SELECT COUNT(DISTINCT root_domain) FROM urls WHERE status IN ('verified_ready','submitted','valid_confirmed')"
            ).fetchone()[0]

        db_size_mb = round(os.path.getsize(self.db_path) / (1024 * 1024), 2) if os.path.exists(self.db_path) else 0.0
        disk = shutil.disk_usage(Path(self.db_path).parent)
        disk_free_gb = round(disk.free / (1024 ** 3), 2)
        disk_total_gb = round(disk.total / (1024 ** 3), 2)

        return {
            "total_urls": total,
            "by_status": by_status,
            "by_category": by_category,
            "by_source": by_source,
            "ready_unbatched_by_tier": ready_by_tier,
            "ready_unbatched_total": sum(ready_by_tier.values()),
            "ai_pending": ai_pending,
            "unique_roots_ready": unique_roots_ready,
            "db_size_mb": db_size_mb,
            "disk_free_gb": disk_free_gb,
            "disk_total_gb": disk_total_gb,
        }

"""Orchestrator for running passive discovery engines cleanly with job tracking."""

from __future__ import annotations

from typing import Any, Dict

from src.database import HunterDB
from src.discovery.crtsh_miner import run_crtsh_miner
from src.discovery.feeds_miner import run_feeds_miner
from src.discovery.urlscan_miner import run_urlscan_miner


async def run_discovery_suite(
    db: HunterDB,
    *,
    engine: str = "all",
    urlscan_api_key: str = "",
) -> Dict[str, Any]:
    """Run one or all passive discovery engines and record job metrics."""
    job_id = db.start_job(f"discovery:{engine}", f"Menjalankan discovery engine: {engine}")
    results: Dict[str, Any] = {}
    total_inserted = 0

    try:
        if engine in ("all", "urlscan"):
            res = await run_urlscan_miner(db, api_key=urlscan_api_key)
            results["urlscan"] = res
            total_inserted += res.get("inserted", 0)

        if engine in ("all", "crtsh"):
            res = await run_crtsh_miner(db, include_brand_pivots=True)
            results["crtsh"] = res
            total_inserted += res.get("inserted", 0)

        if engine in ("all", "feeds"):
            res = await run_feeds_miner(db)
            results["feeds"] = res
            total_inserted += res.get("inserted", 0)

        summary = f"Selesai ({engine}): +{total_inserted} kandidat unik baru ditemukan"
        db.finish_job(job_id, status="completed", summary=summary, metrics=results)
        return {"job_id": job_id, "total_inserted": total_inserted, "details": results}
    except Exception as exc:
        db.finish_job(job_id, status="failed", summary=str(exc)[:200], metrics=results)
        raise

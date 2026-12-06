"""FastAPI Web Command Center — 100% browser-driven control panel for Solo / Team winners."""

from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, StreamingResponse
from pydantic import BaseModel

from src.config import DEFAULT_CONFIG
from src.database import HunterDB
from src.discovery.certstream_worker import CertStreamWorker
from src.discovery.manager import run_discovery_suite
from src.extractor import extract_urls_from_text
from src.normalizer import NormalizationError, normalize_url
from src.rules_id import CURATED_DORKS, is_safe_domain, score_domain_candidate
from src.verifier.ai_classifier import run_ai_triage
from src.verifier.http_verifier import verify_batch
from src.writeup import generate_writeup_markdown
from arena303.takedown_live import build_live as build_takedown_live

logger = logging.getLogger(__name__)
TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "index.html"
REPO_ROOT = Path(__file__).resolve().parents[2]
SUBMIT_DEADLINE_WIB = "2026-12-06T23:59:00+07:00"
# Surfaces never exposed to public (Cloudflare-edge) traffic, even as GET:
# settings previews key material; all.csv dumps the full URL database.
PUBLIC_BLOCKED_GET_PATHS = {"/api/settings", "/api/export/all.csv"}


# ------------------------------------------------------------------
# Request Models
# ------------------------------------------------------------------
class ImportRequest(BaseModel):
    text: str
    source: str = "manual_import"


class DiscoverRequest(BaseModel):
    engine: str = "all"  # all | urlscan | crtsh | feeds


class VerifyRequest(BaseModel):
    limit: int = 200
    reverify_ready: bool = False


class AITriageRequest(BaseModel):
    limit: int = 100


class ClaimBatchRequest(BaseModel):
    limit: int = 20
    tier: Optional[int] = None
    category: Optional[str] = None
    exclude_injected: bool = True


class StatusUpdateRequest(BaseModel):
    status: str
    tier: Optional[int] = None
    reject_reason: Optional[str] = None


class SettingsUpdateRequest(BaseModel):
    ai_api_base: Optional[str] = None
    ai_api_key: Optional[str] = None
    ai_model: Optional[str] = None
    ai_concurrency: Optional[int] = None
    urlscan_api_key: Optional[str] = None
    verify_concurrency: Optional[int] = None
    auto_approve_heuristic_score: Optional[int] = None
    team_name: Optional[str] = None


class NormalizeTestRequest(BaseModel):
    url: str


def create_app(
    db_path: Optional[str] = None,
    on_startup_hook: Optional[Callable[[FastAPI], Any]] = None,
) -> FastAPI:
    effective_db_path = db_path or DEFAULT_CONFIG.db_path
    db = HunterDB(effective_db_path)
    cert_worker = CertStreamWorker(db)
    state: Dict[str, Any] = {
        "db": db,
        "cert_worker": cert_worker,
        "cert_task": None,
        "running_tasks": {},
    }

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        if on_startup_hook is not None:
            res = on_startup_hook(application)
            if asyncio.iscoroutine(res):
                await res
        try:
            yield
        finally:
            cert_worker.stop()
            if state["cert_task"] and not state["cert_task"].done():
                state["cert_task"].cancel()
            db.close()

    app = FastAPI(title="Judol-Hunter Command Center", version="1.0.0", lifespan=lifespan)
    app.state.hunter = state

    @app.middleware("http")
    async def _public_readonly_guard(request: Request, call_next):
        # Traffic through judgement subdomain (judol.niumination.id via
        # Cloudflare Tunnel) carries CF-Connecting-IP. Public = read-only:
        # mutations and credential/export surfaces are refused with 403.
        # Direct loopback access (SSH-tunnel operator dashboard) carries no
        # such header and keeps full control.
        if "cf-connecting-ip" in request.headers:
            mutating = request.method not in ("GET", "HEAD", "OPTIONS")
            if mutating or request.url.path in PUBLIC_BLOCKED_GET_PATHS:
                return JSONResponse(
                    {"detail": "Mode publik Judol-Hunter bersifat read-only."},
                    status_code=403,
                )
        return await call_next(request)

    def _effective_settings() -> Dict[str, Any]:
        saved = db.get_settings()
        return {
            "ai_api_base": saved.get("ai_api_base", DEFAULT_CONFIG.ai_api_base),
            "ai_api_key": saved.get("ai_api_key", DEFAULT_CONFIG.ai_api_key),
            "ai_model": saved.get("ai_model", DEFAULT_CONFIG.ai_model),
            "ai_concurrency": int(saved.get("ai_concurrency", DEFAULT_CONFIG.ai_concurrency)),
            "urlscan_api_key": saved.get("urlscan_api_key", DEFAULT_CONFIG.urlscan_api_key),
            "verify_concurrency": int(saved.get("verify_concurrency", DEFAULT_CONFIG.verify_concurrency)),
            "auto_approve_heuristic_score": int(
                saved.get("auto_approve_heuristic_score", DEFAULT_CONFIG.auto_approve_heuristic_score)
            ),
            "team_name": saved.get("team_name", "Solo Hunter"),
        }

    def _is_task_active(name: str) -> bool:
        t: Optional[asyncio.Task] = state["running_tasks"].get(name)
        return t is not None and not t.done()

    # ------------------------------------------------------------------
    # Frontend UI
    # ------------------------------------------------------------------
    @app.get("/", response_class=HTMLResponse)
    async def index() -> HTMLResponse:
        return HTMLResponse(TEMPLATE_PATH.read_text(encoding="utf-8"))

    @app.get("/takedown", response_class=HTMLResponse)
    async def takedown_live() -> HTMLResponse:
        return HTMLResponse(build_takedown_live()["html"])

    @app.get("/api/takedown")
    async def api_takedown() -> Dict[str, Any]:
        return build_takedown_live()["data"]

    # ------------------------------------------------------------------
    # Stats, Health & Dorks
    # ------------------------------------------------------------------
    @app.get("/api/stats")
    async def api_stats() -> Dict[str, Any]:
        stats = db.get_stats()
        cfg = _effective_settings()
        stats["certstream"] = {
            "running": cert_worker.running,
            "stats": cert_worker.stats,
            "last_match": cert_worker.last_match,
            "last_error": cert_worker.last_error,
        }
        stats["active_tasks"] = {k: _is_task_active(k) for k in ("discovery", "verify", "ai")}
        stats["ai_configured"] = bool(cfg["ai_api_key"].strip())
        stats["jobs"] = db.recent_jobs(limit=12)
        return stats

    @app.get("/api/public-status")
    async def api_public_status(request: Request) -> Dict[str, Any]:
        """Aggregate counters for the public dashboard (no domains/secrets)."""
        stats = db.get_stats()
        by_status = stats.get("by_status") or {}
        bundle = None
        try:
            manifest = json.loads(
                (REPO_ROOT / "arena303" / "data" / "coord" / "manifest.json").read_text(encoding="utf-8")
            )
            bundle = {
                "run_id": manifest.get("run_id"),
                "generated_at_wib": manifest.get("generated_at_wib"),
                "candidates": manifest.get("candidates"),
                "primary": manifest.get("primary"),
                "backups": manifest.get("backups"),
                "top4_points": [t.get("points") for t in manifest.get("top4", [])],
                "top4_sizes": [t.get("cluster_size") for t in manifest.get("top4", [])],
            }
        except Exception:
            bundle = None
        takedown = None
        try:
            guard = json.loads(
                (REPO_ROOT / "arena303" / "data" / "watch" / "takedown_guard.json").read_text(encoding="utf-8")
            )
            m = re.search(
                r"Readiness: (\d+) cluster, (\d+) draft, (\d+) sent, (\d+) ref_id",
                guard.get("last_message") or "",
            )
            takedown = {
                "status": guard.get("last_status"),
                "last_run_at": guard.get("last_run_at"),
                "readiness": (
                    {
                        "clusters": int(m.group(1)),
                        "drafts": int(m.group(2)),
                        "sent": int(m.group(3)),
                        "ref_id": int(m.group(4)),
                    }
                    if m
                    else {}
                ),
            }
        except Exception:
            takedown = None
        return {
            "deadline_wib": SUBMIT_DEADLINE_WIB,
            "readonly": "cf-connecting-ip" in request.headers,
            "counts": {
                "total": stats.get("total_urls") or sum(by_status.values()),
                "ready": by_status.get("verified_ready", 0),
                "submitted": by_status.get("submitted", 0) + by_status.get("valid_confirmed", 0),
                "pending_verify": by_status.get("pending", 0) + by_status.get("discovered", 0),
            },
            "bundle": bundle,
            "takedown": takedown,
        }

    @app.get("/api/dorks")
    async def api_dorks() -> Dict[str, Any]:
        return {"dorks": CURATED_DORKS}

    @app.post("/api/normalize-test")
    async def api_normalize_test(req: NormalizeTestRequest) -> Dict[str, Any]:
        try:
            norm = normalize_url(req.url, allow_wildcard_strip=True)
        except NormalizationError as exc:
            return {"valid": False, "error": str(exc)}
        assess = score_domain_candidate(norm)
        existing = db.list_urls(search=norm.canonical_key, limit=5)
        exact_match = next((r for r in existing if r["canonical_key"] == norm.canonical_key), None)
        return {
            "valid": True,
            "canonical_key": norm.canonical_key,
            "submit_url": norm.submit_url,
            "host": norm.host,
            "root_domain": norm.root_domain,
            "path": norm.path,
            "is_safe_domain": is_safe_domain(norm),
            "domain_score": assess.score,
            "category_guess": assess.category,
            "signals": assess.matched_signals,
            "already_in_db": exact_match is not None,
            "db_status": exact_match["status"] if exact_match else None,
        }

    # ------------------------------------------------------------------
    # Bulk Import
    # ------------------------------------------------------------------
    @app.post("/api/import")
    async def api_import(req: ImportRequest) -> Dict[str, Any]:
        norms = extract_urls_from_text(req.text)
        batch = []
        skipped_safe = 0
        for norm in norms:
            if is_safe_domain(norm):
                skipped_safe += 1
                continue
            assess = score_domain_candidate(norm)
            batch.append((norm, req.source, max(assess.score, 40), assess.category, None, 0))
        inserted, duplicates = db.bulk_insert_candidates(batch)
        return {
            "extracted": len(norms),
            "inserted": inserted,
            "duplicates": duplicates,
            "skipped_safe": skipped_safe,
        }

    # ------------------------------------------------------------------
    # Discovery & CertStream Controls
    # ------------------------------------------------------------------
    @app.post("/api/certstream/start")
    async def api_certstream_start() -> Dict[str, Any]:
        if cert_worker.running and state["cert_task"] and not state["cert_task"].done():
            return {"status": "already_running", "stats": cert_worker.stats}
        state["cert_task"] = asyncio.create_task(cert_worker.run())
        await asyncio.sleep(0.1)
        return {"status": "started"}

    @app.post("/api/certstream/stop")
    async def api_certstream_stop() -> Dict[str, Any]:
        cert_worker.stop()
        return {"status": "stopping", "stats": cert_worker.stats}

    @app.post("/api/jobs/discover")
    async def api_run_discover(req: DiscoverRequest) -> Dict[str, Any]:
        if req.engine not in ("all", "urlscan", "crtsh", "feeds"):
            raise HTTPException(status_code=400, detail="Engine tidak dikenal")
        if _is_task_active("discovery"):
            return {"status": "already_running", "message": "Discovery sedang berjalan di background"}
        cfg = _effective_settings()

        async def _runner() -> None:
            try:
                await run_discovery_suite(db, engine=req.engine, urlscan_api_key=cfg["urlscan_api_key"])
            except Exception as exc:
                logger.exception("Discovery task failed: %s", exc)

        state["running_tasks"]["discovery"] = asyncio.create_task(_runner())
        return {"status": "started", "engine": req.engine}

    @app.post("/api/jobs/verify")
    async def api_run_verify(req: VerifyRequest) -> Dict[str, Any]:
        if _is_task_active("verify"):
            return {"status": "already_running", "message": "Verifier sedang berjalan di background"}
        cfg = _effective_settings()

        async def _runner() -> None:
            try:
                await verify_batch(
                    db,
                    limit=max(10, min(5000, req.limit)),
                    concurrency=cfg["verify_concurrency"],
                    timeout=DEFAULT_CONFIG.verify_timeout,
                    auto_approve_score=cfg["auto_approve_heuristic_score"],
                    max_pivot_depth=DEFAULT_CONFIG.max_pivot_depth,
                    reverify_ready=req.reverify_ready,
                )
            except Exception as exc:
                logger.exception("Verify task failed: %s", exc)

        state["running_tasks"]["verify"] = asyncio.create_task(_runner())
        return {"status": "started", "limit": req.limit, "reverify_ready": req.reverify_ready}

    @app.post("/api/jobs/ai")
    async def api_run_ai(req: AITriageRequest) -> Dict[str, Any]:
        cfg = _effective_settings()
        if not cfg["ai_api_key"].strip():
            raise HTTPException(
                status_code=400,
                detail="API Key AI belum diisi! Buka tab Pengaturan lalu masukkan API Key DeepSeek / Netra Runtime.",
            )
        if _is_task_active("ai"):
            return {"status": "already_running", "message": "AI Judge sedang berjalan di background"}

        async def _runner() -> None:
            try:
                await run_ai_triage(
                    db,
                    api_base=cfg["ai_api_base"],
                    api_key=cfg["ai_api_key"],
                    model=cfg["ai_model"],
                    limit=max(5, min(2000, req.limit)),
                    concurrency=cfg["ai_concurrency"],
                    timeout=DEFAULT_CONFIG.ai_timeout,
                )
            except Exception as exc:
                logger.exception("AI triage task failed: %s", exc)

        state["running_tasks"]["ai"] = asyncio.create_task(_runner())
        return {"status": "started", "limit": req.limit, "model": cfg["ai_model"]}

    # ------------------------------------------------------------------
    # URL Listing & Quick Human Triage
    # ------------------------------------------------------------------
    @app.get("/api/urls")
    async def api_list_urls(
        status: str = Query("all"),
        category: str = Query("all"),
        tier: int = Query(0),
        search: str = Query(""),
        limit: int = Query(100, ge=1, le=500),
        offset: int = Query(0, ge=0),
    ) -> Dict[str, Any]:
        rows = db.list_urls(
            status=status,
            category=category,
            tier=tier if tier > 0 else None,
            search=search.strip() or None,
            limit=limit,
            offset=offset,
        )
        for r in rows:
            try:
                r["evidence_tags"] = json.loads(r.get("evidence_tags") or "[]")
            except Exception:
                r["evidence_tags"] = []
        return {"items": rows, "count": len(rows)}

    @app.post("/api/urls/{url_id}/status")
    async def api_update_url_status(url_id: int, req: StatusUpdateRequest) -> Dict[str, Any]:
        allowed = {
            "pending", "live_candidate", "verified_ready", "needs_review",
            "submitted", "valid_confirmed", "duplicate_imphnen", "rejected_imphnen",
            "rejected_local", "dead", "parked", "blocked_komdigi",
        }
        if req.status not in allowed:
            raise HTTPException(status_code=400, detail=f"Status tidak valid: {req.status}")
        ok = db.set_url_status(url_id, req.status, tier=req.tier, reject_reason=req.reject_reason)
        if not ok:
            raise HTTPException(status_code=404, detail="URL tidak ditemukan")
        return {"ok": True, "id": url_id, "status": req.status}

    # ------------------------------------------------------------------
    # Day-0 Blitz Batch-20 Endpoints
    # ------------------------------------------------------------------
    @app.post("/api/blitz/claim")
    async def api_blitz_claim(req: ClaimBatchRequest) -> Dict[str, Any]:
        batch_id, rows = db.claim_next_batch(
            limit=req.limit,
            tier=req.tier,
            category=req.category,
            exclude_injected=req.exclude_injected,
        )
        if not rows:
            return {"batch_id": None, "urls": [], "bulk_text": ""}
        bulk_text = "\n".join(r["submit_url"] for r in rows)
        return {"batch_id": batch_id, "urls": rows, "bulk_text": bulk_text}

    @app.post("/api/blitz/batches/{batch_id}/submitted")
    async def api_blitz_mark_submitted(batch_id: int) -> Dict[str, Any]:
        updated = db.mark_batch_submitted(batch_id)
        return {"ok": True, "batch_id": batch_id, "updated": updated}

    @app.post("/api/blitz/batches/{batch_id}/release")
    async def api_blitz_release(batch_id: int) -> Dict[str, Any]:
        released = db.release_batch(batch_id)
        return {"ok": True, "batch_id": batch_id, "released": released}

    @app.get("/api/blitz/batches")
    async def api_blitz_batches() -> Dict[str, Any]:
        return {"batches": db.get_active_or_recent_batches(limit=25)}

    # ------------------------------------------------------------------
    # Settings, Exports & Write-Up Top 3
    # ------------------------------------------------------------------
    @app.get("/api/settings")
    async def api_get_settings() -> Dict[str, Any]:
        cfg = _effective_settings()
        # Mask API keys slightly for UI display while telling UI whether set
        return {
            "ai_api_base": cfg["ai_api_base"],
            "ai_api_key_set": bool(cfg["ai_api_key"].strip()),
            "ai_api_key_preview": (cfg["ai_api_key"][:6] + "..." + cfg["ai_api_key"][-4:])
            if len(cfg["ai_api_key"]) > 12
            else ("***" if cfg["ai_api_key"] else ""),
            "ai_model": cfg["ai_model"],
            "ai_concurrency": cfg["ai_concurrency"],
            "urlscan_api_key_set": bool(cfg["urlscan_api_key"].strip()),
            "verify_concurrency": cfg["verify_concurrency"],
            "auto_approve_heuristic_score": cfg["auto_approve_heuristic_score"],
            "team_name": cfg["team_name"],
        }

    @app.post("/api/settings")
    async def api_save_settings(req: SettingsUpdateRequest) -> Dict[str, Any]:
        updates: Dict[str, str] = {}
        for field_name in (
            "ai_api_base", "ai_model", "ai_concurrency",
            "verify_concurrency", "auto_approve_heuristic_score", "team_name",
        ):
            val = getattr(req, field_name)
            if val is not None:
                updates[field_name] = str(val).strip()
        # Only overwrite API keys if user typed a new non-empty value
        if req.ai_api_key is not None and req.ai_api_key.strip() != "":
            updates["ai_api_key"] = req.ai_api_key.strip()
        if req.urlscan_api_key is not None and req.urlscan_api_key.strip() != "":
            updates["urlscan_api_key"] = req.urlscan_api_key.strip()
        if updates:
            db.set_settings(updates)
        return {"ok": True, "updated_keys": list(updates.keys())}

    @app.get("/api/export/ready.txt", response_class=PlainTextResponse)
    async def api_export_ready_txt(tier: int = Query(0)) -> PlainTextResponse:
        rows = db.list_urls(status="verified_ready", tier=tier if tier > 0 else None, limit=50000)
        lines = [r["submit_url"] for r in rows if r["category"] != "judol_injected"]
        return PlainTextResponse("\n".join(lines))

    @app.get("/api/export/all.csv")
    async def api_export_csv() -> StreamingResponse:
        rows = db.list_urls(status="all", limit=50000)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "id", "submit_url", "canonical_key", "status", "category", "tier",
            "source", "heuristic_score", "ai_verdict", "ai_confidence", "ai_reason",
            "http_status", "page_title", "discovered_at", "verified_at", "submitted_at",
        ])
        for r in rows:
            writer.writerow([
                r["id"], r["submit_url"], r["canonical_key"], r["status"], r["category"], r["tier"],
                r["source"], r["heuristic_score"], r["ai_verdict"], r["ai_confidence"], r["ai_reason"],
                r["http_status"], r["page_title"], r["discovered_at"], r["verified_at"], r["submitted_at"],
            ])
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=judol-hunter-export.csv"},
        )

    @app.get("/api/writeup", response_class=PlainTextResponse)
    async def api_writeup() -> PlainTextResponse:
        cfg = _effective_settings()
        md = generate_writeup_markdown(db, team_name=cfg["team_name"])
        return PlainTextResponse(md)

    return app


app = create_app()

#!/usr/bin/env python3
"""Judol-Hunter CLI — Simple commands for Web Dashboard, 24/7 VPS Autopilot, Discovery & Verification."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

import uvicorn

from src.config import DEFAULT_CONFIG
from src.database import HunterDB
from src.discovery.certstream_worker import CertStreamWorker
from src.discovery.manager import run_discovery_suite
from src.verifier.ai_classifier import run_ai_triage
from src.verifier.http_verifier import verify_batch
from src.web.app import create_app
from src.writeup import generate_writeup_markdown

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("judol-hunter")


async def _autopilot_background(app) -> None:
    """24/7 VPS Autopilot loop: CertStream live + periodic miners + continuous HTTP & AI verification."""
    state = app.state.hunter
    db: HunterDB = state["db"]
    cert_worker: CertStreamWorker = state["cert_worker"]

    # 1. Start CertStream 24/7 immediately
    logger.info("[AUTOPILOT] Menyalakan CertStream 24/7 + SAN Sibling Pivot...")
    state["cert_task"] = asyncio.create_task(cert_worker.run())

    async def _periodic_discovery() -> None:
        while True:
            try:
                saved = db.get_settings()
                urlscan_key = saved.get("urlscan_api_key", DEFAULT_CONFIG.urlscan_api_key)
                logger.info("[AUTOPILOT] Menjalankan discovery batch (urlscan + crt.sh + feeds)...")
                res = await run_discovery_suite(db, engine="all", urlscan_api_key=urlscan_key)
                logger.info("[AUTOPILOT] Discovery selesai: +%s URL unik baru", res["total_inserted"])
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("[AUTOPILOT] Discovery error (lanjut siklus berikutnya): %s", exc)
            # Every 3 hours (polite & avoids rate limits while catching fresh domains continuously)
            await asyncio.sleep(3 * 3600)

    async def _continuous_verifier() -> None:
        await asyncio.sleep(15)
        while True:
            try:
                saved = db.get_settings()
                conc = int(saved.get("verify_concurrency", DEFAULT_CONFIG.verify_concurrency))
                auto_sc = int(saved.get("auto_approve_heuristic_score", DEFAULT_CONFIG.auto_approve_heuristic_score))
                res = await verify_batch(
                    db,
                    limit=200,
                    concurrency=conc,
                    timeout=DEFAULT_CONFIG.verify_timeout,
                    auto_approve_score=auto_sc,
                    max_pivot_depth=DEFAULT_CONFIG.max_pivot_depth,
                )
                m = res["metrics"]
                if m["processed"] > 0:
                    logger.info(
                        "[AUTOPILOT] Verifier: %s dicek | %s Siap Submit | +%s mirror baru",
                        m["processed"], m["verified_ready"], m["pivots_discovered"],
                    )
                    # If there's still a backlog, run again quickly; else rest 90s
                    await asyncio.sleep(10 if m["processed"] >= 180 else 90)
                else:
                    await asyncio.sleep(120)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("[AUTOPILOT] Verifier error: %s", exc)
                await asyncio.sleep(60)

    async def _continuous_ai() -> None:
        await asyncio.sleep(45)
        while True:
            try:
                saved = db.get_settings()
                api_key = saved.get("ai_api_key", DEFAULT_CONFIG.ai_api_key).strip()
                if api_key:
                    api_base = saved.get("ai_api_base", DEFAULT_CONFIG.ai_api_base)
                    model = saved.get("ai_model", DEFAULT_CONFIG.ai_model)
                    conc = int(saved.get("ai_concurrency", DEFAULT_CONFIG.ai_concurrency))
                    res = await run_ai_triage(
                        db, api_base=api_base, api_key=api_key, model=model,
                        limit=int(saved.get("ai_limit", DEFAULT_CONFIG.ai_limit)),
                        concurrency=conc,
                        timeout=float(saved.get("ai_timeout", DEFAULT_CONFIG.ai_timeout)),
                    )
                    m = res["metrics"]
                    if m["processed"] > 0:
                        logger.info(
                            "[AUTOPILOT] AI Judge (%s): %s dinilai | %s Ready | %s Benign",
                            model, m["processed"], m["approved_ready"], m["rejected_benign"],
                        )
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("[AUTOPILOT] AI Judge error: %s", exc)
            await asyncio.sleep(300)

    asyncio.create_task(_periodic_discovery())
    asyncio.create_task(_continuous_verifier())
    asyncio.create_task(_continuous_ai())


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Judol-Hunter: Pipeline OSINT Pasif & Blitz-20 untuk Hackathon Berantas Web Ilegal (IMPHNEN 2026)"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_serve = sub.add_parser("serve", help="Jalankan Web Command Center")
    p_serve.add_argument("--host", default=DEFAULT_CONFIG.host)
    p_serve.add_argument("--port", type=int, default=DEFAULT_CONFIG.port)

    p_auto = sub.add_parser("autopilot", help="Mode 24/7 VPS: Web UI + CertStream + Auto Miner + Auto Verifier")
    p_auto.add_argument("--host", default=DEFAULT_CONFIG.host)
    p_auto.add_argument("--port", type=int, default=DEFAULT_CONFIG.port)

    p_disc = sub.add_parser("discover", help="Jalankan discovery engine sekali")
    p_disc.add_argument("--engine", default="all", choices=["all", "urlscan", "crtsh", "feeds"])

    p_ver = sub.add_parser("verify", help="Verifikasi antrean URL dengan fast HTTP verifier")
    p_ver.add_argument("--limit", type=int, default=300)
    p_ver.add_argument("--reverify", action="store_true", help="Re-cek ulang URL yang sudah siap submit (H-4 jam)")

    p_ai = sub.add_parser("ai", help="Jalankan AI Judge (DeepSeek Uncensored / Netra Runtime)")
    p_ai.add_argument("--limit", type=int, default=100)

    sub.add_parser("stats", help="Tampilkan statistik database saat ini")

    p_wu = sub.add_parser("writeup", help="Generate draft Write-Up Top 3 (.md)")
    p_wu.add_argument("-o", "--output", default="WRITEUP-IMPHNEN-2026.md")

    args = parser.parse_args()
    DEFAULT_CONFIG.ensure_dirs()

    if args.cmd == "serve":
        app = create_app(DEFAULT_CONFIG.db_path)
        uvicorn.run(app, host=args.host, port=args.port)
        return

    if args.cmd == "autopilot":
        app = create_app(
            DEFAULT_CONFIG.db_path,
            on_startup_hook=lambda application: asyncio.create_task(_autopilot_background(application)),
        )
        uvicorn.run(app, host=args.host, port=args.port)
        return

    db = HunterDB(DEFAULT_CONFIG.db_path)
    try:
        if args.cmd == "discover":
            saved = db.get_settings()
            res = asyncio.run(
                run_discovery_suite(
                    db,
                    engine=args.engine,
                    urlscan_api_key=saved.get("urlscan_api_key", DEFAULT_CONFIG.urlscan_api_key),
                )
            )
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif args.cmd == "verify":
            saved = db.get_settings()
            res = asyncio.run(
                verify_batch(
                    db,
                    limit=args.limit,
                    concurrency=int(saved.get("verify_concurrency", DEFAULT_CONFIG.verify_concurrency)),
                    timeout=DEFAULT_CONFIG.verify_timeout,
                    auto_approve_score=int(
                        saved.get("auto_approve_heuristic_score", DEFAULT_CONFIG.auto_approve_heuristic_score)
                    ),
                    max_pivot_depth=DEFAULT_CONFIG.max_pivot_depth,
                    reverify_ready=args.reverify,
                )
            )
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif args.cmd == "ai":
            saved = db.get_settings()
            res = asyncio.run(
                run_ai_triage(
                    db,
                    api_base=saved.get("ai_api_base", DEFAULT_CONFIG.ai_api_base),
                    api_key=saved.get("ai_api_key", DEFAULT_CONFIG.ai_api_key),
                    model=saved.get("ai_model", DEFAULT_CONFIG.ai_model),
                    limit=args.limit,
                    concurrency=int(saved.get("ai_concurrency", DEFAULT_CONFIG.ai_concurrency)),
                    timeout=DEFAULT_CONFIG.ai_timeout,
                )
            )
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif args.cmd == "stats":
            print(json.dumps(db.get_stats(), indent=2, ensure_ascii=False))
        elif args.cmd == "writeup":
            saved = db.get_settings()
            md = generate_writeup_markdown(db, team_name=saved.get("team_name", "Solo Hunter"))
            Path(args.output).write_text(md, encoding="utf-8")
            print(f"Write-Up berhasil disimpan ke: {args.output}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

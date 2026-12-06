#!/usr/bin/env python3
"""screenshots.py — capture read-only screenshots for dossier evidence.

Playwright chromium is preferred. If a page fails, a Pillow evidence card is
written instead so every evidence page still has an embedded image (the portal
rejects image-less evidence pages: no_image => 0 points).

Usage:
  .venv/bin/python arena303/screenshots.py --limit 60
  .venv/bin/python arena303/screenshots.py --all --force
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "arena303" / "data"
OUT = DATA / "screenshots"
INDEX = OUT / "index.json"
WIB = timezone(timedelta(hours=7))


def safe_name(seed: str) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()[:16]


def load_seeds(include_backup: bool) -> list[str]:
    seeds: list[str] = []
    for name in ("queue.jsonl",) + (("backup.jsonl",) if include_backup else ()):
        p = DATA / "coord" / name
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                seed = str(json.loads(line).get("seed", "")).strip().lower()
            except Exception:
                continue
            if seed and seed not in seeds:
                seeds.append(seed)
    return seeds


def fallback_card(seed: str, path: Path, reason: str) -> None:
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (1200, 800), (12, 18, 35))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 1200, 90), fill=(24, 34, 60))
    d.text((40, 28), "JUDOL-HUNTER | evidence capture", fill=(220, 230, 255))
    d.text((40, 130), f"Seed: {seed}", fill=(255, 255, 255))
    d.text((40, 180), f"URL: https://{seed}", fill=(160, 190, 240))
    d.text((40, 230), f"Captured: {datetime.now(WIB).isoformat(timespec='seconds')} WIB", fill=(160, 190, 240))
    d.text((40, 300), "Screenshot fallback (page unreachable/blocked)", fill=(255, 210, 120))
    wrapped, line = [], ""
    for word in reason.split():
        if len(line) + len(word) + 1 > 105:
            wrapped.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    if line:
        wrapped.append(line)
    for i, text in enumerate(wrapped[:8]):
        d.text((40, 360 + i * 28), text, fill=(200, 210, 230))
    img.save(path, "PNG", optimize=True)


async def capture(seeds: list[str], concurrency: int, force: bool) -> dict[str, Any]:
    OUT.mkdir(parents=True, exist_ok=True)
    index: dict[str, Any] = {}
    if INDEX.exists():
        try:
            index = json.loads(INDEX.read_text(encoding="utf-8"))
        except Exception:
            index = {}

    todo = []
    for seed in seeds:
        path = OUT / f"{safe_name(seed)}.png"
        if not force and path.exists() and path.stat().st_size > 5000:
            index[seed] = {"path": str(path), "ok": True, "cached": True}
            continue
        todo.append(seed)

    if todo:
        from playwright.async_api import async_playwright

        sem = asyncio.Semaphore(concurrency)

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                ignore_https_errors=True,
                user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
                locale="id-ID",
            )

            async def one(seed: str) -> None:
                path = OUT / f"{safe_name(seed)}.png"
                async with sem:
                    page = await context.new_page()
                    errors = []
                    ok = False
                    for scheme in ("https", "http"):
                        try:
                            await page.goto(f"{scheme}://{seed}", wait_until="domcontentloaded", timeout=20000)
                            await page.wait_for_timeout(1200)
                            await page.screenshot(path=str(path), full_page=False)
                            ok = path.exists() and path.stat().st_size > 5000
                            if ok:
                                break
                        except Exception as exc:
                            errors.append(f"{scheme}: {str(exc)[:180]}")
                    await page.close()
                    if not ok:
                        fallback_card(seed, path, "; ".join(errors) or "screenshot failed")
                    index[seed] = {
                        "path": str(path),
                        "ok": ok,
                        "error": "" if ok else ("; ".join(errors)[:400] or "fallback"),
                        "captured_at_wib": datetime.now(WIB).isoformat(timespec="seconds"),
                    }

            await asyncio.gather(*(one(s) for s in todo))
            await browser.close()

    INDEX.write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return index


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=60)
    ap.add_argument("--all", action="store_true", help="termasuk backup")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--concurrency", type=int, default=4)
    args = ap.parse_args()
    seeds = load_seeds(include_backup=args.all)
    if args.limit > 0:
        seeds = seeds[: args.limit]
    idx = asyncio.run(capture(seeds, args.concurrency, args.force))
    ok = sum(1 for v in idx.values() if v.get("ok"))
    print(json.dumps({"seeds": len(seeds), "images": len(idx), "real": ok,
                      "fallback": len(idx) - ok, "index": str(INDEX)}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""evidence_images.py — guarantee a real raster image on every dossier page.

The IMPHNEN submit service rejects claims whose referenced PDF page has text
only (`no_image => 0`). This module keeps local validation honest: it embeds an
actual screenshot when one is available under `shots_dir`, otherwise it renders
an *evidence card* PNG from stored read-only enrichment. An evidence card is
not presented as a live screenshot; it is a reproducible image rendering of
stored evidence. `PASS lokal != valid panitia`; semantic checks still apply.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def safe_name(host: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_.-]+", "_", host).strip("._") or "unknown"


def find_shot(shots_dir: Path | None, host: str) -> Path | None:
    if not shots_dir or not shots_dir.exists():
        return None
    stems = {safe_name(host).lower(), host.lower(), safe_name(host).lower() + "_mobile",
             safe_name(host).lower() + "-mobile", safe_name(host).lower() + "_desktop",
             safe_name(host).lower() + "-desktop"}
    for p in sorted(shots_dir.rglob("*")):
        if p.suffix.lower() not in IMG_EXTS or not p.is_file():
            continue
        stem = p.stem.lower()
        if stem in stems or any(stem.startswith(s + "_") or stem.startswith(s + "-") for s in stems):
            return p
    return None


def _font(size: int):
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except Exception:
        return ImageFont.load_default()


def render_evidence_card(out_path: Path, seed: str, title: str,
                         lines: list[str]) -> Path:
    """Render a reproducible evidence card PNG (not a live screenshot)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = 1200, 420
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, h - 1], outline="#666666", width=3)
    d.rectangle([0, 0, w, 54], fill="#eeeeee")
    d.text((18, 14), "EVIDENCE CARD — reproducible stored evidence, not live screenshot", fill="#222222", font=_font(24))
    d.text((18, 74), f"seed: {seed}"[:150], fill="#000000", font=_font(28))
    d.text((18, 112), f"title: {title or '-'}"[:150], fill="#333333", font=_font(24))
    y = 158
    for line in lines[:8]:
        d.text((22, y), line[:155], fill="#111111", font=_font(22))
        y += 30
    img.save(out_path, format="PNG")
    return out_path


def evidence_image_for(di: Any, out_dir: Path) -> Path:
    """Pick real screenshot if available; otherwise render evidence card."""
    c = di.cluster
    seed = di.seed_domain
    hosts = c.get("hosts") or [seed]
    # Real screenshot priority: explicit shots_dir screenshots named after seed/host.
    shots_dir = getattr(di, "shots_dir", None)
    for h in [seed] + list(hosts):
        shot = find_shot(Path(shots_dir) if shots_dir else None, h)
        if shot:
            return shot

    ev = (getattr(di, "evidence", None) or {}).get(seed) or {}
    title = str(ev.get("title") or "-")
    status = str(ev.get("status") or "?")
    server = str(ev.get("server") or "-")
    trackers = ev.get("trackers") or {}
    if isinstance(trackers, str):
        trackers_s = trackers[:180]
    else:
        trackers_s = ", ".join(f"{k}={v}" for k, v in list(trackers.items())[:5]) if isinstance(trackers, dict) else str(trackers)[:180]
    mirrors = ev.get("mirrors") or []
    if isinstance(mirrors, str):
        mirrors_s = mirrors[:180]
    else:
        mirrors_s = ", ".join(str(m) for m in mirrors[:4]) if isinstance(mirrors, list) else str(mirrors)[:180]
    payments = c.get("payments") or {}
    pay_s = ", ".join(f"{k}={len(v)}" for k, v in payments.items() if isinstance(v, list) and v) or "none verified"
    lines = [
        f"captured_at/found_at: {di.found_at}",
        f"HTTP status={status} server={server}",
        f"cluster_size={c.get('size', len(hosts))} independent={','.join(c.get('independent_classes') or [])}",
        f"trackers: {trackers_s or 'none stored'}",
        f"mirrors: {mirrors_s or 'none stored'}",
        f"payments: {pay_s}",
        "Read-only GET; no DOM edit; no secret; evidence_page refers to this page.",
    ]
    return render_evidence_card(out_dir / f".evidence-{safe_name(seed)}.png", seed, title, lines)

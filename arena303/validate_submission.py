"""validate_submission.py — cek read-only dossier Hackathon 303 sebelum submit manual.

Memeriksa checklist Playbook Peserta: seed_domain valid, ai_used menyebut deepseek,
evidence_page menunjuk halaman fisik PDF yang benar, setiap halaman bukti punya
text layer (bukan gambar saja), batas ukuran/jumlah item, found_at tidak lebih
24 jam dari sekarang, dan tidak ada secret yang ikut tertulis di claims.json.

Pakai: .venv/bin/python arena303/validate_submission.py [dir-dossier ...]
Tanpa argumen: memeriksa semua dossier di arena303/data/dossiers/*/claims.json
Exit 0 = semua PASS (WARN diperbolehkan), 1 = ada FAIL.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOMAIN_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$", re.I)
SECRET_RE = re.compile(r"(sk-[A-Za-z0-9_-]{10,}|Bearer\s+\S{8,}|NETRA_API_KEY\s*=\s*\S+|AI_API_KEY\s*=\s*\S+)")


def parse_time(s: str) -> datetime | None:
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _page_has_image(page) -> bool:
    """True if a PDF page contains any raster image XObject.

    IMPHNEN submit rejects text-only evidence pages; local PASS must not
    claim readiness without checking the page images.
    """
    try:
        if len(page.images) > 0:
            return True
    except Exception:
        pass
    try:
        resources = page.get("/Resources") or {}
        xobjects = resources.get("/XObject") or {}
        if hasattr(xobjects, "get_object"):
            xobjects = xobjects.get_object()
        if hasattr(xobjects, "values"):
            return len(list(xobjects.values())) > 0
    except Exception:
        return False
    return False


def check_dossier(claims_path: Path) -> tuple[str, list[tuple[str, str, str]]]:
    """Return (label, [(status, name, detail)]) with status in PASS/WARN/FAIL."""
    out: list[tuple[str, str, str]] = []
    ddir = claims_path.parent
    label = ddir.name

    def add(status: str, name: str, detail: str = "") -> None:
        out.append((status, name, detail))

    raw = claims_path.read_bytes()
    add("PASS" if len(raw) <= 64 * 1024 else "FAIL", "claims.json <= 64 KB", f"{len(raw)} bytes")
    if SECRET_RE.search(raw.decode("utf-8", "replace")):
        add("FAIL", "tidak ada secret di claims.json", "ditemukan pola key/token")
    else:
        add("PASS", "tidak ada secret di claims.json")

    try:
        data = json.loads(raw)
    except Exception as e:
        add("FAIL", "claims.json valid JSON", str(e))
        return label, out

    seed = str(data.get("seed_domain", ""))
    add("PASS" if DOMAIN_RE.match(seed) else "FAIL", "seed_domain valid", seed or "(kosong)")
    add("PASS" if data.get("category_claim") else "WARN", "category_claim terisi", str(data.get("category_claim", "")))

    ai_used = " ".join(str(x) for x in data.get("ai_used") or [])
    add("PASS" if "deepseek" in ai_used.lower() else "FAIL",
        "ai_used menyebut deepseek", ai_used[:80] or "(kosong)")

    claims = data.get("claims") or []
    add("PASS" if 0 < len(claims) <= 40 else "FAIL", "jumlah item 1..40", f"{len(claims)} item")
    for c in claims:
        if str(c.get("item_code", "")).startswith("ACT_") and not c.get("ref_id"):
            add("FAIL", f"{c.get('item_code')} butuh ref_id", seed)

    fa = parse_time(str(data.get("found_at", "")))
    if fa is None:
        add("FAIL", "found_at ISO 8601 valid", str(data.get("found_at", "")))
    else:
        age_h = (datetime.now(timezone.utc) - fa).total_seconds() / 3600
        if age_h > 24:
            add("WARN", "found_at >24 jam — perbarui saat re-discovery dalam window", f"{age_h:.1f} jam lalu")
        elif age_h < 0:
            add("WARN", "found_at di masa depan", f"{age_h:.1f} jam")
        else:
            add("PASS", "found_at dalam 24 jam", f"{age_h:.1f} jam lalu")

    cluster = data.get("cluster_claim") or []
    add("PASS" if cluster else "WARN", "cluster_claim terisi", f"{len(cluster)} domain")

    pdf = ddir / "dossier.pdf"
    if not pdf.exists():
        add("FAIL", "dossier.pdf ada", str(pdf))
        return label, out
    size = pdf.stat().st_size
    add("PASS" if size <= 25 * 1024 * 1024 else "FAIL", "PDF <= 25 MB", f"{size} bytes")

    try:
        from pypdf import PdfReader
    except ImportError:
        add("FAIL", "pypdf tersedia untuk validator", "jalankan: .venv/bin/pip install pypdf")
        return label, out

    try:
        reader = PdfReader(str(pdf))
    except Exception as e:
        add("FAIL", "PDF terbaca", str(e))
        return label, out
    pages = len(reader.pages)
    add("PASS", "halaman PDF terbaca", f"{pages} halaman")

    page_text = []
    page_images = []
    for i, page in enumerate(reader.pages, 1):
        try:
            page_text.append(page.extract_text() or "")
        except Exception:
            page_text.append("")
        page_images.append(_page_has_image(page))

    for c in claims:
        code = str(c.get("item_code", "?"))
        pg = c.get("evidence_page")
        if not isinstance(pg, int) or pg < 1 or pg > pages:
            add("FAIL", f"{code} evidence_page dalam rentang", f"page={pg}, total={pages}")
        elif len(page_text[pg - 1].strip()) < 30:
            add("FAIL", f"{code} halaman {pg} punya text layer", f"{len(page_text[pg - 1].strip())} char teks")
        elif not page_images[pg - 1]:
            add("FAIL", f"{code} halaman {pg} punya screenshot/gambar",
                "IMPHNEN: halaman bukti tanpa screenshot/gambar dapat 0 poin")
        else:
            add("PASS", f"{code} -> halaman {pg} (teks + gambar terbukti)",
                f"{len(page_text[pg - 1].strip())} char + image")
    return label, out


def main() -> int:
    args = [Path(a) for a in sys.argv[1:]]
    targets: list[Path] = []
    for a in args:
        targets.append(a / "claims.json" if a.is_dir() else a)
    if not targets:
        targets = sorted((HERE / "data" / "dossiers").glob("*/claims.json"))
    if not targets:
        print("Tidak ada dossier ditemukan di arena303/data/dossiers/")
        return 1

    worst = 0
    rank = {"PASS": 0, "WARN": 1, "FAIL": 2}
    for t in targets:
        label, results = check_dossier(t)
        print(f"\n== {label} ==")
        for status, name, detail in results:
            worst = max(worst, rank[status])
            print(f"  [{status}] {name}" + (f" — {detail}" if detail else ""))
    print("\nRingkasan:", "FAIL ditemukan, perbaiki sebelum submit." if worst == 2
          else "Semua PASS/WARN — siap submit manual." if worst == 1 else "Semua PASS.")
    return 1 if worst == 2 else 0


if __name__ == "__main__":
    raise SystemExit(main())

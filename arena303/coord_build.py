#!/usr/bin/env python3
"""coord_build.py — build the 3-node submission bundle from validated dossiers.

Reads arena303/data/dossiers/index.json + claims.json + clusters.json, ranks
one seed per cluster, and writes a hash-verified outbox/queue/manifest under
arena303/data/coord/. No network, no submission, no secret.

Usage:
  .venv/bin/python arena303/coord_build.py --top 60 --team Niumination
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "arena303" / "data"
COORD = DATA / "coord"
WIB = timezone(timedelta(hours=7))
JUDOL_CATEGORIES = {"judol", "judol_injected"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def write_jsonl(path: Path, rows: list[dict]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def db_meta(seed: str) -> dict:
    db = ROOT / "data" / "hunter.db"
    if not db.exists():
        return {"root_domain": seed, "category": "unknown", "status": "unknown"}
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        row = con.execute(
            "SELECT root_domain, category, status FROM urls "
            "WHERE host=? OR root_domain=? "
            "ORDER BY (status='verified_ready') DESC LIMIT 1",
            (seed, seed),
        ).fetchone()
    finally:
        con.close()
    return dict(row) if row else {"root_domain": seed, "category": "unknown", "status": "unknown"}


def score(entry: dict, cluster: dict) -> tuple:
    payments = cluster.get("payments") or {}
    npay = sum(len(payments.get(k, [])) for k in ("banks", "ewallets", "qris", "va") if isinstance(payments.get(k), list))
    return (
        int(entry.get("total_points") or 0),
        int(cluster.get("size") or 0),
        len(cluster.get("independent_classes") or []),
        npay,
        len(cluster.get("deep") or []),
        int(entry.get("pages") or 0),
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=60)
    ap.add_argument("--team", default="Niumination")
    ap.add_argument("--index", default=str(DATA / "dossiers" / "index.json"))
    ap.add_argument("--clusters", default=str(DATA / "clusters.json"))
    ap.add_argument("--out", default=str(COORD))
    ap.add_argument("--exclude", default="uangme.id", help="comma-separated seeds to exclude")
    args = ap.parse_args()

    index = json.loads(Path(args.index).read_text(encoding="utf-8"))
    clusters = json.loads(Path(args.clusters).read_text(encoding="utf-8"))
    seed_to_cluster = {c["hosts"][0]: c for c in clusters if c.get("hosts")}
    excluded = {s.strip().lower() for s in args.exclude.split(",") if s.strip()}

    candidates: list[dict] = []
    skipped: list[dict] = []
    seen_roots: set[str] = set()

    for entry in index:
        seed = str(entry.get("seed", "")).strip().lower()
        cluster = seed_to_cluster.get(seed)
        if not seed or cluster is None:
            skipped.append({"seed": seed, "reason": "cluster_not_found"})
            continue
        if seed in excluded:
            skipped.append({"seed": seed, "reason": "excluded_seed"})
            continue
        meta = db_meta(seed)
        if meta.get("category") not in JUDOL_CATEGORIES:
            skipped.append({"seed": seed, "reason": f"category={meta.get('category')}"})
            continue
        root = str(meta.get("root_domain") or seed).lower()
        if root in seen_roots:
            skipped.append({"seed": seed, "reason": f"duplicate_root={root}"})
            continue
        seen_roots.add(root)

        dossier_dir = Path(entry["dir"])
        pdf = dossier_dir / "dossier.pdf"
        claims_path = dossier_dir / "claims.json"
        if not pdf.is_file() or not claims_path.is_file():
            skipped.append({"seed": seed, "reason": "missing_pdf_or_claims"})
            continue
        claims = json.loads(claims_path.read_text(encoding="utf-8"))
        found_at = str(claims.get("found_at", ""))
        try:
            age_h = (datetime.now(WIB) - datetime.fromisoformat(found_at)).total_seconds() / 3600
        except Exception:
            age_h = None
        if age_h is not None and (age_h < 0 or age_h > 24):
            skipped.append({"seed": seed, "reason": f"found_at_age={age_h:.2f}h"})
            continue

        pdf_hash = sha256_file(pdf)
        claims_hash = sha256_file(claims_path)
        unit_id = hashlib.sha256(f"{seed}\n{pdf_hash}\n{claims_hash}".encode()).hexdigest()[:16]
        payments = cluster.get("payments") or {}
        candidates.append({
            "unit_id": unit_id,
            "seed": seed,
            "root_domain": root,
            "category": meta.get("category"),
            "source_status": meta.get("status"),
            "cluster_id": hashlib.sha256("\n".join(sorted(cluster.get("hosts", []))).encode()).hexdigest()[:16],
            "cluster_size": int(cluster.get("size") or 0),
            "classes": list(cluster.get("independent_classes") or []),
            "payments": {k: len(v) for k, v in payments.items() if isinstance(v, list) and v},
            "deep_count": len(cluster.get("deep") or []),
            "points": int(entry.get("total_points") or 0),
            "pages": int(entry.get("pages") or 0),
            "found_at": found_at,
            "found_at_age_h": round(age_h, 2) if age_h is not None else None,
            "pdf": str(pdf),
            "claims": str(claims_path),
            "pdf_sha256": pdf_hash,
            "claims_sha256": claims_hash,
            "_score": score(entry, cluster),
        })

    candidates.sort(key=lambda x: (x["_score"], x["seed"]), reverse=True)
    for i, c in enumerate(candidates, 1):
        c["rank"] = i
        c["group"] = "primary" if i <= args.top else "backup"
        c["status"] = "queued"
        c.pop("_score", None)

    out = Path(args.out)
    outbox = out / "outbox"
    if outbox.exists():
        shutil.rmtree(outbox)
    outbox.mkdir(parents=True, exist_ok=True)

    for c in candidates:
        unit_dir = outbox / c["unit_id"]
        unit_dir.mkdir(parents=True, exist_ok=False)
        shutil.copyfile(c["pdf"], unit_dir / "dossier.pdf")
        shutil.copyfile(c["claims"], unit_dir / "claims.json")
        unit_meta = {k: v for k, v in c.items() if k not in {"pdf", "claims"}}
        unit_meta["dossier_file"] = "dossier.pdf"
        unit_meta["claims_file"] = "claims.json"
        write_json(unit_dir / "unit.json", unit_meta)

    primary = [c for c in candidates if c["group"] == "primary"]
    backups = [c for c in candidates if c["group"] == "backup"]
    public = lambda rows: [{k: v for k, v in c.items() if k not in {"pdf", "claims"}} for c in rows]
    write_jsonl(out / "queue.jsonl", public(primary))
    write_jsonl(out / "backup.jsonl", public(backups))

    now_utc = datetime.now(timezone.utc)
    now_wib = now_utc.astimezone(WIB)
    run_id = "judol-" + now_wib.strftime("%Y%m%d-%H%M")
    manifest = {
        "schema": "judol-coord-v1",
        "run_id": run_id,
        "generated_at_utc": now_utc.isoformat(timespec="seconds"),
        "generated_at_wib": now_wib.isoformat(timespec="seconds"),
        "team": args.team,
        "top": args.top,
        "candidates": len(candidates),
        "primary": len(primary),
        "backups": len(backups),
        "skipped": skipped,
        "queue_sha256": sha256_file(out / "queue.jsonl"),
        "backup_sha256": sha256_file(out / "backup.jsonl"),
        "rules": {
            "one_seed_per_submission": True,
            "min_gap_seconds": 300,
            "max_full_submissions": 60,
            "max_full_clusters": 4,
            "max_updates_per_seed": 5,
            "found_at_max_age_hours": 24,
        },
        "top4": [{"rank": c["rank"], "seed": c["seed"], "points": c["points"], "cluster_size": c["cluster_size"]} for c in primary[:4]],
    }
    write_json(out / "manifest.json", manifest)

    baseline = {
        "checked_at_wib": None,
        "dashboard_url": "https://imphnen.dev/hackaton-anti-judol",
        "logged_in": None,
        "total_submissions_visible": None,
        "last_submit_at_wib": None,
        "submitted_seeds": [],
        "form_mode": None,
        "form_fields": [],
        "notes": "Isi setelah screenshot baseline; jangan menebak form_mode.",
    }
    write_json(out / "baseline-template.json", baseline)

    runlog = (
        f"# RUNLOG — {run_id}\n\n"
        f"- Generated: {now_wib.isoformat(timespec='seconds')} WIB\n"
        f"- Team: {args.team}\n"
        f"- Candidates: {len(candidates)} (primary {len(primary)}, backup {len(backups)})\n"
        f"- Skipped: {len(skipped)} (lihat manifest.json)\n"
        f"- Queue SHA-256: `{manifest['queue_sha256']}`\n"
        f"- Backup SHA-256: `{manifest['backup_sha256']}`\n\n"
        "## Top 4 (klaster penuh)\n\n"
        + "\n".join(f"{c['rank']}. {c['seed']} — {c['points']} poin, {c['cluster_size']} host" for c in primary[:4])
        + "\n\n## Aturan\n\n"
        "- Satu seed/dossier per submission; jeda minimum 5 menit (buffer 5m30s).\n"
        "- Maksimal 60 submission penuh; setelah itu stop submit baru.\n"
        "- Maksimal 5 update per seed; update tidak memotong jeda.\n"
        "- `found_at` <24 jam saat submit; validator PASS; hash cocok.\n"
        "- Mac adalah satu-satunya penulis receipt; VPS satu-satunya penulis queue.\n"
        "- Stop submit baru 23:45 WIB; final audit 23:55 WIB.\n"
    )
    (out / "RUNLOG.md").write_text(runlog, encoding="utf-8")

    print(json.dumps({
        "run_id": run_id,
        "candidates": len(candidates),
        "primary": len(primary),
        "backups": len(backups),
        "skipped": len(skipped),
        "top4": manifest["top4"],
        "out": str(out),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

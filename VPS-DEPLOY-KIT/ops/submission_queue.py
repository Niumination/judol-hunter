"""submission_queue.py — Antrean submit + timer 5 menit + cap 60/4 + found_at check.

Handbook §5.3:
- 5 menit jeda antar-submission baru per tim.
- Submit ulang domain sama = idempoten (tidak potong jeda, tidak gandakan poin).
- Update bukti ≤5x per submission, tidak potong jeda.
- 60 submission poin penuh, setelah itu ×0,5.
- Maks 4 klaster dihitung penuh, ke-5+ ×0,5.
- found_at tidak boleh mundur >24 jam dari waktu submit.

File state: arena303/data/submission-queue.json
  {queue: [{seed, cluster_id, dossier_pdf, claims_json, found_at, status, submitted_at, updates}],
   last_submit_at: ISO8601, total_submitted: int, clusters_full: int}

Status: queued | ready | submitted | updated | rejected
"""
from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

WIB = timezone(timedelta(hours=7))
QUEUE_PATH = Path("arena303/data/submission-queue.json")
MIN_GAP = timedelta(minutes=5)
MAX_FULL_SUBMISSIONS = 60
MAX_FULL_CLUSTERS = 4
MAX_UPDATES = 5
FOUND_AT_MAX_AGE = timedelta(hours=24)


def _now() -> datetime:
    return datetime.now(WIB)


def _load() -> dict:
    if not QUEUE_PATH.exists():
        return {"queue": [], "last_submit_at": None, "total_submitted": 0, "clusters_full": 0}
    return json.loads(QUEUE_PATH.read_text(encoding="utf-8"))


def _save(state: dict) -> None:
    QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
    QUEUE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def enqueue(seed: str, cluster_id: str, dossier_pdf: str, claims_json: str, found_at: str) -> dict:
    state = _load()
    # Idempoten: domain sama tidak boleh dobel antre
    for item in state["queue"]:
        if item["seed"].lower() == seed.lower() and item["status"] in ("queued", "ready", "submitted"):
            return {"ok": False, "reason": f"Domain {seed} sudah ada di antrean (idempoten). Gunakan update bukti, bukan submit baru."}
    item = {
        "seed": seed.lower(),
        "cluster_id": cluster_id,
        "dossier_pdf": dossier_pdf,
        "claims_json": claims_json,
        "found_at": found_at,
        "status": "queued",
        "submitted_at": None,
        "updates": 0,
    }
    state["queue"].append(item)
    _save(state)
    return {"ok": True, "item": item}


def can_submit_now() -> dict:
    return {"ok": False, "reason": "Timer dinonaktifkan: gunakan konfirmasi portal dan jam terverifikasi."}
    state = _load()
    last = state.get("last_submit_at")
    if not last:
        return {"ok": True, "wait_seconds": 0}
    last_dt = datetime.fromisoformat(last)
    elapsed = _now() - last_dt
    if elapsed >= MIN_GAP:
        return {"ok": True, "wait_seconds": 0}
    wait = int((MIN_GAP - elapsed).total_seconds())
    return {"ok": False, "wait_seconds": wait, "reason": f"Tunggu {wait} detik lagi (jeda 5 menit)."}


def mark_ready(seed: str) -> dict:
    return {"ok": False, "reason": "Queue dinonaktifkan: belum aman sebagai penentu kesiapan atau timer. Gunakan catatan manual dan portal resmi."}
    state = _load()
    for item in state["queue"]:
        if item["seed"].lower() == seed.lower():
            # Cek found_at ≤24 jam
            try:
                found = datetime.fromisoformat(item["found_at"])
                if found.tzinfo is None:
                    found = found.replace(tzinfo=WIB)
                age = _now() - found
                if age > FOUND_AT_MAX_AGE:
                    return {"ok": False, "reason": f"found_at {item['found_at']} lebih dari 24 jam lalu ({age}). Refresh temuan dulu."}
                if age < timedelta(0):
                    return {"ok": False, "reason": "found_at di masa depan. Perbaiki waktu temuan."}
            except Exception as exc:
                return {"ok": False, "reason": f"found_at tidak valid: {exc}"}
            # Cek PDF ≤25 MB + text layer (cek ukuran dulu; text layer dicek manual via pdftotext)
            pdf = Path(item["dossier_pdf"])
            claims = Path(item["claims_json"])
            if not pdf.is_file() or not claims.is_file():
                return {"ok": False, "reason": "PDF atau claims JSON tidak ditemukan; periksa path."}
            if pdf.stat().st_size > 25 * 1024 * 1024:
                return {"ok": False, "reason": f"PDF {pdf.stat().st_size/1024/1024:.1f} MB > 25 MB. Kompres dulu."}
            item["status"] = "ready"
            _save(state)
            return {"ok": True, "item": item}
    return {"ok": False, "reason": "Seed tidak ditemukan di antrean."}


def mark_submitted(seed: str) -> dict:
    return {"ok": False, "reason": "Queue dinonaktifkan; catat konfirmasi dan waktu portal secara manual."}
    gate = can_submit_now()
    if not gate["ok"]:
        return gate
    state = _load()
    for item in state["queue"]:
        if item["seed"].lower() == seed.lower() and item["status"] == "ready":
            item["status"] = "submitted"
            item["submitted_at"] = _now().isoformat(timespec="seconds")
            state["last_submit_at"] = item["submitted_at"]
            state["total_submitted"] += 1
            # Hitung klaster penuh (unik cluster_id yang sudah submitted)
            full = {i["cluster_id"] for i in state["queue"] if i["status"] == "submitted"}
            state["clusters_full"] = len(full)
            _save(state)
            mult = 1.0
            if state["total_submitted"] > MAX_FULL_SUBMISSIONS:
                mult = 0.5
            if len(full) > MAX_FULL_CLUSTERS:
                mult = 0.5
            return {"ok": True, "item": item, "multiplier_note": f"Poin ×{mult} (total {state['total_submitted']}/60, klaster penuh {len(full)}/4)"}
    return {"ok": False, "reason": "Seed tidak berstatus ready. Jalankan mark_ready dulu."}


def mark_updated(seed: str) -> dict:
    state = _load()
    for item in state["queue"]:
        if item["seed"].lower() == seed.lower() and item["status"] == "submitted":
            if item["updates"] >= MAX_UPDATES:
                return {"ok": False, "reason": f"Sudah {MAX_UPDATES}x update (maks). Tidak bisa update lagi."}
            item["updates"] += 1
            _save(state)
            return {"ok": True, "item": item, "note": "Update tidak memotong jeda 5 menit."}
    return {"ok": False, "reason": "Hanya submission yang sudah submitted yang bisa di-update."}


def status() -> dict:
    state = _load()
    gate = can_submit_now()
    return {
        "total_submitted": state["total_submitted"],
        "clusters_full": state["clusters_full"],
        "can_submit_now": gate,
        "queue": state["queue"],
    }


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Submission queue (5-min timer, 60/4 cap)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("enqueue"); e.add_argument("seed"); e.add_argument("cluster_id"); e.add_argument("pdf"); e.add_argument("claims"); e.add_argument("found_at")
    r = sub.add_parser("ready"); r.add_argument("seed")
    s = sub.add_parser("submit"); s.add_argument("seed")
    u = sub.add_parser("update"); u.add_argument("seed")
    sub.add_parser("status")
    args = ap.parse_args()
    if args.cmd == "enqueue":
        print(json.dumps(enqueue(args.seed, args.cluster_id, args.pdf, args.claims, args.found_at), indent=2, ensure_ascii=False))
    elif args.cmd == "ready":
        print(json.dumps(mark_ready(args.seed), indent=2, ensure_ascii=False))
    elif args.cmd == "submit":
        print(json.dumps(mark_submitted(args.seed), indent=2, ensure_ascii=False))
    elif args.cmd == "update":
        print(json.dumps(mark_updated(args.seed), indent=2, ensure_ascii=False))
    else:
        print(json.dumps(status(), indent=2, ensure_ascii=False))

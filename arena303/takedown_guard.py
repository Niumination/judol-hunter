#!/usr/bin/env python3
"""takedown_guard.py — 2-hour result watchdog for takedown drafts.

Purpose: the live preview may show drafts/sent rows, but a real result means a
non-empty ref_id, a non-pending ack, or a non-pending effect. This guard checks
every 2 hours and sends Telegram only when:
  - a new result appears, or
  - no result exists after the 2-hour window (then every 2 hours).

It is deliberately separate from agent_watch.py:
  - agent_watch: PR/branch + live-preview changes (2 min timer)
  - takedown_guard: result stall/success only (2-hour timer)
Both read the same data; only agent_watch writes last_summary.json, only guard
writes takedown_guard.json. A non-blocking flock prevents guard overlap.

Read-only. No submission, no auto-takedown, no secret printed.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
WATCH = ROOT / "arena303" / "data" / "watch"
STATE_PATH = WATCH / "takedown_guard.json"
LOCK_PATH = WATCH / "takedown_guard.lock"
WIB = timezone(timedelta(hours=7))
PREVIEW_URL = os.getenv(
    "JUDOL_PREVIEW_URL",
    "https://arch-kali-baik2641-client-cloudbaik-id.tailec8707.ts.net/takedown",
)

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
except Exception:
    pass


def now() -> datetime:
    return datetime.now(WIB)


def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(state: dict) -> None:
    WATCH.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, STATE_PATH)


def notify(message: str) -> tuple[bool, str]:
    message = message.strip()
    if len(message) > 3900:
        message = message[:3890].rsplit("\n", 1)[0] + "\n…"
    exe = "/usr/local/bin/judol-notify"
    if Path(exe).exists():
        try:
            p = subprocess.run([exe, message], capture_output=True, text=True, timeout=40)
            return p.returncode == 0, (p.stdout or p.stderr).strip()[-200:]
        except Exception as exc:
            return False, str(exc)[:200]
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat = os.getenv("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        return False, "TELEGRAM_BOT_TOKEN/CHAT_ID kosong"
    try:
        import httpx

        r = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data={"chat_id": chat, "text": message, "disable_web_page_preview": "true"},
            timeout=20,
        )
        return r.status_code == 200, f"HTTP {r.status_code}"
    except Exception as exc:
        return False, str(exc)[:200]


def collect_results() -> dict:
    try:
        from arena303.takedown_live import build_data

        data = build_data()
    except Exception as exc:
        return {"error": str(exc), "counts": {}, "results": [], "pending": []}

    def pending_value(value: str) -> bool:
        raw = (value or "").strip().lower()
        if raw in {"", "pending", "no", "false", "-"}:
            return True
        parts = [p.strip() for p in raw.split("/") if p.strip()]
        return bool(parts) and all(p in {"pending", "no", "false", "-"} for p in parts)

    results: list[dict] = []
    seen: set[tuple] = set()

    def add(seed: str, rail: str, ref: str = "", acked: str = "", effect: str = "") -> None:
        ref, acked, effect = (ref or "").strip(), (acked or "").strip(), (effect or "").strip()
        if not ref and pending_value(acked) and pending_value(effect):
            return
        key = (seed.lower(), rail.lower(), ref, acked, effect)
        if key in seen:
            return
        seen.add(key)
        results.append({"seed": seed, "rail": rail, "ref_id": ref, "acked": acked, "effect": effect})

    for item in data.get("readiness") or []:
        add(str(item.get("seed", "")), "readiness", str(item.get("ref_id", "")),
            str(item.get("acked", "")), "")
    for row in data.get("tracking") or []:
        add(str(row.get("seed", "")), str(row.get("rail", "")), str(row.get("ref_id", "")),
            str(row.get("acked", "")), str(row.get("effect", "")))

    pending = []
    for item in data.get("readiness") or []:
        if not str(item.get("ref_id", "")).strip():
            pending.append({
                "seed": item.get("seed", ""),
                "registrar": item.get("registrar", ""),
                "sent": item.get("sent", False),
                "requires": (item.get("requires") or [])[:3],
            })

    return {
        "counts": data.get("counts") or {},
        "results": results,
        "pending": pending,
    }


def build_message(kind: str, info: dict, state: dict) -> str:
    c = info.get("counts") or {}
    results = info.get("results") or []
    pending = info.get("pending") or []
    lines = [
        "[JUDOL-HUNTER] TAKEDOWN GUARD",
        f"Waktu: {now().isoformat(timespec='seconds')} WIB",
        f"Preview tailnet: {PREVIEW_URL}",
        f"Status: {kind}",
        f"Readiness: {c.get('readiness', 0)} cluster, {c.get('drafts', 0)} draft, "
        f"{c.get('sent', 0)} sent, {c.get('ref_ids', 0)} ref_id, {len(results)} hasil terdeteksi",
    ]
    if results:
        lines.append("HASIL:")
        for r in results[:8]:
            parts = [f"{r['seed']} ({r['rail']})"]
            if r.get("ref_id"):
                parts.append("ref=" + r["ref_id"])
            if r.get("acked"):
                parts.append("ack=" + r["acked"])
            if r.get("effect"):
                parts.append("effect=" + r["effect"])
            lines.append("• " + " | ".join(parts))
    else:
        lines.append("HASIL: belum ada ref_id/ack/effect nyata.")
        if pending:
            lines.append("Pending:")
            for p in pending[:5]:
                lines.append(f"• {p['seed']} — {p.get('registrar') or '-'} — sent={p.get('sent')}")
    lines.extend([
        "",
        "Aksi: kirim takedown manual, simpan ref_id nyata di tracking.csv. "
        "Guard cek tiap 2 jam; watcher PR/branch terpisah tiap 2 menit.",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--notify", action="store_true")
    ap.add_argument("--force", action="store_true", help="kirim status sekarang")
    ap.add_argument("--stall-hours", type=float, default=2.0)
    args = ap.parse_args()

    WATCH.mkdir(parents=True, exist_ok=True)
    lock_fh = LOCK_PATH.open("w")
    try:
        fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(json.dumps({"skipped": "guard already running"}))
        return 0

    state = load_state()
    info = collect_results()
    results = info.get("results") or []
    result_count = len(results)
    now_dt = now()

    if not state.get("installed_at"):
        state["installed_at"] = now_dt.isoformat(timespec="seconds")

    last_alert = None
    try:
        last_alert = datetime.fromisoformat(state["last_alert_at"]) if state.get("last_alert_at") else None
    except Exception:
        last_alert = None

    installed = None
    try:
        installed = datetime.fromisoformat(state["installed_at"]) if state.get("installed_at") else None
    except Exception:
        installed = None

    previous_results = int(state.get("last_result_count") or 0)
    if result_count > previous_results:
        kind = "HASIL MASUK"
        should = True
    elif result_count == 0 and last_alert and (now_dt - last_alert).total_seconds() >= args.stall_hours * 3600:
        kind = f"BELUM ADA HASIL {args.stall_hours:g} JAM"
        should = True
    elif result_count == 0 and installed and last_alert is None and \
            (now_dt - installed).total_seconds() >= args.stall_hours * 3600:
        kind = f"BELUM ADA HASIL {args.stall_hours:g} JAM"
        should = True
    elif args.force:
        kind = "GUARD AKTIF — BELUM ADA HASIL" if result_count == 0 else "STATUS GUARD (manual)"
        should = True
    else:
        kind = "menunggu"
        should = False

    message = build_message(kind, info, state)
    sent = False
    detail = "dry-run"
    if args.notify and should:
        sent, detail = notify(message)
        if sent:
            state["last_alert_at"] = now_dt.isoformat(timespec="seconds")

    state["last_run_at"] = now_dt.isoformat(timespec="seconds")
    state["last_result_count"] = result_count
    if result_count:
        state["last_result_at"] = state.get("last_result_at") or now_dt.isoformat(timespec="seconds")
    state["last_status"] = kind
    state["last_message"] = message
    save_state(state)

    print(json.dumps({
        "kind": kind,
        "should_notify": should,
        "notified": sent,
        "detail": detail,
        "results": result_count,
        "counts": info.get("counts") or {},
        "last_alert_at": state.get("last_alert_at"),
    }, indent=2, ensure_ascii=False))
    if not args.notify:
        print("\n" + message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

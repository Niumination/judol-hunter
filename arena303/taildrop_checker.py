#!/usr/bin/env python3
"""taildrop_checker.py — receive and validate reports from Taildrop.

Pipeline:
  1. `tailscale file get --conflict=rename` into arena303/data/inbox/taildrop
  2. validate every new file with report_validate.py
  3. move accepted/rejected with a sidecar meta (sha256, errors, source)
  4. copy receipt JSONL into coord/inbox for reconciliation
  5. Telegram summary only when new files arrive

Read-only against targets; never submits, never merges PRs, never prints secrets.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
INBOX = ROOT / "arena303" / "data" / "inbox" / "taildrop"
REPORTS = ROOT / "arena303" / "data" / "reports"
ACCEPT = REPORTS / "accepted"
REJECT = REPORTS / "rejected"
DUP = REPORTS / "duplicates"
COORD_INBOX = ROOT / "arena303" / "data" / "coord" / "inbox"
STATE_PATH = REPORTS / "processed.json"
LOCK_PATH = REPORTS / "checker.lock"
WIB = timezone(timedelta(hours=7))

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
except Exception:
    pass


def now() -> datetime:
    return datetime.now(WIB)


def run(cmd: list[str], timeout: int = 120):
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except Exception as exc:
        return 1, "", str(exc)


def notify(message: str) -> tuple[bool, str]:
    message = message.strip()
    if len(message) > 3900:
        message = message[:3890].rsplit("\n", 1)[0] + "\n…"
    exe = "/usr/local/bin/judol-notify"
    if Path(exe).exists():
        rc, out, err = run([exe, message], timeout=40)
        return rc == 0, (out or err)[-200:]
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN", ""), os.getenv("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        return False, "telegram env kosong"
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


def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"seen": {}}


def save_state(state: dict) -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, STATE_PATH)


def write_meta(path: Path, meta: dict) -> None:
    meta_path = path.with_name(path.name + ".meta.json")
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def safe_extract(path: Path, dest: Path) -> list[str]:
    dest.mkdir(parents=True, exist_ok=True)
    names: list[str] = []
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            for info in zf.infolist():
                p = Path(info.filename)
                if p.is_absolute() or ".." in p.parts:
                    continue
                zf.extract(info, dest)
                if info.is_dir() is False:
                    names.append(info.filename)
    elif tarfile.is_tarfile(path):
        with tarfile.open(path, mode="r:*") as tf:
            members = []
            for info in tf.getmembers():
                p = Path(info.name)
                if p.is_absolute() or ".." in p.parts:
                    continue
                members.append(info)
            tf.extractall(dest, members=members, filter="data")
            names = [m.name for m in members if m.isfile()]
    return names


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--notify", action="store_true")
    ap.add_argument("--no-receive", action="store_true", help="validate files already in inbox")
    args = ap.parse_args()

    REPORTS.mkdir(parents=True, exist_ok=True)
    for d in (ACCEPT, REJECT, DUP, INBOX, COORD_INBOX):
        d.mkdir(parents=True, exist_ok=True)

    lock = LOCK_PATH.open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(json.dumps({"skipped": "taildrop checker already running"}))
        return 0

    receive = {"rc": None, "out": "", "err": ""}
    if not args.no_receive:
        rc, out, err = run(["tailscale", "file", "get", "--conflict=rename", str(INBOX)], timeout=90)
        receive = {"rc": rc, "out": out[-300:], "err": err[-300:]}

    from arena303.report_validate import validate_report

    state = load_state()
    seen = state.setdefault("seen", {})
    accepted, rejected, duplicates = [], [], []
    for path in sorted(INBOX.iterdir()):
        if not path.is_file() or path.name.endswith(".meta.json"):
            continue
        result = validate_report(path)
        sha = result["sha256"]
        if sha in seen:
            dest = DUP / f"{sha[:12]}-{path.name}"
            shutil.move(str(path), str(dest))
            duplicates.append(dest.name)
            continue
        dest_dir = ACCEPT if result["ok"] else REJECT
        dest = dest_dir / f"{sha[:12]}-{path.name}"
        shutil.move(str(path), str(dest))
        meta = {
            "received_at_wib": now().isoformat(timespec="seconds"),
            "source": "taildrop",
            "original_name": path.name,
            "sha256": sha,
            "size": result["size"],
            "kind": result["kind"],
            "ok": result["ok"],
            "errors": result["errors"],
            "warnings": result["warnings"],
            "members": result["members"],
            "path": str(dest),
        }
        if result["ok"] and result["kind"] == "archive":
            extract_dir = ACCEPT / f"{sha[:12]}-{path.stem.replace('.tar', '')}"
            try:
                meta["extracted"] = safe_extract(dest, extract_dir)
            except Exception as exc:
                meta["extract_error"] = str(exc)[:300]
        write_meta(dest, meta)
        seen[sha] = {"status": "accepted" if result["ok"] else "rejected", "name": path.name, "at": meta["received_at_wib"]}
        if result["ok"]:
            accepted.append(dest.name)
            if "receipt" in path.name.lower():
                shutil.copyfile(dest, COORD_INBOX / f"{sha[:12]}-{path.name}")
        else:
            rejected.append(f"{dest.name}: {'; '.join(result['errors'][:2])}")

    save_state(state)

    if args.notify and (accepted or rejected or duplicates):
        lines = ["[JUDOL-HUNTER] TAILDROP REPORT CHECKER", f"Waktu: {now().isoformat(timespec='seconds')} WIB"]
        if accepted:
            lines.append(f"DITERIMA ({len(accepted)}):")
            lines.extend("• " + n for n in accepted[:10])
        if rejected:
            lines.append(f"DITOLAK ({len(rejected)}):")
            lines.extend("• " + n for n in rejected[:10])
        if duplicates:
            lines.append(f"DUPLIKAT ({len(duplicates)}): " + ", ".join(duplicates[:5]))
        lines.append(f"Lokasi: {ACCEPT} / {REJECT}")
        notify("\n".join(lines))

    print(json.dumps({
        "receive": receive,
        "accepted": accepted,
        "rejected": rejected,
        "duplicates": duplicates,
        "inbox": str(INBOX),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

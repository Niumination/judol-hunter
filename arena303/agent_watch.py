#!/usr/bin/env python3
"""agent_watch.py — Telegram watcher for takedown live preview + incoming agent work.

Checks:
  - takedown readiness/tracking snapshot (live preview link + counts)
  - remote branches not on main
  - GitHub pull requests (all states), with files/commits/checks
  - changes attributable to OpenCode Mac or Hermes zb-vela, inferred from
    branch name, author, or title. Unknown agents are still listed.

State is append-only-ish JSON under arena303/data/watch/state.json. Notifies
only on new/updated PRs, new branch heads, changed takedown snapshot, or a
heartbeat. No submission, no auto-takedown, no secret printed.

Usage:
  .venv/bin/python arena303/agent_watch.py --notify --force
  .venv/bin/python arena303/agent_watch.py --notify
"""
from __future__ import annotations

import argparse
import hashlib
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
DATA = ROOT / "arena303" / "data"
WATCH = DATA / "watch"
STATE_PATH = WATCH / "state.json"
SUMMARY_PATH = WATCH / "last_summary.json"
REPO = "Niumination/judol-hunter"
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


def run(cmd: list[str], timeout: int = 60) -> tuple[int, str, str]:
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except Exception as exc:
        return 1, "", str(exc)


def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"seen_prs": {}, "seen_branches": {}, "last_notified_at": None, "last_takedown_hash": None}


def save_state(state: dict) -> None:
    WATCH.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, STATE_PATH)


def write_summary(summary: dict) -> None:
    WATCH.mkdir(parents=True, exist_ok=True)
    tmp = SUMMARY_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, SUMMARY_PATH)


def gh_json(args: list[str]) -> Any:
    rc, out, err = run(["gh"] + args, timeout=60)
    if rc != 0 or not out:
        return None
    try:
        return json.loads(out)
    except Exception:
        return None


def fetch_remote() -> tuple[bool, str]:
    rc, out, err = run(["git", "fetch", "--all", "--prune"], timeout=60)
    return rc == 0, (err or out)[-300:]


def main_ref() -> dict:
    rc, sha, _ = run(["git", "rev-parse", "origin/main"])
    rc2, line, _ = run(["git", "log", "-1", "--date=iso", "--pretty=%h|%ad|%an|%s", "origin/main"])
    return {"sha": sha[:12] if sha else "", "line": line if rc2 == 0 else ""}


def remote_branches() -> list[dict]:
    fmt = "%(refname:short)%09%(objectname)%09%(committerdate:iso-strict)%09%(authorname)%09%(subject)"
    rc, out, _ = run(["git", "for-each-ref", f"--format={fmt}", "refs/remotes/origin"])
    rows = []
    if rc != 0:
        return rows
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 5:
            continue
        name, sha, date, author, subject = parts[:5]
        if name in {"origin/HEAD", "origin/main"}:
            continue
        rows.append({"name": name, "sha": sha, "date": date, "author": author, "subject": subject})
    return rows


def branch_stats(name: str) -> dict:
    rc, count, _ = run(["git", "rev-list", "--count", f"origin/main..{name}"])
    rc2, numstat, _ = run(["git", "diff", "--numstat", f"origin/main...{name}"])
    adds = dels = 0
    files: list[str] = []
    if rc2 == 0:
        for line in numstat.splitlines():
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            a, d, f = parts[0], parts[1], "\t".join(parts[2:])
            files.append(f)
            if a.isdigit():
                adds += int(a)
            if d.isdigit():
                dels += int(d)
    rc3, subjects, _ = run(["git", "log", f"origin/main..{name}", "--pretty=format:%h%x09%s", "-n", "8"])
    commits = [s for s in subjects.splitlines() if s.strip()] if rc3 == 0 else []
    return {
        "commits": int(count) if count.isdigit() else 0,
        "additions": adds,
        "deletions": dels,
        "files": files,
        "subjects": commits,
    }


def classify(*parts: str) -> str:
    text = " ".join(str(p or "") for p in parts).lower()
    branch = str(parts[0] or "").lower() if parts else ""
    if "hermes" in text or "zb-vela" in text or "zbvela" in text:
        return "hermes"
    if branch.startswith("feat/") or "opencode" in text or "macbook" in text or "zhalls" in text or " mac" in f" {text}":
        return "mac"
    return "other"


def file_groups(files: list[str]) -> list[str]:
    groups: dict[str, int] = {}
    for f in files:
        if f.startswith("tests/"):
            k = "tests"
        elif f.startswith("docs/") or f.endswith(".md"):
            k = "docs"
        elif f.startswith("arena303/"):
            k = "arena303"
        elif f.startswith("src/"):
            k = "src"
        elif f.startswith(".github/"):
            k = "CI"
        else:
            k = "other"
        groups[k] = groups.get(k, 0) + 1
    return [f"{k}:{v}" for k, v in sorted(groups.items())]


FILE_NOTES = {
    "arena303/accuracy.py": "lapisan akurasi read-only: fetch sopan, ekstraksi pembayaran ketat, filter shell/empty",
    "arena303/money_scan.py": "probe halaman deposit; no-guess; coverage auditabel",
    "arena303/dossier.py": "klaim dossier hanya dari bukti yang ada; LINK_ALT/ADS_AUDIT diperketat",
    "arena303/cli.py": "menyambungkan evidence enrichment nyata ke dossier",
    "tests/test_accuracy.py": "tes baru untuk ekstraksi pembayaran dan no-guess",
}


def impact_notes(files: list[str]) -> list[str]:
    return [note for path, note in FILE_NOTES.items() if path in files][:5]


def summarize_branch(b: dict, st: dict) -> dict:
    source = classify(b["name"], b["author"], b["subject"])
    bullets = [
        f"{st['commits']} commit, +{st['additions']}/-{st['deletions']}, {len(st['files'])} file",
        "grup: " + ", ".join(file_groups(st["files"])) if st["files"] else "tidak ada file",
    ]
    bullets.extend(impact_notes(st["files"]))
    for subj in st["subjects"][:5]:
        bullets.append(subj)
    return {
        "kind": "branch",
        "source": source,
        "name": b["name"],
        "summary": "; ".join(bullets[:2]),
        "items": bullets,
        "sha": b["sha"][:12],
        "url": "",
    }


def pr_details(number: int) -> dict:
    data = gh_json([
        "pr", "view", str(number), "--repo", REPO, "--json",
        "number,title,state,author,headRefName,baseRefName,url,isDraft,additions,deletions,changedFiles,files,commits,statusCheckRollup,updatedAt,createdAt",
    ])
    return data if isinstance(data, dict) else {}


def summarize_pr(pr: dict, detail: dict) -> dict:
    author = (pr.get("author") or {}).get("login", "") if isinstance(pr.get("author"), dict) else str(pr.get("author") or "")
    head = pr.get("headRefName", "")
    source = classify(head, author, pr.get("title", ""))
    files = [f.get("path", "") for f in (detail.get("files") or []) if isinstance(f, dict)]
    commits = detail.get("commits") or []
    checks = detail.get("statusCheckRollup") or []
    check_states = [str(c.get("conclusion") or c.get("status") or "") for c in checks if isinstance(c, dict)]
    bullets = [
        f"{pr.get('state', '')}{' draft' if pr.get('isDraft') else ''} PR #{pr.get('number')} oleh {author or '?'} ({head or '?'})",
        f"+{detail.get('additions', 0)}/-{detail.get('deletions', 0)}, {detail.get('changedFiles', len(files))} file",
        "grup: " + ", ".join(file_groups(files)) if files else "tidak ada file",
    ]
    bullets.extend(impact_notes(files))
    bullets.append(f"commit: {len(commits)}; checks: {', '.join(check_states[:6]) or 'n/a'}")
    for c in commits[:4]:
        msg = c.get("messageHeadline") or c.get("message") or ""
        if msg:
            bullets.append(str(msg)[:160])
    return {
        "kind": "pr",
        "source": source,
        "name": f"PR #{pr.get('number')} — {pr.get('title', '')}",
        "summary": bullets[1] if len(bullets) > 1 else bullets[0],
        "items": bullets,
        "sha": "",
        "url": pr.get("url", ""),
        "head": head,
        "state": pr.get("state", ""),
        "updatedAt": pr.get("updatedAt", ""),
    }


def takedown_snapshot() -> dict:
    try:
        from arena303.takedown_live import build_live

        live = build_live()
        data = live["data"]
        # Hash only decision-relevant fields. generated_at/agents timestamps
        # change every run and must not look like a new takedown result.
        stable = {
            "counts": data.get("counts") or {},
            "queue": {
                "primary": (data.get("queue") or {}).get("primary"),
                "backups": (data.get("queue") or {}).get("backups"),
                "top4": (data.get("queue") or {}).get("top4"),
                "run_id": (data.get("queue") or {}).get("run_id"),
            },
            "readiness": [
                {k: r.get(k) for k in ("seed", "sent", "ref_id", "acked")}
                for r in (data.get("readiness") or [])
            ],
            "tracking": data.get("tracking") or [],
        }
        return {
            "data": data,
            "hash": hashlib.sha256(json.dumps(stable, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
        }
    except Exception as exc:
        return {"data": {"counts": {}, "queue": {}, "readiness": [], "tracking": []}, "hash": "error:" + str(exc)[:80]}


def format_takedown(data: dict) -> str:
    c = data.get("counts") or {}
    q = data.get("queue") or {}
    top4 = q.get("top4") or []
    lines = [
        "TAKEDOWN LIVE (draft only; tidak ada auto-takedown)",
        f"Preview tailnet: {PREVIEW_URL}",
        f"Readiness: {c.get('readiness', 0)} cluster, {c.get('drafts', 0)} draft, "
        f"{c.get('sent', 0)} sent, {c.get('ref_ids', 0)} ref_id nyata",
        f"Queue: {c.get('queue_primary', 0)} primary / {c.get('queue_backup', 0)} backup",
    ]
    if top4:
        lines.append("Top4: " + " | ".join(f"#{x.get('rank')} {x.get('seed')} ({x.get('points')}p)" for x in top4))
    lines.append("Kirim manual; simpan ref_id nyata; update dossier maksimal 5x.")
    return "\n".join(lines)


def format_agents(summary: dict) -> str:
    lines: list[str] = []
    for key, label in (
        ("mac", "OPENCODE MAC"),
        ("hermes", "HERMES ZB-VELA"),
        ("other", "AGENT LAIN / BELUM TERKLASIFIKASI"),
    ):
        block = summary.get(key) or {}
        items = block.get("items") or []
        lines.append(f"--- {label} ---")
        if not items:
            lines.append(block.get("empty") or "Belum ada perubahan terdeteksi.")
            continue
        for it in items[:8]:
            lines.append(f"• {it.get('name', '')}")
            for b in (it.get("items") or [])[:8]:
                lines.append(f"  - {b}")
            if it.get("url"):
                lines.append(f"  {it['url']}")
    return "\n".join(lines)


def build_summary() -> dict:
    main = main_ref()
    branches = remote_branches()
    prs_raw = gh_json([
        "pr", "list", "--repo", REPO, "--state", "all", "--limit", "50", "--json",
        "number,state,title,author,headRefName,baseRefName,createdAt,updatedAt,url,isDraft,mergedAt,closedAt",
    ])
    prs_raw = prs_raw if isinstance(prs_raw, list) else []
    prs = []
    for pr in prs_raw:
        detail = pr_details(int(pr["number"])) if pr.get("number") else {}
        prs.append(summarize_pr(pr, detail))

    pr_heads = {p.get("head") for p in prs if p.get("head")}
    branches = [b for b in branches if b["name"].removeprefix("origin/") not in pr_heads]
    items = [summarize_branch(b, branch_stats(b["name"])) for b in branches] + prs
    mac = [x for x in items if x.get("source") == "mac"]
    hermes = [x for x in items if x.get("source") == "hermes"]
    other = [x for x in items if x.get("source") not in {"mac", "hermes"}]

    def block(label: str, empty: str, rows: list[dict]) -> dict:
        return {"label": label, "empty": empty, "items": rows}

    return {
        "generated_at_wib": now().isoformat(timespec="seconds"),
        "main": main,
        "mac": block("OpenCode Mac", "Belum ada branch/PR baru dari OpenCode Mac di origin.", mac),
        "hermes": block("Hermes zb-vela", "Belum ada branch/PR baru dari Hermes zb-vela di origin.", hermes),
        "other": block("Agent lain / tidak terklasifikasi", "Tidak ada branch/PR lain.", other),
        "prs": prs,
        "branches": [{"name": b["name"], "sha": b["sha"][:12], "author": b["author"], "subject": b["subject"]} for b in branches],
    }


def notify(message: str) -> tuple[bool, str]:
    message = message.strip()
    if len(message) > 3900:
        message = message[:3890].rsplit("\n", 1)[0] + "\n…"
    exe = "/usr/local/bin/judol-notify"
    if Path(exe).exists():
        rc, out, err = run([exe, message], timeout=40)
        return rc == 0, (out or err)[-200:]
    # fallback: direct Telegram API (token never printed)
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--notify", action="store_true", help="kirim ke Telegram")
    ap.add_argument("--force", action="store_true", help="kirim meski tidak ada perubahan")
    ap.add_argument("--heartbeat-minutes", type=int, default=60)
    args = ap.parse_args()

    fetch_ok, fetch_note = fetch_remote()
    state = load_state()
    summary = build_summary()
    takedown = takedown_snapshot()

    seen_prs = state.get("seen_prs") or {}
    seen_branches = state.get("seen_branches") or {}
    new_prs = [p for p in summary["prs"] if str(p.get("name")) and p.get("kind") == "pr" and
               (str(p.get("name")) not in seen_prs or seen_prs.get(str(p.get("name"))) != p.get("updatedAt"))]
    # PR identity above is name; use URL as stable key instead.
    new_prs = []
    for pr in summary["prs"]:
        key = str(pr.get("url") or pr.get("name"))
        if seen_prs.get(key) != pr.get("updatedAt"):
            new_prs.append(pr)
    new_branches = [b for b in summary["branches"] if seen_branches.get(b["name"]) != b["sha"]]

    now_dt = now()
    last_dt = None
    try:
        last_dt = datetime.fromisoformat(state.get("last_notified_at")) if state.get("last_notified_at") else None
    except Exception:
        last_dt = None
    heartbeat_due = bool(args.heartbeat_minutes >= 0 and last_dt and
                         (now_dt - last_dt).total_seconds() >= args.heartbeat_minutes * 60)
    if args.heartbeat_minutes == 0:
        heartbeat_due = False

    takedown_changed = state.get("last_takedown_hash") != takedown["hash"]
    should_notify = args.force or bool(new_prs) or bool(new_branches) or takedown_changed or heartbeat_due

    message_lines = [
        "[JUDOL-HUNTER] LIVE TAKEDOWN + AGENT WATCH",
        f"Waktu: {summary['generated_at_wib']} WIB",
        f"main: {summary['main'].get('line', '-')}",
        "",
        format_takedown(takedown["data"]),
        "",
    ]
    if new_prs:
        message_lines.append("PR MASUK / BERUBAH:")
        for pr in new_prs[:8]:
            message_lines.append(f"• {pr['name']} [{pr.get('state', '')}]")
            message_lines.append(f"  {pr.get('summary', '')}")
            if pr.get("url"):
                message_lines.append(f"  {pr['url']}")
    else:
        message_lines.append("PR MASUK: belum ada PR baru/berubah.")
    message_lines.append("")
    message_lines.append(format_agents(summary))
    message_lines.append("")
    message_lines.append(f"Fetch: {'ok' if fetch_ok else 'gagal'} {fetch_note}".strip())
    message = "\n".join(message_lines)

    summary["takedown"] = {
        "counts": takedown["data"].get("counts", {}),
        "queue": takedown["data"].get("queue", {}),
    }
    summary["new_prs"] = len(new_prs)
    summary["new_branches"] = len(new_branches)
    summary["message"] = message
    write_summary(summary)

    sent = False
    detail = "dry-run"
    if args.notify and should_notify:
        sent, detail = notify(message)
        if sent:
            state["last_notified_at"] = now_dt.isoformat(timespec="seconds")
    if args.notify:
        state["last_takedown_hash"] = takedown["hash"]
        for pr in summary["prs"]:
            key = str(pr.get("url") or pr.get("name"))
            state["seen_prs"][key] = pr.get("updatedAt")
        for b in summary["branches"]:
            state["seen_branches"][b["name"]] = b["sha"]
        save_state(state)

    print(json.dumps({
        "generated_at_wib": summary["generated_at_wib"],
        "new_prs": len(new_prs),
        "new_branches": len(new_branches),
        "takedown_changed": takedown_changed,
        "heartbeat_due": heartbeat_due,
        "should_notify": should_notify,
        "notified": sent,
        "detail": detail,
        "message_chars": len(message),
    }, indent=2, ensure_ascii=False))
    if not args.notify:
        print("\n" + message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

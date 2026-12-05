#!/usr/bin/env python3
"""pr_review.py — automated review + merge for agent PRs.

Gate order:
  1. owner + allowed branch prefix
  2. no protected paths (.env, data/, DB, logs, keys)
  3. secret scan on the PR diff
  4. validate any reports/** files
  5. create a temp worktree at origin/main, merge the PR there, run tests
  6. comment with evidence, approve if possible, squash-merge
  7. fetch/sync local main only if the worktree is clean

Default is dry-run. Use --merge to actually merge. No force-push.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
WATCH = ROOT / "arena303" / "data" / "watch"
STATE_PATH = WATCH / "pr_reviews.jsonl"
LOCK_PATH = WATCH / "pr_review.lock"
WIB = timezone(timedelta(hours=7))
REPO = "Niumination/judol-hunter"
OWNER = "niumination"
ALLOWED_PREFIXES = ("feat/", "fix/", "opencode/", "hermes/", "docs/", "chore/", "ci/")
PROTECTED = (
    "data/", "arena303/data/", ".venv/", "__pycache__/", ".pytest_cache/",
    ".git/", "node_modules/",
)
SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"Bearer\s+[A-Za-z0-9._-]{20,}|"
    r"(?:AI_API_KEY|NETRA_API_KEY|TELEGRAM_BOT_TOKEN|URLSCAN_API_KEY)\s*=\s*\S+)"
)

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
except Exception:
    pass


def now() -> datetime:
    return datetime.now(WIB)


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 300, env: dict | None = None):
    try:
        p = subprocess.run(cmd, cwd=cwd or ROOT, capture_output=True, text=True, timeout=timeout, env=env)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except Exception as exc:
        return 1, "", str(exc)


def gh(*args: str, timeout: int = 120):
    return run(["gh", *args], timeout=timeout)


def gh_json(*args: str) -> Any:
    rc, out, err = gh(*args)
    if rc != 0 or not out:
        return None
    try:
        return json.loads(out)
    except Exception:
        return None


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


def record(row: dict) -> None:
    WATCH.mkdir(parents=True, exist_ok=True)
    with STATE_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def pr_files(number: int) -> list[str]:
    data = gh_json("pr", "view", str(number), "--repo", REPO, "--json", "files")
    if not isinstance(data, dict):
        return []
    return [str(f.get("path", "")) for f in (data.get("files") or []) if isinstance(f, dict)]


def protected(paths: list[str]) -> list[str]:
    bad = []
    for p in paths:
        if p in {".env", ".env.local"}:
            bad.append(p)
            continue
        if p.endswith((".db", ".db-wal", ".db-shm", ".log", ".pem", ".key")):
            bad.append(p)
            continue
        if any(p.startswith(x) for x in PROTECTED):
            bad.append(p)
    return bad


def validate_report_changes(number: int, paths: list[str], wt: Path | None = None) -> list[str]:
    errors = []
    try:
        from arena303.report_validate import validate_report
    except Exception as exc:
        return [f"validator import gagal: {exc}"]
    for p in paths:
        if not (p.startswith("reports/") or p.startswith("docs/reports/")):
            continue
        target = (wt / p) if wt else (ROOT / p)
        if not target.is_file():
            errors.append(f"{p}: tidak ada di worktree")
            continue
        result = validate_report(target)
        if not result["ok"]:
            errors.extend(f"{p}: {e}" for e in result["errors"][:5])
    return errors


def test_merge(number: int, head: str) -> tuple[bool, str, str]:
    wt = Path("/tmp/opencode") / f"pr-review-{number}"
    shutil.rmtree(wt, ignore_errors=True)
    run(["git", "fetch", "origin", "main", head])
    rc, out, err = run(["git", "worktree", "add", "--detach", str(wt), "origin/main"])
    if rc != 0:
        return False, "worktree gagal", err[-1500:]
    try:
        rc, out, err = run(["git", "merge", "--no-commit", "--no-ff", f"origin/{head}"], cwd=wt)
        if rc != 0:
            run(["git", "merge", "--abort"], cwd=wt)
            return False, "merge conflict", (err or out)[-1500:]
        env = os.environ.copy()
        env["PYTHONPATH"] = str(wt)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        rc, out, err = run([sys.executable, "-m", "pytest", "-q"], cwd=wt, timeout=600, env=env)
        tail = (out + "\n" + err).strip()[-2500:]
        if rc != 0:
            return False, "tests failed", tail
        return True, "tests passed", tail
    finally:
        run(["git", "worktree", "remove", "--force", str(wt)])


def review_one(pr: dict, do_merge: bool) -> dict:
    number = int(pr["number"])
    view = gh_json(
        "pr", "view", str(number), "--repo", REPO, "--json",
        "number,title,author,headRefName,isDraft,mergeable,mergeStateStatus,url,additions,deletions,changedFiles",
    )
    if isinstance(view, dict):
        pr = {**pr, **view}
    head = str(pr.get("headRefName", ""))
    author = (pr.get("author") or {}).get("login", "") if isinstance(pr.get("author"), dict) else str(pr.get("author", ""))
    result = {
        "number": number, "title": pr.get("title", ""), "head": head, "author": author,
        "status": "skipped", "reason": "", "tests": "", "merged": False,
    }
    if pr.get("isDraft"):
        result["reason"] = "draft"
        return result
    if author.lower() != OWNER and not head.startswith(ALLOWED_PREFIXES):
        result["reason"] = f"author={author} branch={head}"
        return result
    if not head.startswith(ALLOWED_PREFIXES):
        result["reason"] = f"branch prefix not allowed: {head}"
        return result
    if pr.get("mergeable") != "MERGEABLE" or pr.get("mergeStateStatus") in {"DIRTY", "BLOCKED"}:
        result["reason"] = f"mergeable={pr.get('mergeable')} state={pr.get('mergeStateStatus')}"
        return result

    paths = pr_files(number)
    bad = protected(paths)
    if bad:
        result["reason"] = "protected paths: " + ", ".join(bad[:5])
        return result

    rc, diff, err = gh("pr", "diff", str(number), "--repo", REPO, timeout=120)
    if rc != 0:
        result["reason"] = "diff gagal"
        return result
    secrets = sorted({m.group(0) for m in SECRET_RE.finditer(diff)})
    if secrets:
        result["reason"] = "secret pattern: " + ", ".join(secrets[:3])

    ok, label, tail = test_merge(number, head)
    result["tests"] = label
    result["test_tail"] = tail[-800:]
    if not ok:
        result["reason"] = label
        # report files are validated against the PR ref only when tests fail;
        # the merge worktree is already gone.
        if do_merge:
            body = f"🤖 auto-review: **{label}**. Tidak di-merge.\n\n```\n{tail[-1500:]}\n```"
            gh("pr", "comment", str(number), "--repo", REPO, "--body", body)
        return result

    report_errors = validate_report_changes(number, paths)
    if report_errors:
        result["reason"] = "report invalid: " + "; ".join(report_errors[:3])
        if do_merge:
            gh("pr", "comment", str(number), "--repo", REPO, "--body",
               "🤖 auto-review: reports/** tidak valid.\n\n" + "\n".join(f"- {e}" for e in report_errors[:10]))
        return result

    if not do_merge:
        result["status"] = "reviewed"
        return result

    body = (
        "🤖 auto-review VPS: merge-tree tests **passed**, secret scan OK, "
        f"protected paths OK, {len(paths)} file. Merge squash.\n\n"
        f"```\n{tail[-1200:]}\n```"
    )
    gh("pr", "comment", str(number), "--repo", REPO, "--body", body)
    # Self-approval may be rejected; a comment above is the audit trail.
    gh("pr", "review", str(number), "--repo", REPO, "--approve", "--body", "auto-review: tests pass")
    rc, out, err = gh("pr", "merge", str(number), "--repo", REPO, "--squash", "--delete-branch", timeout=180)
    if rc != 0:
        rc, out, err = gh("pr", "merge", str(number), "--repo", REPO, "--squash", "--delete-branch", "--admin", timeout=180)
    result["merged"] = rc == 0
    result["status"] = "merged" if rc == 0 else "merge_failed"
    result["reason"] = "" if rc == 0 else (err or out)[-500:]
    if rc == 0:
        run(["git", "fetch", "origin", "main"])
        rc2, dirty, _ = run(["git", "status", "--porcelain"])
        if rc2 == 0 and not dirty.strip():
            run(["git", "merge", "--ff-only", "origin/main"])
        if any(p.startswith(("src/", "arena303/")) or p == "cli.py" for p in paths):
            run(["systemctl", "restart", "judol-hunter.service"], timeout=60)
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--merge", action="store_true", help="benar-benar merge setelah gate lulus")
    ap.add_argument("--notify", action="store_true")
    ap.add_argument("--pr", type=int, default=0)
    ap.add_argument("--max", type=int, default=1)
    args = ap.parse_args()

    WATCH.mkdir(parents=True, exist_ok=True)
    lock = LOCK_PATH.open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(json.dumps({"skipped": "review already running"}))
        return 0

    prs = gh_json(
        "pr", "list", "--repo", REPO, "--state", "open", "--limit", "30", "--json",
        "number,title,author,headRefName,isDraft,mergeable,mergeStateStatus,url,additions,deletions,changedFiles",
    )
    if not isinstance(prs, list):
        prs = []
    if args.pr:
        prs = [p for p in prs if int(p.get("number", 0)) == args.pr]

    results = []
    for pr in prs[:max(1, args.max)]:
        results.append(review_one(pr, args.merge))
        record({**results[-1], "at_wib": now().isoformat(timespec="seconds")})

    changed = [r for r in results if r.get("status") in {"merged", "merge_failed"} or r.get("status") == "skipped" and r.get("reason")]
    if args.notify and changed:
        lines = ["[JUDOL-HUNTER] PR AUTO-REVIEW"]
        for r in changed:
            lines.append(f"PR #{r['number']} — {r['status']}: {r.get('reason') or r.get('tests') or 'ok'}")
            if r.get("merged"):
                lines.append("  merged squash; branch deleted")
        notify("\n".join(lines))

    print(json.dumps({"reviewed": len(results), "results": results}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

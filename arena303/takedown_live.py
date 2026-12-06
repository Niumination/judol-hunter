#!/usr/bin/env python3
"""takedown_live.py — live preview for takedown drafts and submission queue.

Read-only. Builds an HTML/JSON snapshot from:
  - arena303/data/takedown-prep/readiness.json
  - arena303/data/takedown-prep/tracking.csv
  - arena303/data/takedown-prep/<seed>/*.txt
  - arena303/data/coord/{manifest,queue,backup}.json(l)
  - arena303/data/watch/last_summary.json (if the agent watcher has run)

No network, no submission, no auto-takedown. Serve at /takedown.
"""
from __future__ import annotations

import csv
import html
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

_MUTED_DASH = '<span class="muted">-</span>'

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "arena303" / "data"
PREP = DATA / "takedown-prep"
COORD = DATA / "coord"
WATCH = DATA / "watch"
WIB = timezone(timedelta(hours=7))
RAILS = ("registrar", "hosting", "cloudflare", "komdigi")


def _json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            continue
    return rows


def _tracking() -> list[dict]:
    path = PREP / "tracking.csv"
    if not path.exists():
        return []
    rows: list[dict] = []
    try:
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                rows.append({str(k): (v or "") for k, v in row.items() if k is not None})
    except Exception:
        return []
    return rows


def _drafts(item: dict) -> dict[str, str]:
    raw_dir = item.get("drafts_dir") or ""
    d = Path(raw_dir) if raw_dir else PREP / str(item.get("seed", ""))
    out: dict[str, str] = {}
    if not d.is_dir():
        return out
    for rail in RAILS:
        p = d / f"{rail}.txt"
        if p.is_file():
            try:
                out[rail] = p.read_text(encoding="utf-8", errors="replace")[:4000]
            except Exception:
                out[rail] = ""
    return out


def _sent(item: dict, tracking: list[dict]) -> tuple[bool, str, str]:
    ref = str(item.get("ref_id") or "")
    sent = bool(item.get("sent"))
    acked = ""
    effect = ""
    for row in tracking:
        if str(row.get("seed", "")).lower() != str(item.get("seed", "")).lower():
            continue
        sent = sent or str(row.get("sent", "")).lower() == "true"
        ref = ref or str(row.get("ref_id", ""))
        acked = str(row.get("acked", "")) or acked
        effect = str(row.get("effect", "")) or effect
    return sent, ref, (acked + (" / " + effect if effect else "")).strip(" /")


def build_data() -> dict:
    readiness = _json(PREP / "readiness.json", [])
    if not isinstance(readiness, list):
        readiness = []
    tracking = _tracking()
    manifest = _json(COORD / "manifest.json", {})
    queue = _jsonl(COORD / "queue.jsonl")
    backups = _jsonl(COORD / "backup.jsonl")
    agents_raw = _json(WATCH / "last_summary.json", {})
    agents = {}
    if isinstance(agents_raw, dict):
        # Keep only display fields. `last_summary.takedown` can contain the
        # previous summary and recurse; never feed it back into the API model.
        for key in ("generated_at_wib", "new_prs", "new_branches", "mac", "hermes", "other"):
            if key in agents_raw:
                agents[key] = agents_raw[key]

    guard_raw = _json(WATCH / "takedown_guard.json", {})
    guard = {}
    if isinstance(guard_raw, dict):
        for key in ("last_run_at", "last_status", "last_result_count", "last_alert_at", "last_result_at"):
            if key in guard_raw:
                guard[key] = guard_raw[key]

    enriched = []
    drafts_total = 0
    sent_total = 0
    ref_total = 0
    for item in readiness:
        if not isinstance(item, dict):
            continue
        drafts = _drafts(item)
        drafts_total += len(drafts)
        sent, ref, acked = _sent(item, tracking)
        sent_total += 1 if sent else 0
        ref_total += 1 if ref else 0
        enriched.append({
            "submission_id": item.get("submission_id", ""),
            "seed": item.get("seed", ""),
            "hosts_count": item.get("hosts_count", 0),
            "registrar": item.get("registrar", ""),
            "registrar_abuse": item.get("registrar_abuse", ""),
            "abuse_url": item.get("abuse_url", ""),
            "ips": item.get("ips", []),
            "shared_hosting": item.get("seed_on_shared_hosting"),
            "sent": sent,
            "ref_id": ref,
            "acked": acked,
            "requires": item.get("requires_before_sending", []),
            "drafts": drafts,
            "drafts_dir": item.get("drafts_dir", ""),
        })

    return {
        "generated_at_wib": datetime.now(WIB).isoformat(timespec="seconds"),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "banner": "DRAFT ONLY — mesin tidak mengirim takedown; operator yang mengirim dan menyimpan ref_id nyata.",
        "counts": {
            "readiness": len(enriched),
            "drafts": drafts_total,
            "sent": sent_total,
            "ref_ids": ref_total,
            "queue_primary": len(queue),
            "queue_backup": len(backups),
            "queue_total": len(queue) + len(backups),
        },
        "queue": {
            "primary": len(queue),
            "backups": len(backups),
            "top4": manifest.get("top4", []),
            "run_id": manifest.get("run_id", ""),
        },
        "readiness": enriched,
        "tracking": tracking,
        "agents": agents,
        "guard": guard,
        "links": {
            "live": "/takedown",
            "api": "/api/takedown",
        },
    }


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _status(sent: bool, ref: str) -> str:
    if ref:
        return "REF SAVED"
    return "SENT" if sent else "DRAFT"


def _render_rows(data: dict) -> str:
    rows = []
    for item in data["readiness"]:
        drafts = item["drafts"]
        detail = "".join(
            f"<details><summary>{_esc(rail)}.txt</summary><pre>{_esc(text)}</pre></details>"
            for rail, text in drafts.items()
        ) or "<span class='muted'>belum ada draft</span>"
        req = "<br/>".join(f"• {_esc(x)}" for x in item.get("requires", [])[:5])
        rows.append(
            "<tr>"
            f"<td><b>{_esc(item['seed'])}</b><br/><span class='muted'>{_esc(item.get('submission_id', ''))}</span></td>"
            f"<td>{_esc(item.get('hosts_count', 0))}</td>"
            f"<td>{_esc(item.get('registrar', ''))}<br/><span class='muted'>{_esc(item.get('registrar_abuse', ''))}</span></td>"
            f"<td>{'yes' if item.get('shared_hosting') else 'no'}</td>"
            f"<td><span class='pill {'ok' if item.get('ref_id') else 'warn'}'>{_esc(_status(item.get('sent'), item.get('ref_id', '')))}</span>"
            f"<br/><span class='muted'>{_esc(item.get('ref_id', '') or 'no ref_id')}</span></td>"
            f"<td>{_esc(item.get('acked', ''))}</td>"
            f"<td>{req or _MUTED_DASH}</td>"
            f"<td>{detail}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _render_tracking(data: dict) -> str:
    rows = []
    for row in data["tracking"]:
        rows.append(
            "<tr>"
            f"<td>{_esc(row.get('seed', ''))}</td>"
            f"<td>{_esc(row.get('rail', ''))}</td>"
            f"<td>{_esc(row.get('target', ''))}</td>"
            f"<td>{_esc(row.get('sent_at', ''))}</td>"
            f"<td>{_esc(row.get('ref_id', '') or '-')}</td>"
            f"<td>{_esc(row.get('acked', '') or '-')}</td>"
            f"<td>{_esc(row.get('effect', '') or '-')}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _render_agents(data: dict) -> str:
    agents = data.get("agents") or {}
    if not agents:
        return "<p class='muted'>Watcher belum menghasilkan ringkasan agent.</p>"
    out = [f"<p class='muted'>Last run: {_esc(agents.get('generated_at_wib', '-'))}</p>"]
    for key in ("mac", "hermes"):
        block = agents.get(key) or {}
        items = block.get("items") or []
        out.append(f"<h3>{_esc(block.get('label', key))}</h3>")
        if not items:
            out.append(f"<p class='muted'>{_esc(block.get('empty', 'Belum ada perubahan.'))}</p>")
            continue
        out.append("<ul>")
        for it in items[:8]:
            out.append(f"<li><b>{_esc(it.get('name', ''))}</b> — {_esc(it.get('summary', ''))}</li>")
        out.append("</ul>")
    return "\n".join(out)


def _render_guard(data: dict) -> str:
    g = data.get("guard") or {}
    if not g:
        return "<h2>Guard hasil takedown</h2><p class='muted'>Guard belum pernah jalan.</p>"
    lines = [
        f"<li><b>Status terakhir</b> — {_esc(g.get('last_status', '-'))}</li>",
        f"<li><b>Hasil nyata terhitung</b> — {_esc(g.get('last_result_count', 0))}</li>",
        f"<li><b>Run terakhir</b> — {_esc(g.get('last_run_at', '-'))}</li>",
        f"<li><b>Alert terakhir</b> — {_esc(g.get('last_alert_at', '-'))}</li>",
    ]
    return "<h2>Guard hasil takedown</h2><ul>" + "".join(lines) + "</ul>"


def render_html(data: dict) -> str:
    c = data["counts"]
    q = data["queue"]
    top4 = "".join(
        f"<li>#{_esc(x.get('rank'))} {_esc(x.get('seed'))} — {_esc(x.get('points'))} poin, {_esc(x.get('cluster_size'))} host</li>"
        for x in q.get("top4", [])
    ) or "<li class='muted'>queue belum dibangun</li>"
    css = """
    :root{--bg:#0b1020;--panel:#121a2f;--line:#26314d;--text:#e8eefc;--muted:#8ea0c0;--ok:#2dd4a7;--warn:#fbbf24;--bad:#fb7185;}
    *{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.45 -apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif}
    header{padding:20px 24px;border-bottom:1px solid var(--line);background:linear-gradient(90deg,#101a33,#0b1020)}
    h1{margin:0 0 6px;font-size:20px}h2{margin:24px 0 8px;font-size:16px}h3{margin:14px 0 6px;font-size:13px}
    .wrap{padding:18px 24px 40px;max-width:1500px;margin:0 auto}.muted{color:var(--muted)}.banner{border:1px solid #8a6d1d;background:#2a220d;color:#f8df8a;padding:10px 12px;border-radius:8px;margin:12px 0}
    .cards{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0}.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 14px;min-width:120px}
    .card b{display:block;font-size:20px}.pill{display:inline-block;padding:1px 7px;border-radius:999px;font-size:11px;border:1px solid var(--line)}
    .pill.ok{color:#06281f;background:var(--ok);border-color:var(--ok)}.pill.warn{color:#2a220d;background:var(--warn);border-color:var(--warn)}
    table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line)}th,td{border-bottom:1px solid var(--line);padding:7px 8px;vertical-align:top;text-align:left;font-size:12px}
    th{background:#17213a;color:#cbd8f3;position:sticky;top:0}tr:hover td{background:#16203a}pre{white-space:pre-wrap;word-break:break-word;background:#0a0f1d;border:1px solid var(--line);padding:8px;border-radius:6px;max-height:260px;overflow:auto;font-size:11px}
    details{margin:3px 0}summary{cursor:pointer;color:#9fc4ff}a{color:#7dd3fc}code{background:#0a0f1d;padding:1px 4px;border-radius:4px}
    """
    rows = _render_rows(data) or "<tr><td colspan='8' class='muted'>Belum ada readiness takedown.</td></tr>"
    tracking = _render_tracking(data) or "<tr><td colspan='7' class='muted'>Belum ada tracking.</td></tr>"
    agents = _render_agents(data)
    guard_block = _render_guard(data)
    return f"""<!doctype html>
<html lang="id"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<meta http-equiv="refresh" content="30"/>
<title>Takedown Live — Judol-Hunter</title><style>{css}</style></head>
<body>
<header><h1>Takedown Live — Judol-Hunter</h1>
<div class="muted">Generated {_esc(data['generated_at_wib'])} WIB · auto-refresh 30s · tailnet only</div></header>
<div class="wrap">
<div class="banner">{_esc(data['banner'])}</div>
<div class="cards">
  <div class="card"><b>{c['readiness']}</b><span class="muted">cluster readiness</span></div>
  <div class="card"><b>{c['drafts']}</b><span class="muted">draft files</span></div>
  <div class="card"><b>{c['sent']}</b><span class="muted">sent</span></div>
  <div class="card"><b>{c['ref_ids']}</b><span class="muted">ref_id nyata</span></div>
  <div class="card"><b>{c['queue_primary']}</b><span class="muted">queue primary</span></div>
  <div class="card"><b>{c['queue_backup']}</b><span class="muted">backup</span></div>
</div>
<h2>Submission queue { _esc(q.get('run_id','')) }</h2>
<ul>{top4}</ul>
<h2>Takedown readiness</h2>
<table><thead><tr><th>Seed</th><th>Hosts</th><th>Registrar / abuse</th><th>Shared hosting</th><th>Status</th><th>Ack/effect</th><th>Wajib dicek sebelum kirim</th><th>Draft</th></tr></thead><tbody>{rows}</tbody></table>
<h2>Tracking</h2>
<table><thead><tr><th>Seed</th><th>Rail</th><th>Target</th><th>Sent at</th><th>Ref ID</th><th>Acked</th><th>Effect</th></tr></thead><tbody>{tracking}</tbody></table>
<h2>Agent / PR masuk</h2>
{agents}
{guard_block}
<p class="muted">API: <a href="/api/takedown">/api/takedown</a> · Sumber: readiness.json, tracking.csv, coord manifest, watch summary, guard. Tidak ada auto-takedown.</p>
</div></body></html>"""


def build_live() -> dict:
    data = build_data()
    return {"data": data, "html": render_html(data)}


def main() -> int:
    out = build_live()
    DATA.joinpath("takedown").mkdir(parents=True, exist_ok=True)
    (DATA / "takedown" / "live.json").write_text(json.dumps(out["data"], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (DATA / "takedown" / "live.html").write_text(out["html"], encoding="utf-8")
    print(json.dumps({"json": str(DATA / "takedown" / "live.json"), "html": str(DATA / "takedown" / "live.html"), "counts": out["data"]["counts"]}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

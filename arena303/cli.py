"""cli.py — pipeline runner for the Hackathon 303 dossier engine.

  python -m arena303.cli extract --limit 3000 --min-score 90
  python -m arena303.cli enrich
  python -m arena303.cli cluster --min 10
  python -m arena303.cli dossier --top 60
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sqlite3
import sys
from pathlib import Path

from . import cluster as cluster_mod
from . import dossier as dossier_mod
from .enrich import Enricher, load_done

import os
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
DB = Path(os.getenv("DB_PATH", str(BASE.parent / "data" / "hunter.db")))


def extract(args: argparse.Namespace) -> None:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    q = """SELECT submit_url, host, root_domain, heuristic_score, tier, page_title
           FROM urls
           WHERE status='verified_ready' AND category!='judol_injected'
             AND heuristic_score >= ?
           ORDER BY tier ASC, heuristic_score DESC, id ASC
           LIMIT ?"""
    rows = con.execute(q, (args.min_score, args.limit)).fetchall()
    DATA.mkdir(parents=True, exist_ok=True)
    out = DATA / "seeds.txt"
    with out.open("w", encoding="utf-8") as fh:
        for url, host, root, score, tier, title in rows:
            fh.write(json.dumps({"url": url, "host": host, "root": root,
                                 "score": score, "tier": tier, "title": title},
                                ensure_ascii=False) + "\n")
    print(f"seeds: {len(rows)} -> {out}")


def enrich(args: argparse.Namespace) -> None:
    seeds = [json.loads(l)["url"] for l in (DATA / "seeds.txt").read_text().splitlines() if l.strip()]
    out = DATA / "enriched.jsonl"
    done = load_done(out)
    todo = [u for u in seeds if u not in done]
    print(f"enrich: {len(todo)} pending / {len(seeds)} seeds")
    eng = Enricher(concurrency=args.concurrency)
    n = asyncio.run(eng.enrich_many(todo, out))
    print(f"enriched: {n} -> {out}")


def cluster(args: argparse.Namespace) -> None:
    nodes = cluster_mod.load_enriched(DATA / "enriched.jsonl")
    clusters = cluster_mod.build_clusters(nodes, min_members=args.min)
    (DATA / "clusters.json").write_text(json.dumps(clusters, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"clusters: {len(clusters)} (min {args.min} hosts)")
    for c in clusters[:15]:
        print(f"  {c['size']:3d} hosts  classes={','.join(c['independent_classes']):24s} "
              f"pay={len(c['payments'].get('banks', []))}b/{len(c['payments'].get('ewallets', []))}e "
              f"deep={len(c['deep'])}  seed={c['hosts'][0]}")


def dossier(args: argparse.Namespace) -> None:
    clusters = json.loads((DATA / "clusters.json").read_text())
    # host -> real enrichment row, so the dossier's active-sites table quotes
    # the stored HTTP/server/title instead of inventing a status.
    evidence: dict[str, dict[str, Any]] = {}
    enriched = DATA / "enriched.jsonl"
    if enriched.exists():
        for line in enriched.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            host = urlparse(str(row.get("url", ""))).netloc.lower()
            if host and host not in evidence:
                evidence[host] = row
    # Pick by score, not file order: `--top 6` must mean the six best units,
    # otherwise a 20-point cluster sits unrendered behind a bigger 11-point one.
    ranked = dossier_mod.rank_clusters(clusters, evidence)
    by_seed = {c["hosts"][0]: c for c in clusters}
    chosen = [by_seed[r["seed"]] for r in ranked[: args.top]]
    out_root = DATA / "dossiers"
    made = []
    for i, c in enumerate(chosen, 1):
        seed = c["hosts"][0]
        sid = f"SUB-{i:04d}"
        out_dir = out_root / f"{i:03d}-{seed.replace('.', '_')}"
        di = dossier_mod.DossierInput(
            seed_domain=seed, team=args.team, submission_id=sid,
            category="judol", found_at=args.found_at, cluster=c,
            evidence=evidence,
        )
        res = dossier_mod.build(di, out_dir)
        made.append({"seed": seed, "dir": str(out_dir), **{k: res[k] for k in ("pdf", "total_points", "pages")}})
        print(f"{sid} {seed:40s} hosts={c['size']:3d} pts={res['total_points']:2d} pages={res['pages']}")
    out_root.mkdir(parents=True, exist_ok=True)
    (DATA / "dossiers" / "index.json").write_text(json.dumps(made, indent=1, ensure_ascii=False), encoding="utf-8")


def _evidence_table() -> dict[str, dict[str, Any]]:
    """host -> stored enrichment row, so ranking reads the same evidence the
    dossier renders instead of guessing from the cluster blob."""
    evidence: dict[str, dict[str, Any]] = {}
    enriched = DATA / "enriched.jsonl"
    if not enriched.exists():
        return evidence
    for line in enriched.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception:
            continue
        host = urlparse(str(row.get("url", ""))).netloc.lower()
        if host and host not in evidence:
            evidence[host] = row
    return evidence


def rank(args: argparse.Namespace) -> None:
    """Score every cluster with the dossier's own gates, without rendering."""
    clusters = json.loads((DATA / "clusters.json").read_text())
    scored = dossier_mod.rank_clusters(clusters, _evidence_table())
    top = scored[: args.top]
    if args.json:
        print(json.dumps(top, indent=1, ensure_ascii=False))
        return
    for i, r in enumerate(top, 1):
        print(f"{i:2d} pts={r['points']:2d} hosts={r['size']:4d} "
              f"classes={'+'.join(r['classes']):24s} {r['seed']}")
    print(f"-- {len(scored)} clusters, top {len(top)} = {sum(r['points'] for r in top)} points")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("extract"); e.add_argument("--limit", type=int, default=3000)
    e.add_argument("--min-score", type=int, default=90); e.set_defaults(fn=extract)

    en = sub.add_parser("enrich"); en.add_argument("--concurrency", type=int, default=24)
    en.set_defaults(fn=enrich)

    cl = sub.add_parser("cluster"); cl.add_argument("--min", type=int, default=10)
    cl.set_defaults(fn=cluster)

    d = sub.add_parser("dossier"); d.add_argument("--top", type=int, default=60)
    d.add_argument("--team", default="Niumination")
    d.add_argument("--found-at", default="2026-12-05T00:30:00+07:00")
    d.set_defaults(fn=dossier)

    r = sub.add_parser("rank"); r.add_argument("--top", type=int, default=60)
    r.add_argument("--json", action="store_true")
    r.set_defaults(fn=rank)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()

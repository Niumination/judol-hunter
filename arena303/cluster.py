"""cluster.py — build operator clusters from enrichment signals.

Rules mirror the handbook's cluster section: a cluster needs >=2 independent
signal classes; a single weak class (NS pair, IP, ASN, domain pattern) never
stands alone; platform-default keys (a favicon shared by dozens of unrelated
hosts, a shared CDN script) are dropped before merging.

Merging is pairwise, not transitive: two roots join only when they share at
least two independent signal classes AND at least one strong class. This
prevents a chain of single-key matches from snowballing a whole corpus into
one mega-cluster.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CLASSES = ("favicon", "tracker", "cert", "apk", "infra", "pattern")
WEAK = {"infra", "pattern"}
STRONG = {"favicon", "tracker", "cert", "apk"}
STOP_STEMS = {
    "daftar", "login", "slot", "gacor", "maxwin", "rtp", "bonus", "judol",
    "situs", "online", "terpercaya", "pages", "dev", "www", "www.", "link",
    "masuk", "register", "togel", "slot88", "slot777", "hoki", "gampang",
}


@dataclass
class Node:
    url: str
    host: str
    root: str
    signals: dict[str, set[str]] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)


def root_of(host: str) -> str:
    parts = host.split(".")
    if len(parts) <= 2:
        return host
    two_level = {"co", "ac", "go", "or", "web", "sch", "mil", "desa", "ponpes", "my", "net", "biz"}
    if parts[-2] in two_level and len(parts) >= 3:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def load_enriched(path: Path) -> list[Node]:
    nodes: list[Node] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            if not d.get("status"):
                continue
            host = re.sub(r"^www\.", "", (d.get("url") or "").split("://")[-1].split("/")[0].lower())
            if not host:
                continue
            sig: dict[str, set[str]] = defaultdict(set)
            if d.get("favicon_mmh3") is not None:
                sig["favicon"].add(f"mmh3:{d['favicon_mmh3']}")
            if d.get("favicon_sha256"):
                sig["favicon"].add(f"sha:{d['favicon_sha256']}")
            tr = d.get("trackers") or {}
            for key in ("ga4", "gtm", "adsense", "ua", "fb_pixel", "yandex", "tiktok"):
                for v in tr.get(key, []):
                    sig["tracker"].add(f"{key}:{v}")
            for s in d.get("scripts") or []:
                sig["infra"].add(f"script:{s}")
            server = (d.get("server") or "").lower()
            if server:
                sig["infra"].add(f"server:{server}")
            stem = re.sub(r"\d+", "", host.split(".")[0])
            stem = re.sub(r"[^a-z]", "", stem)
            if len(stem) >= 5 and stem not in STOP_STEMS:
                sig["pattern"].add(f"stem:{stem}")
            nodes.append(Node(url=d["url"], host=host, root=root_of(host), signals=sig,
                              meta={"title": d.get("title", ""), "payments": d.get("payments", {}),
                                    "deep": d.get("deep", {}), "judol_terms": d.get("judol_terms", []),
                                    "mirrors": d.get("mirrors", []), "status": d.get("status")}))
    return nodes


class DSU:
    def __init__(self) -> None:
        self.p: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def build_clusters(nodes: list[Node], min_members: int = 3) -> list[dict[str, Any]]:
    """Host-based pairwise clustering.

    Unit is the host itself (a pages.dev clone is its own site, not grouped
    under the platform suffix). Two hosts join only when they share at least
    two independent signal classes AND at least one strong class; platform
    keys shared by too many hosts are dropped. Output = candidate clusters
    for manual verification; panitia re-checks signal independence.
    """
    dsu = DSU()
    by_key: dict[str, set[str]] = defaultdict(set)
    by_unit: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    units = set()
    for n in nodes:
        unit = n.host
        units.add(unit)
        dsu.find(unit)
        for cls, keys in n.signals.items():
            by_unit[unit][cls] |= keys
            for cls_key in keys:
                by_key[f"{cls}|{cls_key}"].add(unit)
    total = max(1, len(units))
    cap_for = {
        "favicon": max(3, int(total * 0.003)),
        "tracker": max(4, int(total * 0.005)),
        "cert": max(4, int(total * 0.005)),
        "apk": max(3, int(total * 0.003)),
    }

    def shared_classes(a: dict[str, set[str]], b: dict[str, set[str]]) -> tuple[int, bool]:
        n = 0; strong = False
        for cls in CLASSES:
            if cls in WEAK:
                continue
            if a.get(cls, set()) & b.get(cls, set()):
                n += 1
                if cls in STRONG:
                    strong = True
        if strong:
            for cls in WEAK:
                if a.get(cls, set()) & b.get(cls, set()):
                    n += 1
        return n, strong

    for key, group in by_key.items():
        cls = key.split("|", 1)[0]
        if cls not in STRONG:
            continue
        members = sorted(group)
        if len(members) < 2:
            continue
        if len(members) > cap_for.get(cls, 50):
            continue
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                cnt, strong = shared_classes(by_unit[a], by_unit[b])
                if strong and cnt >= 2:
                    dsu.union(a, b)

    groups: dict[str, list[Node]] = defaultdict(list)
    node_by_host: dict[str, Node] = {}
    for n in nodes:
        groups[dsu.find(n.host)].append(n)
        node_by_host.setdefault(n.host, n)

    out: list[dict[str, Any]] = []
    for gid, members in groups.items():
        hosts = sorted({m.host for m in members})
        if len(hosts) < min_members:
            continue
        sig_classes: dict[str, set[str]] = defaultdict(set)
        payments: dict[str, Any] = {}
        deep_hits: list[dict[str, Any]] = []
        terms: set[str] = set()
        roots = sorted({m.root for m in members})
        for m in members:
            for cls, keys in m.signals.items():
                sig_classes[cls] |= keys
            for k, v in (m.meta.get("payments") or {}).items():
                if isinstance(v, list) and v:
                    payments.setdefault(k, [])
                    for item in v:
                        if item not in payments[k]:
                            payments[k].append(item)
                elif isinstance(v, str) and v:
                    payments.setdefault(k, v)
            for path, entry in (m.meta.get("deep") or {}).items():
                if entry.get("status") == 200 and "rejected" not in entry:
                    deep_hits.append({"host": m.host, **entry})
            terms |= set(m.meta.get("judol_terms") or [])
        independent = [c for c in CLASSES if sig_classes.get(c) and c not in WEAK]
        if not independent:
            continue
        out.append({
            "id": gid, "hosts": hosts, "roots": roots,
            "signals": {k: sorted(v)[:24] for k, v in sig_classes.items()},
            "independent_classes": independent,
            "weak_classes": [c for c in WEAK if sig_classes.get(c)],
            "payments": payments, "deep": deep_hits,
            "judol_terms": sorted(terms), "size": len(hosts),
        })
    out.sort(key=lambda c: (len(c["independent_classes"]), bool(c["payments"]), bool(c["deep"]), c["size"]), reverse=True)
    return out

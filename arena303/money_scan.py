"""money_scan.py — targeted read-only probe for a PUBLIC deposit table.

One question only: does any reachable money page expose an account number (or
an `a/n` holder line next to a bank) without a login? The sweep is GET-only,
per-host throttled, and tries the five paths where Indonesian judol templates
actually render the bank table:

    /deposit, /?content=cms&page=bank, /info/faq-banking, /bank, /promotion

A hit is written as a row with the exact line the dossier can quote. A host
with no hit is written with `hit: false` so coverage is auditable, never
silently dropped.
"""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urljoin, urlparse

import httpx

from arena303.accuracy import (PoliteFetcher, UA, extract_payment_instruments,
                               looks_empty, looks_like_shell, payments_any,
                               strip_visible_text)

MONEY_PATHS = [
    "/deposit",
    "/?content=cms&page=bank",
    "/info/faq-banking",
    "/bank",
    "/promotion",
]

# A holder line next to a bank name is an account table even when the digits
# are broken by markup; record it as a secondary, clearly weaker signal.
HOLDER_LINE_RE = re.compile(
    r"(?i)(?:^|\s)(?:a/?n|atas\s*nama)\s*:?\s*[A-Za-z][A-Za-z .'\-]{2,60}"
)


def _host_of(url: str) -> str:
    return urlparse(url).netloc.lower()


async def scan_money(hosts: Iterable[str], out_path: Path, *,
                     concurrency: int = 18, timeout: float = 12.0,
                     host_delay: float = 0.25) -> dict[str, int]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done: set[str] = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["url"])
            except Exception:
                continue

    fetcher = PoliteFetcher(concurrency=concurrency, timeout=timeout, host_delay=host_delay)
    fetched = hits = holder_only = 0
    lock = asyncio.Lock()

    async with httpx.AsyncClient(
        headers={"User-Agent": UA, "Accept-Language": "id-ID,id;q=0.9,en;q=0.8"},
        verify=False, limits=httpx.Limits(max_connections=concurrency * 2),
        follow_redirects=False,
    ) as client:
        async def one(url: str) -> None:
            nonlocal fetched, hits, holder_only
            if url in done:
                return
            base = url if url.endswith("/") else url + "/"
            home = await fetcher.get(client, base)
            row: dict[str, Any] = {
                "url": url, "status": home["status"], "final_url": home["final_url"],
                "title": "", "hit": False, "payments": {}, "money_url": "",
                "holder_lines": [], "tried": [],
            }
            shell_fp = None
            if home["status"] == 200 and home["body"]:
                home_html = home["body"].decode("utf-8", "replace")
                m = re.search(r"(?is)<title[^>]*>(.*?)</title>", home_html)
                row["title"] = re.sub(r"<[^>]+>", "", m.group(1)).strip()[:200] if m else ""
                row["empty_shell"] = looks_empty(home_html)
                shell_fp = strip_visible_text(home_html)[:400]

            targets = [urljoin(base, p) for p in MONEY_PATHS]
            for cand in targets:
                row["tried"].append(cand)
                page = await fetcher.get(client, cand)
                if page["status"] != 200 or not page["body"]:
                    continue
                ph = page["body"].decode("utf-8", "replace")
                if shell_fp and looks_like_shell(ph, shell_fp):
                    continue
                vis = strip_visible_text(ph)
                pay = extract_payment_instruments(vis)
                holders = [re.sub(r"\s+", " ", h)[:100] for h in HOLDER_LINE_RE.findall(vis)][:5]
                if holders:
                    row["holder_lines"] = holders
                if payments_any(pay):
                    row["hit"] = True
                    row["payments"] = pay
                    row["money_url"] = page["final_url"]
                    hits += 1
                    break
            if not row["hit"] and row["holder_lines"]:
                holder_only += 1
            fetched += 1
            async with lock:
                with out_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")

        await asyncio.gather(*(one(u) for u in hosts))
    return {"fetched": fetched, "hits": hits, "holder_only": holder_only,
            "already_done": len(done)}

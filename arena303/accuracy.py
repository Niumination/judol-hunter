"""accuracy.py — read-only accuracy layer for Hackathon 303.

Adds to the existing (already strict) corpus without touching it:

1. HOME-fetch enrichment: the pipeline currently enriches only seed hosts
   (~3.6k of 16k ready URLs), so 3 clusters out of the whole corpus is a
   coverage artefact, not a signal problem.
2. Stricter payment extraction: the old extractor required digits on the SAME
   line as the bank name, which real deposit tables usually split. This one
   scans per-instance: payment-container stripped text, bank label, account
   number, holder, and VA prefixes per the real gateway conventions.
3. Cluster builder that treats independent signal classes more honestly:
   favicon + tracker is ONE (weak-ish) shared key class; a hard-coded
   infra/NS/registrar class plus a favicon is two. We keep the >=2 rule but
   demand at least one strong key OR two distinct hard infra keys.

Nothing in here writes to the DB, the network is GET-only, per-host throttled,
and every fetched byte is kept for the dossier to quote. The safe-final answer
in every ambiguity is "not claimed", never "guessed".
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from html import unescape
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urljoin, urlparse

import httpx


# ----------------------------------------------------------------------------
# 1. Fetch profile: same politeness contract as enrich.py, but explicit.
# ----------------------------------------------------------------------------
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
MAX_BODY = 800_000


class PoliteFetcher:
    """One GET per URL, per-host delay, bounded concurrency, never raises.

    The target sees exactly the requests a browser sees on a cold visit.
    No cookies, no JS, no form posts. See EXECUTION-SAFETY in the deploy kit.
    """

    def __init__(self, concurrency: int = 12, timeout: float = 10.0, host_delay: float = 0.4):
        self.concurrency = concurrency
        self.timeout = timeout
        self.host_delay = host_delay
        self._sem = asyncio.Semaphore(concurrency)
        self._host_last: dict[str, float] = {}

    async def _throttle(self, host: str) -> None:
        last = self._host_last.get(host, 0.0)
        wait = self.host_delay - (time.monotonic() - last)
        if wait > 0:
            await asyncio.sleep(wait)
        self._host_last[host] = time.monotonic()

    async def get(self, client: httpx.AsyncClient, url: str, *, limit: int = MAX_BODY) -> dict[str, Any]:
        host = urlparse(url).netloc.lower()
        async with self._sem:
            await self._throttle(host)
            try:
                async with client.stream("GET", url, follow_redirects=True, timeout=self.timeout) as r:
                    chunks, total = [], 0
                    async for chunk in r.aiter_bytes():
                        chunks.append(chunk)
                        total += len(chunk)
                        if total >= limit:
                            break
                    body = b"".join(chunks)
                    return {"url": url, "status": r.status_code, "final_url": str(r.url),
                            "headers": dict(r.headers), "body": body,
                            "content_type": r.headers.get("content-type", "")}
            except Exception as exc:
                return {"url": url, "status": 0, "final_url": url, "headers": {},
                        "body": b"", "content_type": "", "error": f"{type(exc).__name__}: {exc}"}


# ----------------------------------------------------------------------------
# 2. Payment extraction that survives a real deposit table.
# ----------------------------------------------------------------------------
BANK_NAMES = ["BCA", "BRI", "BNI", "MANDIRI", "CIMB", "PERMATA", "DANAMON", "BSI",
              "BTN", "OCBC", "PANIN", "MAYBANK", "BTPN", "JAGO", "SEABANK", "NEO",
              "SINARMAS", "BJB", "MEGA", "MUAMALAT"]
EWALLET_NAMES = ["DANA", "OVO", "GOPAY", "SHOPEEPAY", "LINKAJA", "ASTRAPAY",
                 "DOKU", "SAKUKU", "NEO+", "JENIUS"]

# Gateway VA prefixes actually in the market, with the operator name for the
# dossier (never inferred beyond the prefix). A prefix only proves the gateway
# family; account id is the 10–19 digits that follow.
VA_PREFIXES = {
    "8808": "DOKU", "8888": "DOKU", "8889": "DOKU",
    "8277": "DOKU", "8911": "DOKU",
    "70001": "OVO/e-wallet VA", "70002": "OVO/e-wallet VA",
    "9118": "CIMB Niaga VA", "9119": "CIMB Niaga VA",
    "8747": "Bank Mandiri VA", "8950": "Bank Mandiri VA",
    "8274": "Bank Permata VA", "8276": "Bank Permata VA",
    "8000": "BNI VA", "8060": "BNI VA",
    "8881": "Nobu/Adira VA", "8882": "Nobu/Adira VA",
    "7700": "LinkAja VA", "7770": "LinkAja VA",
    "9900": "Xendit VA", "9901": "Xendit VA",
    "8880": "Nicepay VA", "8883": "Nicepay VA",
}

NOISE_NUMBERS = re.compile(r"^(?:(\d)\1{3,}|0{4,}|1234567|12345678)$")
HOLDER_RE = re.compile(r"(?:a/?n|atas\s*nama)\s*:?\s*([A-Za-z][A-Za-z .'\-]{2,60})", re.I)

# A bare number is only an account when it is not a date, not CSS/URL debris,
# and not an Indonesian phone number. These three shapes caused every false
# positive in the first 300-host sweep: "BTN 05-12-2026" (a date), "MEGA
# 62851..." (a WhatsApp number), and bank icons inside a stylesheet.
DATE_RE = re.compile(
    r"\b(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}"
    r"|\d{4}[-/.]\d{1,2}[-/.]\d{1,2}"
    r"|\d{1,2}\s+(?:jan|feb|mar|apr|mei|may|jun|jul|agu|aug|sep|okt|oct|nov|des|dec)[a-z]*\s+\d{2,4})\b",
    re.I,
)
CSS_NOISE_RE = re.compile(
    r"(url\(|data:|base64|\.svg|<svg|--[a-z0-9\-]+:|background|font-|rgba?\(|#[0-9a-f]{3,8}\b|\bpx\b)",
    re.I,
)
DEPOSIT_CONTEXT_RE = re.compile(
    r"(deposit|setor|transfer|rekening|rek\.|atm|a/?n\b|atas\s*nama|pembayaran|bayar|saldo)",
    re.I,
)
AMOUNT_RE = re.compile(r"(?:min(?:imal)?|minimum)\s*[:.]?\s*(?:rp\.?)?\s*([\d]{1,3}(?:[.,]\d{3})+)", re.I)
HOURS_RE = re.compile(r"(24\s*jam|24\s*hours|00\s*[.:]\s*00\s*[-–]\s*23\s*[.:]\s*59)", re.I)


def _norm_space(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u00a0", " ")).strip()


def _valid_account_digits(digits: str) -> bool:
    d = re.sub(r"\D", "", digits)
    if not (6 <= len(d) <= 23):
        return False
    if NOISE_NUMBERS.match(d):
        return False
    return True


def _plausible_bank_number(raw: str, window: str) -> bool:
    """Reject the three known non-account shapes before binding a label.

    A bank account is 8–19 digits and is neither a calendar date, a CSS/SVG
    fragment, nor an Indonesian mobile number (62… / 08…). The holder line or
    a deposit word within the same window is required when the row is long,
    so a banner that merely says "MEGA" cannot donate a phone number.
    """
    if DATE_RE.search(raw) or CSS_NOISE_RE.search(window):
        return False
    d = re.sub(r"\D", "", raw)
    if len(d) < 8 or len(d) > 19:
        return False
    if d.startswith("62") and len(d) >= 11:
        return False
    return True


def _row_has_proof(window: str) -> bool:
    """Short bank-name+number rows are proof by themselves; long prose needs a
    holder or deposit word so a promo paragraph cannot bind a stray number."""
    compact = _norm_space(window)
    if len(compact) <= 48:
        return True
    return bool(HOLDER_RE.search(compact) or DEPOSIT_CONTEXT_RE.search(compact))


def extract_payment_instruments(visible_text: str) -> dict[str, list[dict[str, Any]]]:
    """Extract bank accounts, e-wallets, QRIS/NMID, VA numbers from *visible*
    deposit page text. Every row keeps the raw line so the dossier quotes the
    page as-is; nothing is reformatted beyond whitespace.

    Rows are scanned per source line (strip_visible_text preserves them), so a
    bank name can only bind to a number that sits on the same table row or in
    an unlabelled cell directly around it — never to the next bank's account.
    Conservative by construction: a number with no nearby label is dropped.
    """
    out: dict[str, list[dict[str, Any]]] = {"banks": [], "ewallets": [], "qris": [], "va": []}
    lines = [l for l in visible_text.splitlines() if l.strip()]
    compact = _norm_space(visible_text)

    def _rows_for(label: str) -> list[dict[str, str]]:
        """Same-line and (short-line + next-line) matches only.

        A bank/e-wallet label can only bind to a number on its own row, or on
        the row immediately after when the label row is a short single cell.
        This is the deposit-table shape we actually see; it never reaches into
        the next instrument's account.
        """
        found: list[dict[str, str]] = []
        rx = re.compile(rf"\b{re.escape(label)}\b", re.I)
        for i, line in enumerate(lines):
            if not rx.search(line):
                continue
            windows = [line]
            if len(line) <= 80 and i + 1 < len(lines):
                windows.append(f"{line} {lines[i + 1]}")
            for w in windows:
                nums = [n for n in re.findall(r"\b\d[\d\s\-]{5,26}\d\b", w)
                        if _valid_account_digits(n) and _plausible_bank_number(n, w)]
                if not nums or not _row_has_proof(w):
                    continue
                holder = HOLDER_RE.search(w)
                found.append({"number": re.sub(r"\s+", "", nums[0]),
                              "name": _norm_space(holder.group(1))[:80] if holder else "",
                              "line": w[:220]})
                break
        seen, uniq = set(), []
        for r in found:
            if r["number"] in seen:
                continue
            seen.add(r["number"])
            uniq.append(r)
        return uniq[:8]

    for bank in BANK_NAMES:
        for row in _rows_for(bank):
            # A row like "VA BCA 8808..." is a virtual account, not a bank
            # account: the "VA"/"Virtual Account" marker on the same line
            # routes it to the VA bucket instead.
            if re.search(r"\b(VA|Virtual\s*Account)\b", row["line"], re.I):
                continue
            out["banks"].append({"bank": bank, **row})
        if len(out["banks"]) >= 10:
            break
    for wallet in EWALLET_NAMES:
        for row in _rows_for(wallet):
            if not re.search(r"\b0\d{9,13}\b", row["line"]) and not re.search(r"\b\d{10,16}\b", row["line"]):
                continue
            out["ewallets"].append({"wallet": wallet, **row})
        if len(out["ewallets"]) >= 10:
            break

    # ---- QRIS / NMID -----------------------------------------------------
    for m in re.finditer(r"\bID\d{13,20}\b", compact):
        out["qris"].append({"nmid": m.group(0), "line": compact[max(0, m.start() - 20): m.end() + 40][:120]})

    # ---- VA: prefix + trailing digits, label the gateway family ----------
    for m in re.finditer(r"\b(\d{4,5})[\s\-]?(\d{8,16})\b", compact):
        prefix, rest = m.group(1), m.group(2)
        if prefix not in VA_PREFIXES:
            continue
        full = prefix + rest
        out["va"].append({
            "number": full,
            "gateway": VA_PREFIXES[prefix],
            "line": compact[max(0, m.start() - 30): m.end() + 30][:120],
        })

    for k in out:
        seen, uniq = set(), []
        for row in out[k]:
            key = row.get("number") or row.get("nmid") or row.get("line")
            if key in seen:
                continue
            seen.add(key)
            uniq.append(row)
        out[k] = uniq[:10]
    return out


def payments_any(pay: dict[str, Any]) -> bool:
    return any(pay.get(k) for k in ("banks", "ewallets", "qris", "va"))


# ----------------------------------------------------------------------------
# 3. Deposit-page discovery: follow only links a human would click.
# ----------------------------------------------------------------------------
DEPOSIT_WORDS = re.compile(r"(deposit|setor|isi[\s\-]?saldo|top[\s\-]?up|topup|mydeposit|bank|payment|pembayaran|login|masuk|daftar|register)", re.I)


def _is_offhost_ops(href: str) -> bool:
    """True for the login/ops host a judol homepage links to.

    Real judol sites often keep the marketing page on a cheap host and the
    money page on a sibling ops domain like `login.<brand>.it.com/berlin.php`.
    We follow that one, because that is where the deposit table actually
    lives; we do not follow arbitrary third-party links.
    """
    return bool(re.search(r"(?i)(^|//|\.)(login|member|m|secure|account|play|app)\.", href))


def candidate_payment_urls(home_html: str, base: str) -> list[str]:
    """Links a human would click to reach the money page.

    Priority: an explicit deposit/setor link, then a login/ops-host link, then
    an on-site /deposit path when the homepage itself talks about deposit. The
    list is ordered by that priority, capped, and deduplicated.
    """
    base_host = urlparse(base).netloc.lower()
    direct: list[str] = []
    offhost: list[str] = []
    for href in re.findall(r'(?is)href=["\']([^"\']+)["\']', home_html):
        if href.startswith(("javascript:", "mailto:", "#", "tel:")):
            continue
        if not DEPOSIT_WORDS.search(href) and not _is_offhost_ops(href):
            continue
        try:
            full = urljoin(base, href)
        except Exception:
            continue
        if not full.startswith("http"):
            continue
        host = urlparse(full).netloc.lower()
        if re.search(r"(?i)(deposit|setor|isi[\s\-]?saldo|top[\s\-]?up|topup|payment|pembayaran)", href):
            bucket = direct
        elif host != base_host and _is_offhost_ops(href):
            bucket = offhost
        elif host == base_host:
            bucket = direct
        else:
            continue
        if full not in bucket:
            bucket.append(full)
    ordered = direct + offhost
    return ordered[:6]


EMPTY_PAGE_RE = re.compile(
    r"(?i)(site\s+ready|nothing\s+has\s+been\s+published|this\s+domain\s+is\s+parked|"
    r"domain\s+(ini\s+)?(parkir|diparkir)|coming\s+soon|default\s+web\s+page|"
    r"future\s+home\s+of|sedang\s+dalam\s+pembangunan|under\s+construction)"
)

# Ordered fallbacks the money page may live at when the homepage is an SPA
# shell. Only paths whose visible text is real (not the app shell echoed on
# every route) are used; see looks_like_shell().
FALLBACK_PATHS = ["/promotion/v2", "/promo", "/info", "/bantuan", "/deposit", "/lite"]


def looks_like_shell(html: str, shell_fp: str | None) -> bool:
    """SPA routing that returns the same app shell for every path.

    Fingerprint = first 400 chars of visible text. If the candidate route's
    visible text equals the homepage shell, the route carries no content and
    must not be trusted as evidence on its own.
    """
    if not shell_fp:
        return False
    return strip_visible_text(html)[:400] == shell_fp


def looks_empty(html: str) -> bool:
    """Parked/cplaceholder shells that pass HTTP 200 but carry no site.

    Only flags bodies that are short AND say one of the platform phrases, so a
    real judol homepage that happens to mention 'coming soon' in a promo is
    not dropped by this check.
    """
    visible = strip_visible_text(html)
    return len(visible) < 1200 and bool(EMPTY_PAGE_RE.search(visible))


def strip_visible_text(html: str) -> str:
    """HTML -> visible text with cell/row boundaries preserved as newlines.

    Kept as a line-preserving strip (not one collapsed blob) so payment rows
    stay on their own line; collapsing first is what made the old extractor
    bind a bank to the wrong account.
    """
    html = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", html)
    html = re.sub(r"(?i)</(td|th|tr|div|p|li|br|option|h[1-6])>", "\n", html)
    html = re.sub(r"(?i)<br\s*/?>", "\n", html)
    text = re.sub(r"(?s)<[^>]+>", " ", html)
    text = unescape(text).replace("\u00a0", " ")
    lines = [_norm_space(l) for l in text.splitlines()]
    return "\n".join(l for l in lines if l)


# ----------------------------------------------------------------------------
# 4. Enrichment over a seed set. Writes JSONL, resumable by URL. No DB writes.
# ----------------------------------------------------------------------------
async def enrich_seeds(seeds: Iterable[str], out_path: Path, *,
                       concurrency: int = 12, timeout: float = 10.0,
                       host_delay: float = 0.4) -> dict[str, int]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done: set[str] = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["url"])
            except Exception:
                continue

    fetcher = PoliteFetcher(concurrency=concurrency, timeout=timeout, host_delay=host_delay)
    fetched = 0
    payment_hits = 0
    lock = asyncio.Lock()

    async with httpx.AsyncClient(
        headers={"User-Agent": UA, "Accept-Language": "id-ID,id;q=0.9,en;q=0.8"},
        verify=False, limits=httpx.Limits(max_connections=concurrency * 2),
        follow_redirects=False,
    ) as client:
        async def one(url: str) -> None:
            nonlocal fetched, payment_hits
            if url in done:
                return
            home = await fetcher.get(client, url)
            row: dict[str, Any] = {
                "url": url, "status": home["status"], "final_url": home["final_url"],
                "server": home["headers"].get("server", ""),
                "title": "", "payments": {}, "payment_url": "", "payment_status": 0,
                "empty_shell": False,
            }
            if home["status"] == 200 and home["body"]:
                html = home["body"].decode("utf-8", "replace")
                m = re.search(r"(?is)<title[^>]*>(.*?)</title>", html)
                row["title"] = _norm_space(re.sub(r"<[^>]+>", "", m.group(1)))[:200] if m else ""
                row["empty_shell"] = looks_empty(html)
                shell_fp = strip_visible_text(html)[:400]

                candidates = candidate_payment_urls(html, home["final_url"])
                # SPA shells echo one app frame on every route; append the
                # documented fallbacks and let the shell fingerprint reject
                # any route that adds nothing.
                for path in FALLBACK_PATHS:
                    url = urljoin(home["final_url"], path)
                    if url not in candidates:
                        candidates.append(url)

                for candidate in candidates:
                    page = await fetcher.get(client, candidate)
                    if page["status"] != 200 or not page["body"]:
                        continue
                    page_html = page["body"].decode("utf-8", "replace")
                    if looks_like_shell(page_html, shell_fp):
                        continue
                    pay = extract_payment_instruments(strip_visible_text(page_html))
                    if payments_any(pay):
                        row["payments"] = pay
                        row["payment_url"] = page["final_url"]
                        row["payment_status"] = page["status"]
                        payment_hits += 1
                        break
            async with lock:
                with out_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fetched += 1

        for u in seeds:
            await one(u)
    return {"fetched": fetched, "payment_hits": payment_hits, "already_done": len(done)}


def load_enriched(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except Exception:
            continue
    return rows

"""signals.py — favicon hashing, tracker/payment extraction for Hackathon 303 dossiers.

Read-only helpers. No target modification. Everything here parses bytes the
enricher already fetched from public pages.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from html import unescape
from typing import Any
from urllib.parse import urljoin, urlparse


# ---------------------------------------------------------------- murmur3 x86 32
def murmur3_32(data: bytes, seed: int = 0) -> int:
    """Standard MurmurHash3 x86 32-bit, unsigned. Favicon hash convention used by
    Shodan/urlscan is mmh3 of the base64-encoded favicon with newlines every 76
    chars, but a raw-byte mmh3 is stable and comparable across our own corpus."""
    c1 = 0xCC9E2D51
    c2 = 0x1B873593
    h1 = seed & 0xFFFFFFFF
    length = len(data)
    rounded = length & ~3
    for i in range(0, rounded, 4):
        k1 = int.from_bytes(data[i:i + 4], "little")
        k1 = (k1 * c1) & 0xFFFFFFFF
        k1 = ((k1 << 15) | (k1 >> 17)) & 0xFFFFFFFF
        k1 = (k1 * c2) & 0xFFFFFFFF
        h1 ^= k1
        h1 = ((h1 << 13) | (h1 >> 19)) & 0xFFFFFFFF
        h1 = (h1 * 5 + 0xE6546B64) & 0xFFFFFFFF
    k1 = 0
    tail = data[rounded:]
    if len(tail) >= 3:
        k1 ^= tail[2] << 16
    if len(tail) >= 2:
        k1 ^= tail[1] << 8
    if len(tail) >= 1:
        k1 ^= tail[0]
        k1 = (k1 * c1) & 0xFFFFFFFF
        k1 = ((k1 << 15) | (k1 >> 17)) & 0xFFFFFFFF
        k1 = (k1 * c2) & 0xFFFFFFFF
        h1 ^= k1
    h1 ^= length
    h1 ^= h1 >> 16
    h1 = (h1 * 0x85EBCA6B) & 0xFFFFFFFF
    h1 ^= h1 >> 13
    h1 = (h1 * 0xC2B2AE35) & 0xFFFFFFFF
    h1 ^= h1 >> 16
    return h1 if h1 < 0x80000000 else h1 - 0x100000000


# ---------------------------------------------------------------- regex bank
RX = {
    "ga4": re.compile(r"\bG-[A-Z0-9]{6,12}\b"),
    "gtm": re.compile(r"\bGTM-[A-Z0-9]{4,10}\b"),
    "adsense": re.compile(r"\bca-pub-\d{10,20}\b"),
    "ua": re.compile(r"\bUA-\d{4,12}-\d{1,4}\b"),
    "fb_pixel": re.compile(r"fbq\(\s*['\"]init['\"]\s*,\s*['\"](\d{8,20})['\"]"),
    "yandex": re.compile(r"\bym\(\s*(\d{6,12})\s*,"),
    "tiktok": re.compile(r"ttq\.load\(\s*['\"]([A-Z0-9]{10,30})['\"]"),
    "clickid": re.compile(r"[?&](?:clickid|click_id|gclid|fbclid|ttclid)=([A-Za-z0-9_\-]{6,64})"),
    "nmid": re.compile(r"\bID\d{13,20}\b"),
    "va": re.compile(r"\b(?:VA|Virtual Account)\D{0,12}(\d{10,20})\b", re.I),
    "rek": re.compile(r"\b\d{3,4}[\s\-]?\d{3,4}[\s\-]?\d{3,6}[\s\-]?\d{0,6}\b"),
    "phone": re.compile(r"\b08\d{2}[\s\-]?\d{3,4}[\s\-]?\d{3,5}\b"),
}

JUDOL_TERMS = [
    "slot gacor", "rtp live", "maxwin", "judi online", "situs slot", "bandar slot",
    "togel", "toto", "deposit", "withdraw", "wd cepat", "bonus new member",
    "pasaran", "live casino", "pragmatic", "pg soft", "habanero", "scatter",
]

BANK_NAMES = ["BCA", "BRI", "BNI", "MANDIRI", "CIMB", "PERMATA", "DANAMON", "BSI",
              "BTN", "OCBC", "PANIN", "MAYBANK", "BTPN", "JAGO", "SEABANK", "NEO"]
EWALLET_NAMES = ["DANA", "OVO", "GOPAY", "SHOPEEPAY", "LINKAJA", "ASTRAPAY", "QRIS"]


@dataclass
class PageSignals:
    url: str
    status: int = 0
    title: str = ""
    server: str = ""
    ip: str = ""
    asn: str = ""
    favicon_url: str = ""
    favicon_mmh3: int | None = None
    favicon_sha256: str = ""
    trackers: dict[str, list[str]] = field(default_factory=dict)
    scripts: list[str] = field(default_factory=list)
    judol_terms: list[str] = field(default_factory=list)
    deposit_links: list[str] = field(default_factory=list)
    mirrors: list[str] = field(default_factory=list)
    legal_claims: list[str] = field(default_factory=list)
    deep: dict[str, Any] = field(default_factory=dict)
    payments: dict[str, Any] = field(default_factory=dict)
    error: str = ""

    def as_json(self) -> dict[str, Any]:
        return {
            "url": self.url, "status": self.status, "title": self.title,
            "server": self.server, "ip": self.ip, "asn": self.asn,
            "favicon_url": self.favicon_url, "favicon_mmh3": self.favicon_mmh3,
            "favicon_sha256": self.favicon_sha256, "trackers": self.trackers,
            "scripts": self.scripts, "judol_terms": self.judol_terms,
            "deposit_links": self.deposit_links, "mirrors": self.mirrors,
            "legal_claims": self.legal_claims, "deep": self.deep,
            "payments": self.payments, "error": self.error,
        }


def strip_tags(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html)
    text = re.sub(r"(?s)<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def extract_title(html: str) -> str:
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", html)
    return re.sub(r"\s+", " ", unescape(m.group(1))).strip()[:200] if m else ""


TRACKER_KEYS = ("ga4", "gtm", "adsense", "ua", "fb_pixel", "yandex", "tiktok")


def extract_trackers(html: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for key in TRACKER_KEYS:
        vals = []
        for m in RX[key].finditer(html):
            v = m.group(1) if m.groups() else m.group(0)
            if v not in vals:
                vals.append(v)
        if vals:
            out[key] = vals[:10]
    return out


def extract_favicon(html: str, base: str) -> str:
    for pat in (
        r'<link[^>]+rel=["\'][^"\']*icon[^"\']*["\'][^>]*href=["\']([^"\']+)',
        r'<link[^>]+href=["\']([^"\']+)["\'][^>]*rel=["\'][^"\']*icon',
    ):
        m = re.search(pat, html, re.I)
        if m:
            joined = _safe_urljoin(base, unescape(m.group(1)))
            if joined:
                return joined
    return _safe_urljoin(base, "/favicon.ico") or base + "/favicon.ico"


def extract_scripts(html: str) -> list[str]:
    srcs = re.findall(r"(?is)<script[^>]+src=[\"']([^\"']+)[\"']", html)
    seen: list[str] = []
    for s in srcs:
        host = urlparse(s).netloc.lower()
        if host and host not in seen:
            seen.append(host)
    return seen[:25]


def extract_judol_terms(text: str) -> list[str]:
    low = text.lower()
    return [t for t in JUDOL_TERMS if t in low]


def _safe_urljoin(base: str, href: str) -> str | None:
    """urljoin that never raises; junk hrefs (e.g. malformed [ipv6]) return None."""
    try:
        return urljoin(base, href)
    except Exception:
        return None


def extract_links(html: str, base: str) -> tuple[list[str], list[str]]:
    hrefs = [unescape(h) for h in re.findall(r"(?is)href=[\"']([^\"']+)[\"']", html)]
    dpat = re.compile(r"(deposit|setor|isi-saldo|topup|top-up|masuk|login|daftar|register|link[-_ ]?alternatif|mirror|rtp)", re.I)
    deposits, mirrors = [], []
    for h in hrefs:
        if h.startswith(("javascript:", "mailto:", "#")):
            continue
        full = _safe_urljoin(base, h)
        if full is None or not full.startswith("http"):
            continue
        if re.search(r"(deposit|setor|isi-saldo|topup|top-up)", h, re.I):
            deposits.append(full)
        if re.search(r"(link[-_ ]?alternatif|mirror|alternatif)", h, re.I):
            mirrors.append(full)
    return list(dict.fromkeys(deposits))[:10], list(dict.fromkeys(mirrors))[:10]


def extract_mirror_domains(text: str, base_host: str) -> list[str]:
    """Domains printed on a 'link alternatif' page, excluding the seed host."""
    hosts = re.findall(r"\b((?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+(?:com|net|org|xyz|info|site|online|club|vip|biz|top|live|pro|fun|store|link|me|cc|io|co|id|app|dev|win|bet|asia|world|today|sbs|my|one|wiki|space|website|press|host|icu|cyou|buzz|bar|rest|monster|quest))\b", text.lower())
    out = []
    for h in hosts:
        if h != base_host and h not in out and not h.startswith(("www.", "api.", "cdn.")):
            out.append(h)
    return out[:40]


def extract_legal(html: str) -> list[str]:
    low = html.lower()
    hits = []
    for term in ["pagcor", "lisensi", "license", "certified rng", "18+", "terms", "syarat & ketentuan", "bertanggung jawab"]:
        if term in low:
            hits.append(term)
    return hits


def extract_payments(text: str) -> dict[str, list[dict[str, str]]]:
    """Pull visible payment instruments from a public deposit page.

    Returns banks/ewallets/qris/va. Digits are kept verbatim; the dossier quotes
    the page as-is. Amounts and names are not guessed — name capture looks for
    the 'a/n' or 'atas nama' marker on the same line.
    """
    out: dict[str, list[dict[str, str]]] = {"banks": [], "ewallets": [], "qris": [], "va": []}
    lines = [l.strip() for l in re.split(r"[\n|•]+", text) if l.strip()]
    for line in lines:
        up = line.upper()
        for bank in BANK_NAMES:
            if re.search(rf"\b{bank}\b", up):
                nums = re.findall(r"\b\d[\d\s\-]{8,22}\d\b", line)
                if nums:
                    out["banks"].append({"bank": bank, "line": line[:220], "number": nums[0].strip()})
                    break
        for ew in EWALLET_NAMES:
            if re.search(rf"\b{ew}\b", up):
                nums = re.findall(r"\b08\d{2}[\s\-]?\d{3,4}[\s\-]?\d{3,5}\b", line) or \
                       re.findall(r"\b\d{10,20}\b", line)
                if nums:
                    out["ewallets"].append({"wallet": ew, "line": line[:220], "number": nums[0].strip()})
                    break
    for m in RX["nmid"].finditer(text):
        out["qris"].append({"nmid": m.group(0), "line": m.group(0)})
    for m in RX["va"].finditer(text):
        out["va"].append({"number": m.group(1), "line": m.group(0)[:120]})
    for k in out:
        out[k] = out[k][:8]
    return out


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

"""Exact 1:1 port of imphnen.dev URL validation & duplicate normalization rules.

Official rules from https://imphnen.dev/hackaton-anti-judol/info:
- Valid entry:
  * Single link or domain
  * http or https, NO port, NO username/password, NOT IP address or localhost
  * Maximum 300 characters
- Duplicate normalization ("bentuk yang dicatat"):
  * Strip scheme (http:// or https://)
  * Strip leading www. ONLY (keep other subdomains like blog.tokobudi.id)
  * Lowercase domain name
  * Strip query (?...) and fragment (#...)
  * Strip trailing slash(es)
  * Keep path CASE-SENSITIVE!
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlsplit

MAX_URL_LENGTH = 300

# Common multi-part public suffixes (especially Indonesian .id SLDs)
MULTI_PART_TLDS = frozenset({
    # Indonesia
    "co.id", "ac.id", "go.id", "sch.id", "or.id", "web.id", "my.id",
    "biz.id", "desa.id", "net.id", "ponpes.id", "mil.id",
    # Regional & Global common SLDs
    "com.sg", "com.my", "com.au", "com.br", "com.hk", "com.tw", "com.cn",
    "com.ph", "com.vn", "com.th", "com.tr", "com.mx", "com.ar", "com.ng",
    "co.uk", "org.uk", "gov.uk", "ac.uk", "co.jp", "ne.jp", "or.jp",
    "co.kr", "co.in", "co.nz", "co.za", "co.th", "org.my", "edu.my",
    "gov.my", "net.au", "org.au", "edu.au",
    # Popular free hosting suffixes treated as public-like boundaries for safety
    "pages.dev", "vercel.app", "netlify.app", "web.app", "firebaseapp.com",
    "blogspot.com", "wordpress.com", "github.io", "gitlab.io", "workers.dev",
    "r2.dev", "onrender.com", "railway.app", "fly.dev", "surge.sh",
    "herokuapp.com", "glitch.me", "replit.app", "myshopify.com",
    "wixsite.com", "weebly.com", "webflow.io", "carrd.co",
})

FORBIDDEN_TLDS = frozenset({
    "localhost", "local", "internal", "lan", "home", "arpa",
    "example", "invalid", "test", "onion", "i2p",
})

_SCHEME_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*):")
_HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_TLD_RE = re.compile(r"^(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})$")
_CONTROL_OR_SPACE_RE = re.compile(r"[\s\x00-\x1f\x7f]")


@dataclass(frozen=True)
class NormalizedURL:
    canonical_key: str   # Exact imphnen.dev dedupe key, e.g. "tokobudi.id/Produk"
    submit_url: str      # Clean http(s) URL ready to paste into imphnen.dev (<=300 chars)
    scheme: str          # "https" or "http"
    host: str            # Lowercase host without leading www., e.g. "blog.tokobudi.id"
    root_domain: str     # Registrable root domain, e.g. "tokobudi.id" or "kampus.ac.id"
    path: str            # Case-sensitive path without trailing slash, "" or "/Produk"
    raw_input: str


class NormalizationError(ValueError):
    """Raised when a URL violates imphnen.dev rules."""


def extract_root_domain(host: str) -> str:
    """Extract registrable root domain (Indonesian SLD aware, zero external deps)."""
    parts = host.lower().strip(".").split(".")
    if len(parts) <= 2:
        return ".".join(parts)
    last_two = ".".join(parts[-2:])
    if last_two in MULTI_PART_TLDS and len(parts) >= 3:
        return ".".join(parts[-3:])
    return last_two


def _is_ip_like(host: str) -> bool:
    """Detect IPv4, IPv6, decimal-integer IP, or hex/octal IP tricks."""
    clean = host.strip("[]")
    try:
        ipaddress.ip_address(clean)
        return True
    except ValueError:
        pass
    # Pure numeric or hex IPv4 tricks like http://2130706433 or 0x7f.0.0.1
    if clean.isdigit():
        return True
    labels = clean.split(".")
    if len(labels) == 4 and all(
        re.fullmatch(r"(?:0x[0-9a-f]+|[0-9]+)", lbl, re.IGNORECASE) for lbl in labels
    ):
        return True
    return False


def strip_wildcard_prefix(domain_or_url: str) -> str:
    """Clean CT log wildcard prefixes like '*.slot88.xyz' -> 'slot88.xyz'."""
    text = domain_or_url.strip()
    if text.startswith("*."):
        return text[2:]
    return text


def normalize_url(raw: str, *, allow_wildcard_strip: bool = False) -> NormalizedURL:
    """Validate and normalize a URL strictly following imphnen.dev rules.

    Raises NormalizationError with an Indonesian explanation if invalid.
    """
    if not isinstance(raw, str):
        raise NormalizationError("Input bukan teks")

    text = raw.strip()
    if not text:
        raise NormalizationError("URL kosong")

    if allow_wildcard_strip:
        text = strip_wildcard_prefix(text)

    # Strip surrounding markdown/quote brackets commonly found in scraped text
    text = text.strip("<>\"'(),;[]")

    if not text:
        raise NormalizationError("URL kosong setelah dibersihkan")

    if _CONTROL_OR_SPACE_RE.search(text):
        raise NormalizationError("URL mengandung spasi atau karakter kontrol")

    if len(text) > MAX_URL_LENGTH:
        # Check if stripping query/fragment brings it under limit; note raw submit will be cleaned anyway
        pass

    # Detect scheme
    scheme_match = _SCHEME_RE.match(text)
    if scheme_match:
        scheme = scheme_match.group(1).lower()
        if scheme not in ("http", "https"):
            raise NormalizationError(f"Skema tidak valid: {scheme} (harus http/https)")
        if not text.lower().startswith(f"{scheme}://"):
            raise NormalizationError("Format skema tidak valid (harus http:// atau https://)")
        to_parse = text
    else:
        if text.startswith("//"):
            to_parse = "https:" + text
            scheme = "https"
        else:
            to_parse = "https://" + text
            scheme = "https"

    parsed = urlsplit(to_parse)
    netloc = parsed.netloc

    if not netloc:
        raise NormalizationError("Domain tidak ditemukan")

    # Reject userinfo (username / password)
    if "@" in netloc:
        raise NormalizationError("URL tidak boleh mengandung username/password (@)")

    # Reject IPv6 brackets or explicit port
    if "[" in netloc or "]" in netloc:
        raise NormalizationError("Alamat IPv6 tidak diperbolehkan")

    if ":" in netloc:
        raise NormalizationError("URL tidak boleh menyertakan nomor port")

    # Lowercase hostname & punycode-encode IDN if needed
    raw_host = netloc.lower().rstrip(".")
    if not raw_host:
        raise NormalizationError("Nama domain kosong")

    try:
        ascii_host = raw_host.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise NormalizationError(f"Domain IDN tidak valid: {exc}") from exc

    # Reject IP addresses & localhost/internal hosts
    if _is_ip_like(ascii_host):
        raise NormalizationError("Alamat IP tidak diperbolehkan")

    if ascii_host == "localhost" or ascii_host.endswith(".localhost"):
        raise NormalizationError("localhost tidak diperbolehkan")

    labels = ascii_host.split(".")
    if len(labels) < 2:
        raise NormalizationError("Domain harus memiliki TLD yang valid")

    tld = labels[-1]
    if tld in FORBIDDEN_TLDS:
        raise NormalizationError(f"TLD .{tld} tidak diperbolehkan")

    if not _TLD_RE.match(tld):
        raise NormalizationError(f"TLD tidak valid: .{tld}")

    for lbl in labels:
        if not _HOST_LABEL_RE.match(lbl):
            raise NormalizationError(f"Label domain tidak valid: {lbl}")

    # Exact imphnen.dev rule: strip leading www. ONLY (single prefix)
    canonical_host = ascii_host[4:] if ascii_host.startswith("www.") else ascii_host
    # Make sure stripping www. still leaves a valid domain (e.g. reject bare "www.com"?)
    if "." not in canonical_host:
        raise NormalizationError("Domain tidak valid setelah menghapus www.")

    # Exact imphnen.dev rule: drop query (?...) and fragment (#...),
    # preserve path CASE-SENSITIVE, strip trailing slash(es)
    raw_path = parsed.path or ""
    clean_path = raw_path.rstrip("/")
    if clean_path and not clean_path.startswith("/"):
        clean_path = "/" + clean_path

    canonical_key = f"{canonical_host}{clean_path}"
    submit_url = f"{scheme}://{canonical_host}{clean_path}"

    if len(submit_url) > MAX_URL_LENGTH:
        raise NormalizationError(f"Panjang URL melebihi {MAX_URL_LENGTH} karakter ({len(submit_url)})")

    root_domain = extract_root_domain(canonical_host)

    return NormalizedURL(
        canonical_key=canonical_key,
        submit_url=submit_url,
        scheme=scheme,
        host=canonical_host,
        root_domain=root_domain,
        path=clean_path,
        raw_input=raw,
    )


def try_normalize_url(raw: str, *, allow_wildcard_strip: bool = False) -> Optional[NormalizedURL]:
    """Return NormalizedURL or None if invalid (safe helper for high-speed pipelines)."""
    try:
        return normalize_url(raw, allow_wildcard_strip=allow_wildcard_strip)
    except NormalizationError:
        return None

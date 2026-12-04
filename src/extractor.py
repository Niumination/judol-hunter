"""URL extraction from raw text/HTML/CSV + Recursive Link Alternatif & AMP Harvester."""

from __future__ import annotations

import re
from typing import Iterable, List, Set, Tuple
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from src.normalizer import NormalizedURL, try_normalize_url
from src.rules_id import is_aggregator_url, is_safe_domain

# Matches full http(s) URLs OR bare domain-like tokens in pasted text/CSVs
_FULL_URL_RE = re.compile(r"https?://[^\s<>\"'\]\)\},;]+", re.IGNORECASE)
_BARE_DOMAIN_RE = re.compile(
    r"(?<![/@\w.-])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"(?:com|net|org|id|co\.id|my\.id|biz\.id|web\.id|ac\.id|go\.id|sch\.id|desa\.id|"
    r"xyz|top|site|online|icu|vip|cfd|sbs|shop|pro|cyou|cc|bet|win|fun|club|live|"
    r"store|click|buzz|info|me|io|dev|app|pages\.dev|vercel\.app|netlify\.app|"
    r"blogspot\.com|link|bio|page|tv|gg|co|us|uk|sg|my|pw|ws|uno|lat|lol|space|tech)"
    r"(?:/[^\s<>\"'\]\)\},;]*)?",
    re.IGNORECASE,
)

# Anchor text or URL keywords indicating Link Alternatif / Mirror / Login / Daftar
_PIVOT_HINT_RE = re.compile(
    r"(?:login|daftar|register|masuk|alternatif|link\s*alt|mirror|cadangan|rtp|"
    r"slot|togel|main|play|claim|klaim|bonus|promo|resmi|official|vip|gacor|maxwin|amp|go|visit|buka)",
    re.IGNORECASE,
)

# Meta refresh & simple JS window.location redirects
_META_REFRESH_RE = re.compile(r"url\s*=\s*['\"]?([^'\";\s>]+)", re.IGNORECASE)
_JS_REDIRECT_RE = re.compile(
    r"(?:window\.location(?:\.href)?|location\.replace|location\.assign)\s*(?:=|\()\s*['\"](https?://[^'\"\\]+)['\"]",
    re.IGNORECASE,
)


def extract_urls_from_text(raw_text: str) -> List[NormalizedURL]:
    """Extract and normalize all valid http(s) URLs and bare domains from arbitrary pasted text."""
    seen: Set[str] = set()
    results: List[NormalizedURL] = []

    def _add(candidate: str) -> None:
        cleaned = candidate.rstrip(".,;:!?)'\"]}>")
        norm = try_normalize_url(cleaned, allow_wildcard_strip=True)
        if not norm:
            return
        if norm.canonical_key in seen:
            return
        seen.add(norm.canonical_key)
        results.append(norm)

    for match in _FULL_URL_RE.findall(raw_text):
        _add(match)

    # Also support line-by-line bare domains / CSV cells
    for line in raw_text.splitlines():
        token = line.strip()
        if not token or token.startswith("#"):
            continue
        # If the whole line looks like a single URL/domain
        if " " not in token and "\t" not in token and "," not in token:
            _add(token)
        else:
            for match in _BARE_DOMAIN_RE.findall(line):
                _add(match)

    return results


def extract_page_metadata_and_pivots(
    html: str,
    base_url: str,
    *,
    parent_root_domain: str,
    is_aggregator_page: bool = False,
) -> Tuple[str, str, str, List[Tuple[NormalizedURL, str]]]:
    """Parse HTML safely into (title, meta_desc, clean_body_text, pivot_urls_with_source).

    Pivot sources returned:
      - 'amp_pivot'       : <link rel="amphtml"> or <link rel="canonical"> on another domain
      - 'js_redirect'     : <meta refresh> or window.location redirect
      - 'bio_pivot'       : outbound links from heylink/linktr.ee/lynk.id bio pages
      - 'link_alternatif' : outbound Login/Daftar/Alternatif/RTP links to external domains
    """
    soup = BeautifulSoup(html or "", "lxml")

    title = ""
    if soup.title and soup.title.string:
        title = re.sub(r"\s+", " ", soup.title.string).strip()[:300]

    meta_desc = ""
    for meta_name in ("description", "og:description", "keywords"):
        tag = soup.find("meta", attrs={"name": re.compile(f"^{meta_name}$", re.I)}) or soup.find(
            "meta", attrs={"property": re.compile(f"^{meta_name}$", re.I)}
        )
        if tag and tag.get("content"):
            piece = re.sub(r"\s+", " ", str(tag["content"])).strip()
            if piece:
                meta_desc = f"{meta_desc} {piece}".strip()
    meta_desc = meta_desc[:400]

    pivots: List[Tuple[NormalizedURL, str]] = []
    seen_pivot_keys: Set[str] = set()

    def _add_pivot(raw_href: str, pivot_source: str) -> None:
        if not raw_href:
            return
        href = raw_href.strip()
        if href.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
            return
        full = urljoin(base_url, href)
        norm = try_normalize_url(full)
        if not norm:
            return
        # Skip safe/protected domains (google, facebook, whatsapp, etc.)
        if is_safe_domain(norm):
            return
        # Avoid self-links on exact same host unless it's a different subdomain
        if norm.host == parent_root_domain or (
            norm.root_domain == parent_root_domain and not is_aggregator_page and norm.host == try_normalize_url(base_url).host if try_normalize_url(base_url) else False
        ):
            return
        # Skip static asset URLs (.png, .jpg, .css, .js, .svg, .ico, .woff, .pdf)
        if re.search(r"\.(?:png|jpe?g|gif|webp|svg|ico|css|js|woff2?|ttf|eot|mp4|webm|pdf|zip|xml)$", norm.path, re.I):
            return
        # For root-level gambling mirror domains, normalize clean root if path is just tracking/login noise
        # Wait: keep path if it's an aggregator link (e.g. heylink.me/bandar) or institutional subpath
        if norm.canonical_key in seen_pivot_keys:
            return
        seen_pivot_keys.add(norm.canonical_key)
        pivots.append((norm, pivot_source))

    # 1. AMP & Canonical external links (HUGE source of hidden mirror domains!)
    for link_tag in soup.find_all("link", href=True):
        rels = [r.lower() for r in (link_tag.get("rel") or [])]
        if "amphtml" in rels or "canonical" in rels or "alternate" in rels:
            _add_pivot(str(link_tag["href"]), "amp_pivot")

    # 2. Meta refresh redirects
    for meta_tag in soup.find_all("meta", attrs={"http-equiv": re.compile("^refresh$", re.I)}):
        content = str(meta_tag.get("content") or "")
        m = _META_REFRESH_RE.search(content)
        if m:
            _add_pivot(m.group(1), "js_redirect")

    # 3. Simple JS window.location redirects (inspect before stripping script tags)
    for script_tag in soup.find_all("script"):
        script_text = script_tag.string or ""
        if script_text and len(script_text) < 20000:
            for m in _JS_REDIRECT_RE.findall(script_text):
                _add_pivot(m, "js_redirect")

    # 4. Anchor links: on bio-aggregator pages harvest ALL non-safe external links;
    #    on regular illegal pages harvest links with Login/Daftar/Alternatif/RTP hints or external roots
    for a_tag in soup.find_all("a", href=True):
        href = str(a_tag["href"]).strip()
        anchor_text = a_tag.get_text(" ", strip=True)[:120]
        if is_aggregator_page:
            _add_pivot(href, "bio_pivot")
        elif _PIVOT_HINT_RE.search(anchor_text) or _PIVOT_HINT_RE.search(href):
            _add_pivot(href, "link_alternatif")

    # Strip non-visible tags to extract clean body text
    for tag in soup(["script", "style", "noscript", "svg", "iframe", "template"]):
        tag.decompose()

    body_text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()[:3000]

    # Limit pivots per page to prevent noise explosion
    return title, meta_desc, body_text, pivots[:25]


def extract_brand_stem(root_domain: str) -> str:
    """Extract brand stem for crt.sh mirror pivoting (e.g., 'slotgacor88.xyz' -> 'slotgacor88')."""
    stem = root_domain.split(".")[0].lower().strip("-")
    # Strip trailing generic suffixes like 'vip', 'pro', 'id', 'login', 'alt' only if stem remains long enough
    if len(stem) >= 6:
        return stem
    return ""

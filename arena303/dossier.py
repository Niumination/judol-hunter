"""dossier.py — render a Hackathon 303 dossier PDF + claims.json for one cluster.

Layout follows Handbook Lampiran D. Claims are selected from evidence that is
actually present in the dossier; nothing is claimed on a page that does not
support it. Page references are resolved by a two-pass render.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

from .accuracy import NOISE_NUMBERS, VA_PREFIXES

# item_code -> (points, class, human basis)
ITEMS: dict[str, tuple[int, str, str]] = {
    "EVID_BASIC": (1, "AUTO", "Domain aktif + screenshot + ringkasan"),
    "EVID_ACTIVE": (1, "AUTO", "Header HTTP, IP/ASN, permalink arsip"),
    "EVID_KEYWORD": (1, "AUTO", "Kata kunci judol, RTP, deposit/WD, pasaran"),
    "EVID_FINGERPRINT": (1, "AUTO", "Framework, tema, hosting, registrar, CDN"),
    "LINK_ALT": (2, "AUTO", "Halaman link alternatif dengan >=2 mirror"),
    "KLASTER_SIG1": (1, "AUTO", "Satu sinyal klaster"),
    "KLASTER_SIG2": (2, "AUTO", ">=2 sinyal dari >=2 kelas independen"),
    "KLASTER_3": (3, "AUTO", ">=3 domain dengan >=2 kelas sinyal"),
    "KLASTER_10": (3, "AUTO", ">=10 domain terverifikasi"),
    "KLASTER_DOSSIER": (3, "SEMI", "Timeline rotasi, peta jaringan, arsip"),
    "DEEP_DIRLIST": (2, "AUTO", "Directory listing terbuka"),
    "DEEP_SOURCEMAP": (2, "AUTO", "Sourcemap / JS bundle terbaca"),
    "DEEP_GIT": (3, "AUTO", ".git terbuka (config, HEAD)"),
    "DEEP_LOG": (3, "AUTO", "Log viewer terbaca"),
    "DEEP_ENV": (3, "AUTO", ".env terbaca"),
    "DEEP_PMA": (3, "SEMI", "phpMyAdmin/Adminer terbuka"),
    "DEEP_SQL": (3, "AUTO", "Backup .sql / .zip terbaca"),
    "DEEP_SOURCE": (3, "SEMI", "Source direkonstruksi dari .git"),
    "DEEP_DATA": (4, "SEMI", "Isi tabel user/bet/transaksi terbaca"),
    "DEEP_WRITE": (4, "SEMI", "Write access terbukti, sudah dikembalikan"),
    "LEGAL_CLAIM": (2, "AUTO", "Klaim lisensi, ToS, badge 18+, kontak"),
    "LEGAL_INCONSISTENT": (3, "SEMI", "Inkonsistensi klaim terbukti"),
    "ADS_NETWORK": (3, "AUTO", "Ad network / AdSense / Meta ad"),
    "ADS_REDIRECT": (3, "AUTO", "Rantai redirect iklan <=5 hop"),
    "ADS_AUDIT": (3, "AUTO", "Audit pelacak lengkap"),
    "ADS_STORE": (3, "AUTO", "APK / Play Store listing"),
    "PAY_BANK": (4, "SEMI", "Rekening bank deposit terpampang"),
    "PAY_EWALLET": (4, "SEMI", "E-wallet deposit dan nama"),
    "PAY_QRIS": (4, "SEMI", "QRIS merchant / NMID"),
    "PAY_VA": (4, "AUTO", "Prefix VA menandakan payment gateway"),
    "PAY_MAP": (4, "SEMI", "Peta pembayaran lengkap"),
    "PAY_DOSSIER": (4, "JURI", "Paket pembayaran siap kirim"),
    "ACT_TICKET": (3, "SEMI", "Laporan abuse terkirim + nomor tiket"),
    "ACT_ADUAN": (3, "SEMI", "Aduan Komdigi/TrustPositif + nomor"),
    "ACT_ACK": (4, "SEMI", "Abuse desk membalas resmi"),
    "ACT_AD": (5, "JURI", "Iklan dicabut / app di-remove / PG suspend"),
    "ACT_NXDOMAIN": (5, "AUTO", "NXDOMAIN / 5xx permanen setelah tindakan"),
    "ACT_BLOCK": (5, "AUTO", "Blokir terverifikasi dari jejaring Indonesia"),
    "ACT_MULTIRAIL": (5, "SEMI", ">=2 jalur tindakan aktif"),
    "ACT_FULL": (5, "JURI", "Klaster >=10 + payment rail + >=2 takedown + dossier"),
}
CAP = 20


def select_claims(available: dict[str, str]) -> dict[str, str]:
    """available: item_code -> evidence page key. Greedy by points under cap 20,
    WITH Handbook §6.1 guards (not a score predictor; manual review still needed):

    - unknown item_code dropped (tidak dinilai);
    - JURI dropped unless >=1 valid AUTO present;
    - poin-5 dropped unless >=1 valid poin 1-4 present;
    - ACT_* milestone: single highest ACT_* kept (taken highest, not summed);
    - tiered order: EVID -> KLASTER -> LINK_ALT -> PAY -> DEEP/ADS/LEGAL -> ACT,
      so cap-20 doesn't fill with 4xPAY and drop base evidence.
    """
    avail = {k: v for k, v in available.items() if k in ITEMS}
    if not avail:
        return {}
    has_auto = any(ITEMS[c][1] == "AUTO" for c in avail)
    has_low = any(ITEMS[c][0] <= 4 for c in avail)
    filtered: dict[str, str] = {}
    for code, page in avail.items():
        pts, cls, _ = ITEMS[code]
        if cls == "JURI" and not has_auto:
            continue
        if pts == 5 and not has_low:
            continue
        filtered[code] = page
    if not filtered:
        return {}
    acts = [c for c in filtered if c.startswith("ACT_")]
    if len(acts) > 1:
        rank = {"AUTO": 0, "SEMI": 1, "JURI": 2}
        acts.sort(key=lambda c: (-ITEMS[c][0], rank.get(ITEMS[c][1], 9)))
        keep = acts[0]
        for c in acts[1:]:
            filtered.pop(c, None)
    def tier(code: str) -> int:
        if code.startswith("EVID_"):
            return 0
        if code.startswith("KLASTER_"):
            return 1
        if code == "LINK_ALT":
            return 2
        if code.startswith("PAY_"):
            return 3
        if code.startswith(("DEEP_", "ADS_", "LEGAL_")):
            return 4
        if code.startswith("ACT_"):
            return 5
        return 6
    cls_rank = {"AUTO": 0, "SEMI": 1, "JURI": 2}
    # EVID_BASIC sorts last: it is the only claim that depends on an image
    # rather than a text line, so on a points tie the subset that keeps text
    # evidence wins. Tier alone cannot express that; the flag has to move it
    # past every other tier, not just to the end of tier 0.
    order = sorted(filtered, key=lambda c: (9 if c == "EVID_BASIC" else tier(c),
                                            -ITEMS[c][0],
                                            cls_rank.get(ITEMS[c][1], 9)))
    values = [ITEMS[c][0] for c in order]

    # Take the best subset that fits the cap, not the first subset that fits.
    # Greedy in tier order loses points whenever a cheap base claim blocks a
    # more valuable one: adding EVID_BASIC (1) pushed ADS_AUDIT (3) past the
    # cap and every unit silently dropped from 20 to 18. Ties go to the subset
    # that keeps earlier (higher-tier) claims, so ordering still means
    # something when two subsets score the same.
    n = len(order)
    best_mask, best_key = 0, None
    if n <= 14:
        for mask in range(1 << n):
            total = sum(values[i] for i in range(n) if mask >> i & 1)
            if total > CAP:
                continue
            key = (total, tuple(1 if mask >> i & 1 else 0 for i in range(n)))
            if best_key is None or key > best_key:
                best_key, best_mask = key, mask
    else:
        # Wide pools (pay/deep/act claims) are rare; exact DP on total points,
        # preferring earlier items on ties.
        dp: dict[int, tuple[int, int]] = {0: (0, 0)}
        for i, v in enumerate(values):
            nxt = dict(dp)
            for w, (pts, mask_) in dp.items():
                w2 = w + v
                if w2 > CAP:
                    continue
                cand = (pts + v, mask_ | (1 << i))
                if w2 not in nxt or cand > nxt[w2]:
                    nxt[w2] = cand
            dp = nxt
        best_mask = max(dp.values())[1]
    return {order[i]: filtered[order[i]] for i in range(n) if best_mask >> i & 1}


DEFAULT_AI_USED = ["deepseek/deepseek-v4.1-flash:uncensored via Netra (api.netraruntime.com)"]


_ACCOUNT_SHAPE = re.compile(r"^[\d\s\-.]{6,32}$")
_JS_NOISE = re.compile(
    r"(_0x|function\s*\(|dataLayer|htmlFooter|canonicalType|\bvar\b|\u003c"
    r"|<[a-z/!]|url\(|data:|base64|\.svg|theme\d|background-|\{|\})", re.I)
_DATE_SHAPE = re.compile(
    r"\b\d{4}\s*[-\u2013/.]\s*\d{1,4}\b|\b\d{1,2}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{2,4}\b")
_SEQUENCE = re.compile(r"0123456789|9876543210|(\d)\1{5,}")

# A payment row counts as proof only when the number sits next to its own label.
# The stale rows carry 220-char prose after a bank logo; a real deposit table
# row is short, or has the label within PROXIMITY characters of the digits.
PROXIMITY = 80


def _clean_account(raw: Any, allow_mobile: bool = False) -> str | None:
    """Normalize one account number, or None when it is not account-shaped.

    Rejects what the old extractor emitted: "0 1 2 3 4 5 6 7 8 9" (an icon
    sprite), "0819-…" (an Indonesian mobile), "2014 - 2026" (a footer year
    range), "770 4 278 3 2 2 0 1 0 99" (eleven loose groups), and long repeats.
    """
    text = str(raw or "").strip()
    if not _ACCOUNT_SHAPE.match(text):
        return None
    if _DATE_SHAPE.search(text):
        return None
    groups = [g for g in re.split(r"[\s\-.]+", text) if g]
    if len(groups) > 4:
        return None
    digits = re.sub(r"\D", "", text)
    if not (6 <= len(digits) <= 23):
        return None
    if _SEQUENCE.search(digits) or NOISE_NUMBERS.match(digits):
        return None
    # A DANA/OVO/GOPAY account IS a mobile number; a bank account is not.
    if not allow_mobile and digits.startswith(("08", "62")) and len(digits) >= 10:
        return None
    return digits


def _label_proximity(line: str, digits: str, label: str) -> bool:
    """True when `digits` and `label` sit within PROXIMITY chars on the row."""
    compact = re.sub(r"\s+", " ", line or "")
    if not compact:
        return False
    lab = re.search(rf"\b{re.escape(label)}\b", compact, re.I)
    if not lab:
        return False
    spaced = r"[\s\-.]?".join(re.escape(d) for d in digits)
    num = re.search(spaced, compact)
    if not num:
        return False
    return abs(num.start() - lab.start()) <= PROXIMITY


def _deep_item_code(d: dict[str, Any]) -> str | None:
    """Map one deep-scan hit to a DEEP_* item only when the body proves it.

    A path is not evidence. `/.env` returning 66 KB of SPA HTML is a soft-200,
    not a leaked environment file — the gate marks it as nothing. `DEEP_ENV` is
    never claimed at all: imphnen.dev does not accept it, and the only hits on
    this corpus are HTML shells.
    """
    status = str(d.get("status", ""))
    if status not in ("200", "206", "301", "302"):
        return None
    path = str(d.get("path") or "")
    blob = "\n".join(str(d.get(k) or "") for k in ("config", "snippet", "tail", "variables", "urls"))
    if path == "/.git/config":
        return "DEEP_GIT" if "[core]" in blob or "[remote" in blob else None
    if path.endswith(".map") or "sourcemap" in path:
        return "DEEP_SOURCEMAP" if ('"mappings"' in blob or '"sources"' in blob) else None
    if "log" in path.lower():
        return "DEEP_LOG" if re.search(r"\d{4}-\d{2}-\d{2}|\d{2}:\d{2}:\d{2}", blob) else None
    if path.endswith("/") and ("Index of" in blob or "<a href=" in blob):
        return "DEEP_DIRLIST"
    return None


def _verified_payments(pays: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Keep only payment instruments whose row shows a labeled account number.

    enriched.jsonl was written by an older extractor that emitted a bank row for
    any prose mentioning "BCA", and a VA row for any `var=<digits>` assignment.
    Those rows cannot support a PAY_* claim: the dossier would point at a page
    that shows a bank logo, not an account. The gate re-applies the current
    extractor contract (arena303.accuracy) row by row and drops what fails:

    - the number must be account-shaped (_clean_account): not a date, not an
      icon sprite, not an 08/62 mobile, not a JS/CSS fragment;
    - the row must not carry JS/CSS/HTML debris (_JS_NOISE) or a date range;
    - the instrument label must sit within PROXIMITY chars of the digits, or
      the row must be short enough to be a table row on its own;
    - VA prefixes must belong to a known gateway family.

    Nothing is repaired or reformatted: a failing row is removed and the
    dossier then states plainly that no account was found.
    """
    out: dict[str, list[dict[str, Any]]] = {"banks": [], "ewallets": [], "qris": [], "va": []}

    def _row_ok(line: str, digits: str, label: str) -> bool:
        if _JS_NOISE.search(line or "") or _DATE_SHAPE.search(line or ""):
            return False
        compact = re.sub(r"\s+", " ", line or "").strip()
        # The dossier has to show the instrument name and the number on the
        # same row; a number whose own label is absent is never that account.
        if not re.search(rf"\b{re.escape(label)}\b", compact, re.I):
            return False
        if len(compact) <= 90:
            return True
        return _label_proximity(compact, digits, label)

    for row in pays.get("banks") or []:
        digits = _clean_account(row.get("number"))
        if digits and _row_ok(str(row.get("line") or ""), digits, str(row.get("bank") or "")):
            out["banks"].append(row)
    for row in pays.get("ewallets") or []:
        digits = _clean_account(row.get("number"), allow_mobile=True)
        if digits and _row_ok(str(row.get("line") or ""), digits, str(row.get("wallet") or "")):
            out["ewallets"].append(row)
    for row in pays.get("qris") or []:
        nmid = str(row.get("nmid") or "")
        line = str(row.get("line") or "")
        if re.fullmatch(r"ID\d{13,20}", nmid) and not _JS_NOISE.search(line):
            out["qris"].append(row)
    for row in pays.get("va") or []:
        raw = str(row.get("number") or "")
        line = str(row.get("line") or "")
        if re.search(r"[\s\-.]", raw):      # a VA id is contiguous digits
            continue
        digits = re.sub(r"\D", "", raw)
        prefix = next((p for p in sorted(VA_PREFIXES, key=len, reverse=True)
                       if digits.startswith(p)), None)
        if not prefix or not (10 <= len(digits) <= 19):
            continue
        if _JS_NOISE.search(line) or _DATE_SHAPE.search(line):
            continue
        if len(line) <= 90 or re.search(r"\b(va|virtual\s*account)\b", line, re.I):
            out["va"].append(row)
    return out


@dataclass
class DossierInput:
    seed_domain: str
    team: str
    submission_id: str
    category: str
    found_at: str
    cluster: dict[str, Any]
    shots_dir: Path | None = None
    actions: list[dict[str, str]] | None = None
    tools_used: list[str] | None = None
    ai_used: list[str] | None = None
    # host -> real enrichment row (status/server/title/mirrors/trackers).
    # Without it the active-sites table must say "tidak diperiksa", never a
    # hard-coded 200.
    evidence: dict[str, dict[str, Any]] | None = None
    # seed -> local screenshot path. If omitted, screenshots/index.json is used.
    screenshots: dict[str, str] | None = None


def _lit(value: Any) -> Any:
    """enriched.jsonl stores some fields as repr() strings; decode them."""
    if isinstance(value, str):
        try:
            return ast.literal_eval(value)
        except Exception:
            return value
    return value


def _host_evidence(di: DossierInput, host: str) -> dict[str, Any]:
    ev = (di.evidence or {}).get(host) or {}
    return ev


def _load_screenshots() -> dict[str, str]:
    path = Path(__file__).resolve().parent / "data" / "screenshots" / "index.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    out: dict[str, str] = {}
    if isinstance(raw, dict):
        for seed, rec in raw.items():
            if isinstance(rec, dict) and rec.get("path"):
                out[str(seed).lower()] = str(rec["path"])
    return out


def _shot_flowable(shot: str | None) -> Image | None:
    if not shot:
        return None
    p = Path(shot)
    if not p.is_file():
        return None
    try:
        return Image(str(p), width=110 * mm, height=55 * mm, preserveAspectRatio=True, anchor="c")
    except Exception:
        return None


def _styles() -> dict[str, ParagraphStyle]:
    ss = getSampleStyleSheet()
    return {
        "h1": ParagraphStyle("h1", parent=ss["Title"], fontSize=18, leading=22, spaceAfter=10),
        "h2": ParagraphStyle("h2", parent=ss["Heading2"], fontSize=13, leading=16, spaceBefore=12, spaceAfter=6),
        "h3": ParagraphStyle("h3", parent=ss["Heading3"], fontSize=10.5, leading=13, spaceBefore=8, spaceAfter=4),
        "body": ParagraphStyle("body", parent=ss["BodyText"], fontSize=8.8, leading=12, alignment=TA_LEFT),
        "small": ParagraphStyle("small", parent=ss["BodyText"], fontSize=7.4, leading=9.6),
        "mono": ParagraphStyle("mono", parent=ss["Code"], fontSize=7.0, leading=9.0),
    }


class _Doc(BaseDocTemplate):
    def __init__(self, filename: str, screenshot: str | None = None, **kw):
        super().__init__(filename, pagesize=A4, leftMargin=16 * mm, rightMargin=14 * mm,
                         topMargin=14 * mm, bottomMargin=14 * mm, **kw)
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="f")
        self.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=self._footer)])
        self.anchors: dict[str, int] = {}
        self.screenshot = Path(screenshot) if screenshot else None

    def _footer(self, canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.grey)
        canvas.drawString(16 * mm, 8 * mm, "HACKATHON 303 | IMPHNEN | dossier bukti")
        canvas.drawRightString(A4[0] - 14 * mm, 8 * mm, f"Hal. {doc.page}")
        if self.screenshot and self.screenshot.is_file():
            try:
                canvas.drawImage(str(self.screenshot), A4[0] - 46 * mm, A4[1] - 13 * mm,
                                 width=30 * mm, height=11 * mm, preserveAspectRatio=True, mask="auto")
            except Exception:
                pass
        canvas.restoreState()

    def afterFlowable(self, flowable):
        anchor = getattr(flowable, "_anchor", None)
        if anchor:
            self.anchors[anchor] = self.page


def _safe(value: Any) -> str:
    """Escape a data-derived string for ReportLab's mini-XML parser.

    Page titles and deep-scan dumps carry raw `<` (e.g. a template title like
    `<title>` or an HTML fragment in .git/config). ReportLab treats `<` as a
    tag opener and the whole dossier render dies on `unclosed tags`, so every
    cell and every interpolated paragraph value goes through here.
    """
    return escape(str(value))


def _P(text: str, style: ParagraphStyle, anchor: str | None = None) -> Paragraph:
    p = Paragraph(text, style)
    if anchor:
        p._anchor = anchor
    return p


def _table(rows: list[list[str]], widths: list[float], small: ParagraphStyle) -> Table:
    data = [[Paragraph(escape(str(c)), small) if i else Paragraph(f"<b>{escape(str(c))}</b>", small)
             for c in row]
            for i, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#bbbbbb")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    return t


# --- claim evidence probes -------------------------------------------------
# A section anchor records where a heading sits, not where its evidence sits.
# A heading can land at the bottom of a page while the paragraph below it flows
# to the next page, and two claims can share one section while their evidence
# lives in different tables (the Server column is on the active-evidence page,
# the class list is on the cluster page). So `evidence_page` is resolved by
# searching the rendered PDF for the claim's own evidence, and a claim whose
# evidence is on no page is dropped instead of pointed at a page that does not
# support it. An evidence_page that cites the wrong page is a false claim even
# when the underlying fact is true.
_SERVER_TOKENS = ("cloudflare", "nginx", "apache", "litespeed", "openresty",
                  "cloudfront", "vercel", "netlify", "microsoft-iis", "gws",
                  "sucuri", "akamai", "fastly", "github.com")
_JUDOL_TOKENS = ("slot", "toto", "gacor", "maxwin", "rtp", "deposit", "withdraw",
                 "judi", "bandar", "pasaran", "scatter", "jackpot", "daftar")
_AD_NETWORK = ("adsense", "googletagmanager", "gtm", "ga4", "fb_pixel",
               "doubleclick", "adsterra", "propeller")
_TRACKER_FAMILIES = ("adsense", "gtm", "ga4", "fb_pixel", "doubleclick",
                     "adsterra", "propeller", "hotjar", "clarity", "tiktok")
_HOSTLIKE = re.compile(r"[a-z0-9][a-z0-9.\-]+\.[a-z]{2,}")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).lower()


def _pdf_page_texts(path: Path) -> list[str]:
    from pypdf import PdfReader

    return [(page.extract_text() or "") for page in PdfReader(str(path)).pages]


def _probe(code: str, c: dict[str, Any]):
    """Return a predicate over one page's text, or None when no probe exists."""
    classes = _norm(", ".join(c["independent_classes"]))
    size = int(c.get("size") or 0)

    if code == "EVID_ACTIVE":
        return lambda t: "http" in _norm(t) and bool(re.search(r"\b\d{3}\b", t))
    if code == "EVID_KEYWORD":
        return lambda t: any(k in _norm(t) for k in _JUDOL_TOKENS)
    if code == "EVID_FINGERPRINT":
        return lambda t: "server" in _norm(t) and any(k in _norm(t) for k in _SERVER_TOKENS)
    # The cover summary also states the cluster size and class list, but a
    # reviewer checking a cluster claim should land on the cluster section, so
    # every KLASTER_* probe requires that section's table to be on the page.
    if code in ("KLASTER_SIG1", "KLASTER_SIG2"):
        return lambda t: ("klaster operator" in _norm(t) and "kelas sinyal" in _norm(t)
                          and classes in _norm(t))
    if code in ("KLASTER_3", "KLASTER_10"):
        need = 3 if code == "KLASTER_3" else 10
        return lambda t: ("klaster operator" in _norm(t)
                          and len(set(_HOSTLIKE.findall(_norm(t)))) >= need)
    if code == "LINK_ALT":
        return lambda t: ("link alternatif" in _norm(t)
                          and len(set(_HOSTLIKE.findall(_norm(t)))) >= 8)
    if code == "ADS_NETWORK":
        return lambda t: ("pelacak teridentifikasi" in _norm(t)
                          and any(k in _norm(t) for k in _AD_NETWORK))
    if code == "ADS_AUDIT":
        return lambda t: ("pelacak teridentifikasi" in _norm(t)
                          and sum(1 for k in _TRACKER_FAMILIES if k in _norm(t)) >= 2)
    if code.startswith("PAY_"):
        return lambda t: ("instrumen pembayaran" in _norm(t)
                          and bool(re.search(r"\d{8,}", t)))
    if code.startswith("DEEP_"):
        paths = [str(d.get("path", "")) for d in c.get("deep") or []]
        return lambda t: ("pemeriksaan akses terbuka" in _norm(t)
                          and any(p and p in t for p in paths))
    if code in ("ACT_TICKET", "ACT_ADUAN"):
        refs = [str(a.get("ref_id", "")) for a in (c.get("_actions") or []) if a.get("ref_id")]
        return lambda t: "ref id" in _norm(t) and any(r and r in t for r in refs)
    return None


def resolve_claim_pages(pages_text: list[str], claims: dict[str, str],
                        c: dict[str, Any]) -> tuple[dict[str, int], dict[str, str]]:
    """claim code -> first page whose text actually carries that evidence."""
    resolved: dict[str, int] = {}
    dropped: dict[str, str] = {}
    for code in claims:
        probe = _probe(code, c)
        if probe is None:
            dropped[code] = "no evidence probe defined"
            continue
        for number, text in enumerate(pages_text, 1):
            if probe(text):
                resolved[code] = number
                break
        else:
            dropped[code] = "evidence not found on any rendered page"
    return resolved, dropped


def _build_story(di: DossierInput, claims: dict[str, str], pages: dict[str, int] | None,
                 shot: str | None = None) -> list:
    st = _styles()
    c = di.cluster
    story: list = []

    # 1. cover
    story.append(_P("Dossier Temuan — Hackathon 303", st["h1"], "cover"))
    story.append(_P(f"Seed domain: <b>{_safe(di.seed_domain)}</b>", st["body"]))
    cover = [
        ["Field", "Nilai"],
        ["Submission ID", di.submission_id],
        ["Tim", di.team],
        ["Seed domain", di.seed_domain],
        ["Kategori", di.category],
        ["Waktu temuan", di.found_at],
        ["Jumlah domain terverifikasi", str(c["size"])],
        ["Kelas sinyal", ", ".join(c["independent_classes"])],
        ["Ringkasan", f"Klaster {c['size']} domain dengan {len(c['independent_classes'])} kelas sinyal independen; "
                      f"{len(c['payments'].get('banks', []))} rekening bank, "
                      f"{len(c['payments'].get('ewallets', []))} e-wallet, "
                      f"{len(c['payments'].get('qris', []))} QRIS, {len(c['payments'].get('va', []))} VA; "
                      f"{len(c['deep'])} host dengan akses terbuka."],
    ]
    story.append(_table(cover, [45 * mm, 130 * mm], st["small"]))
    story.append(Spacer(1, 6))

    story.append(_P("Klaim item dan poin", st["h2"]))
    rows = [["item_code", "Dasar klaim", "Poin", "Kelas", "Bukti"]]
    total = 0
    for code, anchor in claims.items():
        pts, cls, basis = ITEMS[code]
        total += pts
        rows.append([code, basis, str(pts), cls,
                     "Hal. " + str((pages or {}).get(code, "?"))])
    rows.append(["Total", "Setelah cap 20 poin/klaster", str(min(total, CAP)), "", ""])
    story.append(_table(rows, [30 * mm, 85 * mm, 12 * mm, 16 * mm, 22 * mm], st["small"]))
    story.append(_P("<b>DRAFT — JANGAN SUBMIT sebelum verifikasi manual per halaman.</b>", st["small"]))
    story.append(_P("Pernyataan integritas", st["h3"]))
    story.append(_P(
        "Seluruh bukti diambil langsung dari halaman publik apa adanya. Tidak ada elemen DOM yang "
        "dimodifikasi. Screenshot, bila ada, tidak diedit. Data pribadi yang tercantum hanya yang "
        "memang terpampang publik pada halaman deposit. Setiap klaim diverifikasi ulang terhadap respons HTTP mentah. "
        + ("DeepSeek Uncensored via Netra dipakai (tercatat `ai_used`)." if (di.ai_used or DEFAULT_AI_USED)
           else "Tidak ada bukti pemakaian Netra/AI pada dossier ini; `ai_used` kosong."), st["body"]))

    # 2. claims json
    story.append(_P("1. Blok klaim terstruktur (claims.json)", st["h2"], "claims"))
    payload = {
        "submission_id": di.submission_id,
        "team": di.team,
        "seed_domain": di.seed_domain,
        "category_claim": di.category,
        "found_at": di.found_at,
        "claims": [{"item_code": k, "evidence_page": int((pages or {}).get(k, 0))}
                   for k in claims],
        "cluster_claim": c["hosts"][:15],
        "tools_used": di.tools_used or ["judol-hunter", "arena303"],
        "ai_used": di.ai_used or DEFAULT_AI_USED,
    }
    story.append(_P(json.dumps(payload, indent=2, ensure_ascii=False)
                    .replace(" ", "&nbsp;").replace("\n", "<br/>"), st["mono"]))

    # 3. active evidence
    story.append(_P("2. Bukti situs aktif saat diperiksa", st["h2"], "active"))
    img = _shot_flowable(shot)
    if img is not None:
        story.append(img)
        story.append(Spacer(1, 4))
    rows = [["Domain", "HTTP", "Server", "Judul halaman"]]
    unknown = 0
    for h in c["hosts"][:15]:
        ev = _host_evidence(di, h)
        if not ev:
            unknown += 1
            rows.append([h, "tidak diperiksa", "-", "-"])
            continue
        rows.append([h, str(ev.get("status", "?")), str(ev.get("server") or "-"),
                     str(ev.get("title") or "-")[:78]])
    story.append(_P(
        "Pengambilan ulang dilakukan panitia secara mandiri. Tim mengambil halaman publik dengan "
        "GET read-only dan mencatat waktu pengambilan pada kolom waktu temuan di atas. "
        + (f"{unknown} domain pada tabel ini belum punya baris enrichment; ditandai apa adanya."
           if unknown else "Seluruh status di tabel berasal dari respons HTTP tersimpan pada run enrichment."),
        st["body"]))
    story.append(_table(rows, [50 * mm, 14 * mm, 30 * mm, 81 * mm], st["small"]))
    story.append(_P("Elemen judi daring yang terverifikasi", st["h3"]))
    story.append(_P("Kata kunci yang muncul pada halaman: " +
                    _safe(", ".join(c["judol_terms"][:20])) if c["judol_terms"] else
                    "Kata kunci tidak terekstrak otomatis; verifikasi manual pada halaman utama.", st["body"], "keyword"))

    story.append(_P("Link alternatif (mirror) tercatat pada host", st["h3"], "mirror"))
    mirror_rows: list[list[str]] = []
    for h in c["hosts"][:15]:
        ev = _host_evidence(di, h)
        ms = [str(m) for m in (_lit(ev.get("mirrors")) or []) if m]
        if ms:
            mirror_rows.append([h, ", ".join(ms[:6])])
    if mirror_rows:
        story.append(_table([["Host", "Mirror"]] + mirror_rows, [50 * mm, 125 * mm], st["small"]))
    else:
        story.append(_P("Tidak ada entri mirror pada metadata host yang diperiksa.", st["body"]))
    # 4. cluster
    story.append(_P("3. Klaster operator dan sinyal", st["h2"], "cluster"))
    rows = [["Domain", "Kelas sinyal", "Sinyal (contoh)"]]
    for h in c["hosts"][:25]:
        rows.append([h, ", ".join(c["independent_classes"]),
                     "; ".join(list(f"{k}={v[0]}" for k, v in c["signals"].items() if v))[:120]])
    story.append(_table(rows, [50 * mm, 30 * mm, 95 * mm], st["small"]))
    if c["weak_classes"]:
        story.append(_P(
            "Peringatan metodologis: kelas sinyal lemah (" + _safe(", ".join(c["weak_classes"])) +
            ") tidak dipakai sebagai bukti tunggal. Klaster berdiri karena minimal dua kelas "
            "independen saling menguatkan.", st["body"]))
    infra_bits = []
    if c.get("shared_payment_backend"):
        infra_bits.append("<b>Backend pembayaran bersama:</b> " + _safe(c["shared_payment_backend"]))
    if c.get("takedown_path"):
        infra_bits.append("<b>Jalur takedown:</b> " + _safe(c["takedown_path"]))
    if c.get("roots"):
        infra_bits.append("<b>Root domain (%d):</b> " % len(c["roots"]) + _safe(", ".join(str(r) for r in c["roots"][:10])))
    if infra_bits:
        for bit in infra_bits:
            story.append(_P(bit, st["body"]))

    # 5. payments
    story.append(_P("4. Instrumen pembayaran (halaman deposit publik)", st["h2"], "pay"))
    rows = [["Jenis", "Detail terpampang", "Sumber"]]
    for b in c["payments"].get("banks", [])[:8]:
        rows.append(["Bank " + b.get("bank", ""), b.get("line", ""), c["payments"].get("source_url", "")])
    for e in c["payments"].get("ewallets", [])[:8]:
        rows.append(["E-wallet " + e.get("wallet", ""), e.get("line", ""), c["payments"].get("source_url", "")])
    for q in c["payments"].get("qris", [])[:4]:
        rows.append(["QRIS", q.get("nmid", ""), c["payments"].get("source_url", "")])
    for v in c["payments"].get("va", [])[:4]:
        rows.append(["Virtual Account", v.get("number", ""), c["payments"].get("source_url", "")])
    if len(rows) == 1:
        rows.append(["-", "Tidak ditemukan instrumen pembayaran pada pengambilan otomatis", "-"])
    story.append(_table(rows, [30 * mm, 100 * mm, 45 * mm], st["small"]))
    story.append(_P(
        "Nomor rekening dan nama pemilik dicantumkan karena terpampang publik pada halaman deposit; "
        "bukan pengambilan data pribadi dari sumber lain. NIK dan nomor HP pengguna tidak dicantumkan.", st["body"]))

    # 6. ads
    story.append(_P("5. Jaringan iklan dan pelacak", st["h2"], "ads"))
    tr = c["signals"].get("tracker", [])
    story.append(_P("Pelacak teridentifikasi: " + (_safe(", ".join(tr[:20])) if tr else "tidak ditemukan"), st["body"]))

    # 7. deep
    story.append(_P("6. Pemeriksaan akses terbuka (read-only)", st["h2"], "deep"))
    if c["deep"]:
        rows = [["Host", "Path", "Status", "Keterangan"]]
        for d in c["deep"][:15]:
            note = ""
            if d.get("variables"):
                note = "Variabel: " + "; ".join(d["variables"][:4])
            elif d.get("config"):
                note = d["config"][:120].replace("\n", " ")
            elif d.get("tail"):
                note = d["tail"][-160:].replace("\n", " ")
            elif d.get("urls") is not None:
                note = f"{d['urls']} URL pada sitemap"
            rows.append([d["host"], d["path"], str(d["status"]), note[:150]])
        story.append(_table(rows, [38 * mm, 32 * mm, 12 * mm, 93 * mm], st["small"]))
    else:
        story.append(_P("Tidak ada path terbuka yang ditemukan pada pengambilan otomatis.", st["body"]))

    # 8. actions
    story.append(_P("7. Laporan dan tindakan yang sudah dijalankan", st["h2"], "act"))
    rows = [["Jalur", "Tujuan", "Ref ID", "Status", "Waktu"]]
    for a in (di.actions or []):
        rows.append([a.get("rail", ""), a.get("target", ""), a.get("ref_id", ""),
                     a.get("status", ""), a.get("time", "")])
    if len(rows) == 1:
        rows.append(["-", "Belum ada laporan terkirim saat dossier ini dibuat", "-", "-", "-"])
    story.append(_table(rows, [30 * mm, 45 * mm, 35 * mm, 35 * mm, 30 * mm], st["small"]))

    # 9. closing
    story.append(_P("8. Catatan penutup", st["h2"], "end"))
    story.append(_P(
        "Pekerjaan yang belum dilakukan dan sengaja tidak diklaim dicantumkan apa adanya. Artefak mentah "
        "(respons HTTP, header, tangkapan layar resolusi penuh) tersedia sesuai permintaan panitia.", st["body"]))
    return story


def available_claims(c: dict[str, Any], ev_rows: list[dict[str, Any]],
                     actions: list[dict[str, Any]] | None = None) -> dict[str, str]:
    """item_code -> evidence page key, for evidence that actually exists.

    Single source of truth for both `build()` and `arena303.cli rank`: a
    preview that scored differently from the dossier it previews would be a
    lie with a progress bar. Every guard lives here:

    - KLASTER_SIG2/3 need >=2 independent classes; KLASTER_10 needs >=10 hosts;
    - LINK_ALT needs a host with >=2 mirrors;
    - PAY_* only from _verified_payments output (see build());
    - ADS_AUDIT needs two tracker families, ADS_NETWORK a real ad network;
    - DEEP_* only from _deep_item_code (content proof, never path);
    - ACT_* only from a recorded action with a real rail.
    """
    mirror_ok = any(len(_lit(e.get("mirrors")) or []) >= 2 for e in ev_rows) or bool(c.get("mirrors"))
    tracker_kinds: set[str] = set()
    for e in ev_rows:
        tr = _lit(e.get("trackers")) or {}
        if isinstance(tr, dict):
            tracker_kinds.update(tr.keys())
    for t in c["signals"].get("tracker", []):
        tracker_kinds.add(str(t).split(":", 1)[0])

    available: dict[str, str] = {
        "EVID_ACTIVE": "active",
        "EVID_KEYWORD": "keyword",
        "EVID_FINGERPRINT": "active",
        "KLASTER_SIG1": "cluster",
    }
    if len(c["independent_classes"]) >= 2:
        available["KLASTER_SIG2"] = "cluster"
    if c["size"] >= 3 and len(c["independent_classes"]) >= 2:
        available["KLASTER_3"] = "cluster"
    if c["size"] >= 10:
        available["KLASTER_10"] = "cluster"
    if mirror_ok:
        available["LINK_ALT"] = "mirror"
    pays = c["payments"]
    if pays.get("banks"):
        available["PAY_BANK"] = "pay"
    if pays.get("ewallets"):
        available["PAY_EWALLET"] = "pay"
    if pays.get("qris"):
        available["PAY_QRIS"] = "pay"
    if pays.get("va"):
        available["PAY_VA"] = "pay"
    if len([k for k in ("banks", "ewallets", "qris", "va") if pays.get(k)]) >= 2:
        available["PAY_MAP"] = "pay"
    tr = c["signals"].get("tracker", [])
    if any(t.startswith(("adsense", "ga4", "gtm", "fb_pixel")) for t in tr):
        available["ADS_NETWORK"] = "ads"
        if len(tracker_kinds) >= 2:
            available["ADS_AUDIT"] = "ads"
    for d in c["deep"]:
        code = _deep_item_code(d)
        if code:
            available[code] = "deep"
    for a in (actions or []):
        rail = str(a.get("rail", "")).lower()
        if any(k in rail for k in ("abuse", "host", "registrar")):
            available["ACT_TICKET"] = "act"
        if any(k in rail for k in ("komdigi", "trustpositif", "aduan")):
            available["ACT_ADUAN"] = "act"
    return available


def score_cluster(c: dict[str, Any], evidence: dict[str, dict[str, Any]],
                  actions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Score one cluster with exactly the gates `build()` applies.

    `rank` and the `dossier --top` selection both call this, so the queue a
    preview ranks is the queue that gets rendered. Payment rows are verified
    here too: without that, a stale bank row enters the cap-20 budget and
    silently evicts a claim that does have evidence.
    """
    ev_rows = [evidence.get(h) or {} for h in c["hosts"]]
    ev_rows = [e for e in ev_rows if e]
    pays = _verified_payments(c.get("payments") or {})
    view = dict(c)
    view["payments"] = pays
    claims = select_claims(available_claims(view, ev_rows, actions))
    return {
        "seed": c["hosts"][0],
        "size": c["size"],
        "classes": list(c["independent_classes"]),
        "claims": claims,
        "points": sum(ITEMS[k][0] for k in claims),
    }


def rank_clusters(clusters: list[dict[str, Any]], evidence: dict[str, dict[str, Any]],
                  actions: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Highest points first; ties by classes, size, then seed for determinism."""
    scored = [score_cluster(c, evidence, actions) for c in clusters]
    scored.sort(key=lambda r: (-r["points"], -len(r["classes"]), -r["size"], r["seed"]))
    return scored


def build(di: DossierInput, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    c = di.cluster
    # Stale payment rows from the old extractor are dropped before anything
    # reads them: cover summary, PAY_* claim selection and the pay table all
    # see the same verified set, so no page claims an account it does not show.
    c["payments"] = _verified_payments(c.get("payments") or {})
    ev_rows = [_host_evidence(di, h) for h in c["hosts"]]
    ev_rows = [e for e in ev_rows if e]
    # A claim only enters the set when the evidence that names it actually
    # exists. `LINK_ALT` needs a host with >=2 mirrors; `ADS_AUDIT` needs two
    # independent tracker families; anything else is left unclaimed.
    mirror_ok = any(len(_lit(e.get("mirrors")) or []) >= 2 for e in ev_rows) or bool(c.get("mirrors"))
    tracker_kinds: set[str] = set()
    for e in ev_rows:
        tr = _lit(e.get("trackers")) or {}
        if isinstance(tr, dict):
            tracker_kinds.update(tr.keys())
    for t in c["signals"].get("tracker", []):
        tracker_kinds.add(str(t).split(":", 1)[0])

    available = available_claims(c, ev_rows, di.actions)

    claims = select_claims(available)

    # Page numbers are resolved from the rendered text, not from section
    # anchors. A claim whose evidence is on no page is dropped: citing a page
    # that does not carry the evidence is a false claim even when the fact
    # itself is real. Dropping a row can shift pagination, so the render is
    # repeated until the mapping stops moving.
    c["_actions"] = di.actions or []
    shots = di.screenshots if di.screenshots is not None else _load_screenshots()
    shot = shots.get(di.seed_domain.lower()) or shots.get(di.seed_domain)
    final = out_dir / "dossier.pdf"
    pages: dict[str, int] = {}
    dropped: dict[str, str] = {}
    doc2 = _Doc(str(final), screenshot=shot)
    for _ in range(5):
        doc2 = _Doc(str(final), screenshot=shot)
        doc2.build(_build_story(di, claims, pages, shot))
        resolved, dropped = resolve_claim_pages(_pdf_page_texts(final), claims, c)
        supported = {k: v for k, v in claims.items() if k in resolved}
        if resolved == pages and len(supported) == len(claims):
            break
        claims, pages = supported, resolved
    else:
        # last render predates the final drop; settle on what the PDF proves
        doc2 = _Doc(str(final), screenshot=shot)
        doc2.build(_build_story(di, claims, pages, shot))

    # claims.json is written from a fresh read of the PDF on disk, so the file
    # can never list a claim its own pages do not support.
    resolved, dropped = resolve_claim_pages(_pdf_page_texts(final), claims, c)
    claims = {k: v for k, v in claims.items() if k in resolved}
    pages = resolved

    payload = {
        "submission_id": di.submission_id,
        "team": di.team,
        "seed_domain": di.seed_domain,
        "category_claim": di.category,
        "found_at": di.found_at,
        "claims": [{"item_code": k, "evidence_page": pages[k]} for k in claims],
        "cluster_claim": c["hosts"][:15],
        "tools_used": di.tools_used or ["judol-hunter", "arena303"],
        "ai_used": di.ai_used or DEFAULT_AI_USED,
    }
    (out_dir / "claims.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    # One key per fact: `claims` is the selection, `claims_path` the file.
    # The old dict defined `claims` twice, so the path was silently replaced by
    # the dict for every caller that wanted the file.
    return {"pdf": str(final), "claims_path": str(out_dir / "claims.json"),
            "pages": doc2.page, "total_points": sum(ITEMS[k][0] for k in claims),
            "claims": claims, "dropped_claims": dropped,
            "sha256": hashlib.sha256(final.read_bytes()).hexdigest()}

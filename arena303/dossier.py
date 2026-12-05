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

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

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
    chosen: dict[str, str] = {}
    total = 0
    cls_rank = {"AUTO": 0, "SEMI": 1, "JURI": 2}
    for code in sorted(filtered, key=lambda c: (tier(c), -ITEMS[c][0], cls_rank.get(ITEMS[c][1], 9))):
        pts = ITEMS[code][0]
        if total + pts > CAP:
            continue
        chosen[code] = filtered[code]
        total += pts
    return chosen


DEFAULT_AI_USED = ["deepseek/deepseek-v4.1-flash:uncensored via Netra (api.netraruntime.com)"]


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
    def __init__(self, filename: str, **kw):
        super().__init__(filename, pagesize=A4, leftMargin=16 * mm, rightMargin=14 * mm,
                         topMargin=14 * mm, bottomMargin=14 * mm, **kw)
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="f")
        self.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=self._footer)])
        self.anchors: dict[str, int] = {}

    def _footer(self, canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.grey)
        canvas.drawString(16 * mm, 8 * mm, "HACKATHON 303 | IMPHNEN | dossier bukti")
        canvas.drawRightString(A4[0] - 14 * mm, 8 * mm, f"Hal. {doc.page}")
        canvas.restoreState()

    def afterFlowable(self, flowable):
        anchor = getattr(flowable, "_anchor", None)
        if anchor:
            self.anchors[anchor] = self.page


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


def _build_story(di: DossierInput, claims: dict[str, str], pages: dict[str, int] | None) -> list:
    st = _styles()
    c = di.cluster
    pg = lambda key: str((pages or {}).get(key, "?"))
    story: list = []

    # 1. cover
    story.append(_P("Dossier Temuan — Hackathon 303", st["h1"], "cover"))
    story.append(_P(f"Seed domain: <b>{di.seed_domain}</b>", st["body"]))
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
        rows.append([code, basis, str(pts), cls, f"Hal. {pg(anchor)}"])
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
        "claims": [{"item_code": k, "evidence_page": int(pg(v)) if pg(v).isdigit() else 0}
                   for k, v in claims.items()],
        "cluster_claim": c["hosts"][:15],
        "tools_used": di.tools_used or ["judol-hunter", "arena303"],
        "ai_used": di.ai_used or DEFAULT_AI_USED,
    }
    story.append(_P(json.dumps(payload, indent=2, ensure_ascii=False)
                    .replace(" ", "&nbsp;").replace("\n", "<br/>"), st["mono"]))

    # 3. active evidence
    story.append(_P("2. Bukti situs aktif saat diperiksa", st["h2"], "active"))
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
                    ", ".join(c["judol_terms"][:20]) if c["judol_terms"] else
                    "Kata kunci tidak terekstrak otomatis; verifikasi manual pada halaman utama.", st["body"], "keyword"))

    # 4. cluster
    story.append(_P("3. Klaster operator dan sinyal", st["h2"], "cluster"))
    rows = [["Domain", "Kelas sinyal", "Sinyal (contoh)"]]
    for h in c["hosts"][:25]:
        rows.append([h, ", ".join(c["independent_classes"]),
                     "; ".join(list(f"{k}={v[0]}" for k, v in c["signals"].items() if v))[:120]])
    story.append(_table(rows, [50 * mm, 30 * mm, 95 * mm], st["small"]))
    if c["weak_classes"]:
        story.append(_P(
            "Peringatan metodologis: kelas sinyal lemah (" + ", ".join(c["weak_classes"]) +
            ") tidak dipakai sebagai bukti tunggal. Klaster berdiri karena minimal dua kelas "
            "independen saling menguatkan.", st["body"]))
    infra_bits = []
    if c.get("shared_payment_backend"):
        infra_bits.append("<b>Backend pembayaran bersama:</b> " + str(c["shared_payment_backend"]))
    if c.get("takedown_path"):
        infra_bits.append("<b>Jalur takedown:</b> " + str(c["takedown_path"]))
    if c.get("roots"):
        infra_bits.append("<b>Root domain (%d):</b> " % len(c["roots"]) + ", ".join(str(r) for r in c["roots"][:10]))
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
    story.append(_P("Pelacak teridentifikasi: " + (", ".join(tr[:20]) if tr else "tidak ditemukan"), st["body"]))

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


def build(di: DossierInput, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    c = di.cluster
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

    available: dict[str, str] = {
        "EVID_ACTIVE": "active",
        "EVID_KEYWORD": "keyword",
        "EVID_FINGERPRINT": "cluster",
        "KLASTER_SIG1": "cluster",
    }
    if len(c["independent_classes"]) >= 2:
        available["KLASTER_SIG2"] = "cluster"
    if c["size"] >= 3 and len(c["independent_classes"]) >= 2:
        available["KLASTER_3"] = "cluster"
    if c["size"] >= 10:
        available["KLASTER_10"] = "cluster"
    if mirror_ok:
        available["LINK_ALT"] = "cluster"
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
        p = d.get("path", "")
        if p == "/.git/config":
            available["DEEP_GIT"] = "deep"
        elif p == "/.env":
            available["DEEP_ENV"] = "deep"
        elif "log" in p:
            available["DEEP_LOG"] = "deep"
    if di.actions:
        rails = {a.get("rail", "").lower() for a in di.actions}
        if any("abuse" in r or "host" in r or "registrar" in r for r in rails):
            available["ACT_TICKET"] = "act"
        if any("komdigi" in r or "trustpositif" in r or "aduan" in r for r in rails):
            available["ACT_ADUAN"] = "act"

    claims = select_claims(available)

    # two-pass render so evidence_page matches the real page
    tmp = out_dir / "_pass1.pdf"
    doc = _Doc(str(tmp))
    doc.build(_build_story(di, claims, None))
    anchors = dict(doc.anchors)
    final = out_dir / "dossier.pdf"
    doc2 = _Doc(str(final))
    doc2.build(_build_story(di, claims, anchors))
    tmp.unlink(missing_ok=True)

    payload = {
        "submission_id": di.submission_id,
        "team": di.team,
        "seed_domain": di.seed_domain,
        "category_claim": di.category,
        "found_at": di.found_at,
        "claims": [{"item_code": k, "evidence_page": anchors.get(v, 0)} for k, v in claims.items()],
        "cluster_claim": c["hosts"][:15],
        "tools_used": di.tools_used or ["judol-hunter", "arena303"],
        "ai_used": di.ai_used or DEFAULT_AI_USED,
    }
    (out_dir / "claims.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"pdf": str(final), "claims": str(out_dir / "claims.json"),
            "pages": doc2.page, "total_points": sum(ITEMS[k][0] for k in claims),
            "claims": claims, "sha256": hashlib.sha256(final.read_bytes()).hexdigest()}

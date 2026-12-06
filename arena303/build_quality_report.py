# language: Python, file: arena303/build_quality_report.py
# Build the final quality report PDF for Hackathon 303 / team Niumination.
# *reportlab does not hyphenate or wrap long hex strings; hashes are split
#  manually into 32-char lines so table cells stay inside the frame.*
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "hackathon303" / "REPORT-KUALITAS-NIUMINATION.pdf"
ASSETS = ROOT / "docs" / "hackathon303" / "assets"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_M = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

pdfmetrics.registerFont(TTFont("DV", FONT))
pdfmetrics.registerFont(TTFont("DVB", FONT_B))
pdfmetrics.registerFont(TTFont("DVM", FONT_M))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DVB")

NAVY = colors.HexColor("#0d1b2a")
BLUE = colors.HexColor("#1f6feb")
INK = colors.HexColor("#1f2328")
MUTED = colors.HexColor("#57606a")
LINE = colors.HexColor("#d0d7de")
BG = colors.HexColor("#f3f6fa")
AMBER = colors.HexColor("#9a6700")

W, H = A4

body = ParagraphStyle("body", fontName="DV", fontSize=9.4, leading=14.2,
                      alignment=TA_JUSTIFY, textColor=INK, spaceAfter=6)
body_left = ParagraphStyle("body_left", parent=body, alignment=TA_LEFT)
lead = ParagraphStyle("lead", parent=body, fontSize=10.2, leading=15.6)
h1 = ParagraphStyle("h1", fontName="DVB", fontSize=17, leading=21, textColor=NAVY,
                    spaceBefore=4, spaceAfter=8)
h2 = ParagraphStyle("h2", fontName="DVB", fontSize=12.4, leading=16, textColor=NAVY,
                    spaceBefore=12, spaceAfter=5)
h3 = ParagraphStyle("h3", fontName="DVB", fontSize=10.4, leading=13.5, textColor=NAVY,
                    spaceBefore=8, spaceAfter=4)
caption = ParagraphStyle("caption", fontName="DV", fontSize=7.8, leading=10.5,
                         textColor=MUTED, alignment=TA_LEFT, spaceBefore=3, spaceAfter=10)
cell = ParagraphStyle("cell", fontName="DV", fontSize=8.3, leading=11, textColor=INK)
cellb = ParagraphStyle("cellb", parent=cell, fontName="DVB")
cellh = ParagraphStyle("cellh", parent=cell, fontName="DVB", textColor=colors.white)
cellr = ParagraphStyle("cellr", parent=cell, alignment=2)
hashcell = ParagraphStyle("hashcell", fontName="DVM", fontSize=7.0, leading=9.2, textColor=INK)
note = ParagraphStyle("note", fontName="DVB", fontSize=8.2, leading=11, textColor=AMBER)


def P(text, style=body):
    return Paragraph(text, style)


def tbl(rows, widths, header=True, zebra=True, align_right=None):
    data = []
    for i, row in enumerate(rows):
        out = []
        for j, value in enumerate(row):
            if isinstance(value, str):
                st = cellh if (header and i == 0) else (cellr if (align_right and j in align_right) else cell)
                out.append(Paragraph(value, st))
            else:
                out.append(value)
        data.append(out)
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    cmds = [
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        cmds += [("BACKGROUND", (0, 0), (-1, 0), NAVY),
                 ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    if zebra:
        for r in range(1 if header else 0, len(rows)):
            if r % 2 == 0:
                cmds.append(("BACKGROUND", (0, r), (-1, r), BG))
    t.setStyle(TableStyle(cmds))
    return t


def pic(name, width=16.2 * cm):
    path = ASSETS / name
    im = PILImage.open(path)
    height = width * im.height / im.width
    return Image(str(path), width=width, height=height)


def cover(canv, doc):
    canv.saveState()
    canv.setFillColor(NAVY)
    canv.rect(0, 0, W, H, fill=1, stroke=0)
    canv.setFillColor(colors.HexColor("#12263a"))
    canv.rect(0, H - 7.2 * cm, W, 7.2 * cm, fill=1, stroke=0)
    canv.setFillColor(BLUE)
    canv.rect(2.0 * cm, H - 7.35 * cm, 3.4 * cm, 0.12 * cm, fill=1, stroke=0)

    canv.setFillColor(colors.HexColor("#8b949e"))
    canv.setFont("DVB", 9)
    canv.drawString(2.0 * cm, H - 3.1 * cm, "HACKATHON 303  ·  BERANTAS WEB ILEGAL  ·  IMPHNEN")
    canv.setFillColor(colors.white)
    canv.setFont("DVB", 30)
    canv.drawString(2.0 * cm, H - 4.7 * cm, "Laporan Kualitas")
    canv.setFont("DVB", 30)
    canv.drawString(2.0 * cm, H - 6.0 * cm, "Judol-Hunter")
    canv.setFillColor(colors.HexColor("#c9d1d9"))
    canv.setFont("DV", 12)
    canv.drawString(2.0 * cm, H - 6.9 * cm, "OSINT pasif, verifikasi tiga lapis, dossier klaster judol")

    y = H - 9.6 * cm
    canv.setFillColor(colors.white)
    canv.setFont("DVB", 11)
    canv.drawString(2.0 * cm, y, "Tim Niumination")
    canv.setFillColor(colors.HexColor("#c9d1d9"))
    canv.setFont("DV", 10)
    canv.drawString(2.0 * cm, y - 0.55 * cm, "Afrizal Munthe  ·  6 Desember 2026")
    canv.drawString(2.0 * cm, y - 1.1 * cm, "Audit: 6–14 Desember 2026  ·  Pengumuman: 14 Desember 2026")

    canv.setStrokeColor(colors.HexColor("#30363d"))
    canv.line(2.0 * cm, 4.4 * cm, W - 2.0 * cm, 4.4 * cm)
    canv.setFillColor(colors.HexColor("#8b949e"))
    canv.setFont("DV", 9)
    canv.drawString(2.0 * cm, 3.8 * cm, "Web UI publik")
    canv.setFillColor(colors.white)
    canv.setFont("DVB", 11)
    canv.drawString(2.0 * cm, 3.25 * cm, "https://judol.niumination.id")
    canv.setFillColor(colors.HexColor("#8b949e"))
    canv.setFont("DV", 8.5)
    canv.drawString(2.0 * cm, 2.55 * cm, "READ-ONLY  ·  TANPA AUTO-SUBMIT  ·  TANPA AUTO-TAKEDOWN")
    canv.drawRightString(W - 2.0 * cm, 2.55 * cm, "repo: github.com/Niumination/judol-hunter")
    canv.restoreState()


def page(canv, doc):
    canv.saveState()
    canv.setFont("DV", 7.6)
    canv.setFillColor(MUTED)
    canv.drawString(2.0 * cm, H - 1.35 * cm, "Laporan Kualitas — Judol-Hunter  ·  Niumination")
    canv.drawRightString(W - 2.0 * cm, H - 1.35 * cm, "Hackathon 303  ·  6 Desember 2026")
    canv.setStrokeColor(LINE)
    canv.setLineWidth(0.4)
    canv.line(2.0 * cm, H - 1.55 * cm, W - 2.0 * cm, H - 1.55 * cm)
    canv.line(2.0 * cm, 1.45 * cm, W - 2.0 * cm, 1.45 * cm)
    canv.setFont("DV", 7.6)
    canv.drawString(2.0 * cm, 1.05 * cm, "judol.niumination.id  ·  bukti read-only, hashes in appendix")
    canv.drawRightString(W - 2.0 * cm, 1.05 * cm, f"{doc.page}")
    canv.restoreState()


def split_hash(h, n=32):
    return "<br/>".join(h[i:i + n] for i in range(0, len(h), n))


def build():
    doc = BaseDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=2.0 * cm, rightMargin=2.0 * cm,
        topMargin=1.9 * cm, bottomMargin=1.8 * cm,
        title="Laporan Kualitas — Judol-Hunter (Niumination, Hackathon 303)",
        author="Tim Niumination",
        subject="OSINT pasif, verifikasi tiga lapis, dossier klaster judol",
    )
    cover_frame = Frame(0, 0, W, H, id="cover", showBoundary=0)
    body_frame = Frame(2.0 * cm, 1.8 * cm, W - 4.0 * cm, H - 3.7 * cm, id="body",
                       leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[cover_frame], onPage=cover),
        PageTemplate(id="body", frames=[body_frame], onPage=page),
    ])

    s = [NextPageTemplate("body"), PageBreak()]

    s.append(P("1 · Ringkasan eksekutif", h1))
    s.append(P(
        "Judol-Hunter adalah pipeline OSINT pasif untuk menemukan, memverifikasi, dan "
        "mengelompokkan situs judi online berbahasa Indonesia, lalu menghasilkan dossier bukti "
        "per klaster yang siap disubmit manual ke panitia. Tidak ada login ke situs target, tidak "
        "ada transaksi, tidak ada eksploitasi, dan tidak ada takedown otomatis. Semua akses target "
        "bersifat read-only. Panel publik di judol.niumination.id membuka angka dan status yang sama "
        "untuk diperiksa panitia.", lead))

    # key numbers box
    kpi_style = ParagraphStyle("kpi", fontName="DV", fontSize=7.4, leading=10.2, textColor=MUTED)

    def kpi(value, label):
        return Paragraph(
            f'<font size="15" color="#0d1b2a"><b>{value}</b></font><br/>'
            f'<font size="7.4" color="#57606a">{label}</font>', kpi_style)

    k = Table(
        [[kpi("49.348", "URL terpantau"), kpi("17.835", "terverifikasi siap"),
          kpi("8.322", "root unik siap")],
         [kpi("319", "klaster ≥3 host"), kpi("283", "klaster ≥2 kelas"),
          kpi("25", "klaster sinyal bayar")]],
        colWidths=[5.4 * cm] * 3,
    )
    k.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, LINE),
        ("BACKGROUND", (0, 0), (-1, -1), BG),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    s.append(Spacer(1, 2)); s.append(k); s.append(Spacer(1, 8))

    s.append(P(
        "Pada snapshot sementara <b>6 Desember 2026 pukul 13.30 WIB</b>, tim mencatat "
        "<b>2 submission, 2 klaster, skor sementara 9,1, dan peringkat #269</b>. Skor itu terdiri "
        "dari CL-00002 (7sistersfoundation.pages.dev) senilai <b>9 poin</b> dan CL-01037 "
        "(abong-…-business-vo.pages.dev) senilai <b>0,1</b>. Kegagalan CL-01037 bukan pada klaster, "
        "melainkan pada gerbang gambar: seluruh halaman bukti yang disubmit tidak memuat screenshot, "
        "sehingga 10 item ditolak."))
    s.append(P(
        "<b>Update panitia terbaru (dashboard imphnen.dev, 6 Desember 2026):</b> “Kirim submisi terbaikmu. "
        "Ini submit terakhir. Kamu hanya punya 1 kali kirim, jadi gabungkan beberapa temuan atau olah "
        "jadi submisi terbaikmu. claims.json dan PDF harus baru (tidak boleh sama dengan yang pernah "
        "dikirim). Tidak ada API key. Batas: Min 6 Des 23.59 WIB. Sisa kirim: 1.” VPS tidak auto-submit; "
        "operator menyiapkan paket baru dan mengirim manual. Paket final dipilih karena <b>13 item "
        "(nominal 26 poin), klaster 28 host pada 20 root, 3 kelas independen, bukti teks+gambar per "
        "halaman terverifikasi probe dan validator PASS</b>; bukan file lama yang pernah "
        "disubmit."))
    s.append(P(
        "Yang tetap bisa diaudit sampai 14 Desember adalah bukti kerjanya: pipeline, database, "
        "dossier, queue, arsip, dan panel publik. Laporan ini memisahkan secara eksplisit mana yang "
        "benar-benar disubmit, mana yang diregenerasi setelah snapshot sementara, dan mana yang tidak "
        "pernah diklaim."))

    s.append(P("2 · Publik dan dapat diaudit — judol.niumination.id", h1))
    s.append(P(
        "Panel publik sengaja dibuka agar panitia dan publik dapat memeriksa angka tanpa meminta akses "
        "ke VPS. Halaman utama, /takedown, /api/stats, /api/public-status, dan /api/takedown merespons "
        "HTTP 200 dan bersifat read-only. Kontrol operator hanya ada di dashboard lokal; endpoint "
        "sensitif seperti /api/settings dan /api/export/all.csv diblokir di edge. Snapshot angka pada "
        "6 Desember 2026 pukul 15.12 WIB tercantum di tabel berikut."))
    s.append(tbl([
        ["Metrik", "Nilai"],
        ["URL terpantau", "49.348"],
        ["Terverifikasi siap dossier", "17.835"],
        ["Root unik siap", "8.322"],
        ["Kategori judol", "28.706"],
        ["Klaster (≥3 host)", "319"],
        ["Klaster dengan ≥2 kelas independen", "283"],
        ["Klaster dengan sinyal pembayaran", "25"],
        ["Ukuran database", "100,32 MB"],
        ["Ruang disk bebas", "1,64 GB / 18,33 GB"],
    ], [11.0 * cm, 5.2 * cm], align_right={1}))
    s.append(Spacer(1, 8))
    s.append(KeepTogether([pic("webui.jpg"),
                           P("Gambar 1 — Panel publik judol.niumination.id: status kirim terakhir, "
                             "ringkasan pipeline, dan badge read-only.", caption)]))
    s.append(KeepTogether([pic("takedown.jpg"),
                           P("Gambar 2 — Halaman /takedown: 4 klaster siap, 14 draft, 1 ditandai "
                             "terkirim, 0 ref_id nyata.", caption)]))

    s.append(P("3 · Metodologi", h1))
    s.append(P("<b>Discovery pasif.</b> Sumber: CertStream, urlscan.io, crt.sh, feed OpenPhish, link "
               "alternatif, pivot AMP, pivot redirect, dan pivot bio. Tidak ada pemindaian agresif; "
               "concurrency dibatasi dan user-agent menyebutkan alat."))
    s.append(P("<b>Verifikasi tiga lapis.</b> Lapis pertama HTTP: status, judul, kata kunci judol, "
               "header server, IP/ASN. Lapis kedua model AI sebagai judge, bukan sumber bukti. Lapis "
               "ketiga aturan lokal Indonesia dan normalisasi domain resmi (public suffix list) agar "
               "foo.pages.dev tidak dianggap satu domain dengan bar.pages.dev."))
    s.append(P("<b>Klasterisasi.</b> Sinyal independen: favicon hash (mmh3/SHA-256), ID tracker "
               "(Facebook Pixel, GA4, GTM, TikTok, Universal Analytics), mirror/link alternatif, dan "
               "pola nama host. Sinyal lemah seperti NS, IP, dan ASN hanya menjadi penguat; default "
               "platform (pages.dev, CDN script, tracker injector bersama) dibuang. Klaster hanya "
               "diklaim jika punya minimal 3 host dan 2 kelas independen."))
    s.append(P("<b>Dossier.</b> Setiap seed menghasilkan PDF berisi tabel server/IP/ASN, kata kunci, "
               "fingerprint, kelas sinyal, daftar mirror, dan tabel tracker. claims.json memetakan "
               "setiap item ke halaman yang benar-benar memuat bukti. Setiap halaman dilengkapi "
               "screenshot 1280×800 agar lolos gerbang gambar panitia."))
    s.append(P("<b>Seleksi klaim.</b> PR #6 mengganti pemilihan rakus dengan subset optimal di bawah "
               "cap 20 poin: exact search untuk ≤14 klaim, dynamic programming di atasnya. EVID_BASIC "
               "dipindah ke tie-break terakhir karena hanya klaim itu yang bergantung pada gambar; "
               "pada poin seri, subset yang mempertahankan bukti teks yang menang. Guard Handbook "
               "dipertahankan: JURI butuh AUTO, klaim poin-5 butuh poin 1–4, satu ACT_* tertinggi, "
               "dan urutan tier."))
    s.append(P("<b>Koordinasi submit.</b> Queue dibangun dengan aturan satu seed per submission, jeda "
               "5 menit, maksimal 4 klaster penuh, maksimal 5 update per seed, dan found_at ≤24 jam. "
               "Submit tetap manual oleh operator; tidak ada auto-submit."))

    s.append(P("4 · Bukti dua klaster yang disubmit", h1))
    s.append(P("4.1 · CL-00002 — 7sistersfoundation.pages.dev (9 poin)", h2))
    s.append(P(
        "Klaster ini memiliki <b>43 host</b> dalam regenerasi terakhir, <b>15 root</b>, dan <b>3 kelas "
        "sinyal independen</b> (favicon, tracker, mirror). Terdapat <b>19 ID tracker</b>: 6 Facebook "
        "Pixel, 8 GA4, 2 GTM, 1 TikTok, dan 2 Universal Analytics. Verifikasi hidup 6 Desember 14.15 "
        "WIB: <b>14 dari 15 root hidup</b>; aadiswan.pages.dev mengembalikan 404. Arsip: "
        "web.archive.org/web/20261206064728/https://7sistersfoundation.pages.dev/.", body_left))
    s.append(P(
        "Skor yang masuk: EVID_FINGERPRINT 1, EVID_KEYWORD 1, LINK_ALT 2, plus <b>5 kredit "
        "konfirmasi</b> = <b>9 poin</b>. Tiga item ditolak karena halaman yang disitir tidak memuat "
        "bukti yang dimaksud (ADS_NETWORK, EVID_ACTIVE, EVID_BASIC), dan empat item klaster tidak "
        "dihitung karena klaster sudah dilaporkan lebih dulu oleh submission lain."))
    s.append(KeepTogether([pic("koitoto.jpg", 15.0 * cm),
                           P("Gambar 3 — Host lain dalam klaster CL-00002, situsslotgampangmenang.co "
                             "(KOITOTO), 6 Desember 2026. Seed 7sistersfoundation.pages.dev menampilkan "
                             "overlay hitam saat capture headless; judul dan DOM-nya tetap BERLINTOTO.",
                             caption)]))

    s.append(P("4.2 · CL-01037 — abong-…-business-vo.pages.dev (0,1)", h2))
    s.append(P(
        "Snapshot submit mencatat <b>108 host</b>, 3 kelas sinyal, dan sinyal 4 bank + 3 e-wallet. "
        "Regenerasi terakhir di VPS menyusutkan klaster menjadi <b>6 host</b> karena host yang mati "
        "dan pivot platform dibuang; <b>6 dari 6 host masih hidup</b> pada 6 Desember 14.15 WIB. "
        "Halaman target menampilkan KOMODO69 dengan deposit/WD, slot, casino, dan tautan alternatif. "
        "Arsip: web.archive.org/web/20261206065157/https://abong-d365lifewithoutcode-microsoft-teams-"
        "with-business-vo.pages.dev/.", body_left))
    s.append(P(
        "Penyebab 0,1 bukan klaster, melainkan <b>gerbang gambar</b>: sepuluh item ditolak dengan "
        "alasan “halaman bukti tidak memuat screenshot atau gambar”. PDF yang disubmit adalah build "
        "lama tanpa gambar; dossier VPS yang diregenerasi sudah memuat screenshot 1280×800 di setiap "
        "halaman, tetapi tidak pernah menggantikan file lama; karena panitia memberi sisa kirim 1 "
        "dengan claims.json dan PDF baru, VPS menyiapkan paket final terpisah tanpa mengklaim CL-01037 "
        "mendapat poin tambahan dari submission lama."))
    s.append(KeepTogether([pic("abong.jpg", 15.4 * cm),
                           P("Gambar 4 — Halaman target klaster abong (KOMODO69), 6 Desember 2026.",
                             caption)]))

    s.append(P("5 · Skor, batas, dan pelajaran", h1))
    s.append(tbl([
        ["Submission", "Seed", "Item", "Konfirmasi", "Total"],
        ["CL-00002", "7sistersfoundation.pages.dev", "4", "5", "9"],
        ["CL-01037", "abong-…-business-vo.pages.dev", "0", "0,1", "0,1"],
    ], [3.0 * cm, 7.8 * cm, 1.5 * cm, 2.4 * cm, 1.5 * cm], align_right={2, 3, 4}))
    s.append(Spacer(1, 6))
    s.append(P(
        "Plafon CL-00002 dengan perbaikan sempurna adalah <b>13 poin</b> (8 item + 5 konfirmasi); "
        "sisa yang bisa dipulihkan hanya EVID_ACTIVE, EVID_BASIC, dan ADS_NETWORK. CL-01037 secara "
        "teori bisa mencapai 20 poin jika PDF bergambar dan pemetaan halaman yang benar disubmit. "
        "Keduanya dicatat sebagai pelajaran audit; karena panitia memberi sisa kirim 1 dengan "
        "claims.json dan PDF baru, paket final dipilih terpisah dan tidak memakai file lama."))

    s.append(P("6 · Kesiapan takedown", h1))
    s.append(P(
        "Panel takedown menunjukkan <b>4 klaster siap, 14 draft, 1 ditandai terkirim, dan 0 ref_id "
        "nyata</b>. Tidak ada laporan yang dikirim otomatis. Draft berisi permintaan suspend ke "
        "registrar/hosting dengan daftar domain, bukti klaster, dan permintaan nomor tiket; kontak "
        "pengirim diisi operator saat benar-benar mengirim. ref_id hanya akan dicatat jika sistem "
        "eksternal menerbitkannya — tidak ada tiket yang dikarang."))

    s.append(P("7 · Kepatuhan dan keamanan", h1))
    for item in [
        "<b>Read-only.</b> Tanpa login, transaksi, upload, atau eksploitasi ke situs target.",
        "<b>Tanpa auto-submit / auto-takedown.</b> Submit dan takedown adalah aksi manual.",
        "<b>Bukti utuh.</b> Dossier dan claims.json dibekukan di arena303/data/frozen/2026-12-06-submit/ "
        "dengan SHA256SUMS; arsip Wayback disimpan sebagai permalink eksternal.",
        "<b>Tanpa rahasia di repo.</b> .env, database, log, dan data runtime diabaikan git; panel publik "
        "tidak mengekspos kredensial.",
        "<b>Repo sehat.</b> PR #6 sudah di-merge (squash 699a281), 57 tes lulus, dan seluruh modul lolos "
        "compileall.",
    ]:
        s.append(P("• " + item))

    s.append(P("8 · Dampak", h1))
    s.append(P(
        "Dari 49.348 URL yang terpantau, 17.835 sudah siap dossier dan 8.322 di antaranya adalah root "
        "unik. Klaster yang memenuhi ambang bukti berjumlah 319; 283 punya minimal dua kelas independen "
        "dan 25 menunjukkan sinyal pembayaran. Pipeline yang sama menghasilkan 60 dossier prioritas dan "
        "queue 60 unit bernilai <b>993 poin</b> pada regenerasi pasca-submit (top 4: 20/20/20/20). "
        "Angka ini menunjukkan kapasitas deteksi, bukan klaim skor baru."))

    s.append(P("9 · Alat, model AI, dan peran AI", h1))
    s.append(P(
        "<b>Alat:</b> Python 3.12, FastAPI/Uvicorn, SQLite, httpx, Playwright/Chromium, reportlab, "
        "pypdf, Pillow, mmh3, CertStream, urlscan.io, crt.sh, Wayback Machine, curl. "
        "<b>Model AI:</b> deepseek/deepseek-v4.1-flash:uncensored melalui Netra "
        "(api.netraruntime.com), rate limit 30 request/menit. AI dipakai sebagai lapis klasifikasi dan "
        "penilaian, bukan sebagai sumber bukti; setiap klaim tetap ditopang halaman PDF dan respons "
        "HTTP yang tersimpan."))

    s.append(P("10 · Umpan balik untuk panitia", h1))
    for item in [
        "<b>Gerbang gambar diumumkan di awal.</b> CL-01037 kehilangan seluruh poin item karena aturan "
        "“bukti wajib bergambar” baru terlihat pada alasan penolakan. Cantumkan di halaman aturan dan "
        "checklist submit.",
        "<b>Skor per item tersedia di dashboard.</b> Tim hanya melihat agregat 9,1/0,1; alasan per item "
        "muncul setelah audit. API status per item akan sangat membantu.",
        "<b>Perjelas aturan first reporter.</b> Empat item klaster CL-00002 tidak dihitung karena "
        "klaster sudah dilaporkan lebih dulu; status “sudah diklaim” sebaiknya terlihat sebelum submit.",
        "<b>Jendela koreksi singkat.</b> Jika submit ditutup tetapi audit masih 8 hari, sediakan "
        "mekanisme koreksi bukti (bukan submission baru) untuk kasus seperti PDF tanpa gambar.",
        "<b>Broadcast perubahan jadwal lebih awal.</b> Pengumuman “Mengulang Hackathon” untuk Top 50 "
        "datang dekat dengan penutupan; tim di luar Top 50 tidak terpengaruh, tetapi kepastian lebih "
        "awal mengurangi kebisingan.",
        "<b>Validator resmi.</b> Sediakan validator PDF/claims (ukuran, gambar per halaman, found_at) "
        "agar tim bisa gagal cepat sebelum submit.",
    ]:
        s.append(P("• " + item))

    s.append(PageBreak())
    s.append(P("Lampiran A · Hash dan arsip", h1))
    s.append(P(
        "Artefak yang dibekukan adalah hasil regenerasi VPS, <b>bukan</b> file yang disubmit. File "
        "submit CL-00002 masih dipegang mesin Mac dengan hash yang tercatat; artefak submit CL-01037 "
        "tidak tercatat di VPS. Pemisahan ini sengaja agar tidak ada klaim yang mencampur bukti "
        "submit dengan hasil regenerasi."))
    rows = [["Artefak", "SHA-256", "Ukuran"]]
    artifacts = [
        ("001-…abong…/dossier.pdf", "442d9830d6d743d5835ee5f8afa55b6a8f68818852f44176bb3ff733957b483c", "37.129 B"),
        ("001-…abong…/claims.json", "58fb828c6c94129d519f153a1d0dd1fbc12f38a863e4804e4fbb6017d95221cb", "1.672 B"),
        ("002-…7sisters…/dossier.pdf", "1d5a4edd912eb18d2c4f7bc05d394209e8a85ed32a912beaf106c26be9ae2fcf", "197.414 B"),
        ("002-…7sisters…/claims.json", "f088984a6853206a43f10c177a0167bd678368759ac10a4bfdfe3918338da3da", "1.571 B"),
        ("Queue submit 1324", "147a65d61e21cbcf4dd79b24dc35dbcc0aba94cb0401156c2ec83929b87a0ee2", "—"),
        ("Backup submit 1324", "ef22d67574a9dd1bcca41b6064bea0ae1eb09bc5172b951cd73cb40c7a339f44", "—"),
    ]
    for name, digest, size in artifacts:
        rows.append([Paragraph(name, cell), Paragraph(split_hash(digest), hashcell), Paragraph(size, cellr)])
    s.append(tbl(rows, [4.6 * cm, 9.1 * cm, 2.5 * cm], align_right={2}))
    s.append(Spacer(1, 8))
    s.append(P("<b>File submit CL-00002 (dipegang Mac, tidak ada di VPS):</b>", body))
    s.append(tbl([
        ["Berkas", "SHA-256"],
        ["dossier.pdf", Paragraph(split_hash("9a784a63c2cf848f53f12b7afd6523f832154f50db9eea6802335c5ac147d29d"), hashcell)],
        ["claims.json", Paragraph(split_hash("d3085a1b2e873ecbb06a679f63598cf7a8628ed74838d52cda3d5cdc8a962408"), hashcell)],
    ], [4.6 * cm, 11.6 * cm]))
    s.append(P("<b>Arsip target:</b> web.archive.org/web/20261206064728/https://7sistersfoundation.pages.dev/ "
               "dan web.archive.org/web/20261206065157/https://abong-d365lifewithoutcode-microsoft-teams-"
               "with-business-vo.pages.dev/."))

    s.append(P("Lampiran B · Reproduksi", h1))
    code_style = ParagraphStyle("code", fontName="DVM", fontSize=7.6, leading=10.6, textColor=INK,
                                backColor=BG, borderColor=LINE, borderWidth=0.4, borderPadding=6,
                                spaceBefore=2, spaceAfter=8)
    s.append(P(
        "curl -s https://judol.niumination.id/api/stats<br/>"
        "curl -s https://judol.niumination.id/api/takedown<br/><br/>"
        ".venv/bin/python -m arena303.cli cluster --min 3<br/>"
        ".venv/bin/python -m arena303.cli rank --top 60<br/>"
        ".venv/bin/python -m arena303.cli dossier --top 60 --team Niumination \\<br/>"
        "  --found-at \"$(TZ=Asia/Jakarta date -Iseconds)\"<br/>"
        ".venv/bin/python arena303/coord_build.py --top 60 --team Niumination<br/><br/>"
        ".venv/bin/python arena303/validate_submission.py<br/>"
        ".venv/bin/python -m pytest -q", code_style))
    s.append(P(
        "<b>Status repo:</b> PR #6 sudah di-merge (squash 699a281); 57 tes lulus; compileall bersih. Dokumen ini "
        "dan PDF-nya adalah deliverables terpisah dari submission yang sudah dinilai."))

    doc.build(s)
    print("wrote", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    build()

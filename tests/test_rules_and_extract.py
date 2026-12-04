"""Unit tests for Indonesian illegal-site scoring, false-positive protection, and pivot extraction."""

from src.extractor import extract_page_metadata_and_pivots, extract_urls_from_text
from src.normalizer import normalize_url
from src.rules_id import is_aggregator_url, is_safe_domain, score_domain_candidate, score_page_content


def test_safe_domains_are_protected():
    for safe in ["https://detik.com/berita-judol", "https://bri.co.id/brimo", "https://imphnen.dev/hackaton-anti-judol"]:
        n = normalize_url(safe)
        assert is_safe_domain(n)
        assert score_domain_candidate(n).score == 0


def test_domain_scoring_categories():
    j = score_domain_candidate(normalize_url("https://slotgacor88.xyz"))
    assert j.category == "judol" and j.score >= 60

    p = score_domain_candidate(normalize_url("https://gebyar-undian-brimo2026.site"))
    assert p.category == "phishing_id" and p.score >= 60

    l = score_domain_candidate(normalize_url("https://pinjaman-cepat-cair.my.id"))
    assert l.category == "pinjol_ilegal" and l.score >= 55

    inj = score_domain_candidate(normalize_url("https://kampuscontoh.ac.id/slot-gacor88"))
    assert inj.category == "judol_injected" and inj.score >= 55


def test_page_scoring_judol_high_precision():
    n = normalize_url("https://raja88vip.xyz")
    assess = score_page_content(
        n,
        final_url="https://raja88vip.xyz/",
        http_status=200,
        title="RAJA88VIP - Situs Slot Gacor Maxwin Hari Ini Deposit QRIS",
        meta_desc="Link alternatif resmi Pragmatic Play dan PG Soft RTP Live tertinggi",
        body_text=(
            "Daftar sekarang di RAJA88VIP situs slot gacor gampang maxwin minimal deposit 10k via QRIS, DANA, OVO, GOPAY, BCA, BRI. "
            "Gates of Olympus, Mahjong Ways, Bonus New Member 100%, Live Chat 24 Jam, Withdraw cepat!"
        ),
        domain_score=70,
        domain_category="judol",
    )
    assert assess.status_hint == "illegal"
    assert assess.category == "judol"
    assert assess.score >= 85


def test_page_scoring_phishing_brimo():
    n = normalize_url("https://tarif-baru-brimo26.site")
    assess = score_page_content(
        n,
        final_url="https://tarif-baru-brimo26.site/",
        http_status=200,
        title="Konfirmasi Perubahan Tarif Transaksi Bank BRI",
        meta_desc="Formulir konfirmasi tarif transfer baru nasabah BRImo",
        body_text=(
            "Kepada nasabah Bank BRI, segera konfirmasi perubahan tarif transaksi atau klik cetak kupon Gebyar Undian. "
            "Masukkan nomor kartu ATM, saldo akhir, dan kode OTP Anda sekarang."
        ),
        raw_html_snippet='<input name="saldo" placeholder="Masukkan saldo akhir"><input name="pin">',
        domain_score=65,
        domain_category="phishing_id",
    )
    assert assess.status_hint == "illegal"
    assert assess.category == "phishing_id"
    assert assess.score >= 85


def test_anti_false_positive_news_article():
    n = normalize_url("https://blogberita-independen.id/bahaya-slot-gacor")
    assess = score_page_content(
        n,
        final_url="https://blogberita-independen.id/bahaya-slot-gacor",
        http_status=200,
        title="Polisi Menangkap Bandar Slot Gacor, Komdigi Memblokir Ribuan Situs",
        meta_desc="Berita kriminal dan bahaya judi online",
        body_text=(
            "Bareskrim Polri menangkap pelaku situs slot gacor. Komdigi memblokir akses. "
            "Baca juga: cara melaporkan judi online dan bahaya judi online bagi masyarakat. Redaksi wartawan Jakarta."
        ),
        domain_score=35,
        domain_category="judol",
    )
    assert assess.status_hint != "illegal"
    assert assess.score < 50


def test_komdigi_block_and_parked_detection():
    n = normalize_url("https://blocked88.xyz")
    b = score_page_content(
        n,
        final_url="https://trustpositif.kominfo.go.id/block",
        http_status=200,
        title="Situs Diblokir - Internet Sehat dan Aman",
        meta_desc="",
        body_text="Situs ini diblokir berdasarkan Undang-Undang Nomor 19 Tahun 2016 oleh Kementerian Komunikasi dan Digital.",
    )
    assert b.status_hint == "blocked_komdigi"

    p = score_page_content(
        n,
        final_url="https://blocked88.xyz",
        http_status=200,
        title="blocked88.xyz is for sale!",
        meta_desc="",
        body_text="Buy this domain on SedoParking / Afternic.",
    )
    assert p.status_hint == "parked"


def test_recursive_link_alternatif_and_bio_pivot_extraction():
    html = """
    <html>
      <head>
        <title>Heylink Slot Gacor 88</title>
        <link rel="amphtml" href="https://amp-slot88.pages.dev/gacor" />
      </head>
      <body>
        <a href="https://mirror-slot88a.xyz/daftar">Link Alternatif Login</a>
        <a href="https://mirror-slot88b.site/">RTP Live Gacor</a>
        <a href="https://whatsapp.com/channel/123">WA Official</a>
      </body>
    </html>
    """
    n = normalize_url("https://heylink.me/slotgacor88")
    assert is_aggregator_url(n)
    title, _, _, pivots = extract_page_metadata_and_pivots(
        html, n.submit_url, parent_root_domain=n.root_domain, is_aggregator_page=True
    )
    keys = {p[0].canonical_key for p in pivots}
    assert "amp-slot88.pages.dev/gacor" in keys
    assert "mirror-slot88a.xyz/daftar" in keys
    assert "mirror-slot88b.site" in keys
    # Safe domain whatsapp.com must NOT be harvested!
    assert all("whatsapp.com" not in k for k in keys)


def test_extract_urls_from_messy_text():
    raw = """
    Temuan hari ini:
    1. https://www.Gacor777.xyz/?ref=ig#top
    2. gacor777.xyz
    3. pinjol-kilat.my.id/cair
    4. http://192.168.1.1/ignoreme
    """
    norms = extract_urls_from_text(raw)
    keys = [n.canonical_key for n in norms]
    assert keys == ["gacor777.xyz", "pinjol-kilat.my.id/cair"]

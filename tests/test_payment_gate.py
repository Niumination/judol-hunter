"""Payment gate — every row here is taken from the real corpus.

enriched.jsonl was written by an older extractor. Its stale rows are exactly
these shapes: bank names in prose, `var=<digits>` assignments, icon sprites,
year ranges and WhatsApp numbers. A dossier that claims PAY_* on any of them
points at a page that shows no account, so the gate must drop every one.

The single true-positive row is the shape a real deposit table takes; the gate
must keep it, otherwise the fix has traded a false claim for a false denial.
"""
from __future__ import annotations

from arena303.dossier import _clean_account, _verified_payments


def _row(**kw):
    return kw


def test_clean_account_rejects_every_stale_shape():
    # icon sprite, mobile, year range, loose groups, repeat run
    assert _clean_account("0 1 2 3 4 5 6 7 8 9 0 1") is None
    assert _clean_account("081918668179") is None
    assert _clean_account("0812 9077 7722") is None
    assert _clean_account("2014 - 2026") is None
    assert _clean_account("2012 - 2025") is None
    assert _clean_account("770 4 278 3 2 2 0 1 0 99") is None
    assert _clean_account("1784879683927") == "1784879683927"  # contiguous: allowed, row gate decides
    assert _clean_account("") is None


def test_verified_payments_drops_prose_and_js_rows():
    pays = {
        "banks": [
            _row(bank="BCA", line="APEK88 - SITUS SLOT ONLINE TERPERCAYA Beranda Promosi RTP Pusat Info Unduh Apk"),
            _row(bank="BRI", line="[]; function gtag(){dataLayer.push(arguments);} gtag('config', 'G-9Q0CWVN85K');"),
            _row(bank="BRI", line="{},(function(){var _0x346448=_0x7c9707,document['createElement']('script')}"),
            _row(bank="BCA", number="0 1 2 3 4 5 6 7 8 9 0 1", line="Promosi RTP"),
            _row(bank="BCA", number="081918668179", line="Hubungi kami 081918668179 setiap hari"),
            _row(bank="BCA", number="2014 - 2026", line="Situs Live Casino Online Resmi"),
        ],
        "ewallets": [
            _row(wallet="DANA", number="0877-1559-5825", line="Layanan Livechat 24 Jam"),
            _row(wallet="DANA", number="639755034851", line="Situs Slot Resmi Top Nomor #1 Langganan Bos Besar Indonesia"),
            _row(wallet="QRIS", number="1784879683927", line='htmlFooter":"\\u003ch1 style=\\"text-align: center;\\">KU'),
        ],
        "qris": [],
        "va": [
            _row(number="665385596943", line="var=665385596943"),
            _row(number="676453543141", line='varId": "676453543141'),
        ],
    }
    out = _verified_payments(pays)
    assert out == {"banks": [], "ewallets": [], "qris": [], "va": []}


def test_verified_payments_keeps_a_real_deposit_row():
    pays = {
        "banks": [_row(bank="BCA", number="1234567890", name="PT SUMBER REJEKI",
                       line="BCA 1234567890 a/n PT SUMBER REJEKI")],
        "ewallets": [_row(wallet="DANA", number="081234567890", name="",
                          line="DANA 081234567890")],
        "qris": [_row(nmid="ID1234567890123456", line="QRIS ID1234567890123456")],
        "va": [_row(number="8808123456789012", line="Virtual Account BCA 8808123456789012")],
    }
    out = _verified_payments(pays)
    assert out["banks"] and out["banks"][0]["number"] == "1234567890"
    # A DANA/OVO/GOPAY account really is a mobile number: keeping it is honest,
    # while a bank row with an 08 number stays rejected (test above).
    assert out["ewallets"] and out["ewallets"][0]["number"] == "081234567890"
    assert out["qris"] and out["qris"][0]["nmid"] == "ID1234567890123456"
    assert out["va"] and out["va"][0]["number"] == "8808123456789012"


def test_label_far_from_number_is_rejected():
    line = ("BCA" + " " + "promosi bonus new member setiap hari tanpa potongan " * 3
            + " 1234567890")
    pays = {"banks": [_row(bank="BCA", number="1234567890", line=line)], "ewallets": [], "qris": [], "va": []}
    assert _verified_payments(pays)["banks"] == []

"""Tests for arena303.accuracy — payment extraction + candidate discovery.

These encode the judgement calls the accuracy layer is allowed to make:
a label can bind to the number on its own row or the next cell-line, an
unlabelled number is dropped, a VA with a known gateway prefix is surfaced
separately, and a page with no instruments yields empty groups (never a
guess).
"""
from __future__ import annotations

import json

from arena303.accuracy import (
    candidate_payment_urls,
    extract_payment_instruments,
    payments_any,
    strip_visible_text,
)


DEPOSIT_TABLE = """
<html><body><h2>DEPOSIT</h2>
<table>
<tr><td>BCA</td><td>1234567890</td><td>a/n PT HOKI MAKMUR</td></tr>
<tr><td>BRI</td><td>0987 6543 2109</td><td>atas nama BUDI</td></tr>
<tr><td>MANDIRI</td><td>1300023344555</td></tr>
<tr><td>DANA</td><td>081234567890</td><td>a/n SITI</td></tr>
<tr><td>GOPAY</td><td>081298765432</td></tr>
<tr><td>QRIS NMID</td><td>ID1024325678901</td></tr>
<tr><td>VA BCA</td><td>8808123456789012</td></tr>
</table>
<p>Minimal deposit Rp 10.000. Jam operasional 00.00 - 23.59</p>
</body></html>
"""


def test_strip_preserves_rows():
    text = strip_visible_text(DEPOSIT_TABLE)
    assert "BCA" in text and "1234567890" in text
    assert "BRI" in text and "098765432109".replace(" ", "") in text.replace(" ", "")
    assert "PT HOKI MAKMUR" in text


def test_banks_and_ewallets_bind_locally():
    pay = extract_payment_instruments(strip_visible_text(DEPOSIT_TABLE))
    banks = {b["bank"]: b["number"] for b in pay["banks"]}
    assert banks.get("BCA") == "1234567890"
    assert "BRI" in banks
    wallets = {w["wallet"]: w["number"] for w in pay["ewallets"]}
    assert wallets.get("DANA") == "081234567890"
    assert wallets.get("GOPAY") == "081298765432"
    assert pay["qris"] and pay["qris"][0]["nmid"].startswith("ID")


def test_no_guess_on_plain_text():
    pay = extract_payment_instruments("Ukuran 12 inch. Hub 081122334455. RTP 98.7%")
    assert not payments_any(pay)
    assert pay == {"banks": [], "ewallets": [], "qris": [], "va": []}


def test_candidate_urls_filters_navigation():
    home = ('<a href="/deposit">Deposit</a><a href="/tentang">Tentang</a>'
            '<a href="https://example.com/isi-saldo">Isi Saldo</a>'
            '<a href="javascript:void(0)">x</a>')
    urls = candidate_payment_urls(home, "https://x.test/")
    assert any("/deposit" in u for u in urls)
    assert any("isi-saldo" in u for u in urls)
    assert not any("tentang" in u for u in urls)
    assert not any("javascript" in u for u in urls)


def test_jsonl_roundtrip_is_plain_data(tmp_path):
    p = tmp_path / "enriched.jsonl"
    p.write_text(json.dumps({"url": "https://a.test", "status": 200}) + "\n", encoding="utf-8")
    from arena303.accuracy import load_enriched
    rows = load_enriched(p)
    assert rows and rows[0]["url"] == "https://a.test"

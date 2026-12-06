"""Evidence-page gate — a claim must cite a page that actually shows the evidence.

The failure this locks down is subtle: the underlying fact can be true while
`evidence_page` points at a page that does not carry it. Section anchors caused
that. `EVID_FINGERPRINT` pointed at the cluster section while the Server column
sits on the active-evidence page; `LINK_ALT` pointed at the cluster section
while mirrors were never rendered at all; `ADS_*` pointed at a heading whose
paragraph had flowed to the next page. A reviewer checking page 3 for the
tracker line found a host table instead.

So page numbers are now resolved from the rendered text, and a claim whose
evidence is on no page is dropped. These tests hold both halves:

- resolve_claim_pages() drops an unsupported claim instead of guessing page 1;
- a real dossier's claims are re-verified with pypdf alone, by a check that
  shares no code with the renderer.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from arena303.dossier import resolve_claim_pages

DATA = Path(__file__).resolve().parent.parent / "arena303" / "data"

PAGES = [
    "Dossier Temuan - Hackathon 303\nSeed domain: contoh.test\nKelas sinyal: favicon, tracker",
    "2. Bukti situs aktif saat diperiksa\nDomain HTTP Server Judul\ncontoh.test 200 cloudflare Login",
    "3. Klaster operator dan sinyal\nDomain Kelas sinyal Sinyal\n"
    "a.test favicon, tracker favicon=d41d\nb.test favicon, tracker tracker=gtm\n"
    "c.test favicon, tracker tracker=ga4",
    "5. Jaringan iklan dan pelacak\nPelacak teridentifikasi: fb_pixel:123, tiktok:ABC",
]


def _cluster(**kw):
    base = {"hosts": ["contoh.test"], "size": 3, "independent_classes": ["favicon", "tracker"],
            "signals": {}, "payments": {}, "deep": []}
    base.update(kw)
    return base


def test_unsupported_claim_is_dropped_not_pointed_at_page_one():
    claims = {"EVID_ACTIVE": "active", "KLASTER_SIG1": "cluster", "LINK_ALT": "mirror"}
    pages, dropped = resolve_claim_pages(PAGES, claims, _cluster())
    # LINK_ALT has no mirror table on any page: it must not survive.
    assert "LINK_ALT" not in pages
    assert dropped["LINK_ALT"] == "evidence not found on any rendered page"
    assert pages["EVID_ACTIVE"] == 2
    assert pages["KLASTER_SIG1"] == 3


def test_claim_points_at_the_page_holding_its_own_evidence():
    claims = {"EVID_FINGERPRINT": "active", "ADS_NETWORK": "ads", "ADS_AUDIT": "ads"}
    pages, dropped = resolve_claim_pages(PAGES, claims, _cluster())
    assert dropped == {}
    # The Server column is on page 2, not on the cluster page.
    assert pages["EVID_FINGERPRINT"] == 2
    # The tracker line is page 4; two families are printed there.
    assert pages["ADS_NETWORK"] == 4
    assert pages["ADS_AUDIT"] == 4


def test_single_tracker_family_does_not_earn_the_audit_claim():
    pages = ["", "Pelacak teridentifikasi: gtm:GTM-ABC"]
    resolved, dropped = resolve_claim_pages(pages, {"ADS_AUDIT": "ads"}, _cluster())
    assert resolved == {}
    assert "ADS_AUDIT" in dropped


@pytest.mark.skipif(not (DATA / "clusters.json").exists(), reason="clusters.json is runtime data")
def test_real_dossier_claims_survive_a_second_opinion(tmp_path):
    """Build one dossier, then verify every claim with pypdf alone."""
    from pypdf import PdfReader

    from arena303.cli import _evidence_table
    from arena303.dossier import DossierInput, build

    clusters = json.loads((DATA / "clusters.json").read_text())
    cluster = clusters[0]
    di = DossierInput(
        submission_id="TEST-PAGE", team="Niumination", seed_domain=cluster["hosts"][0],
        category="judol", found_at="2026-12-06T01:46:29+07:00", cluster=cluster,
        evidence=_evidence_table(), actions=[], ai_used=None, tools_used=None,
    )
    result = build(di, tmp_path / "unit")
    claims = json.loads((tmp_path / "unit" / "claims.json").read_text())["claims"]
    assert claims, "a real cluster must yield at least one claim"
    pages = [(p.extract_text() or "") for p in PdfReader(result["pdf"]).pages]

    def low(text: str) -> str:
        return re.sub(r"\s+", " ", text).lower()

    for claim in claims:
        code, page = claim["item_code"], claim["evidence_page"]
        assert 1 <= page <= len(pages), f"{code} cites page {page} of {len(pages)}"
        text = pages[page - 1]
        if code == "EVID_FINGERPRINT":
            assert "server" in low(text), f"{code} cites page {page} with no Server column"
        if code == "LINK_ALT":
            assert "link alternatif" in low(text), f"{code} cites page {page} with no mirror table"
        if code == "ADS_NETWORK":
            assert "pelacak teridentifikasi" in low(text), f"{code} cites page {page} with no tracker line"

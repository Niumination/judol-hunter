"""Claim selection must maximize points under the 20-point cap.

The old greedy pass took the first subset that fit, so adding EVID_BASIC (1)
pushed ADS_AUDIT (3) past the cap and every unit silently dropped 20 -> 18.
"""
from arena303.dossier import ITEMS, select_claims


def _full_pool() -> dict[str, str]:
    return {
        "EVID_BASIC": "cover",
        "EVID_ACTIVE": "active",
        "EVID_KEYWORD": "keyword",
        "EVID_FINGERPRINT": "active",
        "KLASTER_SIG1": "cluster",
        "KLASTER_SIG2": "cluster",
        "KLASTER_3": "cluster",
        "KLASTER_10": "cluster",
        "LINK_ALT": "mirror",
        "ADS_NETWORK": "ads",
        "ADS_AUDIT": "ads",
    }


def test_points_are_maximized_not_first_fit() -> None:
    chosen = select_claims(_full_pool())
    total = sum(ITEMS[k][0] for k in chosen)
    assert total == 20, f"expected the cap reached, got {total}: {sorted(chosen)}"


def test_three_point_claim_beats_one_point_claim() -> None:
    chosen = select_claims(_full_pool())
    assert "ADS_AUDIT" in chosen
    assert "ADS_NETWORK" in chosen
    # EVID_BASIC is worth 1 and depends on an image; the 3-point text claim wins.
    assert "EVID_BASIC" not in chosen


def test_pool_that_fits_is_kept_whole() -> None:
    pool = {"EVID_ACTIVE": "active", "KLASTER_SIG1": "cluster"}
    assert select_claims(pool) == pool


def test_never_exceeds_cap() -> None:
    chosen = select_claims(_full_pool())
    assert sum(ITEMS[k][0] for k in chosen) <= 20


def test_screenshot_claim_is_last_in_tie_break() -> None:
    # Both subsets total 20; the text-only one must win.
    pool = _full_pool()
    chosen = select_claims(pool)
    assert "EVID_BASIC" not in chosen
    assert "EVID_FINGERPRINT" in chosen and "LINK_ALT" in chosen

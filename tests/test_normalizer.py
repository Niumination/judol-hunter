"""Exhaustive unit tests for exact 1:1 imphnen.dev URL normalization & validation rules."""

import pytest

from src.normalizer import NormalizationError, extract_root_domain, normalize_url


class TestOfficialImphnenExamples:
    """Exact examples listed on https://imphnen.dev/hackaton-anti-judol/info#duplikat."""

    def test_strip_https_www_uppercase_trailing_slash(self):
        n = normalize_url("https://www.TokoBudi.id/")
        assert n.canonical_key == "tokobudi.id"
        assert n.submit_url == "https://tokobudi.id"
        assert n.root_domain == "tokobudi.id"

    def test_bare_domain(self):
        n = normalize_url("tokobudi.id")
        assert n.canonical_key == "tokobudi.id"
        assert n.submit_url == "https://tokobudi.id"

    def test_strip_http_query_fragment(self):
        n = normalize_url("http://TOKOBUDI.id/?utm=ig#promo")
        assert n.canonical_key == "tokobudi.id"
        assert n.submit_url == "http://tokobudi.id"

    def test_preserve_path(self):
        n = normalize_url("tokobudi.id/produk")
        assert n.canonical_key == "tokobudi.id/produk"
        assert n.submit_url == "https://tokobudi.id/produk"

    def test_path_is_case_sensitive(self):
        n1 = normalize_url("https://tokobudi.id/Produk/")
        n2 = normalize_url("https://tokobudi.id/produk/")
        assert n1.canonical_key == "tokobudi.id/Produk"
        assert n2.canonical_key == "tokobudi.id/produk"
        assert n1.canonical_key != n2.canonical_key

    def test_subdomain_preserved(self):
        n1 = normalize_url("blog.tokobudi.id")
        n2 = normalize_url("tokobudi.id")
        assert n1.canonical_key == "blog.tokobudi.id"
        assert n1.canonical_key != n2.canonical_key
        assert n1.root_domain == "tokobudi.id"

    def test_www_on_subdomain_stripped(self):
        n = normalize_url("https://www.m.Slot88.xyz/daftar/")
        assert n.canonical_key == "m.slot88.xyz/daftar"


class TestValidationRejections:
    @pytest.mark.parametrize(
        "bad_url",
        [
            "",
            "   ",
            "ftp://slot88.xyz",
            "javascript:alert(1)",
            "mailto:admin@slot88.xyz",
            "https://slot88.xyz:8080/login",
            "http://slot88.xyz:80/",
            "https://user:pass@slot88.xyz/",
            "https://admin@slot88.xyz/",
            "http://127.0.0.1/slot",
            "https://192.168.1.1",
            "https://8.8.8.8/",
            "http://[::1]/",
            "https://[2001:db8::1]/slot",
            "http://localhost/judol",
            "https://sub.localhost/test",
            "http://intranet.local",
            "http://2130706433/",
            "nodotdomain",
            "https://bad domain.com/a",
            "https://slot88.xyz/" + ("a" * 305),
        ],
    )
    def test_rejects_invalid_imphnen_entries(self, bad_url):
        with pytest.raises(NormalizationError):
            normalize_url(bad_url)

    def test_wildcard_stripping_for_ct_logs(self):
        n = normalize_url("*.slotgacor88.xyz", allow_wildcard_strip=True)
        assert n.canonical_key == "slotgacor88.xyz"


class TestIndonesianSLDExtraction:
    def test_id_slds(self):
        assert extract_root_domain("sub.kampus.ac.id") == "kampus.ac.id"
        assert extract_root_domain("portal.desa.go.id") == "desa.go.id"
        assert extract_root_domain("slot88.my.id") == "slot88.my.id"
        assert extract_root_domain("a.b.pages.dev") == "b.pages.dev"
        assert extract_root_domain("link.gacor77.xyz") == "gacor77.xyz"

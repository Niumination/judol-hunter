"""Indonesian Illegal Website Intelligence Engine.

Covers:
1. Safe/Protected Domain Allowlist (official banks, fintechs, gov, news, big tech)
2. Bio-Aggregator & Shortener detection (for recursive target harvesting)
3. Fast Domain-Level Candidate Scoring (for CertStream / crt.sh / NRD streams)
4. Deep Page-Level Content Heuristic Scoring (Judol, Pinjol Ilegal, Phishing ID, Scam ID)
5. Komdigi/TrustPositif blockpage & Parked/Error page detection
6. Priority Tiering (Tier 1 = 00:00 Blitz, Tier 2 = Wave 2, Tier 3 = Review/Injected)
7. Curated Indonesian OSINT Dork Templates
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Tuple

from src.normalizer import NormalizedURL, extract_root_domain


# =============================================================================
# 1. SAFE / PROTECTED DOMAINS (NEVER REPORT THESE!)
# =============================================================================

SAFE_ROOT_DOMAINS = frozenset({
    # Competition & AI
    "imphnen.dev", "netraruntime.com", "netra.sh", "deepseek.com", "openai.com",
    "anthropic.com", "amd.com", "huggingface.co",
    # Global Big Tech / Cloud / Social / Infra
    "google.com", "google.co.id", "googleapis.com", "gstatic.com", "googleusercontent.com",
    "youtube.com", "youtu.be", "facebook.com", "fb.com", "fbcdn.net", "messenger.com",
    "instagram.com", "cdninstagram.com", "threads.net", "whatsapp.com", "wa.me",
    "tiktok.com", "twitter.com", "x.com", "t.co", "telegram.org", "t.me",
    "discord.com", "discord.gg", "reddit.com", "linkedin.com", "pinterest.com",
    "github.com", "githubusercontent.com", "gitlab.com", "bitbucket.org",
    "stackoverflow.com", "stackexchange.com", "npmjs.com", "pypi.org",
    "cloudflare.com", "cloudflareinsights.com", "amazonaws.com", "aws.amazon.com",
    "azure.com", "microsoft.com", "live.com", "office.com", "bing.com",
    "apple.com", "icloud.com", "mozilla.org", "wikipedia.org", "wikimedia.org",
    "medium.com", "substack.com", "quora.com", "wordpress.org", "w3.org",
    "schema.org", "iana.org", "icann.org", "letsencrypt.org", "digicert.com",
    "sectigo.com", "godaddy.com", "namecheap.com", "porkbun.com", "hostinger.com",
    "niagahoster.co.id", "domainer.id", "rumahweb.com", "idcloudhost.com",
    "biznetgio.com", "digitalocean.com", "linode.com", "vultr.com", "hetzner.com",
    "vercel.com", "netlify.com", "supabase.com", "stripe.com", "paypal.com",
    "spotify.com", "netflix.com", "zoom.us", "canva.com", "figma.com", "notion.so",
    "dropbox.com", "box.com", "mega.nz", "archive.org", "urlscan.io", "crt.sh",
    "virustotal.com", "abuse.ch", "openphish.com", "phishtank.org",
    # Official Indonesian Banks & Regulated Financial / E-Wallet / E-Commerce
    "bca.co.id", "klikbca.com", "mybca.bca.co.id", "bri.co.id", "bankmandiri.co.id",
    "bni.co.id", "bankbsi.co.id", "btn.co.id", "cimbniaga.co.id", "danamon.co.id",
    "permatabank.com", "ocbc.id", "ocbcnisp.com", "panin.co.id", "bankmega.com",
    "maybank.co.id", "uob.co.id", "hsbc.co.id", "dbs.com", "bankjago.com", "jago.com",
    "seabank.co.id", "bankneo.co.id", "allo.co.id", "allobank.com", "blu.id",
    "bcadigital.co.id", "bankbjb.co.id", "bankdki.co.id", "bankjatim.co.id",
    "bankjateng.co.id", "bankaceh.co.id", "bi.go.id", "ojk.go.id", "lps.go.id",
    "dana.id", "ovo.id", "gopay.co.id", "gojek.com", "grab.com", "linkaja.id",
    "shopeepay.co.id", "shopee.co.id", "tokopedia.com", "bukalapak.com",
    "blibli.com", "lazada.co.id", "zalora.co.id", "traveloka.com", "tiket.com",
    "pegadaian.co.id", "kredivo.com", "akulaku.com", "homecredit.co.id",
    "indodax.com", "tokocrypto.com", "pintu.co.id", "bibit.id", "stockbit.com",
    "ajaib.co.id", "bareksa.com", "pluang.com", "flip.id", "xendit.co", "midtrans.com",
    # Official Indonesian BUMN / Telco / Logistics
    "pln.co.id", "pertamina.com", "telkom.co.id", "telkomsel.com", "indosatooredoo.com",
    "ioh.co.id", "xl.co.id", "smartfren.com", "indihome.co.id", "kai.id",
    "garuda-indonesia.com", "posindonesia.co.id", "jne.co.id", "jet.co.id",
    "sicepat.com", "anteraja.id", "tiki.id", "lionparcel.com", "jntexpress.id",
    # Major Indonesian & Global News / Media (prevent news articles about judol!)
    "detik.com", "kompas.com", "kompas.id", "kompas.tv", "tribunnews.com",
    "liputan6.com", "cnnindonesia.com", "cnbcindonesia.com", "tempo.co",
    "antaranews.com", "suara.com", "merdeka.com", "viva.co.id", "okezone.com",
    "sindonews.com", "inews.id", "kumparan.com", "idntimes.com", "katadata.co.id",
    "bisnis.com", "kontan.co.id", "republika.co.id", "jawapos.com",
    "mediaindonesia.com", "tirto.id", "narasi.tv", "metrotvnews.com",
    "tvonenews.com", "beritasatu.com", "jpnn.com", "pikiran-rakyat.com",
    "grid.id", "kapanlagi.com", "fimela.com", "bola.net", "bola.com",
    "bbc.com", "reuters.com", "bloomberg.com", "theguardian.com", "nytimes.com",
    "cna.asia", "channelnewsasia.com", "straitstimes.com",
    # Indonesian Job / Education / Legal Portals
    "kaskus.co.id", "brain.co.id", "ruangguru.com", "glints.com", "jobstreet.co.id",
    "kalibrr.com", "hukumonline.com", "halodoc.com", "alodokter.com",
})

# Official Indonesian institutional suffixes (ONLY flagged as judol_injected if sub-path has strong gambling!)
INSTITUTIONAL_ID_SUFFIXES = (".go.id", ".ac.id", ".sch.id", ".desa.id", ".mil.id", ".ponpes.id")

# Bio-aggregators & URL shorteners -> expand/harvest their targets instead of blindly reporting root
AGGREGATOR_ROOT_DOMAINS = frozenset({
    "heylink.me", "linktr.ee", "lynk.id", "bio.link", "beacons.ai", "taplink.cc",
    "desty.page", "s.id", "bit.ly", "tinyurl.com", "cutt.ly", "rebrand.ly",
    "shorturl.at", "rb.gy", "t.ly", "is.gd", "gg.gg", "me-qr.com", "campsite.bio",
    "msha.ke", "znap.link", "solo.to", "instabio.cc", "lnk.bio", "shor.by",
    "hoo.be", "allmylinks.com", "linkin.bio", "bio.site", "linkr.bio", "bento.me",
    "milkshake.app", "snipfeed.co", "biolinky.co", "linktree.com", "tiny.cc",
    "ow.ly", "buff.ly", "short.io", "bl.ink", "v.gd", "clck.ru", "urlz.fr",
})

# Cheap / high-abuse TLDs heavily favored by Indonesian judol & phishing operators
SUSPICIOUS_TLDS = frozenset({
    "xyz", "top", "site", "online", "icu", "vip", "cfd", "sbs", "shop", "pro",
    "cyou", "cc", "bet", "win", "fun", "club", "live", "store", "click", "buzz",
    "monster", "quest", "bond", "lol", "pics", "autos", "homes", "boats", "yachts",
    "lat", "rest", "bar", "ink", "mom", "skin", "makeup", "hair", "beauty",
    "digital", "space", "tech", "world", "today", "life", "uno", "bid", "win",
    "pw", "ws", "tk", "ml", "ga", "cf", "gq", "my.id", "biz.id", "web.id",
})


def is_safe_domain(norm: NormalizedURL) -> bool:
    """Return True if domain belongs to a protected legitimate entity (unless injected institutional subpath)."""
    if norm.root_domain in SAFE_ROOT_DOMAINS:
        return True
    # Protect root of institutional .go.id/.ac.id/.sch.id (only sub-paths can be judol_injected)
    if norm.host.endswith(INSTITUTIONAL_ID_SUFFIXES) and not norm.path:
        return True
    return False


def is_institutional_subpath(norm: NormalizedURL) -> bool:
    return norm.host.endswith(INSTITUTIONAL_ID_SUFFIXES) and bool(norm.path)


def is_aggregator_url(norm: NormalizedURL) -> bool:
    return norm.root_domain in AGGREGATOR_ROOT_DOMAINS


# =============================================================================
# 2. DOMAIN-LEVEL CANDIDATE SCORER (FOR FAST REAL-TIME DISCOVERY)
# =============================================================================

# High-precision Indonesian gambling stems (strong standalone indicator in domain name)
JUDOL_STRONG_RE = re.compile(
    r"(?:slot(?:gacor|maxwin|online|resmi|thai|thailand|demo|dana|qris|jp|vip|bet|win|\d{2,4})|"
    r"gacor(?:\d{1,4}|slot|maxwin|vip|pro|win|bet|jp)?|"
    r"maxwin(?:\d{1,4}|slot|vip)?|"
    r"togel(?:\d{1,4}|online|resmi|hk|sgp|sdy|macau|jp|vip|up|cc|win)?|"
    r"toto(?:4d|macau|sgp|hk|sdy|slot|bet|win|jp|resmi|\d{2,4})|"
    r"(?:bandar|situs|agen|raja|dewa|boss?|bos|indo|garuda|nusantara|hoki|cuan|jp|jpmax|petir|zeus|kakek|olympus|mahjong|scatter|rtp|mpo|idn|pay|infini|nexus|pkv|domino|qq|sbobet|bola|parlay|casino|judi|judol)"
    r"(?:slot|togel|toto|gacor|maxwin|4d|88|77|99|138|168|188|288|303|338|365|388|500|777|888|999|5000|bet|win|play|vip|poker|qq|jp)|"
    r"(?:slot|togel|toto|gacor|rtp|mpo|pkv|bola|sbobet|judi|bet|win|hoki|cuan|jp|depo|wd|zeus|olympus|mahjong|scatter|pragmatic|pgsoft)"
    r"[-_]?(?:\d{2,4}|vip|pro|id|indo|resmi|official|alternatif|login|daftar|link|live)|"
    r"link[-_]?alternatif[-_]?[a-z0-9]{2,}|"
    r"rtp[-_]?(?:live|slot|gacor)[a-z0-9-]*|"
    r"[a-z]{3,14}(?:4d|88|77|99|138|168|188|303|388|777|888|5000)(?:slot|togel|toto|bet|win|vip|gacor|login|daftar|link|alt)?$)",
    re.IGNORECASE,
)

# Secondary gambling keywords (need combination or suspicious TLD)
JUDOL_MEDIUM_RE = re.compile(
    r"(?:slot|gacor|maxwin|togel|totomacau|keluaran(?:hk|sgp|sdy)|prediksi(?:hk|sgp|sdy)|"
    r"rtpslot|rtplive|pragmatic|pgsoft|spadegaming|habanero|idnpoker|idnplay|idnslot|"
    r"nexusengine|pay4d|infini88|sbobet|parlay|mixparlay|taruhan|judibola|judionline|"
    r"judol|casinoonline|livecasino|dominoqq|bandarqq|pkvgames|kakekzeus|gateofolympus|"
    r"mahjongways|starlightprincess|spaceman|scatterhitam|depo5k|depo10k|depoqris|slotqris|slotdana)",
    re.IGNORECASE,
)

# Indonesian Phishing (Impersonating Indonesian Banks, E-Wallets, Gov, Bansos, Utilities)
PHISHING_ID_BRANDS_RE = re.compile(
    r"(?:brimo|bankbri|bri[-_]?(?:poin|gebyar|festival|undian|tarif|verif|klaim|update|bantuan)|"
    r"mybca|klikbca|bca[-_]?(?:gebyar|undian|hadiah|tarif|verif|klaim|mobile|poin)|"
    r"livin[-_]?mandiri|bankmandiri|mandiri[-_]?(?:gebyar|undian|hadiah|tarif|verif|klaim|poin)|"
    r"wondr[-_]?bni|bni[-_]?(?:gebyar|undian|hadiah|tarif|verif|klaim|mobile|poin)|"
    r"bsi[-_]?(?:mobile|gebyar|undian|hadiah|tarif|verif|klaim)|"
    r"dana[-_]?(?:kaget|klaim|hadiah|verif|cair|gratis|bantuan|dompet|resmi)|"
    r"ovo[-_]?(?:klaim|hadiah|verif|poin|cair)|gopay[-_]?(?:klaim|hadiah|verif|cair)|"
    r"bansos|kemensos|cekbansos|dtks|pkh[-_]?blt|blt[-_]?(?:dana|bansos|subsidi|cair)|"
    r"prakerja|bpjs[-_]?(?:kesehatan|ketenagakerjaan|bantuan|klaim|verif|cair)|"
    r"coretax|djponline|pajak[-_]?(?:go|verif|refund|klaim)|"
    r"etle[-_]?(?:polri|tilang|korlantas)|tilang[-_]?(?:online|polri|etle|cek)|"
    r"gebyar[-_]?(?:hadiah|undian|bank|bri|bca|bni|mandiri|bsi|dana|pegadaian)|"
    r"undian[-_]?(?:berhadiah|bank|bri|bca|bni|mandiri|bsi|pegadaian|telkomsel)|"
    r"pegadaian[-_]?(?:hadiah|undian|lelang|online)|"
    r"pln[-_]?(?:subsidi|token|gratis|bantuan)|"
    r"cpns[-_]?(?:resmi|daftar|bkn|kemenkumham)|loker[-_]?(?:bumn|pertamina|pln|bri|bca|freeport)|"
    r"posindonesia[-_]?(?:cek|paket|tracking)|jne[-_]?(?:paket|tracking|klaim)|jnt[-_]?(?:paket|klaim)|"
    r"subsidi[-_]?(?:bbm|pln|listrik|pemerintah|bantuan)|"
    r"tarif[-_]?(?:baru|transaksi|transfer)[-_]?(?:bri|bca|bni|mandiri|bsi|bank))",
    re.IGNORECASE,
)

# Pinjol Ilegal (Unlicensed online loans Indonesia)
PINJOL_ID_RE = re.compile(
    r"(?:pinjol|pinjam(?:an)?[-_]?(?:online|cepat|kilat|tunai|dana|uang|langsung|cair|tanpa)|"
    r"dana[-_]?(?:cepat|kilat|tunai|pinjam|cair|darurat|instan|mudah|segar)|"
    r"tunai[-_]?(?:cepat|kilat|cair|instan|ku|kita|mudah)|"
    r"kredit[-_]?(?:cepat|kilat|cair|instan|tanpa|mudah|online)|"
    r"uang[-_]?(?:cepat|kilat|cair|tunai|instan)|"
    r"cair[-_]?(?:cepat|kilat|langsung|tanpa|mudah)|"
    r"koperasi[-_]?(?:simpan[-_]?pinjam|dana|cepat|online|cair))",
    re.IGNORECASE,
)

# General Indonesian Scam patterns
SCAM_ID_RE = re.compile(
    r"(?:giveaway[-_]?(?:indo|resmi|dana|uang|iphone|hadiah)|"
    r"klaim[-_]?(?:hadiah|saldo|dana|bonus|subsidi|bantuan|vocher|voucher)|"
    r"investasi[-_]?(?:profit|cuan|harian|cepat|resmi|syariah|ojk)|"
    r"trading[-_]?(?:profit|cuan|otomatis|harian|indo)|"
    r"tebus[-_]?murah|lelang[-_]?(?:beacukai|bea[-_]?cukai|pegadaian|murah|sitaan))",
    re.IGNORECASE,
)

# Avoid noisy generic false positives in domain matching (e.g. non-ID tech words)
DOMAIN_NOISE_RE = re.compile(
    r"(?:^(?:mail|smtp|imap|pop3|autodiscover|cpanel|webmail|ns\d+|dns\d+|mx\d+|ftp|vpn|cdn|static|assets|img|images|api|dev|staging|test|status)\.|"
    r"timeslot|slotcar|sloth|mailslot|slots-machine-history|prototype|autoto|phototo|kyoto|toronto|risotto|"
    r"motorcycle|motorola|motor|toyota|barbershop|workshop|photoshop|bookshop|webshop)",
    re.IGNORECASE,
)


@dataclass
class DomainAssessment:
    score: int
    category: str
    matched_signals: List[str] = field(default_factory=list)


def score_domain_candidate(norm: NormalizedURL) -> DomainAssessment:
    """Fast domain/path heuristic score (0-100) BEFORE making any HTTP request."""
    if is_safe_domain(norm):
        return DomainAssessment(0, "benign", ["safe_allowlist"])

    if is_aggregator_url(norm):
        # Aggregators with suspicious path get flagged as aggregator for link harvesting
        target = f"{norm.host}{norm.path}".lower()
        if JUDOL_MEDIUM_RE.search(target) or PHISHING_ID_BRANDS_RE.search(target) or PINJOL_ID_RE.search(target):
            return DomainAssessment(65, "aggregator", ["bio_aggregator_suspicious"])
        return DomainAssessment(0, "aggregator", ["bio_aggregator_neutral"])

    target = f"{norm.host}{norm.path}".lower()
    if DOMAIN_NOISE_RE.search(norm.host):
        # Still check if path itself has strong Indonesian gambling injection
        if not (norm.path and (JUDOL_STRONG_RE.search(norm.path) or PHISHING_ID_BRANDS_RE.search(norm.path))):
            return DomainAssessment(0, "benign", ["domain_noise"])

    score = 0
    signals: List[str] = []
    category = "unknown"

    # Check phishing Indonesia (very high signal on non-official domains!)
    phish_matches = PHISHING_ID_BRANDS_RE.findall(target)
    if phish_matches:
        score += 55 + min(20, (len(set(phish_matches)) - 1) * 10)
        signals.extend([f"dom_phish:{m}" for m in list(dict.fromkeys(phish_matches))[:4]])
        category = "phishing_id"

    # Check pinjol ilegal
    pinjol_matches = PINJOL_ID_RE.findall(target)
    if pinjol_matches:
        score += 50 + min(20, (len(set(pinjol_matches)) - 1) * 10)
        signals.extend([f"dom_pinjol:{m}" for m in list(dict.fromkeys(pinjol_matches))[:4]])
        if category == "unknown":
            category = "pinjol_ilegal"

    # Check judol strong
    judol_strong = JUDOL_STRONG_RE.findall(target)
    if judol_strong:
        score += 55 + min(20, (len(set(judol_strong)) - 1) * 10)
        signals.extend([f"dom_judol_strong:{m}" for m in list(dict.fromkeys(judol_strong))[:4]])
        category = "judol_injected" if is_institutional_subpath(norm) else "judol"
    else:
        judol_med = JUDOL_MEDIUM_RE.findall(target)
        if judol_med:
            uniq = list(dict.fromkeys(judol_med))
            score += 35 + min(25, (len(uniq) - 1) * 15)
            signals.extend([f"dom_judol:{m}" for m in uniq[:4]])
            if category == "unknown":
                category = "judol_injected" if is_institutional_subpath(norm) else "judol"

    # Check scam Indonesia
    scam_matches = SCAM_ID_RE.findall(target)
    if scam_matches:
        score += 45
        signals.extend([f"dom_scam:{m}" for m in list(dict.fromkeys(scam_matches))[:3]])
        if category == "unknown":
            category = "scam_id"

    # Bonus for high-abuse TLD or Indonesian cheap TLD (.my.id, .biz.id, .web.id, .xyz, etc.)
    parts = norm.host.split(".")
    tld1 = parts[-1]
    tld2 = ".".join(parts[-2:]) if len(parts) >= 2 else tld1
    if score > 0 and (tld1 in SUSPICIOUS_TLDS or tld2 in SUSPICIOUS_TLDS):
        score += 12
        signals.append(f"tld:{tld2 if tld2 in SUSPICIOUS_TLDS else tld1}")

    # Bonus for lucky-number pattern typical of ID judol brands (e.g. brand88, brand138, brand777)
    if score > 0 and category in ("judol", "judol_injected"):
        if re.search(r"(?:4d|77|88|99|123|138|168|188|288|303|338|365|388|500|777|888|999|5000)", norm.host):
            score += 8
            signals.append("judol_lucky_num")

    return DomainAssessment(min(100, score), category, signals)


# =============================================================================
# 3. PAGE-LEVEL VERIFICATION SCORER (BLOCK / PARKED / ILLEGAL CONTENT)
# =============================================================================

KOMDIGI_BLOCK_RE = re.compile(
    r"(?:trustpositif\.kominfo\.go\.id|internetpositif|aduankonten\.id|mercusuar\.uzone\.id|"
    r"situs\s+(?:ini\s+)?diblokir|website\s+blocked\s+by\s+(?:kominfo|komdigi)|"
    r"undang-undang\s+nomor\s+19\s+tahun\s+2016|internet\s+sehat\s+dan\s+aman|"
    r"kementerian\s+komunikasi\s+dan\s+(?:informatika|digital).*diblokir|"
    r"blockpage\.telkomsel|blockpage\.indosat|laman\s+labuh|nawala)",
    re.IGNORECASE,
)

PARKED_OR_ERROR_RE = re.compile(
    r"(?:sedoparking|bodis\.com|afternic\.com|hugedomains\.com|dan\.com/buy-domain|"
    r"this\s+domain\s+(?:is\s+)?for\s+sale|buy\s+this\s+domain|domain\s+name\s+is\s+for\s+sale|"
    r"domain\s+(?:has\s+)?expired|domain\s+parked|parked\s+free,\s+courtesy\s+of|"
    r"account\s+suspended|this\s+account\s+has\s+been\s+suspended|"
    r"cgi-sys/defaultwebpage|default\s+web\s+site\s+page|apache2?\s+ubuntu\s+default\s+page|"
    r"welcome\s+to\s+nginx!|index\s+of\s+/|website\s+coming\s+soon|under\s+construction|"
    r"error\s+52[0-6]|error\s+1001|error\s+1016|origin\s+is\s+unreachable|"
    r"this\s+site\s+can['’]t\s+be\s+reached|there\s+is\s+nothing\s+here,\s+yet|"
    r"404\s+not\s+found|page\s+not\s+found|halaman\s+tidak\s+ditemukan|sorry,\s+you\s+have\s+been\s+blocked)",
    re.IGNORECASE,
)

# Anti-false-positive patterns: Indonesian news / educational / government articles ABOUT judol/pinjol
NEWS_OR_EDUCATIONAL_RE = re.compile(
    r"(?:polisi\s+(?:menangkap|bongkar|ungkap)|bareskrim|polda\s+metro|komdigi\s+(?:memblokir|blokir)|"
    r"kominfo\s+(?:memblokir|blokir)|satgas\s+(?:judi|pasti)|ppatk|bahaya\s+judi\s+online|"
    r"dampak\s+judi\s+online|cara\s+(?:melaporkan|berhenti|menghindari)\s+(?:judi|judol|pinjol)|"
    r"daftar\s+pinjol\s+(?:resmi|legal)\s+ojk|waspada\s+(?:penipuan|phishing|pinjol\s+ilegal)|"
    r"baca\s+juga\s*:|artikel\s+terkait|redaksi|wartawan|reporter|jurnalis|"
    r"hak\s+cipta.*(?:kompas|detik|tribun|tempo|antara|liputan6|cnn)|"
    r"wikipedia,\s+ensiklopedia\s+bebas|jurnal\s+ilmiah|abstrak\s*:)",
    re.IGNORECASE,
)

# --- Strong Page Signals: JUDOL INDONESIA ---
PAGE_JUDOL_SIGNALS: List[Tuple[str, re.Pattern, int]] = [
    ("slot_gacor", re.compile(r"\bslot\s+gacor\b", re.I), 26),
    ("maxwin", re.compile(r"\b(?:maxwin|gampang\s+maxwin|anti\s+rungkad|rungkad|jp\s+pause|jackpot\s+besar)\b", re.I), 22),
    ("rtp_live", re.compile(r"\b(?:rtp\s+live|rtp\s+slot|bocoran\s+rtp|pola\s+gacor|pola\s+slot)\b", re.I), 24),
    ("togel_id", re.compile(r"\b(?:togel\s+(?:online|hongkong|singapore|sidney|sydney|macau|hk|sgp|sdy)|toto\s+macau|keluaran\s+(?:hk|sgp|sdy|macau)|bandar\s+togel|pasaran\s+togel|prediksi\s+togel)\b", re.I), 26),
    ("providers_judol", re.compile(r"\b(?:pragmatic\s+play|pg\s+soft|habanero|spadegaming|joker123|microgaming|nolimit\s+city|idn\s+play|idn\s+poker|sbobet|cq9|jili\s+slot)\b", re.I), 22),
    ("games_judol", re.compile(r"\b(?:gates?\s+of\s+olympus|mahjong\s+ways|starlight\s+princess|sweet\s+bonanza|kakek\s+zeus|wild\s+bandito|spaceman|scatter\s+hitam)\b", re.I), 20),
    ("depo_wd_id", re.compile(r"\b(?:minimal\s+deposit|min\.?\s*depo|deposit\s+(?:pulsa|dana|qris|ovo|gopay)|depo\s+\d+k|withdraw\s+(?:cepat|kilat)|proses\s+(?:depo|wd)|bonus\s+new\s+member|bonus\s+rollingan|bonus\s+cashback|turnover|to\s+kecil)\b", re.I), 22),
    ("cta_judol", re.compile(r"\b(?:link\s+alternatif|daftar\s+slot|login\s+slot|situs\s+judi|situs\s+slot|agen\s+slot|bandar\s+slot|judi\s+online|taruhan\s+bola|mix\s+parlay|live\s+casino|slot\s+terpercaya|slot\s+resmi|slot\s+terbaik)\b", re.I), 22),
    ("payment_id_cluster", re.compile(r"(?=.*(?:bca|bri|bni|mandiri))(?=.*(?:dana|ovo|gopay|qris))", re.I | re.S), 14),
    ("livechat_daftar", re.compile(r"(?=.*(?:daftar|register))(?=.*(?:login|masuk))(?=.*(?:live\s*chat|whatsapp|telegram|rtp|promo|bonus))", re.I | re.S), 12),
]

# --- Strong Page Signals: PHISHING INDONESIA ---
PAGE_PHISHING_SIGNALS: List[Tuple[str, re.Pattern, int]] = [
    ("phish_bank_impersonation", re.compile(r"\b(?:brimo|bank\s+bri|mybca|bca\s+mobile|livin['’]?\s+by\s+mandiri|bank\s+mandiri|bni\s+mobile|wondr\s+by\s+bni|bsi\s+mobile|bank\s+syariah\s+indonesia)\b", re.I), 24),
    ("phish_ewallet_impersonation", re.compile(r"\b(?:dana\s+kaget|saldo\s+dana\s+gratis|klaim\s+dana|ovo\s+cash|gopay\s+gratis|shopeepay\s+gratis)\b", re.I), 26),
    ("phish_gov_bansos", re.compile(r"\b(?:cek\s+bansos|bansos\s+kemensos|bantuan\s+sosial|program\s+keluarga\s+harapan|pkh\s+tahap|blt\s+mitigasi|kartu\s+prakerja|bpjs\s+kesehatan|bpjs\s+ketenagakerjaan|subsidi\s+pemerintah|etle\s+polri|surat\s+tilang|coretax|direktorat\s+jenderal\s+pajak)\b", re.I), 22),
    ("phish_lure", re.compile(r"\b(?:gebyar\s+(?:undian|hadiah|festival)|kupon\s+undian|cetak\s+kupon|pemenang\s+undian|perubahan\s+tarif\s+transaksi|tarif\s+transfer\s+baru|konfirmasi\s+tarif|aktivasi\s+ulang|blokir\s+sementara|klaim\s+sekarang|cairkan\s+sekarang)\b", re.I), 26),
    ("phish_credential_harvest", re.compile(r"\b(?:masukkan\s+(?:pin|otp|kode\s+otp|password|kata\s+sandi|nomor\s+kartu|saldo\s+akhir|no\.?\s*hp|nomor\s+telegram|kode\s+verifikasi)|saldo\s+terakhir|nomor\s+kartu\s+atm|masa\s+berlaku\s+kartu|cvv|kode\s+akses|verifikasi\s+telegram|input\s+nomor\s+whatsapp)\b", re.I), 32),
    ("phish_form_hint", re.compile(r"(?:name=[\"'](?:pin|otp|saldo|kartu|atm|cvv|pass|password|nope|nohp|telegram)[\"']|placeholder=[\"'][^\"']*(?:saldo\s+akhir|nomor\s+kartu|masukkan\s+pin|kode\s+otp|nomor\s+telegram)[^\"']*[\"'])", re.I), 30),
]

# --- Strong Page Signals: PINJOL ILEGAL INDONESIA ---
PAGE_PINJOL_SIGNALS: List[Tuple[str, re.Pattern, int]] = [
    ("pinjol_core", re.compile(r"\b(?:pinjaman\s+online|pinjol\s+(?:mudah|cepat|cair|terbaru)|dana\s+tunai\s+cepat|pinjam\s+uang\s+(?:online|cepat)|kredit\s+tanpa\s+agunan\s+online)\b", re.I), 24),
    ("pinjol_redflag", re.compile(r"\b(?:tanpa\s+(?:bi\s+checking|slik|verifikasi\s+wajah|jaminan|ribet|survey)|langsung\s+cair\s+\d+\s+menit|cair\s+dalam\s+5\s+menit|limit\s+(?:hingga|sampai)\s+rp\.?\s*\d+\s*juta|cukup\s+ktp|hanya\s+dengan\s+ktp|data\s+busuk\s+bisa\s+cair|galbay\s+bisa\s+cair|joki\s+pinjol|jasa\s+hapus\s+data\s+pinjol)\b", re.I), 32),
    ("pinjol_apk_wa", re.compile(r"\b(?:download\s+apk|unduh\s+aplikasi|ajukan\s+sekarang|pencairan\s+dana|hubungi\s+cs\s+whatsapp|admin\s+pinjaman)\b", re.I), 18),
]

# --- Strong Page Signals: SCAM INDONESIA ---
PAGE_SCAM_SIGNALS: List[Tuple[str, re.Pattern, int]] = [
    ("scam_investasi", re.compile(r"\b(?:investasi\s+(?:profit\s+harian|pasti\s+untung|cuan\s+harian|titip\s+dana)|titip\s+dana\s+trading|jaminan\s+profit\s+\d+%|profit\s+\d+%\s+per\s+hari|penghasilan\s+tambahan\s+jutaan)\b", re.I), 32),
    ("scam_lelang_apk", re.compile(r"\b(?:lelang\s+(?:bea\s+cukai|barang\s+sitaan|pegadaian\s+online)|hp\s+bm\s+murah|iphone\s+(?:15|16|17)\s+pro\s+max\s+rp\.?\s*[1-3]\.?000|unduh\s+file\s+apk|undangan\s+pernikahan\.apk|resi\s+paket\.apk)\b", re.I), 34),
]


@dataclass
class PageAssessment:
    status_hint: str        # "illegal", "review", "benign", "blocked_komdigi", "parked"
    category: str           # "judol", "judol_injected", "phishing_id", "pinjol_ilegal", "scam_id", "benign"
    score: int              # 0..100
    evidence_tags: List[str] = field(default_factory=list)
    summary_id: str = ""    # Short Indonesian note <= 140 chars


def score_page_content(
    norm: NormalizedURL,
    *,
    final_url: str,
    http_status: int,
    title: str,
    meta_desc: str,
    body_text: str,
    raw_html_snippet: str = "",
    domain_score: int = 0,
    domain_category: str = "unknown",
) -> PageAssessment:
    """Evaluate fetched HTML/text to decide if page is genuinely live Indonesian illegal site."""
    combined_header = f"{final_url}\n{title}\n{meta_desc}".strip()
    combined_all = f"{combined_header}\n{body_text}".strip()

    # 1. Check Komdigi / ISP Block Page first!
    if KOMDIGI_BLOCK_RE.search(combined_all):
        return PageAssessment(
            status_hint="blocked_komdigi",
            category="benign",
            score=0,
            evidence_tags=["komdigi_blocked"],
            summary_id="Halaman blokir Komdigi / TrustPositif / Internet Positif",
        )

    # 2. Check Parked / Suspended / Error page
    if http_status in (404, 410, 451, 500, 502, 503, 504, 520, 521, 522, 523, 524, 525, 526):
        return PageAssessment(
            status_hint="parked",
            category="benign",
            score=0,
            evidence_tags=[f"http_{http_status}"],
            summary_id=f"HTTP error {http_status}",
        )

    # If page body is short and matches parked/error signatures
    if len(body_text.strip()) < 1200 and PARKED_OR_ERROR_RE.search(combined_all):
        return PageAssessment(
            status_hint="parked",
            category="benign",
            score=0,
            evidence_tags=["parked_or_suspended"],
            summary_id="Domain parked / dijual / suspended / error",
        )

    # 3. Check if redirected to a safe domain (e.g. dead scam redirecting to google.com or official bank)
    final_host = ""
    if final_url:
        try:
            from src.normalizer import try_normalize_url
            fn = try_normalize_url(final_url)
            if fn and is_safe_domain(fn):
                return PageAssessment(
                    status_hint="benign",
                    category="benign",
                    score=0,
                    evidence_tags=["redirect_to_safe"],
                    summary_id=f"Redirect ke domain resmi/aman ({fn.root_domain})",
                )
            if fn:
                final_host = fn.host
        except Exception:
            pass

    # 4. Score each illegal category independently
    cat_scores = {"judol": 0, "phishing_id": 0, "pinjol_ilegal": 0, "scam_id": 0}
    cat_tags = {"judol": [], "phishing_id": [], "pinjol_ilegal": [], "scam_id": []}

    for tag, pattern, weight in PAGE_JUDOL_SIGNALS:
        if pattern.search(combined_all):
            cat_scores["judol"] += weight
            cat_tags["judol"].append(tag)

    search_phish_text = f"{combined_all}\n{raw_html_snippet[:4000]}"
    for tag, pattern, weight in PAGE_PHISHING_SIGNALS:
        if pattern.search(search_phish_text):
            cat_scores["phishing_id"] += weight
            cat_tags["phishing_id"].append(tag)

    for tag, pattern, weight in PAGE_PINJOL_SIGNALS:
        if pattern.search(combined_all):
            cat_scores["pinjol_ilegal"] += weight
            cat_tags["pinjol_ilegal"].append(tag)

    for tag, pattern, weight in PAGE_SCAM_SIGNALS:
        if pattern.search(combined_all):
            cat_scores["scam_id"] += weight
            cat_tags["scam_id"].append(tag)

    # Boost from domain-level score (capped so domain name alone cannot auto-approve a blank/unrelated page!)
    if domain_category in ("judol", "judol_injected") and cat_scores["judol"] > 0:
        cat_scores["judol"] += min(20, domain_score // 4)
    elif domain_category == "phishing_id" and cat_scores["phishing_id"] > 0:
        cat_scores["phishing_id"] += min(20, domain_score // 4)
    elif domain_category == "pinjol_ilegal" and cat_scores["pinjol_ilegal"] > 0:
        cat_scores["pinjol_ilegal"] += min(20, domain_score // 4)
    elif domain_category == "scam_id" and cat_scores["scam_id"] > 0:
        cat_scores["scam_id"] += min(18, domain_score // 4)

    # Pick dominant category
    best_cat = max(cat_scores, key=lambda k: cat_scores[k])
    best_score = min(100, cat_scores[best_cat])
    tags = list(cat_tags[best_cat])

    # Special rule for phishing: merely mentioning "BRI" or "BPJS" without lure/credential/suspicious domain isn't phishing!
    if best_cat == "phishing_id":
        has_lure_or_cred = any(t in tags for t in ("phish_lure", "phish_credential_harvest", "phish_form_hint"))
        has_brand = any(t in tags for t in ("phish_bank_impersonation", "phish_ewallet_impersonation", "phish_gov_bansos"))
        if not has_lure_or_cred and domain_category != "phishing_id":
            best_score = min(best_score, 40)
        elif has_brand and has_lure_or_cred:
            best_score = min(100, best_score + 15)
            tags.append("brand_plus_lure")

    # Anti-false-positive penalty for news / educational / anti-judol pages!
    news_hits = NEWS_OR_EDUCATIONAL_RE.findall(combined_all)
    if news_hits:
        penalty = min(65, 30 + len(news_hits) * 15)
        best_score = max(0, best_score - penalty)
        tags.append(f"news_penalty:-{penalty}")

    # Institutional sub-path (.go.id/.ac.id/.sch.id) tagging
    final_category = best_cat
    if best_cat == "judol" and is_institutional_subpath(norm):
        final_category = "judol_injected"
        tags.append("institutional_injected")

    # Special case: minimal JS shell (SPA gambling site with strong domain & title, empty static body)
    if best_score < 45 and domain_score >= 60 and len(body_text.strip()) < 250 and http_status == 200:
        # Often a React/Vue SPA judol site whose content loads via JS; send to review instead of discarding!
        if title and (JUDOL_MEDIUM_RE.search(title) or PHISHING_ID_BRANDS_RE.search(title) or PINJOL_ID_RE.search(title)):
            best_score = max(best_score, 68)
            final_category = domain_category if domain_category != "unknown" else "judol"
            tags.append("spa_title_match")
        elif domain_score >= 65:
            best_score = max(best_score, 52)
            final_category = domain_category if domain_category != "unknown" else "judol"
            tags.append("spa_needs_check")

    # Decide status hint
    if best_score >= 70:
        status_hint = "review" if final_category == "judol_injected" else "illegal"
    elif best_score >= 45:
        status_hint = "review"
    else:
        status_hint = "benign"

    # Build crisp Indonesian summary <= 140 chars
    label_map = {
        "judol": "Situs judi online (slot/togel/casino)",
        "judol_injected": "Halaman situs institusi terinjeksi judol",
        "phishing_id": "Situs phishing menyamar layanan/bank/bansos ID",
        "pinjol_ilegal": "Situs pinjaman online ilegal / tak berizin",
        "scam_id": "Situs penipuan digital / investasi bodong",
        "benign": "Tidak terindikasi ilegal",
    }
    clean_tags = [t for t in tags if not t.startswith("news_penalty")][:4]
    summary = f"{label_map.get(final_category, 'Indikasi ilegal')} [{', '.join(clean_tags)}]"
    if title:
        short_title = re.sub(r"\s+", " ", title).strip()[:45]
        summary = f"{label_map.get(final_category, 'Indikasi ilegal')}: {short_title}"
    summary = summary[:140]

    return PageAssessment(
        status_hint=status_hint,
        category=final_category if best_score >= 45 else "benign",
        score=best_score,
        evidence_tags=tags,
        summary_id=summary,
    )


def compute_priority_tier(
    *,
    category: str,
    source: str,
    heuristic_score: int,
    ai_confidence: Optional[int] = None,
    ai_verdict: Optional[str] = None,
) -> int:
    """Compute submission priority tier:
    Tier 1 = Shoot FIRST at 00:00:01 WIB (high confidence + high collision risk with other teams)
    Tier 2 = Wave 2 (high confidence + unique/long-tail pivot sources)
    Tier 3 = Needs manual check or special bucket (judol_injected, borderline)
    """
    if category == "judol_injected":
        return 3

    effective_score = heuristic_score
    if ai_verdict == "illegal" and ai_confidence is not None:
        effective_score = max(heuristic_score, ai_confidence)

    if effective_score < 72:
        return 3

    high_collision_sources = {"urlscan", "urlhaus", "openphish", "phishing_db", "crtsh", "certstream", "manual_import"}
    if source in high_collision_sources and effective_score >= 78:
        return 1

    return 2


# =============================================================================
# 4. CURATED INDONESIAN OSINT DORK TEMPLATES (1-CLICK LAUNCHER IN WEB UI)
# =============================================================================

CURATED_DORKS = [
    {
        "category": "Judol - Link Alternatif & Bio Aggregator",
        "label": "Heylink Slot Gacor Terbaru (7 Hari)",
        "query": 'site:heylink.me ("slot gacor" OR "link alternatif" OR "togel online")',
        "tip": "Buka hasil → copy URL heylink → paste ke tab Import! Mesin otomatis panen semua domain judol di dalamnya.",
    },
    {
        "category": "Judol - Link Alternatif & Bio Aggregator",
        "label": "Linktree & Lynk.id Bandar Judol",
        "query": '(site:linktr.ee OR site:lynk.id OR site:taplink.cc) ("slot gacor" OR "rtp live" OR "depo qris")',
        "tip": "1 halaman link-in-bio sering berisi 5–20 domain mirror aktif!",
    },
    {
        "category": "Judol - Fresh Domains & AMP Mirrors",
        "label": "Domain Murah (.xyz/.site/.top/.vip) Slot Gacor",
        "query": '(site:.xyz OR site:.site OR site:.top OR site:.vip OR site:.cfd OR site:.sbs) "slot gacor" "minimal deposit" "qris"',
        "tip": "Domain murah biasanya baru terbit & belum diblokir Komdigi.",
    },
    {
        "category": "Judol - Fresh Domains & AMP Mirrors",
        "label": "Togel Online & Toto Macau Aktif",
        "query": '"bandar togel" "toto macau" "minimal deposit" "link alternatif" -site:detik.com -site:kompas.com',
        "tip": "Kompetitor sering lupa segmen Togel/4D padahal jumlah mirror-nya ribuan.",
    },
    {
        "category": "Judol - Fresh Domains & AMP Mirrors",
        "label": "AMP Mirror Cloudflare Pages / Netlify / Vercel",
        "query": '(site:pages.dev OR site:netlify.app OR site:vercel.app) ("slot gacor" OR "maxwin" OR "rtp live") "daftar"',
        "tip": "Cek domain utama target di balik tombol Daftar/Login halaman AMP ini.",
    },
    {
        "category": "Phishing Indonesia (High Value, Low Duplicate!)",
        "label": "Phishing Gebyar Undian / Tarif BRImo & Bank",
        "query": '("gebyar undian" OR "perubahan tarif transaksi" OR "cetak kupon") ("BRImo" OR "myBCA" OR "Livin" OR "BNI") -site:bri.co.id -site:bca.co.id -site:bankmandiri.co.id -site:bni.co.id -site:detik.com -site:kompas.com',
        "tip": "Banyak tim hanya cari judol! Phishing bank lokal saingannya jauh lebih sedikit.",
    },
    {
        "category": "Phishing Indonesia (High Value, Low Duplicate!)",
        "label": "Phishing Bansos / PKH / BLT / Prakerja Palsu",
        "query": '("daftar bansos" OR "cek bantuan" OR "pencairan bansos") "nomor telegram" -site:go.id -site:detik.com -site:kompas.com',
        "tip": "Modus phishing Telegram OTP menyamar Bansos sangat marak di Indonesia 2025-2026!",
    },
    {
        "category": "Phishing Indonesia (High Value, Low Duplicate!)",
        "label": "Phishing DANA Kaget / Klaim Saldo Gratis",
        "query": '("dana kaget" OR "klaim saldo dana") ("masukkan nomor" OR "klaim sekarang") -site:dana.id -site:detik.com -site:kompas.com',
        "tip": "Verifikasi form input nomor HP/PIN untuk pastikan bukan blog biasa.",
    },
    {
        "category": "Pinjol Ilegal & Scam Indonesia",
        "label": "Pinjol Ilegal Tanpa BI Checking / Langsung Cair",
        "query": '("pinjaman online" OR "pinjol") ("tanpa bi checking" OR "data busuk bisa cair" OR "cair 5 menit") -site:ojk.go.id -site:detik.com -site:kompas.com',
        "tip": "Pastikan bukan situs berita/artikel edukasi sebelum disubmit.",
    },
    {
        "category": "Pinjol Ilegal & Scam Indonesia",
        "label": "Scam Lelang Bea Cukai / Pegadaian Palsu",
        "query": '("lelang bea cukai" OR "barang sitaan murah") ("whatsapp" OR "daftar sekarang") -site:beacukai.go.id -site:go.id -site:detik.com',
        "tip": "Kategori penipuan digital yang 100% masuk cakupan hackathon.",
    },
]

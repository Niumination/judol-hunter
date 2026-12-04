"""takedown.py — abuse-contact discovery + ready-to-send takedown drafts.

Goal: produce one package per cluster for registrar, hosting/CDN, ad network,
and Komdigi/TrustPositif. A real, sent report with a saved ticket number is
worth 3-5 points (ACT_TICKET / ACT_ADUAN / ACT_ACK). We draft; the operator
sends; the operator pastes the reference id back into the tracking sheet and
updates the dossier (max 5 updates per submission).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

KOMDIGI = "https://komdigi.go.id/aduan"  # verify current form URL on the site
TRUSTPOSITIF = "https://trustpositif.komdigi.go.id"

CLOUDFLARE_ABUSE = "abuse@cloudflare.com"
NAMECHEAP_ABUSE = "abuse@namecheap.com"
GENERIC_ABUSE_PREFIX = "abuse@"

REGISTRAR_ABUSE = {
    "namecheap": NAMECHEAP_ABUSE,
    "namesilo": "abuse@namesilo.com",
    "godaddy": "abuse@godaddy.com",
    "name.com": "abuse@name.com",
    "publicdomainregistry": "abuse@publicdomainregistry.com",
    "dynadot": "abuse@dynadot.com",
    "spaceship": "abuse@spaceship.com",
    "porkbun": "abuse@porkbun.com",
    "cloudflare": CLOUDFLARE_ABUSE,
}


def which(binary: str) -> bool:
    return shutil.which(binary) is not None


def whois_text(domain: str) -> str:
    if not which("whois"):
        return ""
    try:
        return subprocess.run(["whois", domain], capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return ""


def extract_whois(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    def grab(key: str, names: list[str]) -> None:
        for n in names:
            m = re.search(rf"(?im)^{re.escape(n)}\s*:\s*(.+)$", raw)
            if m:
                out[key] = m.group(1).strip()
                return
    grab("registrar", ["Registrar", "Sponsoring Registrar"])
    grab("abuse_email", ["Registrar Abuse Contact Email", "Abuse Contact Email", "Abuse Mailbox"])
    grab("abuse_phone", ["Registrar Abuse Contact Phone"])
    grab("abuse_url", ["Registrar Abuse Contact URL", "Abuse Contact URL"])
    grab("registrant", ["Registrant Organization", "Registrant Name"])
    grab("created", ["Creation Date", "Created On", "Created"])
    grab("expires", ["Registry Expiry Date", "Expiry Date", "Expiration Date"])
    return out


def registrar_abuse_email(info: dict[str, str]) -> str:
    if info.get("abuse_email"):
        return info["abuse_email"]
    reg = (info.get("registrar") or "").lower()
    for key, email in REGISTRAR_ABUSE.items():
        if key in reg:
            return email
    m = re.search(r"([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})", reg)
    if m:
        return m.group(1)
    return "lihat website registrar (abuse@<registrar>)"


def resolve_ip(domain: str) -> list[str]:
    if not which("dig"):
        return []
    try:
        r = subprocess.run(["dig", "+short", "A", domain], capture_output=True, text=True, timeout=15)
        return [l.strip() for l in r.stdout.splitlines() if re.match(r"^\d+\.\d+\.\d+\.\d+$", l.strip())]
    except Exception:
        return []


def reverse_dns(ip: str) -> str:
    if not which("dig"):
        return ""
    try:
        r = subprocess.run(["dig", "+short", "-x", ip], capture_output=True, text=True, timeout=15)
        return r.stdout.strip()
    except Exception:
        return ""


@dataclass
class TakedownPackage:
    cluster_id: str
    seed: str
    hosts: list[str]
    registrar: str
    registrar_abuse: str
    abuse_url: str
    ips: list[str]
    server: str
    payment_summary: str
    deep_summary: str
    submission_id: str

    def drafts(self) -> dict[str, str]:
        sig = f"https://{self.seed}/"
        bank = self.payment_summary or "tidak ditemukan otomatis"
        common = (f"Situs ini menampilkan judi daring (slot/togel/RTP/deposit/WD) berbahasa Indonesia, "
                  f"merupakan klaster {len(self.hosts)} domain.\n\nDomain terkait: "
                  + ", ".join(self.hosts[:15])
                  + f"\n\nInstrumen pembayaran publik: {bank}\n"
                  + f"Akses terbuka: {self.deep_summary}\n\nBukti lengkap terlampir. "
                  + f"Referensi klaster: {self.cluster_id}.")
        registrar_draft = (
            f"Subject: Abuse report — illegal gambling site {self.seed}\n\n"
            f"Kepada {self.registrar or 'Registrar'} Abuse Desk,\n\n"
            f"Kami melaporkan pelanggaran ToS registrar di {sig}\n\n{common}\n\n"
            f"Permintaan: suspend domain {self.seed} dan domain klaster terkait. Mohon nomor tiket.\n"
            f"Reporter kontak resmi akan diisi oleh pengirim.\n")
        hosting_draft = (
            f"Subject: Abuse report — illegal gambling on hosted site {self.seed}\n\n"
            f"Kepada Abuse Desk hosting/CDN (server={self.server or '?'}; IP={','.join(self.ips[:3]) or '?'}),\n\n"
            f"Kami melaporkan situs ilegal yang di-host di infrastruktur Anda: {sig}\n\n{common}\n\n"
            f"Permintaan: takedown konten, suspend site, blokir IP origin bila terbukti. Mohon nomor tiket.\n")
        cloudflare_draft = (
            f"Subject: Cloudflare abuse — illegal gambling behind proxy {self.seed}\n\n"
            f"Situs {sig} berada di belakang Cloudflare. Kami melaporkan konten judi daring ilegal.\n\n"
            f"{common}\n\nPermintaan: evaluasi suspend zona dan leak origin. Mohon referensi CF.\n")
        komdigi_draft = (
            f"Aduan Komdigi/TrustPositif\nSitus: {sig}\nKategori: judi daring / judol\n"
            f"Domain klaster: {', '.join(self.hosts[:15])}\nBukti: screenshot, header, konten, instrumen pembayaran, "
            f"akses terbuka.\nKanal aduan: {KOMDIGI} / {TRUSTPOSITIF}\nSimpan nomor aduan yang diterbitkan.\n")
        return {"registrar": registrar_draft, "hosting": hosting_draft,
                "cloudflare": cloudflare_draft, "komdigi": komdigi_draft}


def package_for(cluster: dict[str, Any], submission_id: str = "-") -> TakedownPackage:
    seed = cluster["hosts"][0]
    raw = whois_text(seed)
    info = extract_whois(raw)
    ips = resolve_ip(seed)
    server = (cluster.get("signals", {}).get("server") or ["-"])[0] if cluster.get("signals", {}).get("server") else "-"
    pays = cluster.get("payments", {})
    pay_parts = []
    if pays.get("banks"): pay_parts.append(f"{len(pays['banks'])} rekening")
    if pays.get("ewallets"): pay_parts.append(f"{len(pays['ewallets'])} e-wallet")
    if pays.get("qris"): pay_parts.append("QRIS")
    if pays.get("va"): pay_parts.append(f"{len(pays['va'])} VA")
    deep = cluster.get("deep", [])
    deep_parts = sorted({d.get("path", "") for d in deep if d.get("status") == 200 and "rejected" not in d})
    return TakedownPackage(
        cluster_id=cluster.get("id", "-"),
        seed=seed,
        hosts=cluster["hosts"],
        registrar=info.get("registrar", ""),
        registrar_abuse=registrar_abuse_email(info),
        abuse_url=info.get("abuse_url", ""),
        ips=ips,
        server=server,
        payment_summary=", ".join(pay_parts),
        deep_summary=", ".join(deep_parts) or "tidak ada",
        submission_id=submission_id,
    )


TRACKING_COLUMNS = ["submission_id", "cluster_id", "seed", "rail", "target", "sent_at",
                    "ref_id", "acked", "effect", "notes"]


def write_tracking_sheet(rows: list[dict[str, str]], path: Path) -> None:
    import csv
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=TRACKING_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in TRACKING_COLUMNS})

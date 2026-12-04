"""Automatic Top-3 Mandatory Write-Up Generator (Markdown) powered by live DB metrics."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict

from src.database import HunterDB


def generate_writeup_markdown(db: HunterDB, team_name: str = "Tim / Solo") -> str:
    stats = db.get_stats()
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    by_status = stats["by_status"]
    by_cat = stats["by_category"]
    by_src = stats["by_source"]

    submitted = by_status.get("submitted", 0) + by_status.get("valid_confirmed", 0)
    ready = by_status.get("verified_ready", 0)
    dead = by_status.get("dead", 0)
    parked = by_status.get("parked", 0)
    blocked = by_status.get("blocked_komdigi", 0)
    rejected_local = by_status.get("rejected_local", 0)

    cat_lines = "\n".join(
        f"| `{cat}` | {cnt:,} |" for cat, cnt in sorted(by_cat.items(), key=lambda x: -x[1])
    ) or "| (belum ada data) | 0 |"

    src_lines = "\n".join(
        f"| `{src}` | {cnt:,} |" for src, cnt in sorted(by_src.items(), key=lambda x: -x[1])
    ) or "| (belum ada data) | 0 |"

    return f"""# Write-Up Hackathon Berantas Web Ilegal di Indo (IMPHNEN 2026)

- **Peserta / Tim:** {team_name}
- **Tanggal Laporan:** {now_str}
- **Cakupan:** Identifikasi pasif, verifikasi presisi tinggi, dan pelaporan sah situs ilegal target Indonesia (Judol, Phishing Bank/Bansos/E-Wallet, Pinjol Ilegal, Scam Digital).

---

## 1. Ringkasan Eksekutif & Statistik Pipeline

| Metrik | Jumlah |
| :--- | ---: |
| Total Kandidat Unik Terkumpul (pasca-dedup) | **{stats['total_urls']:,}** |
| URL Siap Submit (`verified_ready`) | **{ready:,}** |
| URL Telah Dilaporkan (`submitted` + `valid_confirmed`) | **{submitted:,}** |
| Root Domain Unik Terverifikasi | **{stats['unique_roots_ready']:,}** |
| Disaring: Mati / Timeout (`dead`) | {dead:,} |
| Disaring: Parked / Error (`parked`) | {parked:,} |
| Disaring: Sudah Diblokir Komdigi (`blocked_komdigi`) | {blocked:,} |
| Disaring: False Positive / Aman / Berita (`rejected_local`) | {rejected_local:,} |

### Distribusi Kategori Terverifikasi
| Kategori | Jumlah |
| :--- | ---: |
{cat_lines}

### Kontribusi Sumber OSINT Pasif
| Sumber Discovery | Total Kandidat Unik |
| :--- | ---: |
{src_lines}

---

## 2. Arsitektur Metodologi (100% Pasif & Read-Only)

```
[1. Multi-Source Passive OSINT]
    ├── CertStream Real-Time CT Logs + SAN Sibling Pivot
    ├── crt.sh Fresh Certs + Brand-Stem Mirror Pivot
    ├── URLScan.io Passive Search (Judul & Signature Indonesia)
    ├── Public Threat Feeds (URLhaus, OpenPhish, Phishing.DB — Filter ID)
    └── Bio-Aggregator & Recursive Link Alternatif / AMP Harvester
          │
          ▼
[2. Exact IMPHNEN Normalizer + SQLite WAL Deduplication]
    └── Port 1:1 aturan imphnen.dev (strip skema, www., lowercase host,
        pertahankan subdomain & path case-sensitive, buang ?query/#fragment/trailing /)
          │
          ▼
[3. Verifikasi 3-Lapis Anti-Sampah]
    ├── Lapis 1: Read-Only Async HTTP GET (cap 350 KB, filter blokir Komdigi & domain parked)
    ├── Lapis 2: Mesin Skor Heuristik Indonesia + Anti-False-Positive Shield (Allowlist resmi & penalti berita)
    └── Lapis 3: AI Classifier (DeepSeek Uncensored via Netra Runtime API) + Human-in-the-Loop Triage
          │
          ▼
[4. Batch-20 Prioritas & Pelaporan Manual Sah]
    └── Pengelompokan Tier 1/2/3 + Batch 20 link bersih disubmit manual via form resmi imphnen.dev
```

---

## 3. Inovasi Utama

1. **Kombinasi Certificate Transparency + Pivoting Infrastruktur Sindikat:**
   Operator judi online dan phishing Indonesia sering mendaftarkan puluhan domain mirror secara bersamaan pada satu sertifikat TLS (Subject Alternative Names) serta memasang tautan `<link rel="amphtml">` dan halaman "Link Alternatif" (`heylink.me`, `linktr.ee`, `lynk.id`). Dengan melakukan *passive pivoting* dari satu domain terkonfirmasi, pipeline kami mampu menemukan jaringan mirror aktif yang belum diblokir Komdigi.
2. **Proteksi False-Positive Berlapis:**
   Daftar allowlist domain resmi (bank, fintech berizin OJK, portal pemerintah, media berita nasional) digabungkan dengan pendeteksi artikel berita/edukasi dan pendeteksi halaman blokir TrustPositif/Internet Positif memastikan panitia hanya menerima situs yang benar-benar aktif dan jelas ilegal.
3. **Klasifikasi AI DeepSeek Uncensored (Netra Runtime):**
   Kandidat borderline dinilai menggunakan model DeepSeek via API OpenAI-compatible dengan prompt terstruktur berbahasa Indonesia untuk menghasilkan keputusan `illegal/benign/uncertain`, skor keyakinan, serta catatan bukti ringkas <= 140 karakter.

---

## 4. Kepatuhan Hukum & Keamanan Operasional

Seluruh proses pengumpulan dan verifikasi mematuhi aturan hackathon serta peraturan perundang-undangan yang berlaku di Indonesia:
- **100% Pasif & Read-Only:** Tidak melakukan pemindaian port, pemindaian kerentanan, eksploitasi, *brute-force*, *defacement*, DDoS, ataupun serangan terhadap layanan digital mana pun.
- **Nol Interaksi Akun / Data Pribadi:** Tidak mendaftar akun, tidak login, tidak mengisi formulir phishing, dan tidak melakukan deposit pada situs target.
- **Pelaporan Sah & Manual:** Seluruh tautan terverifikasi disubmit secara manual melalui formulir resmi `imphnen.dev` dengan mematuhi batas 20 tautan per kiriman dan jeda 3 detik tanpa bot auto-submit.
- **Penanganan Aman:** Pipeline hanya menyimpan metadata publik dan cuplikan teks singkat (<= 1.500 karakter) tanpa menyimpan kredensial atau data pribadi pihak ketiga.
"""

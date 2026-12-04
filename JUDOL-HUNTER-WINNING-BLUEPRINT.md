> **ARSIP / TIDAK OPERASIONAL:** dokumen lama mungkin memuat klaim dan instruksi salah; dahulukan VPS-DEPLOY-KIT/AUDIT-P0.md dan docs/EXECUTION-SAFETY.md.

# JUDOL-HUNTER — Winning Blueprint Hackathon 303 (IMPHNEN 2026)
**Untuk:** Niumination — Solo Hunter / Tim 1–4 orang
**Tanggal audit:** 4 Des 2026 (H-1 sebelum jendela submit)
**Sumber yang sudah dipelajari:** Folder Drive `judol-hunter` (ZIP `TECHNICAL HACKATHON 303 - IMPHNEN-20261204T124537Z-1-001.zip`), repo `github.com/niumination/judol-hunter` (commit `7a91790`, 39 test lolos), Handbook v1.0 27 hal, Deck revisi 6 slide, contoh `claims.json` + `contoh-submission.pdf` 8 hal.

> **Prinsip juara:** Handbook §1 — *yang dinilai bukan berapa banyak URL, tapi kualitas bukti. Satu laporan klaster 12 domain + rekening deposit > 50 URL tanpa konteks.* Mesin kamu sudah benar arahnya (pasif, read-only, dossier + takedown). Yang harus diubah adalah **mode lama batch-20 → mode baru dossier-per-klaster**.

---

## 1. Ringkasan Eksekutif — Apa yang Berubah Total

| Aspek | README lama (`src/`) | Handbook resmi v1.0 (yang berlaku) |
|---|---|---|
| Satuan submit | 20 link per kiriman, jeda 3 detik | **1 seed domain + `claims.json` + 1 dossier PDF (≤25 MB, text layer)** |
| Jeda | 3,0 detik | **5 menit per submission baru per tim** (update bukti ≤5x tidak potong jeda, idempoten) |
| Kuota | tidak disebut | **60 submission poin penuh, setelah itu ×0,5. Maks 4 klaster dihitung penuh, klaster ke-5+ ×0,5** |
| Skor | hitung URL | **1–5 per `item_code`, cap 20 poin per klaster. ACT_* milestone diambil tertinggi, tidak dijumlahkan. Poin 5 wajib ada item 1–4 valid. JURI tidak dinilai tanpa ≥1 AUTO valid** |
| AI | opsional | **WAJIB DeepSeek Uncensored via Netra `https://api.netra.sh/v1`, model `deepseek/deepseek-v4.1-flash:uncensored`, 30 RPM, key 5–12 Des. Tanpa jejak = tidak lengkap** |
| Jendela | 5 Des 00:00 – 6 Des 00:00 WIB | **Handbook: 5 Des 00:00 – 6 Des 00:00 WIB. Deck revisi: 6 Des 00:01 – 23:59 WIB. ⚠️ KONFLIK — siapkan untuk keduanya, pantau dashboard + WA** |
| Audit | — | **50 teratas + wildcard, 6–14 Des. Wajib respon 2×24 jam atau bisa DQ. Top 20 wajib tools + write-up 500–1500 kata + feedback dalam 3×24 jam** |
| Hadiah | — | **Juara 1: Rp7jt + USD 1.000, Juara 2: Rp5jt + USD 750, Juara 3: Rp3jt + USD 500 (total ~Rp55jt). Peringkat 4–20 hanya sertifikat** |

**Implikasi:** `src/` (CertStream, crt.sh, urlscan, feeds, HTTP verifier, AI judge, Blitz-20) tetap berguna sebagai **feeder discovery**, tapi **tidak lagi jadi produk akhir**. Produk akhir = `arena303/` (enrich → cluster → dossier → takedown). Jangan submit dari Blitz-20 lagi untuk Hackathon 303.

---

## 2. Audit Mesin Awal Kamu — Kekuatan & Celah

### 2.1 Yang sudah sangat bagus (pertahankan)
- **`src/normalizer.py`** — port 1:1 aturan IMPHNEN (buang scheme/www/query/fragment, lowercase domain, path case-sensitive, tolak IP/port/userinfo/localhost, ≤300 char, IDN punycode, SLD `.co.id/.ac.id/.go.id` aware). 30 test normalizer lolos.
- **`src/extractor.py`** — harvester rekursif Link Alternatif / AMP / bio-aggregator (`heylink.me`, `linktr.ee`, `lynk.id`) + JS redirect. Ini mesin mirror pivot terbaik kamu.
- **`src/discovery/`** — CertStream live + SAN sibling pivot, crt.sh 21-hari + brand-stem pivot, urlscan miner, threat feeds filter ID. Pasif 100%.
- **`arena303/enrich.py`** — read-only GET, cap body, throttle per-host 0,25 dtk, validasi anti SPA soft-200 untuk `.git/config`, `.env`, `laravel.log`, `sitemap.xml` (cek bentuk body, bukan cuma status 200). Ini yang membedakan dossier kamu dari sampah.
- **`arena303/cluster.py`** — pairwise (bukan transitif), syarat ≥2 kelas independen + ≥1 kelas kuat (favicon/tracker/cert/APK), buang platform-default key, cegah mega-cluster. Sesuai Handbook §6.3 butir 4 (sinyal lemah tidak boleh tunggal).
- **`arena303/dossier.py`** — ReportLab PDF Lampiran D, `ITEMS` lengkap 41 `item_code` + poin + kelas, greedy cap 20, two-pass `evidence_page` anchor. `claims.json` sudah format contoh.
- **`arena303/takedown.py`** — WHOIS/RDAP + `dig`, peta registrar→abuse email, draft registrar/hosting/Cloudflare/Komdigi, `tracking.csv` (`submission_id, cluster_id, seed, rail, target, sent_at, ref_id, acked, effect`). Fondasi ACT_* sudah ada.
- **Test:** `39 passed, 1 warning` (StarletteDeprecationWarning — abaikan, bukan flaky).

### 2.2 Celah kritis (sudah di-patch hari ini + sisa P0)
| # | Celah | Dampak di audit | Status |
|---|---|---|---|
| P0-1 | `src/config.py` + `.env.example` pakai `https://api.netraruntime.com/v1` + model tanpa `:uncensored` | AI call gagal / jejak tidak diakui panitia (Handbook §4: `api.netra.sh/v1` + `:uncensored`) | ✅ **Sudah di-patch** ke `api.netra.sh/v1` + `:uncensored`, test tetap 39 lolos |
| P0-2 | `arena303/cli.py` hardcode `DB=/home/ubuntu/judol-hunter/data/hunter.db` | Mati di ThinkPad Hackintosh & ASUS Arch — pipeline tidak jalan | ✅ **Sudah di-patch** ke `DB_PATH` env → `data/hunter.db` repo |
| P0-3 | `dossier.py` `select_claims()` greedy murni poin — bisa pilih JURI/poin-5 tanpa AUTO/1–4 prasyarat | Klaim dibatalkan panitia (Handbook §6.1) | ⚠️ **Perlu patch** (lihat §7) |
| P0-4 | Belum ada screenshot Playwright ber-timestamp + URL bar, permalink urlscan, DNS/WHOIS/cert SAN/APK/redirect-chain capture | `EVID_BASIC/ACTIVE`, `KLASTER_*`, `ADS_*` tidak reproducible → skor sementara turun di audit | ⚠️ **Perlu modul baru** (§5) |
| P0-5 | `extract_payments()` cuma regex bank/ewallet/NMID/VA — belum ada peta prefix VA → payment gateway aggregator, `PAY_MAP`/`PAY_DOSSIER` | Kehilangan 4+4 poin per klaster (PAY_* adalah poin 4 tertinggi) | ⚠️ **Perlu tabel PG** (§6) |
| P0-6 | Tidak ada enforcement 5-menit / 60-submission / 4-klaster / `found_at` ≤24 jam / PDF ≤25 MB + text layer | Submit ditolak / poin ×0,5 diam-diam | ⚠️ **Perlu Submission Ops** (§8) |
| P1 | `verify=False` di httpx enrich, `tools_used`/`ai_used` hardcode, tidak ada `PAY_DOSSIER` template ke PG/bank | Risiko keamanan + audit bertanya | Perbaiki sebelum Day-0 |

---

## 3. Matematika Juara — Cara Dapat 20/20 per Klaster

**Target realistis juara:** 4 klaster mega × 20 poin = **80 poin dasar** + milestone ACT tertinggi 5 = **85**, dengan 20–30 submission berkualitas (bukan 60 tipis).

**Resep 20 poin per klaster (contoh kombinasi aman, semua AUTO/SEMI):**
```
EVID_BASIC 1 + EVID_ACTIVE 1 + EVID_KEYWORD 1 + EVID_FINGERPRINT 1 = 4
LINK_ALT 2 = 6
KLASTER_SIG2 2 + KLASTER_3 3 + KLASTER_10 3 = 14  (≥10 domain, ≥2 kelas independen)
PAY_BANK 4 + PAY_QRIS 4 = 22 → cap 20, pilih 2 PAY terbaik + 1 ADS/DEEP
```
Alternatif bila deep terbuka: ganti satu PAY dengan `DEEP_ENV 3` / `DEEP_GIT 3` / `DEEP_LOG 3` + `ADS_NETWORK 3` / `ADS_REDIRECT 3`. **Jangan** kejar `DEEP_DATA 4` / `DEEP_WRITE 4` / `PAY_DOSSIER 4 (JURI)` / `ACT_FULL 5 (JURI)` di semua klaster — JURI lambat dan berisiko tanpa AUTO pendamping.

**Aturan atribusi (Handbook §6.1):** poin klaster ke pelapor pertama, poin dossier/tindakan ke paket bukti terbaik. Artinya **kecepatan + kelengkapan dossier** menang, bukan sekadar cepat. Duplikat klaster cuma 0,1× (maks 5). Jadi: **1 klaster dalam > 3 klaster setengah jadi.**

**Prioritas klaster:** (1) ≥10 domain + payment rail jelas, (2) ≥3 domain + deep `.env`/`.git`/log terbaca, (3) ≥3 domain + ad network + redirect chain, (4) mirror/link-alternatif besar. Sisanya simpan untuk kredit konfirmasi / wildcard audit.

---

## 4. Arsitektur Mesin Utama (3 Lapis)

```
┌─ LAPIS 1: DISCOVERY 24/7 (ASUS Arch / VPS) ─────────────────┐
│ src/ autopilot: CertStream + crt.sh + urlscan + feeds       │
│ → SQLite data/hunter.db (status: verified_ready)           │
│ systemd: judol-hunter.service (Restart=always)             │
└──────────────────────────┬─────────────────────────────────┘
                           │ seeds.txt (extract --min-score 90)
┌─ LAPIS 2: DOSSIER FACTORY (ThinkPad 16GB) ──────────────────┐
│ arena303: enrich (GET read-only + deep probe)              │
│         → cluster (≥2 kelas + ≥1 kuat)                     │
│         → screenshot Playwright + DNS/WHOIS/cert/APK       │
│         → dossier PDF + claims.json (cap 20, two-pass)     │
│         → takedown drafts + tracking.csv                   │
└──────────────────────────┬─────────────────────────────────┘
                           │ dossier.pdf + claims.json + ref_id
┌─ LAPIS 3: SUBMISSION OPS (Vercel + ThinkPad) ───────────────┐
│ Dashboard antrean: 5-menit timer, 60/4 cap, found_at check │
│ Manual submit ke imphnen.dev → paste ref_id → update ≤5x   │
│ Audit inbox: respon ≤2×24 jam, Top-20 write-up generator   │
└─────────────────────────────────────────────────────────────┘
```

**Kenapa split ini:** Discovery butuh uptime 24/7 (jangan matikan ThinkPad), dossier butuh RAM + browser + AI (ThinkPad 16GB), submit butuh manusia + timer (Vercel dashboard + ThinkPad). Semua tetap **pasif read-only** — tidak ada eksploitasi, port scan, brute-force, defacement, DDoS, auto-submit, login, atau transaksi (Handbook §8–9).

---

## 5. Alokasi Hardware — ThinkPad vs ASUS vs VPS

| Mesin | Spesifikasi | Peran utama | Beban & tuning |
|---|---|---|---|
| **ThinkPad X13 Yoga Gen 1 (Hackintosh macOS, 16GB)** | i5/i7 11th gen, Iris Xe, LPDDR4x 16GB | **Commander + Dossier Factory.** Hermes Agent (orkestrator), OpenCode (eksekutor), Playwright screenshot, ReportLab PDF, AI triage, submit manual Day-0 | `enrich --concurrency 16–24`, Playwright 2–3 browser context paralel, `AI_CONCURRENCY=4` (hemat 30 RPM), PDF render 1 proses. RAM aman <10GB. |
| **ASUS Vivobook 14 A1404VA (Arch Linux, 8GB)** | i5-1335U class, 8GB | **Worker 24/7 + Server.** `autopilot` (CertStream + discovery + verifier), systemd service, SQLite WAL, Tailscale host | `VERIFY_CONCURRENCY=12–15` (turun dari 25), `enrich --concurrency 8–12` bila dipakai, `MAX_PIVOT_DEPTH=2`. Jangan jalankan Playwright di sini (RAM pas-pasan). |
| **VPS 20GB (bila masih ada, `/home/ubuntu/judol-hunter`)** | Ubuntu 24.04, systemd | **Server utama bila online.** Ganti ASUS sebagai autopilot. Akses via Tailscale (disarankan) atau `ssh -L 8080:127.0.0.1:8080` | `VERIFY_CONCURRENCY=25`, discovery tiap 3 jam, verifier kontinu. Service `127.0.0.1:8080` (tidak publik). |

**Keputusan hari ini (4 Des):** Bila VPS mati, ASUS Arch = server. Bila VPS hidup, VPS = server, ASUS = cadangan. ThinkPad **selalu** commander — jangan jadikan server 24/7 (baterai + Hackintosh tidak stabil untuk daemon).

**Akses dashboard aman:** Tailscale URL (dari playbook) atau SSH tunnel `ssh -L 8080:127.0.0.1:8080 ubuntu@<IP_VPS>` → `http://localhost:8080`. Jangan buka port publik.

---

## 6. Payment Gateway Engine — Cara Menang Poin 4

Handbook §8 butir 5 + Lampiran A.4: dokumentasikan **yang terpampang publik** di halaman deposit (bank, nomor, nama, e-wallet, QRIS/NMID, prefix VA). Ini **bukan** pengambilan data pribadi — NIK/HP korban tetap tidak dicantumkan (Handbook §9 butir 11, §12).

**Yang sudah ada:** `signals.extract_payments()` — regex BCA/BRI/BNI/Mandiri/dll, DANA/OVO/GoPay/dll, NMID `ID\d{13,20}`, VA. Cukup untuk `PAY_BANK/EWALLET/QRIS/VA` dasar.

**Yang harus ditambah (P0-5):**
1. **Tabel prefix VA → PG/bank** (contoh dari contoh-submission: `3901` = VA BCA via aggregator Indonesia). Kumpulkan dari halaman konfirmasi + pola respons, tandai `SEMI` (klaim tim, bukan AUTO). Jangan tebak — tulis “diidentifikasi dari prefix + respons, SEMI”.
2. **`PAY_MAP`**: tabel instrumen + PG + minimum deposit (Rp10.000) + jam operasional + mata uang IDR. Satu tabel ini mengunci 4 poin.
3. **`PAY_DOSSIER` (JURI)**: paket siap kirim ke PG/bank — 1 halaman ringkas per klaster: seed, instrumen, NMID, prefix VA, screenshot deposit, kontak abuse PG. Hanya untuk 1–2 klaster terbaik (JURI lambat).
4. **Screenshot deposit wajib:** viewport penuh, teks terbaca tanpa overlay, URL + jam sistem terlihat (contoh Screenshot 03). Tanpa ini PAY_* SEMI gugur di audit.

**AI wajib dipakai di sini:** DeepSeek untuk ekstrak field pembayaran dari halaman kotor + ringkas `PAY_MAP` (Handbook §4.2 contoh yang dihargai). Catat di `ai_used` + bagian Metode dossier.

---

## 7. Takedown Engine — 4 Rel + Milestone ACT_*

`arena303/takedown.py` sudah benar: **draft oleh mesin, kirim oleh operator, ref_id ditempel balik.** Laporan nyata + nomor tiket = 3–5 poin (ACT_TICKET/ADUAN/ACK). Jangan pernah memalsukan nomor tiket/status blokir — itu DQ (Handbook §9 butir 5).

**4 rel per klaster (urutan kecepatan):**
1. **Registrar** — WHOIS/RDAP → `abuse@` registrar (Namecheap, NameSilo, GoDaddy, Porkbun, Cloudflare Registrar, dll). Minta suspend domain seed + klaster. Simpan `ref_id` (contoh: `NC-77120`).
2. **Hosting/CDN origin** — dari IP/ASN + origin leak (contoh: IDCloudHost `103.28.14.77`). Minta takedown konten + suspend site. Simpan `ref_id` (contoh: `HS-2291-XYZ`).
3. **Cloudflare** — bila di belakang CF (`server: cloudflare`, `cf-ray`, NS `*.ns.cloudflare.com`). Minta evaluasi suspend zona + leak origin. Simpan `CF-3390`.
4. **Komdigi/TrustPositif** — aduan resmi (`komdigi.go.id/aduan`, `trustpositif.komdigi.go.id`). Simpan nomor aduan. Ini jalur `ACT_ADUAN` + `ACT_BLOCK` (poin 5 AUTO bila terblokir).

**Tambahan bila ada:** AdSense/Meta ad (`ADS_NETWORK`), Play Store/APK (`ADS_STORE`), PG/bank (`PAY_DOSSIER`).

**Ladder ACT_* (ambil tertinggi, bukan jumlah):**
```
ACT_TICKET 3 (tiket abuse) → ACT_ADUAN 3 → ACT_ACK 4 (balasan resmi)
→ ACT_AD 5 / ACT_NXDOMAIN 5 / ACT_BLOCK 5 / ACT_MULTIRAIL 5 (≥2 jalur aktif)
→ ACT_FULL 5 (≥10 + payment rail + ≥2 takedown + dossier reproducible, JURI)
```
**Alur Day-0:** submit dossier dulu (dapat skor sementara) → kirim 4 rel dalam 2 jam → update dossier ≤5x dengan `ref_id` + screenshot konfirmasi tiket → di audit, verifikasi efek (NXDOMAIN/blokir/deindex) menaikkan ke poin 5. Catat baseline Google index (`site:domain` jumlah hasil) saat submit agar penurunan bisa dihitung (contoh §11).

**Patch `select_claims()` yang dibutuhkan:**
```python
# Jangan klaim JURI/poin-5 tanpa AUTO + item 1-4 valid di submission yang sama
# Urutan: kunci AUTO dulu, lalu SEMI, JURI terakhir; tolak ACT_* bila ref_id kosong
```

---

## 8. Orkestrasi Team Agent Super — Hermes + OpenCode

**Hermes Agent = Orkestrator** (di ThinkPad, selalu on saat Day-0). Tugasnya: baca `hunter.db` + `clusters.json`, pilih 4 klaster prioritas, bagi tugas ke OpenCode worker, jaga timer 5 menit + kuota 60/4 + `found_at` ≤24 jam, dan jadi satu-satunya yang boleh menyentuh `claims.json` final.

**OpenCode = Eksekutor** (di ThinkPad + ASUS). Setiap worker punya satu tugas sempit, input/output file jelas, tidak boleh mengarang bukti.

| Agent | Input | Output | Larangan |
|---|---|---|---|
| **1. Recon** | `seeds.txt` | `enriched.jsonl` (status, title, tracker, favicon mmh3, SAN, NS, IP/ASN) | Dilarang scan/port/brute-force. GET/HEAD saja. |
| **2. Enrich-Deep** | seed + `/deposit` | `payments` + `deep` (`.git/.env/log/sitemap` tervalidasi) | Dilarang tulis/ubah target. 1 request per path per host. |
| **3. Cluster** | `enriched.jsonl` | `clusters.json` (≥2 kelas + ≥1 kuat) | Dilarang gabung dari NS/IP tunggal. |
| **4. Payment Hunter** | halaman deposit + screenshot | tabel `PAY_MAP` + prefix VA→PG | Dilarang tebak nomor/nama. Kutip verbatim. |
| **5. Takedown** | klaster + WHOIS/DNS | 4 draft + `tracking.csv` | Dilarang kirim otomatis / palsukan ref_id. Operator kirim manual. |
| **6. Dossier** | klaster + screenshot + ref_id | `dossier.pdf` + `claims.json` (cap 20) | Dilarang klaim tanpa halaman bukti. Screenshot tidak diedit. |
| **7. QA/Audit** | PDF + claims | checklist Lampiran C + skor simulasi | Dilarang loloskan yang tidak reproducible. |

**Shared state (satu-satunya kebenaran):**
- `data/hunter.db` (SQLite WAL) — discovery + status
- `arena303/data/enriched.jsonl` — append-only, resume via `load_done()`
- `arena303/data/clusters.json` — hasil cluster
- `arena303/data/dossiers/*/dossier.pdf + claims.json` — produk submit
- `arena303/data/tracking.csv` — `ref_id` takedown (operator isi)
- `arena303/data/submission-queue.json` — antrean submit + timer 5 menit + cap 60/4

**Budget AI (30 RPM):** `AI_CONCURRENCY=4`, triage `limit=60` tiap 300 detik (sudah di `cli.py`). Jangan paralelkan 7 agent semua panggil AI — hanya Payment Hunter + QA yang panggil DeepSeek, sisanya deterministik. Catat semua pemakaian di `ai_used` + Metode dossier (wajib).

**Prompt Hermes (tempel di Hermes):**
> Kamu orkestrator Judol-Hunter Hackathon 303. Baca Handbook v1.0. Jangan pernah mengarang bukti, nomor tiket, atau skor. Pilih 4 klaster terbaik (≥10 domain + payment rail). Bagi tugas ke OpenCode sesuai tabel 7 agent. Jaga jeda 5 menit, cap 60/4, found_at ≤24 jam, PDF ≤25 MB text layer. Semua klaim harus punya evidence_page yang mendukung. Bila ragu, tandai `tidak_yakin` dan jelaskan — jangan salah tuduh.

---

## 9. Server & Vercel — Dashboard Submission Ops

**Backend (sudah ada):** FastAPI `src/web/app.py` (439 baris) + `cli.py autopilot` (CertStream 24/7 + discovery 3 jam + verifier kontinu + AI 300 detik). Jalan di ASUS/VPS via systemd `install-vps-service.sh` (`127.0.0.1:8080`, `Restart=always`).

**Frontend Vercel (baru, untuk Submission Ops):** dashboard ringan di Vercel yang membaca `submission-queue.json` + `tracking.csv` (via API backend atau GitHub sync), menampilkan:
- Antrean 4 klaster prioritas + skor simulasi per klaster (cap 20)
- Timer 5 menit + penghitung 60/4 + `found_at` freshness
- Checklist Lampiran C per submission (12 item)
- Tombol “Salin claims.json” + “Buka dossier.pdf” + kolom `ref_id` takedown
- Audit inbox: pengingat respon 2×24 jam

**Kenapa Vercel:** gratis, cepat, tidak perlu buka port publik, bisa dibuka dari HP saat audit. Backend tetap di Tailscale/SSH (data sensitif tidak ke publik). Jangan taruh API key Netra di frontend — key hanya di backend `.env` / SQLite settings, tidak pernah ke repo publik (Handbook §9 butir 9 = DQ bila dibagikan).

---

## 10. Runbook H-1 → Day-0 → Audit (WIB)

**Hari ini, 4 Des (sebelum 20:00):**
- [ ] Patch P0-3 (`select_claims` guard) + modul screenshot Playwright + tabel prefix VA (§6–7)
- [ ] `bash setup.sh` di ASUS + ThinkPad, `pytest -q` → 39 lolos, `systemd-analyze verify`
- [ ] Jalankan `extract → enrich → cluster` di ThinkPad, pilih 4 klaster, render 4 dossier dummy, cek PDF ≤25 MB + text layer + `evidence_page` benar
- [ ] Siapkan 2 jendela browser (kiri dashboard/Vercel, kanan `imphnen.dev/hackaton-anti-judol`), akun IMPHNEN + tim (batas ubah anggota 4 Des 00:00 — bila lewat, kunci tim sekarang), WA grup + email ketua aktif
- [ ] 20:00 — jalankan re-verifikasi H-4 (`verify --limit 500 --reverify`), buang yang mati/diblokir Komdigi

**Day-0 (5 Des 00:00 atau 6 Des 00:01 — pantau dashboard):**
- [ ] 00:00 — ambil API key Netra dari dashboard imphnen → tempel di Pengaturan (`api.netra.sh/v1`, model `:uncensored`) → tes 1 call
- [ ] Submit klaster #1 (terbaik) → kirim 4 rel takedown → update `ref_id` → submit klaster #2, #3, #4 dengan jeda 5 menit
- [ ] Sepanjang 24 jam: panen klaster baru, submit sampai 60 (setelah itu ×0,5 — fokus kualitas), catat baseline index + status efek

**Audit 6–14 Des:**
- [ ] Cek email + WA tiap 6 jam. Respon ≤2×24 jam dengan bukti tambahan bila diminta (raw HTTP, header dump, screenshot full-res tersedia)
- [ ] Update dossier ≤5x per submission bila efek muncul (NXDOMAIN/blokir/deindex) → naik ke ACT_* poin 5
- [ ] Bila Top 20: siapkan tools list + write-up 500–1500 kata + feedback dalam 3×24 jam setelah pengumuman 14 Des 00:00

---

## 11. Checklist Lampiran C (tempel di Vercel)
☐ Domain dinormalisasi (tanpa www/path, huruf kecil) ☐ `found_at` ≤24 jam ☐ Situs aktif saat submit ☐ DeepSeek dipakai + tercatat di `ai_used` ☐ Setiap `item_code` punya halaman bukti pendukung ☐ Klaster ≥2 kelas sinyal (bukan NS/IP tunggal) ☐ Subdomain dikelompokkan ke domain terdaftar ☐ Tanpa NIK/HP/kredensial mentah ☐ Screenshot ada URL + waktu, tidak diedit ☐ `DEEP_WRITE` dikembalikan ☐ PDF ≤25 MB + text layer ☐ Nomor tiket persis seperti aslinya

---

## 12. Langkah Berikutnya — Pilih Satu, Aku Eksekusi

1. **Patch P0-3 + screenshot + PG table** langsung di repo ini (disarankan, 30 menit)
2. **Bangun Vercel Submission Ops dashboard** (antrean + timer + checklist)
3. **Jalankan pipeline end-to-end** di workspace ini dengan data dummy → 1 dossier contoh yang lolos QA
4. **Tulis prompt Hermes + 7 agent OpenCode** sebagai file siap pakai di ThinkPad

> **Catatan otoritas:** Semua yang di atas merujuk ke Handbook v1.0 3 Des 2026 yang menggantikan situs `imphnen.dev` bila berbeda. Bila panitia mengumumkan perubahan via email resmi + WA, Handbook yang direvisi yang berlaku. Jangan percaya skor sementara papan skor — final dari audit. Bukti dulu, laporan kemudian.

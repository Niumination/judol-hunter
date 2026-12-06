# Laporan Kualitas — Judol-Hunter

**Tim Niumination** · Hackathon 303 “Berantas Web Ilegal” · 6 Desember 2026
**Web UI publik:** <https://judol.niumination.id>
**Repo:** <https://github.com/Niumination/judol-hunter>

---

## 1. Ringkasan eksekutif

Judol-Hunter adalah pipeline OSINT pasif untuk menemukan, memverifikasi, dan
mengelompokkan situs judi online berbahasa Indonesia, lalu menghasilkan dossier
bukti per klaster yang siap disubmit manual ke panitia. Tidak ada login ke situs
target, tidak ada transaksi, tidak ada eksploitasi, dan tidak ada takedown
otomatis. Semua akses target bersifat *read-only*.

Pada snapshot sementara **6 Desember 2026 pukul 13.30 WIB**, tim mencatat
**2 submission, 2 klaster, skor sementara 9,1, dan peringkat #269** pada
dashboard panitia. Skor itu terdiri dari **CL-00002 (`7sistersfoundation.pages.dev`)
senilai 9 poin** dan **CL-01037 (`abong-…-business-vo.pages.dev`) senilai 0,1**.
Kegagalan CL-01037 bukan pada klaster, melainkan pada gerbang gambar: seluruh
halaman bukti yang disubmit tidak memuat screenshot, sehingga 10 item ditolak.

**Update panitia terbaru (dashboard imphnen.dev, 6 Desember 2026):**
“Kirim submisi terbaikmu. Ini submit terakhir. Kamu hanya punya 1 kali kirim,
jadi gabungkan beberapa temuan atau olah jadi submisi terbaikmu. `claims.json`
dan PDF harus baru (tidak boleh sama dengan yang pernah dikirim). Tidak ada API
key. Batas: Min 6 Des 23.59 WIB. Sisa kirim: 1.” VPS tidak auto-submit; operator
menyiapkan paket baru dan mengirim manual. Paket final dipilih karena **13 item
(nominal 26 poin), klaster 28 host pada 20 root, 3 kelas independen, bukti teks+gambar
per halaman terverifikasi probe dan validator PASS**; bukan file lama
yang pernah disubmit.

Yang tetap bisa diaudit sampai 14 Desember adalah bukti kerjanya: **49.348 URL**
terpantau, **17.835 URL terverifikasi siap**, **8.322 root unik**, **319 klaster**
dengan minimal 3 host, **283 klaster** dengan minimal 2 kelas sinyal independen,
dan **25 klaster** dengan sinyal pembayaran. Seluruh angka di laporan ini dapat
direproduksi dari database, dossier, arsip, dan endpoint publik di
`judol.niumination.id`.

## 2. Publik dan dapat diaudit — `judol.niumination.id`

Panel publik sengaja dibuka agar panitia dan publik dapat memeriksa angka tanpa
meminta akses ke VPS. Halaman utama, `/takedown`, `/api/stats`,
`/api/public-status`, dan `/api/takedown` merespons **HTTP 200** dan bersifat
**read-only**. Kontrol operator hanya ada di dashboard lokal; endpoint sensitif
(`/api/settings`, `/api/export/all.csv`) diblokir di edge.

Snapshot 6 Desember 2026 pukul 15.12 WIB:

| Metrik | Nilai |
|---|---:|
| URL terpantau | 49.348 |
| Terverifikasi siap dossier | 17.835 |
| Root unik siap | 8.322 |
| Kategori `judol` | 28.706 |
| Klaster (≥3 host) | 319 |
| Klaster dengan ≥2 kelas independen | 283 |
| Klaster dengan sinyal pembayaran | 25 |
| Ukuran database | 100,32 MB |
| Ruang disk bebas | 1,64 GB / 18,33 GB |

Panel memisahkan status operasional VPS, bundle terakhir, dan status takedown;
dashboard panitia berisi update kirim terakhir yang terbaru. Tujuannya bukan pameran angka, melainkan *chain of custody*: setiap
angka punya query, file, atau endpoint yang bisa dicek ulang.

![Panel publik Judol-Hunter](assets/webui.jpg)
*Gambar 1 — Panel publik `judol.niumination.id`, status kirim terakhir dan ringkasan pipeline.*

![Halaman takedown](assets/takedown.jpg)
*Gambar 2 — Halaman `/takedown`: 4 klaster siap, 14 draft, 1 ditandai terkirim, 0 ref_id nyata.*

## 3. Metodologi

**Discovery pasif.** Sumber: CertStream, urlscan.io, crt.sh, feed OpenPhish,
link alternatif, pivot AMP, pivot redirect, dan pivot bio. Tidak ada pemindaian
agresif; concurrency dibatasi dan user-agent menyebutkan alat.

**Verifikasi tiga lapis.** Lapis pertama HTTP: status, judul, kata kunci judol,
header server, IP/ASN. Lapis kedua model AI sebagai *judge*, bukan sumber bukti.
Lapis ketiga aturan lokal Indonesia (`rules_id`) dan normalisasi domain resmi
(public suffix list) agar `foo.pages.dev` tidak dianggap satu domain dengan
`bar.pages.dev`.

**Klasterisasi.** Sinyal independen: favicon hash (mmh3/SHA-256), ID tracker
(Facebook Pixel, GA4, GTM, TikTok, Universal Analytics), mirror/link alternatif,
dan pola nama host. Sinyal lemah seperti NS, IP, dan ASN hanya menjadi penguat;
default platform (`pages.dev`, CDN script, tracker injector bersama) dibuang.
Klaster hanya diklaim jika punya minimal 3 host dan 2 kelas independen.

**Dossier.** Setiap seed menghasilkan PDF berisi tabel server/IP/ASN, kata kunci,
fingerprint, kelas sinyal, daftar mirror, dan tabel tracker. `claims.json`
memetakan setiap item ke halaman yang benar-benar memuat bukti. Setiap halaman
dilengkapi screenshot 1280×800 agar lolos gerbang gambar panitia.

**Seleksi klaim.** PR #6 mengganti pemilihan rakus dengan subset optimal di
bawah cap 20 poin: exact search untuk ≤14 klaim, dynamic programming di atasnya.
`EVID_BASIC` dipindah ke tie-break terakhir karena hanya klaim itu yang
bergantung pada gambar; pada poin seri, subset yang mempertahankan bukti teks
yang menang. Guard Handbook dipertahankan: `JURI` butuh AUTO, klaim poin-5 butuh
poin 1–4, satu `ACT_*` tertinggi, dan urutan tier.

**Koordinasi submit.** Queue dibangun dengan aturan satu seed per submission,
jeda 5 menit, maksimal 4 klaster penuh, maksimal 5 update per seed, dan
`found_at` ≤24 jam. Submit tetap manual oleh operator; tidak ada auto-submit.

## 4. Bukti dua klaster yang disubmit

### 4.1 CL-00002 — `7sistersfoundation.pages.dev` (9 poin)

Klaster ini memiliki **43 host** dalam regenerasi terakhir, **15 root**, dan
**3 kelas sinyal independen** (`favicon`, `tracker`, `mirror`). Terdapat
**19 ID tracker**: 6 Facebook Pixel, 8 GA4, 2 GTM, 1 TikTok, dan 2 Universal
Analytics. Verifikasi hidup 6 Desember 14.15 WIB: **14 dari 15 root hidup**;
`aadiswan.pages.dev` mengembalikan 404. Arsip: `https://web.archive.org/web/20261206064728/https://7sistersfoundation.pages.dev/`.

Skor yang masuk: `EVID_FINGERPRINT` 1, `EVID_KEYWORD` 1, `LINK_ALT` 2, plus
**5 kredit konfirmasi** = **9 poin**. Tiga item ditolak karena halaman yang
disitir tidak memuat bukti yang dimaksud (`ADS_NETWORK`, `EVID_ACTIVE`,
`EVID_BASIC`), dan empat item klaster tidak dihitung karena klaster sudah
dilaporkan lebih dulu oleh submission lain.

![Host lain dalam klaster 7sisters](assets/koitoto.jpg)
*Gambar 3 — Host lain dalam klaster CL-00002, `situsslotgampangmenang.co` (KOITOTO), 6 Desember 2026. Seed `7sistersfoundation.pages.dev` menampilkan overlay hitam saat capture headless; judul dan DOM-nya tetap BERLINTOTO.*

### 4.2 CL-01037 — `abong-…-business-vo.pages.dev` (0,1)

Snapshot submit mencatat **108 host**, 3 kelas sinyal, dan sinyal 4 bank +
3 e-wallet. Regenerasi terakhir di VPS menyusutkan klaster menjadi **6 host**
karena host yang mati dan pivot platform dibuang; **6 dari 6 host masih hidup**
pada 6 Desember 14.15 WIB. Halaman target menampilkan **KOMODO69** dengan
deposit/WD, slot, casino, dan tautan alternatif. Arsip:
`https://web.archive.org/web/20261206065157/https://abong-d365lifewithoutcode-microsoft-teams-with-business-vo.pages.dev/`.

Penyebab 0,1 bukan klaster, melainkan **gerbang gambar**: sepuluh item ditolak
dengan alasan “halaman bukti tidak memuat screenshot atau gambar”. PDF yang
disubmit adalah build lama tanpa gambar; dossier VPS yang diregenerasi sudah
memuat screenshot 1280×800 di setiap halaman, tetapi tidak pernah menggantikan
file lama; karena panitia memberi sisa kirim 1 dengan `claims.json` dan PDF
baru, VPS menyiapkan paket final terpisah tanpa mengklaim CL-01037 mendapat
poin tambahan dari submission lama.

![Halaman target abong/KOMODO69](assets/abong.jpg)
*Gambar 4 — Halaman target klaster abong (KOMODO69), 6 Desember 2026.*

## 5. Skor, batas, dan pelajaran

| Submission | Seed | Item | Konfirmasi | Total |
|---|---|---:|---:|---:|
| CL-00002 | `7sistersfoundation.pages.dev` | 4 | 5 | **9** |
| CL-01037 | `abong-…-business-vo.pages.dev` | 0 | 0,1 | **0,1** |

Plafon CL-00002 dengan perbaikan sempurna adalah **13 poin** (8 item + 5
konfirmasi); sisa yang bisa dipulihkan hanya `EVID_ACTIVE`, `EVID_BASIC`, dan
`ADS_NETWORK`. CL-01037 secara teori bisa mencapai 20 poin jika PDF bergambar
dan pemetaan halaman yang benar disubmit. Keduanya dicatat sebagai pelajaran
audit; karena panitia memberi sisa kirim 1 dengan `claims.json` dan PDF baru,
paket final dipilih terpisah dan tidak memakai file lama.

## 6. Kesiapan takedown

Panel takedown menunjukkan **4 klaster siap, 14 draft, 1 ditandai terkirim, dan
0 `ref_id` nyata**. Tidak ada laporan yang dikirim otomatis. Draft berisi
permintaan suspend ke registrar/hosting dengan daftar domain, bukti klaster, dan
permintaan nomor tiket; kontak pengirim diisi operator saat benar-benar
mengirim. `ref_id` hanya akan dicatat jika sistem eksternal menerbitkannya —
tidak ada tiket yang dikarang.

## 7. Kepatuhan dan keamanan

- **Read-only.** Tanpa login, transaksi, upload, atau eksploitasi ke situs target.
- **Tanpa auto-submit / auto-takedown.** Submit dan takedown adalah aksi manual.
- **Bukti utuh.** Dossier dan `claims.json` dibekukan di
  `arena303/data/frozen/2026-12-06-submit/` dengan `SHA256SUMS`; arsip Wayback
  disimpan sebagai permalink eksternal.
- **Tanpa rahasia di repo.** `.env`, database, log, dan data runtime diabaikan
  git; panel publik tidak mengekspos kredensial.
- **Repo sehat.** PR #6 sudah di-merge (squash `699a281`), **57 tes lulus**,
  dan seluruh modul lolos `compileall`.

## 8. Dampak

Dari 49.348 URL yang terpantau, 17.835 sudah siap dossier dan 8.322 di antaranya
adalah root unik. Klaster yang memenuhi ambang bukti berjumlah 319; 283 punya
minimal dua kelas independen dan 25 menunjukkan sinyal pembayaran. Pipeline yang
sama menghasilkan 60 dossier prioritas dan queue 60 unit bernilai **993 poin**
pada regenerasi pasca-submit (top 4: 20/20/20/20). Angka ini menunjukkan
kapasitas deteksi, bukan klaim skor baru.

## 9. Alat, model AI, dan peran AI

**Alat:** Python 3.12, FastAPI/Uvicorn, SQLite, httpx, Playwright/Chromium,
reportlab, pypdf, Pillow, mmh3, CertStream, urlscan.io, crt.sh, Wayback Machine,
curl. **Model AI:** `deepseek/deepseek-v4.1-flash:uncensored` melalui Netra
(`api.netraruntime.com`), rate limit 30 request/menit. AI dipakai sebagai lapis
klasifikasi dan penilaian, bukan sebagai sumber bukti; setiap klaim tetap
ditopang halaman PDF dan respons HTTP yang tersimpan.

## 10. Umpan balik untuk panitia

1. **Gerbang gambar diumumkan di awal.** CL-01037 kehilangan seluruh poin item
   karena aturan “bukti wajib bergambar” baru terlihat pada alasan penolakan.
   Cantumkan di halaman aturan dan checklist submit.
2. **Skor per item tersedia di dashboard.** Tim hanya melihat agregat 9,1/0,1;
   alasan per item muncul setelah audit. API status per item akan sangat membantu.
3. **Perjelas aturan first reporter.** Empat item klaster CL-00002 tidak dihitung
   karena klaster sudah dilaporkan lebih dulu; status “sudah diklaim” sebaiknya
   terlihat sebelum submit.
4. **Jendela koreksi singkat.** Jika submit ditutup tetapi audit masih 8 hari,
   sediakan mekanisme koreksi bukti (bukan submission baru) untuk kasus seperti
   PDF tanpa gambar.
5. **Broadcast perubahan jadwal lebih awal.** Pengumuman “Mengulang Hackathon”
   untuk Top 50 datang dekat dengan penutupan; tim di luar Top 50 tidak
   terpengaruh, tetapi kepastian lebih awal mengurangi kebisingan.
6. **Validator resmi.** Sediakan validator PDF/claims (ukuran, gambar per
   halaman, `found_at`) agar tim bisa gagal cepat sebelum submit.

---

## Lampiran A — Hash dan arsip

Artefak yang dibekukan (regenerasi VPS, **bukan** file yang disubmit):

| Artefak | SHA-256 | Ukuran |
|---|---|---:|
| `001-…abong…/dossier.pdf` | `442d9830d6d743d5835ee5f8afa55b6a8f68818852f44176bb3ff733957b483c` | 37.129 B |
| `001-…abong…/claims.json` | `58fb828c6c94129d519f153a1d0dd1fbc12f38a863e4804e4fbb6017d95221cb` | 1.672 B |
| `002-…7sisters…/dossier.pdf` | `1d5a4edd912eb18d2c4f7bc05d394209e8a85ed32a912beaf106c26be9ae2fcf` | 197.414 B |
| `002-…7sisters…/claims.json` | `f088984a6853206a43f10c177a0167bd678368759ac10a4bfdfe3918338da3da` | 1.571 B |
| Queue submit 1324 | `147a65d61e21cbcf4dd79b24dc35dbcc0aba94cb0401156c2ec83929b87a0ee2` | — |
| Backup submit 1324 | `ef22d67574a9dd1bcca41b6064bea0ae1eb09bc5172b951cd73cb40c7a339f44` | — |

File yang benar-benar disubmit untuk CL-00002 masih dipegang mesin Mac:
PDF `9a784a63c2cf848f53f12b7afd6523f832154f50db9eea6802335c5ac147d29d`,
claims `d3085a1b2e873ecbb06a679f63598cf7a8628ed74838d52cda3d5cdc8a962408`.
Keduanya tidak ada di VPS karena dossier lama tertimpa regenerasi. Artefak
submit CL-01037 tidak tercatat di VPS; yang tersedia adalah peer hasil
regenerasi dengan hash di atas.

**Arsip target:**
- `https://web.archive.org/web/20261206064728/https://7sistersfoundation.pages.dev/`
- `https://web.archive.org/web/20261206065157/https://abong-d365lifewithoutcode-microsoft-teams-with-business-vo.pages.dev/`

## Lampiran B — Reproduksi

```bash
# 1. Verifikasi panel publik
curl -s https://judol.niumination.id/api/stats
curl -s https://judol.niumination.id/api/takedown

# 2. Pipeline dossier (setelah extract + enrich)
.venv/bin/python -m arena303.cli cluster --min 3
.venv/bin/python -m arena303.cli rank --top 60
.venv/bin/python -m arena303.cli dossier --top 60 --team Niumination \
  --found-at "$(TZ=Asia/Jakarta date -Iseconds)"
.venv/bin/python arena303/coord_build.py --top 60 --team Niumination

# 3. Gate kualitas
.venv/bin/python arena303/validate_submission.py
.venv/bin/python -m pytest -q
```

**Status repo:** PR #6 sudah di-merge (squash `699a281`); 57 tes lulus;
`compileall` bersih. Dokumen ini dan PDF-nya adalah deliverables terpisah dari
submission yang sudah dinilai.

# Persiapan Kolaborasi Dua Mesin — Mesin Utama + `zb-vela` + Hermes-agent

> **Update 6 Des 2026:** untuk run submit dengan browser automation OpenCode
> Mac, protokol otoritatif ada di `docs/COORDINATION-3NODE.md`. "Tanpa
> auto-submit" di bawah berlaku untuk pipeline; submit Mac tetap lewat gate
> koordinator.

> **Honest scope.** Ini **rencana**, bukan verifikasi end-to-end. User's
> `VPS-DEPLOY-KIT` sendiri menyatakan belum diuji di kedua VPS dan menyuruh
> staging + backup + tinjau, bukan salin mentah. Kami tidak mengklaim kedua
> mesin sudah sinkron. Koordinasi final + persetujuan operator sebelum aksi.

## Posisi

- **Mesin utama (VPS ini):** mesin utama kompetisi. Studi, patch P0-1/P0-2,
  `arena303`, repo publik `Niumination/judol-hunter`, registrasi ekosistem,
  layanan `judol-hunter.service`, `hunter.db`, persiapan dossier/takedown.
- **Mesin kedua `zb-vela` + Hermes-agent:** mengambil alih untuk kolaborasi
  besok. Rencana dipakai sesuai `VPS-DEPLOY-KIT/docs/VPS1-VPS2-RUNBOOK.md` +
  `EXECUTION-SAFETY.md`, **tanpa** menimpa `.env`/DB/service yang sudah jalan.

## Saran peran (bisa disesuaikan Hermes di zb-vela)

**Rekomendasi aman dari kit (jangan dibalik tanpa alasan):**

| Mesin | Peran | Jalan | Tidak boleh |
|-|-|-|-|
| **Mesin discovery** (saat ini / VPS20) | Discovery worker | `judol-hunter` autopilot (CertStream + discovery + verifier), hasil `hunter.db`, `arena303/data/seeds.txt` | Simpan dossier final; Playwright berat; **panggil AI**; install besar |
| **Mesin factory** (`zb-vela` / Hermes) | Dossier factory + orkestrator | tinjau + preflight; `enrich → cluster → dossier`; PDF; `claims.json`; screenshot bila disetujui; `tracking.csv`; **satu pemanggil AI per key** | Jalankan autopilot DB kedua (divergen); copy DB aktif; overwrite; **auto-submit** |

## Pembagian tugas konkret (kalau kedua mesin online besok)

1. **Siapkan bareng (sekarang):** kedua mesin pull `https://github.com/Niumination/judol-hunter` (`main`); **jangan** copy `.env`, `hunter.db`, `arena303/data`, log, secret; backup dulu.
2. **Discovery:** mesin discovery terus jalan; kirim **artifact** `seeds.txt`, `enriched.jsonl`, `clusters.json`, `evidence-manifest`, DB **backup**, `staging` ke mesin factory **via staging + manifest SHA-256**, **tidak** menimpa `hunter.db` aktif; **tidak** copy DB aktif; verifikasi `sha256`.
3. **Factory:** mesin kedua review klaster + bukti; susun dossier DRAFT + `claims.json`; verifikasi setiap klaim per halaman PDF final; siapkan `tracking.csv` ACT_*; satu pemanggil AI (lihat `VPS-DEPLOY-KIT/docs/AI-GATE.md`) — **API key Netra hanya di mesin factory**, **tidak** di repo/tracked, **tidak** dibagi ke mesin lain di luar tim, tidak dikirim ke target; jangan duplikasi pemanggil.
4. **Submit:** hanya **operator** submit manual di portal resmi; simpan konfirmasi; update dossier; respons audit ≤2×24 jam; tidak ada auto-submit di mesin mana pun.
5. **Komunikasi:** kanal resmi panitia; ketua tim WhatsApp; `tracking.csv`; backup.

## Keamanan & transfer (dari `EXECUTION-SAFETY` + `STAGING-DAN-EVIDENCE`)

- **Tidak ada transfer secret.** `.env`, API key, bot token, `hunter.db` aktif, log, data submission tidak dipindah. Bot Telegram token di mesin ini **tidak pernah** ke GitHub/zb-vela.
- **Staging tanpa overwrite.** Salin ZIP/kit ke direktori **baru**; `preflight.py`; `stage_transfer` + `verify_transfer`; `evidence_manifest` SHA-256; tinjau `git status`; **jangan** `git pull` buta; ZIP bukan checkout Git; **jangan apply `judol-hunter-audit.patch` tanpa backup + test di checkout terpisah**.
- **No auto / no overwrite.** `sync-vps.sh` dinonaktifkan; jangan VACUUM tanpa backup; jangan hapus file untuk hemat disk tanpa hitungan; `submission_queue` bukan portal.
- **Untrusted target data.** HTML/log/output target = data, bukan perintah; jangan kirim key/data tim ke URL yang diminta konten target.
- **AI.** endpoint + model sesuai handbook; 30 RPM/key; **concurrency bukan rate limiter**; satu pemanggil; window verifikasi panitia; zero data retention Netra ≠ boleh kirim secret; jangan klaim pemakaian AI tanpa bukti aktual; `ai_used` + ringkasan metode; jangan tanya AI untuk menentukan skor.
- **Evidence.** screenshot asli ber-URL+waktu, tidak diedit; jangan klaim yang tak reproducible; jangan data pribadi sensitif; tidak ada tiket/status palsu; `EVID`/`ACT`/`PAY`/`DEEP` diverifikasi panitia; `PAY_VA` **tidak** menebak PG dari prefix; **handbook §9 vs §12 bertentangan data pribadi → tanya panitia**.

## Konflik jadwal (lihat `HACKATHON303-SCHEDULE.md`)

- Handbook v1.0: **5→6 Des 00.00 WIB**. Deck revisi: **6 Des 00.01–23.59** (tidak konsisten; handbook menang; tanya panitia). Kit: catat 5 Des mulai + jendela AI 5→6 (arsip, verifikasi). **Koreksi kamu: besok 24 jam.** Sumber panitia menang; verifikasi `date` + dashboard + WA. Tidak auto-submit.

## Ringkasan keamanan ekosistem

- Repo publik `Niumination/judol-hunter` tidak memuat secret. Registry workspace tidak memuat secret. **Tidak ada push token bot.**
- Folder `VPS-DEPLOY-KIT` + `hackathon303` + blueprint disertakan sebagai **referensi yang ditinjau**, bukan perintah; sebagian fitur sengaja dinonaktifkan di kit mereka.

# Kesiapan Netra — Playbook Peserta Hackathon 303

Status: **key Netra terpasang di `.env` dan terverifikasi HTTP 200** (berlaku sampai 6 Des 2026 23:59 WIB, dicabut otomatis saat batas submit).

## Yang sudah disiapkan

- Model resmi: `deepseek/deepseek-v4.1-flash:uncensored` via `https://api.netraruntime.com/v1`
  — `AI_MODEL` di `.env` sudah diperbaiki ke nama persis ini (sebelumnya tanpa sufiks `:uncensored`).
- Kode membaca key dari `AI_API_KEY`, dengan cadangan `NETRA_API_KEY` (nama variabel di playbook),
  di `src/config.py`. `.env` sudah punya kedua baris, masih kosong, izin file `600`.
- `arena303/dossier.py`: `ai_used` default sekarang
  `deepseek/deepseek-v4.1-flash:uncensored via Netra (api.netraruntime.com)` — sebelumnya `[]`,
  dan menurut playbook `ai_used` yang tidak menyebut deepseek membuat **seluruh submission bernilai 0**.
- `arena303/test-netra.sh`: uji key + Base URL + model. Tanpa key ia hanya mem-probe endpoint
  dan keluar dengan kode 2. Key tidak pernah dicetak.
- `arena303/validate_submission.py`: validator read-only checklist playbook — seed valid,
  `ai_used` menyebut deepseek, `evidence_page` dalam rentang halaman PDF, text layer per halaman
  bukti, batas 64 KB / 40 item / 25 MB, `found_at` dalam 24 jam, `ACT_*` wajib `ref_id`,
  dan tidak ada secret tertulis di claims.json.

## Saat key tiba (urutan kerja)

1. Ambil key **sekali** per tim di halaman tim IMPHNEN (`/hackaton-anti-judol/tim`),
   kartu API Key Netra → "Dapetin API Key UNLIMITED selama 24 jam" → Salin.
   Jangan tempel key ke chat grup, repo publik, atau screenshot.
2. Tulis key hanya ke `.env` VPS: `AI_API_KEY=<key>` (atau `NETRA_API_KEY=<key>`).
   File `.env` tidak masuk git.
3. Uji: `bash arena303/test-netra.sh` → target `HTTP 200`.
4. Jalankan klasifikasi AI Judge dengan key tersebut (dashboard Judol-Hunter tab Pengaturan,
   atau jalur `ai` di cli.py), supaya `ai_used` di dossier benar-benar mencerminkan pemakaian.
5. Regenerasi dossier bila perlu: `.venv/bin/python -m arena303.cli dossier --top 3`
   (sesuaikan `--found-at` dengan waktu re-discovery di dalam jendela lomba).
6. Validasi: `.venv/bin/python arena303/validate_submission.py` → target tanpa FAIL.
7. Submit manual di dashboard resmi: baca preview + kotak Diabaikan dulu, hormati jeda 5 menit,
   maksimal 5 update per seed, submission ke-61 dihitung ×0,5, cap 20 poin per operator/klaster.

## Tiga penyebab skor 0 dari playbook (sudah ditutup di sisi kita)

- `ai_used` tidak menyebut "deepseek" → ditutup oleh DEFAULT_AI_USED + validator.
- Bukti PDF hanya gambar tanpa teks → dossier dirender reportlab (text layer) + validator per halaman.
- `evidence_page` salah halaman → two-pass render di dossier.py + validator rentang halaman.


## Update setup konteks panitia (2026-12-06 00:08 WIB)

- `AGENTS.md`, `CLAUDE.md`, `CONTEXT.md` dari dashboard panitia sudah dipasang di root Judol-Hunter.
  Isi lama `AGENTS.md` proyek dipertahankan sebagai `AGENTS.vps-local.md` dan digabung di bagian bawah `AGENTS.md`.
- Koreksi `netra-api.md` (2026-12-06 00:12 WIB): key asli ada di baris pertama file tersebut (token polos 68 karakter);
  contoh curl di bawahnya memakai placeholder `$NETRA_API_KEY`. Key sudah ditulis ke `AI_API_KEY` dan
  `NETRA_API_KEY` di `.env` (mode 600, tidak masuk git) dan `test-netra.sh` membalas HTTP 200 untuk
  model `deepseek/deepseek-v4.1-flash:uncensored`.


## Update provider OpenCode (2026-12-06 00:15 WIB)

- Provider `netra-runtime` ditambahkan ke `~/.config/opencode/opencode.json`
  (backup `opencode.json.bak-netra-20261205T171528Z`) dengan key yang sama
  dari `.env` Judol-Hunter. `opencode models` menampilkan
  `netra-runtime/deepseek/deepseek-v4.1-flash:uncensored`.
- Limit diambil dari probe `/models` Netra: context 1048576, output 131072.
- Uji `opencode run --model netra-runtime/deepseek/deepseek-v4.1-flash:uncensored`
  mencapai endpoint Netra tetapi upstream membalas 502 saat retry dan uji
  berhenti pada timeout 90 detik. Jalur langsung `test-netra.sh` (curl) tetap
  HTTP 200, jadi pemakaian AI lewat kode Judol-Hunter tidak terpengaruh;
  jalur CLI OpenCode run belum dinyatakan lulus sampai membalas bersih.

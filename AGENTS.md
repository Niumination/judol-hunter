# Hackathon 303: konteks proyek

Folder ini dipakai tim peserta Hackathon 303 (IMPHNEN, 5–6 Desember 2026).
Info lengkap soal hackathon, isi submission, daftar item_code, dan contoh
submission ada di `CONTEXT.md`. Baca file itu dulu.

Ringkasnya, satu submission terdiri dari:
1. `seed_domain` (satu domain),
2. `claims.json`,
3. satu dossier PDF (maks 25 MB, ada text layer).

Kirim lewat halaman Submit di imphnen.dev/hackaton-anti-judol. Contoh
`claims.json` dan dossier PDF bisa diunduh di halaman itu.

---

---

## Kondisi aktual lokal — Judol-Hunter @ VPSbaik (per 2026-12-06 00:14 WIB)

- Path: `/home/ubuntu/Niumination-VpsBaik/Judol-Hunter` (nested standalone repo di dalam workspace;
  migrasi selesai — bukan lagi outside workspace).
- Remote: `https://github.com/Niumination/judol-hunter.git`; HEAD remote `main`; branch lokal `master`.
  Push yang benar: `git push origin master:main`.
- Registrasi ekosistem ada di workspace root `docs/registry/project-catalog.md` dan
  `ecosystem-vps.json`; ubah path/branch proyek hanya bersamaan dengan update registry.
- Data: `data/hunter.db` berisi 44.968 URL; `arena303/data/enriched.jsonl` 3.608 baris.
- Dossier DRAFT di `arena303/data/dossiers/` (folder `data/` tidak masuk git):
  `7sistersfoundation.pages.dev` (20 poin, 4 halaman), `bandarslot367.one` (20 poin, 4 halaman),
  `akongkpi.com` (20 poin, 3 halaman).
- Validator: `.venv/bin/python arena303/validate_submission.py` — semua PASS saat divalidasi
  2026-12-06 00:14 WIB. `found_at` dossier (`2026-12-05T00:30:00+07:00`) berumur 23,7 jam saat itu;
  regenerasi dengan `found_at` hasil re-discovery sebelum submit bila sudah >24 jam.
- Netra: key terpasang hanya di `.env` (`AI_API_KEY` + `NETRA_API_KEY`, mode 600, gitignored) dan
  sebagai provider OpenCode `netra-runtime` di `~/.config/opencode/opencode.json`. Model
  `deepseek/deepseek-v4.1-flash:uncensored`, limit dari probe `/models` Netra: context 1048576,
  output 131072. Uji langsung: `bash arena303/test-netra.sh` (HTTP 200). Key tidak pernah dicetak
  atau di-commit.
- Service: `judol-hunter.service` active; 7 timer `judol-hunter*` terdaftar.
- Push policy: selalu push perubahan penting ke GitHub setelah secret scan. `.env`, DB, data,
  dan log tidak pernah masuk git.
- Keselamatan lomba: submit manual saja (tidak ada auto-submit/auto-takedown); klaim jujur;
  jeda 5 menit antar-submit; maksimal 5 update per seed; `DEEP_ENV` tidak dipakai di imphnen.dev.
- Baca juga: `CONTEXT.md` bagian kondisi aktual, `arena303/NETRA-PREPARED.md`, dan
  `AGENTS.vps-local.md` untuk aturan lokal lengkap.

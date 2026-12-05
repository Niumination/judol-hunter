# Judol-Hunter — Catatan lokal VPS (Niumination ecosystem corridor)

File ini aturan lokal VPSbaik untuk folder Judol-Hunter. File
`AGENTS.md` di folder yang sama memuat ringkasan panitia Hackathon 303
di bagian atas, lalu kondisi aktual lokal. Bila berbeda dengan
`CONTEXT.md` panitia, Handbook panitia yang berlaku untuk aturan lomba.

## Registrasi ekosistem

- Nama proyek: **Judol-Hunter**
- Path lokal: `/home/ubuntu/Niumination-VpsBaik/Judol-Hunter` (nested standalone repo di dalam workspace)
- Workspace root: `/home/ubuntu/Niumination-VpsBaik`
- Git root: `/home/ubuntu/Niumination-VpsBaik/Judol-Hunter`
- Remote: `https://github.com/Niumination/judol-hunter.git` (HEAD remote `main`)
- Branch lokal: `master` — push dengan `git push origin master:main`
- Ecosystem location: `/home/ubuntu/Niumination-VpsBaik/Judol-Hunter`
- Source pattern: `Niumination/ecosystem-config`; main manager: Hermes agent on Mac
- Registry: `docs/registry/project-catalog.md` + `ecosystem-vps.json` di workspace root.
  Update registry setiap kali path, branch, remote, atau status proyek berubah.

## Push policy ( standing instruction operator )

**Selalu push ke GitHub pada setiap perubahan penting.** Setelah perubahan
bermakna (source, arena303, docs, registry), jalankan secret scan, commit,
lalu push. Di repo ini perintahnya `git push origin master:main` karena
branch lokal bernama `master` sedangkan HEAD remote adalah `main`.
Jaga isi paket `judol-hunter` bawaan tetap utuh; perubahan bersifat aditif.

## No secrets in tracked files

`.env` (termasuk API key Netra dan bot token), `hunter.db`, folder `data/`,
log, `arena303/data`, dan data bukti scraping tidak pernah masuk git.
Key Netra hanya hidup di `.env` lokal (mode 600) dan di provider OpenCode
`netra-runtime` pada `~/.config/opencode/opencode.json`. Jangan pernah
mencetak, menempel ke screenshot, atau meng-commit nilai key.

## Kondisi aktual (per 2026-12-06 00:14 WIB)

- Database: 44.968 URL; enrichment arena303: 3.608 baris.
- Dossier DRAFT: 3 seed (7sistersfoundation.pages.dev, bandarslot367.one,
  akongkpi.com), masing-masing 20 poin klaim. Validator
  `arena303/validate_submission.py` semua PASS pada 2026-12-06 00:14 WIB;
  `found_at` saat itu berumur 23,7 jam — regenerasi sebelum submit bila >24 jam.
- Netra terverifikasi HTTP 200 lewat `bash arena303/test-netra.sh` untuk model
  `deepseek/deepseek-v4.1-flash:uncensored` (context 1048576 dari probe `/models`).
- `judol-hunter.service` active dengan 7 timer `judol-hunter*`.

## Competition safety

Hackathon 303: handbook v1.0; tanpa auto-submit; tanpa auto-takedown;
klaim jujur; screenshot manual; Netra wajib untuk `ai_used`; read-only
terhadap target; tanpa bukti atau nomor tiket palsu; tanpa data pribadi
sensitif. Submit manual di dashboard dengan jeda 5 menit.

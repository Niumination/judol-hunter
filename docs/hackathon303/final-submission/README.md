# Paket kirim terakhir — `above.idealhoki88core.site`

Siap upload manual ke dashboard `imphnen.dev` sebagai **1 kali kirim terakhir**
(Min 6 Des 2026 **23.59 WIB**). VPS tidak auto-submit. Tidak ada API key.

## Berkas

- `dossier.pdf` — PDF baru, 5 halaman, 1280×800 screenshot bukti, tidak sama
  dengan PDF `CL-00002`, `CL-01037`, atau laporan kualitas.
- `claims.json` — `claims.json` baru, `found_at` baru, 10 item, `seed_domain =
  above.idealhoki88core.site`, tidak ada `DEEP_*`, tidak ada `ref_id`, tidak ada
  secret.
- `SHA256SUMS` — checksum `dossier.pdf` + `claims.json`.

## Gate yang sudah dijalankan

```bash
.venv/bin/python arena303/validate_submission.py docs/hackathon303/final-submission
```

Hasil: `Ringkasan: Semua PASS.` `10/10 PASS`, `claims.json` ≤64 KB, no secret,
PDF ≤25 MB, 5 halaman teks+gambar, `found_at` dalam 24 jam.

## Checklist operator sebelum kirim

1. Verifikasi **Sisa kirim: 1** di dashboard panitia; tidak ada submission lain
   dari tim yang menghabiskan slot ini.
2. Cek `sha256sum -c SHA256SUMS`.
3. Pastikan hash tidak sama dengan file `CL-00002`/`CL-01037` yang pernah
   dikirim atau `REPORT-KUALITAS-NIUMINATION.pdf`.
4. Upload **`dossier.pdf`** + **`claims.json`** baru; tidak ada API key.
5. Seed `above.idealhoki88core.site`; klaster `axes88.org`; 28 host; kelas
   independen `favicon`, `tracker`, `mirror`.
6. Jangan klaim `ref_id` atau `ACT_*`; hanya item yang didukung halaman.
7. Tidak auto-submit/auto-takedown.

## Sumber lama untuk audit defense, bukan untuk kirim ulang

- Frozen `arena303/data/frozen/2026-12-06-submit/SHA256SUMS`
- Submitted `CL-00002`: PDF `9a784a63…`, claims `d3085a1b…`
- Quality report: `docs/hackathon303/REPORT-KUALITAS-NIUMINATION.pdf`

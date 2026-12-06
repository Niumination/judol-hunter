# Hasil submit final — capture dashboard imphnen.dev (6 Desember 2026)

Sumber tunggal kebenaran halaman ini: capture operator
`docs/hackathon303/assets/dashboard-capture-2026-12-06.md`
(`https://imphnen.dev/hackaton-anti-judol/tim`). Angka di bawah disalin
persis dari capture; interpretasi ditandai eksplisit.

## Ringkasan capture

| Field | Nilai pada capture |
|---|---|
| Submission tim | **3** |
| Klaster | **2** |
| Skor sementara | **9,1** |
| Peringkat sementara | **#273** (sebelum submit final tercatat #269) |
| Jatah kirim | **terpakai** (“Jatah kirimmu sudah terpakai”) |
| Countdown | 7 hari 6 jam 53 menit sampai pengumuman |
| API key Netra | **dicabut** — “Hackaton selesai” |

## Submission ke-3 — paket final v2

Paket yang dikirim operator: `docs/hackathon303/final-submission/`
(`dossier.pdf` SHA-256 `98ee1b1266ec3efd7f1aca03bac6d23ba6d2b1513c96a7bdd7aae019d85a5307`,
`claims.json` SHA-256 `fc7c7a33ad6e35e2ac66089eabe98d98a7071ead075bb57434760056b666ac64`,
13 item, `cluster_claim` 28 host).

Capture menampilkan untuk submission ke-3: **0 poin, 0 dari 13 item
dihitung, kredit konfirmasi 0,1 di klaster ini.** Status per item:

| Item | Poin nominal | Status capture |
|---|---:|---|
| `EVID_BASIC` | 1 | Ditahan |
| `EVID_ACTIVE` | 1 | Ditahan |
| `EVID_KEYWORD` | 1 | Ditahan |
| `EVID_FINGERPRINT` | 1 | Ditahan |
| `KLASTER_SIG1` | 1 | Ditahan |
| `KLASTER_SIG2` | 2 | Ditahan |
| `KLASTER_3` | 3 | Ditahan |
| `KLASTER_10` | 3 | Ditahan |
| `KLASTER_DOSSIER` | 3 | Ditahan |
| `LINK_ALT` | 2 | Ditahan |
| `ADS_NETWORK` | 3 | Ditahan |
| `ADS_AUDIT` | 3 | Ditahan |
| `LEGAL_CLAIM` | 2 | **Tidak dihitung** |

Alasan panitia untuk `LEGAL_CLAIM`, tertulis pada capture:

> Item LEGAL tidak dinilai: situs judol memang ilegal, jadi lisensi, ToS, dan badge 18+ bukan bukti.

Interpretasi (ditandai sebagai interpretasi): 12 item “Ditahan” belum dinilai
pada saat capture dan mengikuti audit panitia; angka final dapat bergerak
sampai pengumuman. Capture juga menampilkan nilai 0 pada ringkasan
submission ke-1 dan ke-2, sementara total sementara tim tetap **9,1** —
rekonsiliasi final adalah wewenang audit panitia (top 50 + wildcard),
bukan angka pada ringkasan sementara ini. Dokumen status historis
`docs/FINAL-2026-12-06.md` §2–§3 tetap mencatat skor historis `CL-00002`
(9 = 4 item + 5 konfirmasi) dan `CL-01037` (0,1) apa adanya.

## Kabar panitia pada capture yang sama

- Di luar TOP 50: sertifikat persentil sesuai rank terakhir.
- Kredit $10 per orang bagi siapa saja yang attempt submit, meskipun gagal
  submit, dengan syarat email terdaftar di `https://netra.sh`.
- Kunci API Netra tim dicabut; request dengan key lama ditolak.

## Pelajaran permanen

1. **`LEGAL_CLAIM` tidak pernah bernilai untuk situs judol ilegal.** Jangan
   klaim lagi pada submission judol mana pun: panitia menyatakan lisensi,
   ToS, dan badge 18+ bukan bukti.
2. Gate gambar per halaman bukti tetap syarat mutlak (pelajaran `CL-01037`).
3. Bukti per halaman harus anti-self-referential: sitiran `EVID_ACTIVE` wajib
   menunjuk halaman berisi header/IP/arsip, bukan tabel klaim (pelajaran
   `CL-00002`); paket v2 memperbaikinya, dan item-itemnya kini berstatus
   Ditahan untuk audit, bukan ditolak pada pemeriksaan awal.

# Playbook Submission — Hackathon Berantas Web Ilegal (IMPHNEN 2026)

> **Update 6 Des 2026:** untuk run dengan browser automation OpenCode Mac,
> lihat `docs/COORDINATION-3NODE.md`. Playbook ini tetap berlaku untuk aturan
> link, normalisasi, dan larangan; "tanpa auto-submit" berarti tanpa submit
> liar — Mac submit lewat gate koordinator.

**Untuk:** Peserta / Tim **Solo Hunter**
**Status:** Judol-Hunter aktif 24/7 di VPS, autopilot berjalan, tidak ada auto-submit.
**Dibuat:** 2026-11-30

---

## 0. Ringkasan — apa yang harus kamu submit

| # | Yang disubmit | Kapan | Di mana | Status |
|-|-|-|-|-|
| 1 | Registrasi / upgrade tim | sebelum **Jum 4 Des 2026 00:00 WIB** | akun IMPHNEN | perlu dilakukan |
| 2 | URL judol terverifikasi (batch 20) | **Sab 5 Des 00:00 WIB – Min 6 Des 00:00 WIB** | formulir resmi `imphnen.dev/hackaton-anti-judol` | manual, berulang |
| 3 | Write-up (jika Top 3) | setelah pengumuman **14 Des 2026** | sesuai instruksi panitia | nanti |
| 4 | Bukti pendukung (jika diminta) | saat diminta panitia | screenshot dashboard/statistik | siapkan |

**Aturan keras:** maksimal **20 link per kiriman**, jeda **3,0 detik**, **tanpa auto-submit**. Semua pengiriman dilakukan tangan.

---

## 1. Sebelum hackathon — checklist

- [ ] Pastikan akun IMPHNEN aktif dan sudah terdaftar.
- [ ] Jika ikut tim: lakukan upgrade/join tim **sebelum Jum 4 Des 00:00 WIB** (pengingat masuk Telegram Kam 3 Des 23:00 WIB).
- [ ] Buka dashboard dan pastikan angka `verified_ready` masuk akal.
- [ ] Cek Telegram sudah menerima pesan dari @OCNiuBot.
- [ ] Siapkan dua jendela browser: kiri dashboard, kanan formulir resmi.
- [ ] Pastikan koneksi Tailscale/SSH tunnel aktif.

---

## 2. Akses dashboard

### Opsi A — Tailscale (disarankan)

```
https://arch-kali-baik2641-client-cloudbaik-id.tailec8707.ts.net/
```

Buka dari Mac/HP yang login ke tailnet yang sama. Tidak perlu buka port publik.

### Opsi B — SSH tunnel

```bash
ssh -L 8080:127.0.0.1:8080 ubuntu@<IP_VPS>
# buka http://localhost:8080
```

---

## 3. Aturan link yang boleh disubmit

Link harus berstatus **`verified_ready`** dan sudah dinormalisasi sesuai aturan IMPHNEN:

- tanpa `http://` / `https://`
- tanpa `www.`
- domain huruf kecil
- tanpa `?query` dan `#fragment`
- tanpa trailing `/`
- panjang ≤ 300 karakter
- bukan IP, bukan `localhost`, bukan port/userinfo
- bukan domain aman / berita / parked
- bukan duplikat setelah normalisasi

Dashboard sudah melakukan ini otomatis. Jangan mengedit link secara manual kecuali diminta.

---

## 4. Alur Day-0 (langkah demi langkah)

Waktu: **Sabtu 5 Desember 2026, 00:00 WIB** sampai **Minggu 6 Desember 2026, 00:00 WIB**.

1. Buka dashboard → tab **⚡ Day-0 Blitz (Batch 20)**.
2. Buka formulir resmi di jendela kanan: `imphnen.dev/hackaton-anti-judol`.
3. Pilih **Tier 1** lebih dulu.
4. Klik **⚡ AMBIL & SALIN 20 LINK BERIKUTNYA**.
   - Sistem mengambil 20 link secara atomik (tidak dobel).
   - Link otomatis tersalin ke clipboard.
5. Tempel (`Cmd+V` / `Ctrl+V`) ke kolom formulir resmi.
6. Klik kirim di formulir resmi (manual).
7. Kembali ke dashboard → klik **✅ Tandai Sudah Disubmit**.
8. Tunggu jeda **3,0 detik** sampai indikator hijau.
9. Ulangi langkah 4–8 sampai Tier 1 habis.
10. Lanjut ke **Tier 2** dengan alur yang sama.
11. Sepanjang 24 jam, autopilot terus menambah link baru. Cek tab Ringkasan secara berkala dan ulangi panen.

**Jangan:**
- mengirim lebih dari 20 link per kiriman,
- mengirim lebih cepat dari jeda 3 detik,
- memakai bot/script untuk auto-submit ke `imphnen.dev`,
- mengubah link hasil normalisasi tanpa alasan.

---

## 5. H-4 — re-verifikasi

**Jumat 4 Desember 2026, 20:00 WIB** timer berjalan otomatis:

- Menjalankan `verify --limit 500 --reverify`.
- Link yang mati/diblokir Komdigi dibuang dari antrean siap.
- Ringkasan hasil dikirim ke Telegram.

Yang kamu lakukan: baca pesan Telegram, lalu cek dashboard. Tidak perlu menekan apa pun kecuali ingin memicu manual dari tombol **🔄 Re-Cek URL Siap (H-4 Jam)**.

---

## 6. Review Kilat harian

Setiap hari pukul **09:00 WIB** pengingat masuk Telegram:

- Buka tab **Review Kilat**.
- Tekan **`A`** untuk approve, **`1`** untuk approve Tier 1, **`X`** untuk tolak, **`N`** untuk skip.
- Bersihkan antrean `needs_review`.
- Cek `/api/stats` untuk memastikan angka naik.

---

## 7. Write-up (setelah pengumuman)

Jika masuk **Top 3**:

1. Buka tab **Pengaturan & Write-Up**.
2. Isi `team_name` (sekarang: **Solo Hunter** — ganti jika tim berubah).
3. Klik **✨ Generate Write-Up**.
4. Simpan `WRITEUP-IMPHNEN-2026.md`.
5. Kirim ke panitia sesuai instruksi resmi.

Catatan: statistik di write-up diambil dari database saat generate. Generate ulang setelah semua submission selesai agar angkanya final.

---

## 8. Lokasi data dan backup

| Data | Lokasi |
|-|-|
| Database | `/home/ubuntu/judol-hunter/data/hunter.db` |
| Backup | `/home/ubuntu/judol-hunter/data/backup/` |
| Write-up | `/home/ubuntu/judol-hunter/WRITEUP-IMPHNEN-2026.md` |
| Log H-4 | `/home/ubuntu/judol-hunter/data/h4-verify-last.log` |
| Statistik | dashboard `/api/stats` atau `cli.py stats` |

Backup otomatis dilakukan sebelum Day-0. Jika perlu backup manual, gunakan SQLite online backup (jangan copy file DB saat service hidup).

---

## 9. Troubleshooting cepat

| Gejala | Tindakan |
|-|-|
| Dashboard tidak terbuka | Cek Tailscale aktif; atau pakai SSH tunnel |
| Telegram tidak masuk | Cek bot @OCNiuBot, lalu `journalctl -t judol-hunter -n 20` |
| Angka tidak bertambah | Cek `systemctl status judol-hunter`; lihat `journalctl -u judol-hunter -f` |
| Link terasa basi | Jalankan re-verify manual dari dashboard |
| Formulir menolak link | Pastikan link sudah ternormalisasi (tanpa `http/www`, tanpa query) |
| Service mati | `systemctl restart judol-hunter` |

---

## 10. Larangan

- Tidak ada auto-submit ke `imphnen.dev`.
- Tidak ada eksploitasi, port scanning, brute-force, defacement, atau perubahan target.
- Tidak ada form filling/login ke situs target.
- Tidak ada kontak ke target, WhatsApp, atau panitia di luar kanal resmi.
- Jangan menyalin token bot ke dokumen/chat publik.

---

## 11. Checklist ringkas Day-0

```
[ ] 23:55 WIB — buka dashboard + formulir resmi
[ ] 00:00 WIB — mulai Tier 1
[ ] Ambil 20 → paste → kirim → tandai → jeda 3 detik
[ ] Ulangi sampai Tier 1 habis
[ ] Lanjut Tier 2
[ ] Cek link baru tiap beberapa jam
[ ] 23:50 WIB Minggu — stop, pastikan semua batch ditandai
[ ] Simpan statistik akhir
```

---

*Dokumen ini disimpan di VPS dan dikirim ke Telegram. Tidak memuat token atau kredensial.*

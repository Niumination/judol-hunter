# Audit P0 — jangan submit tanpa verifikasi

Status: prototipe; **belum siap untuk submission produksi**. Instruksi atau klaim kesiapan dalam dokumen lain dan ZIP lama dikesampingkan oleh dokumen ini.

0. **Guard aktif:** `build()` dinonaktifkan dan CLI dossier akan gagal secara sengaja. Pemeriksa mekanis tersedia di `docs/AUDIT-DOSSIER-LOKAL.md`; bukan bukti kesesuaian atau persetujuan.
1. **Dossier dan evidence_page:** pengujian render menunjukkan halaman acuan hasil pass pertama dapat bergeser di PDF akhir. Periksa setiap item terhadap halaman PDF akhir. Parser/generator memberi beberapa klaim berdasarkan keberadaan field, tidak membuktikan pemenuhan syarat atau keberadaan screenshot. Jangan gunakan poin otomatis sebagai skor tervalidasi.
2. **Atribusi alat dan AI:** `dossier.py` mengisi `tools_used` dan `ai_used` secara hardcoded, meskipun belum tentu digunakan. Perbaiki berdasarkan log aktual di PDF dan JSON sebelum digunakan. Tidak boleh mengaku menggunakan alat atau AI tanpa bukti nyata.
3. **Data simulasi:** PDF di `example-output/` berisi data sintetis, termasuk detail aksi/tiket; bukan ekstrak setia contoh resmi dan bukan bukti. Jangan kirim laporan, klaim, atau submission berdasarkan contoh tersebut. Label simulasi telah ditambahkan pada setiap halaman.
4. **Payment gateway:** daftar prefix tidak didukung sumber primer yang cukup. Pemetaan otomatis dinonaktifkan; jangan menyimpulkan bank/aggregator dari prefix semata. Tidak ada tabel PG berbasis bukti nyata dalam paket ini. Penilaian PAY_VA harus mengikuti syarat resmi dan bukti aktual, bukan semata hasil fungsi identifikasi.
5. **Antrean:** Fungsi ready, timer dan pencatatan submit kini dinonaktifkan karena tidak aman dan tidak terhubung ke portal. `submit` hanya mencatat lokal; bukan pengiriman portal. Periksa lagi batas waktu dan jeda secara manual saat mengirim. State berbasis direktori kerja dan tidak aman untuk penggunaan bersamaan oleh banyak proses.
6. **Pemilihan klaim:** algoritma tier bersifat heuristik, bukan penilaian resmi atau optimasi skor, dan tidak menjamin prasyarat terpenuhi setelah pemilihan cap. Prioritas ACT juga dapat tersisih. Periksa semua prasyarat dan bukti secara manual.
7. **VPS/sync:** belum diuji end-to-end pada kedua VPS. Jangan overwrite checkout atau database yang sudah berjalan. Backup, bandingkan perubahan dan uji di direktori terpisah. ZIP tidak berisi metadata Git; `git pull` bukan cara mengambil patch lokal ini.
8. **Vercel:** listing project ditolak karena izin/scope token. Belum ada deployment. Dashboard statis bukan sumber kebenaran sinkron antaroperator; jangan unggah bukti sensitif atau kunci ke situs publik.
9. **Aturan dan waktu:** validasi ulang Handbook, pengumuman terbaru panitia, zona waktu dan jam mesin. Waktu jendela AI berasal dari keterangan pengguna tentang technical meeting; belum diverifikasi secara independen.

Tes regresi terakhir: 53 passed, 1 warning (audit lokal; bukan uji VPS atau kompetisi). Tes tersebut tidak membuktikan keamanan submission atau kebenaran klaim di atas.

10. **Enrichment:** `enrich.py` melakukan request terhadap path yang telah ditentukan dan mengikuti tautan; jangan jalankan sebelum cakupan dan larangan panitia diverifikasi. GET tidak selalu berarti aktivitas diizinkan.

11. **Sinkronisasi:** `ops/sync-vps.sh` dinonaktifkan karena path tujuan salah dan rsync bisa menimpa data lokal. Ada staging offline yang diuji sintetis, tetapi belum ada pengganti transfer jaringan/merge yang diuji di VPS. Perintah runbook lama, termasuk VACUUM, setup dan overwrite .env, tidak boleh dijalankan tanpa tinjauan.

12. **Screenshot:** helper Playwright dinonaktifkan; browser menjalankan skrip pihak ketiga, dapat mengirim request lain, dan screenshot tidak memperlihatkan address bar/jam.
13. **Pembayaran dan takedown:** render PAY_DOSSIER dan drafts takedown otomatis dinonaktifkan karena mengandung pernyataan faktual generik yang belum terverifikasi.
14. **AI:** `ops/ai_review.py` dan rate gate baru diuji mock/lokal; pemanggil lama tidak menggunakan gate. Terapkan kebijakan satu pemanggil; lihat `docs/AI-GATE.md`.
15. **Dashboard:** versi lama menampilkan timer/status dan interpolasi HTML yang tidak aman; diganti halaman statis dinonaktifkan.

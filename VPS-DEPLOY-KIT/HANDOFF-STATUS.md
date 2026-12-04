# Handoff — status jujur per audit lokal

## Yang siap dipindahkan sebagai bahan persiapan

- Kajian statis ARTEX/RedAmon (`docs/ARTEX-REDAMON-REVIEW.md`), pedoman keamanan, template dossier kosong Lampiran D (`templates/TEMPLATE-DOSSIER-REVIEW.docx`), contoh fiktif berlabel, audit dan daftar larangan.
- Utilitas lokal `preflight.py`, staging + verifikasi SHA-256, manifest bukti, generator draft review, pemeriksa mekanis PDF, dan `ai_review.py` + SQLite rate gate; lihat dokumentasi masing-masing. Hasil uji sintetis tidak memvalidasi bukti nyata.
- Patch `judol-hunter-audit.patch` untuk **ditinjau**, dibuat terhadap commit `7a91790d2a856f4b5a30bba69f096d5dcadf9956`, telah diuji `git apply --check` pada salinan bersih commit tersebut. Bukan jaminan berlaku pada repo VPS yang mungkin sudah berkembang. Jangan apply tanpa backup, `git status`, meninjau diff dan pengujian di checkout terpisah. ZIP source tidak memuat `.git`.

## Yang sengaja dinonaktifkan

Generator dossier lama, command CLI `enrich`, screenshot Playwright, draft pembayaran dan takedown, queue timer/kesiapan dan sinkronisasi lama dinonaktifkan. Dashboard lama diganti peringatan statis. Ini **bukan** sistem otomatis siap produksi: ada masalah klaim, ruang lingkup request, dan potensi overwrite. Modul-level `Enricher` dan sistem lama/autopilot lain masih ada dan **tidak otomatis dinonaktifkan**; jangan jalankan terhadap target sampai ditinjau.

## Yang belum bisa dinyatakan selesai di sini

1. Dossier final yang lengkap dengan bukti dan screenshot nyata serta klaim yang dibuktikan per halaman. Tidak ada bukti nyata dalam workspace ini. Template dan generator draft tidak boleh langsung disubmit.
2. Identifikasi PG, kontak abuse, tiket, hasil tindakan dan baseline untuk klaster nyata; semuanya harus diverifikasi per kasus. Belum ada laporan/tiket yang dikirim.
3. Transfer dan integrasi kedua VPS, backup, hardware, kredensial, izin dan kondisi service yang benar. Staging baru hanya operasi lokal dan diuji sintetis.
4. Pembatasan scope di semua jalur jaringan: redirect, DNS/IP dan proses browser. Tidak ada guard universal, termasuk untuk agent pihak ketiga. Jangan gunakan ARTEX/RedAmon untuk target kompetisi.
5. Akses Netra sungguhan, waktu resmi dan perilaku endpoint, limiter di lingkungan nyata, portal submission dan klaim yang diakui panitia. Rate gate hanya berlaku bagi pemanggil yang memakainya dan bukan pengganti pengendalian semua proses.
6. Uji eksekusi lengkap dua VPS dan keputusan hukum/peraturan. Tidak ada pengujian terhadap VPS maupun target atau deployment dari sini.

## Urutan perpindahan aman, bukan otorisasi otomatis

1. Salin ZIP ke direktori staging baru di masing-masing VPS; cek hash dan isi; jangan overwrite direktori kerja/`.env`/DB/service yang sudah ada. Simpan backup yang bisa dipulihkan.
2. Baca `AUDIT-P0.md`, `docs/EXECUTION-SAFETY.md`, `docs/STAGING-DAN-EVIDENCE.md`, `docs/AI-GATE.md`. Jalankan `preflight.py` hanya setelah meninjau kode.
3. Hermes dan OpenCode membandingkan repo VPS dengan patch dan kondisi aktual, melaporkan perbedaan serta rencana sebelum melakukan perubahan. Jangan copy patch secara membabi buta.
4. Konfirmasi rules of engagement, jendela AI, keamanan data dan alur bukti ke panitia. Identifikasi pemanggil AI yang ada dan hentikan duplikasi sebelum menggunakan gate. Tidak ada auto-submit.
5. Setelah ada bukti yang sah: operator menyusun dossier sendiri, menyertakan seluruh bukti dalam PDF, menyandingkan claims dengan PDF final dan menjalankan QA manual. Kirim hanya setelah verifikasi menyeluruh; simpan konfirmasi asli.

Klaim kemenangan, skor final atau kesiapan keseluruhan tidak dapat dijamin. Gunakan instruksi yang telah direview, bukan runbook lama yang ditandai arsip.

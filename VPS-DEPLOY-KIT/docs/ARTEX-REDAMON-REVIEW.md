# Kajian ARTEX + RedAmon untuk Judol-Hunter

## Metode dan batas

Kajian statis terbatas atas README dan file terpilih, bukan audit menyeluruh; tidak menjalankan installer, container, agent, pemindai, atau kode kedua proyek. Snapshot yang ditinjau:

- [BaaRai/ARTEX](https://github.com/BaaRai/ARTEX), commit `490b4e68310ab28babc52a3db6db1a1b4e7117ed`, lisensi AGPL-3.0 (`LICENSE`). README menguraikan planner/worker, dua graph, bukti dan pembatas scope. Diperiksa juga `agent/data_envelope.go`, `evidence/store.go`, `docs/OPS.md`.
- [samugit83/redamon](https://github.com/samugit83/redamon), commit `bfa40dbe68e4504d3ea22113e8b258c237bd494b`, lisensi MIT (`LICENSE`). README menguraikan pemetaan graph, pipeline recon, agent exploitation dan approval gate. Diperiksa juga `agentic/prompt_safety.py`, `agentic/orchestrator_helpers/roe_gate.py` (lokasi), dan `recon/tests/test_roe_redirect_following.py`.

Tidak menyatakan semua fitur aman/cocok, semua klaim performa benar, atau kompatibilitas Netra sudah diuji. Jangan salin kode tanpa review lisensi serta kewajiban distribusi; dokumen ini mengadaptasi ide, bukan menyalin implementasi.

## Keputusan untuk kompetisi

**Jangan deploy atau arahkan ARTEX/RedAmon ke target.** Keduanya adalah platform pentest yang menyertakan otomasi aktif/offensif; approval bawaan bukan izin hukum atau izin panitia. Jangan aktifkan eksploitasi, brute-force, port scanning, login, transaksi, post-exploitation, perubahan target, atau auto-submit. Operasi yang tampak pasif seperti request path dan redirect juga harus ditinjau terhadap aturan dan cakupan. Pengujian kemampuan ofensif hanya di lab milik sendiri atau secara eksplisit diizinkan dan di luar proses kompetisi.

## Ide yang dapat diterapkan, tanpa mengimpor kode

| Ide | Dasar yang ditinjau | Adaptasi yang disarankan | Status dalam kit |
|---|---|---|---|
| Evidence content-addressed | ARTEX `evidence/store.go`: SHA-256, verifikasi ukuran, staging dan rename | Simpan artefak mentah; hash; provenance waktu/sumber; pisahkan snapshot dari interpretasi | Hash dan audit dasar tersedia; penyimpanan atomik/content-addressed belum dibuat |
| Scope fail-closed | ARTEX `guard/`, RedAmon `roe_gate.py`; test redirect RedAmon menunjukkan risiko lintas batas | Putuskan izin per aksi, host, path, redirect dan waktu; default deny; semua redirect ditinjau lagi | Belum ada guard jaringan terpadu; `enrich.py` jangan dijalankan tanpa review |
| Konten target tidak tepercaya | ARTEX `agent/data_envelope.go`; RedAmon `prompt_safety.py` | Batas data untuk model, tanpa memberikan teks target otoritas; izin tool tetap dipaksa di luar model | Disiapkan kebijakan di `EXECUTION-SAFETY.md`; pembungkus kode belum terintegrasi |
| Approval dan audit trail | README kedua proyek | Manusia meninjau sebelum melapor/mensubmit; simpan referensi asli dan keputusan | Draft/timer lokal saja; verifikasi dan pengiriman manual |
| Graph berprovenance | README kedua proyek | Pisahkan domain, instrumen dan observasi; masing-masing edge disertai bukti dan waktu; jangan gabungkan berdasar satu sinyal lemah | `cluster.py` ada; graph bukti terperinci belum teruji |
| Budget/isolasi | ARTEX README; RedAmon README dan RoE tests | Satu pemanggil AI + pembatas laju nyata; sumber daya dan retry dibatasi; jangan asumsikan concurrency=4 berarti 30 RPM | Rencana ada; rate limiter bersama yang teruji belum ada |

## Prioritas kerja engineering berikutnya

1. Tinjau pengambilan bukti dan izin tiap aksi; desain scope guard **sebelum** network request termasuk redirect, DNS/IP privat dan lintas host. Jangan anggap Markdown prompt sebagai security boundary.
2. Buat evidence manifest per observasi dengan hash, waktu berzona, sumber, metode, status, redaksi dan relasi klaim; uji koreksi/tampering. Hash saja tidak membuktikan keaslian.
3. Perbaiki dossier final berbasis data operator dan bukti, render halaman stabil, lalu uji secara independen setiap klaim. Draft saat ini bukan final.
4. Buat rate limiter tersentralisasi sebelum memakai banyak worker; sertakan retry/backoff dan catatan penggunaan tanpa key/data sensitif. Jendela AI mengikuti keterangan technical meeting dari pengguna; cocokkan lagi dengan panitia.
5. Ganti sync rusak dengan staging non-destructive, manifest hash dan verifikasi; uji di direktori sementara di kedua VPS sebelum sinkronisasi nyata.

## Sumber aturan yang perlu diwaspadai

Handbook halaman 8 menyebut 30 RPM dan kewajiban AI; halaman 14 §9.2 melarang mengirim data pribadi sensitif ke dossier/grup, sedangkan halaman 17 §12 memuat redaksi yang bertentangan dan meminta data lengkap. Ambil pendekatan paling aman: jangan kirim NIK, HP korban atau kredensial; minta klarifikasi panitia melalui kanal resmi sebelum keputusan final. Jangan mengasumsikan fitur atau izin dari README proyek dapat mengesampingkan aturan kompetisi atau hukum.

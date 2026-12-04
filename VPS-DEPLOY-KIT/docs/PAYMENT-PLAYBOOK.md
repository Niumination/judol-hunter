> **PERINGATAN AUDIT:** Dokumen lama ini belum diverifikasi dan dapat memuat instruksi yang salah/berisiko. `AUDIT-P0.md` dan `docs/EXECUTION-SAFETY.md` mengesampingkannya. Jangan jalankan perintah atau gunakan klaimnya tanpa review. Generator dossier dan sync lama dinonaktifkan.

# Payment Gateway Playbook — Poin 4 Tertinggi

Handbook Lampiran A.4: `PAY_BANK 4`, `PAY_EWALLET 4`, `PAY_QRIS 4`, `PAY_VA 4 (AUTO)`, `PAY_MAP 4`, `PAY_DOSSIER 4 (JURI)`.
Semua dari halaman deposit publik tanpa login. Kutip verbatim. NIK/HP tidak dicantumkan.

## Alur per klaster
1. Screenshot halaman deposit (Playwright, viewport penuh, teks terbaca, URL + jam terlihat) → `arena303/screenshot.py`
2. Ekstrak via `signals.extract_payments()` (regex bank/e-wallet/NMID/VA) + AI (Worker 4) untuk halaman kotor.
3. Identifikasi PG via `arena303/pg_map.py` — prefix VA + pola respons. Tandai SEMI. Jangan tebak.
   - Contoh resmi: `3901` = VA BCA via aggregator (contoh-submission.pdf). Itu SEMI, bukan AUTO.
4. Bangun `PAY_MAP` (instrumen + PG + minimum + jam + mata uang) → Markdown dossier §6.
5. Untuk 1–2 klaster terbaik: render `PAY_DOSSIER` via `arena303/pay_dossier.py` → kirim ke abuse desk PG/bank.

## Checklist sebelum klaim PAY_*
- [ ] Screenshot deposit ada, URL + waktu terlihat, tidak diedit
- [ ] Nomor/nama dikutip verbatim, tidak ditebak
- [ ] NMID format `ID\d{13,20}` benar
- [ ] Prefix VA → PG ditulis sebagai SEMI dengan catatan verifikasi
- [ ] Minimum deposit + mata uang + jam tercatat bila ada
- [ ] `ai_used` mencatat ekstraksi AI (bila dipakai)

## Yang tidak boleh
- Mengarang nomor/nama/PG
- Klaim `PAY_VA` tanpa screenshot + respons halaman konfirmasi
- Sertakan NIK/HP korban/kredensial mentah
- Kirim data pribadi sensitif ke grup WA

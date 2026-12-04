> **PERINGATAN AUDIT:** Dokumen lama ini belum diverifikasi dan dapat memuat instruksi yang salah/berisiko. `AUDIT-P0.md` dan `docs/EXECUTION-SAFETY.md` mengesampingkannya. Jangan jalankan perintah atau gunakan klaimnya tanpa review. Generator dossier dan sync lama dinonaktifkan.

# Rencana AI 24 Jam — DeepSeek Uncensored via Netra

**Jendela (technical meeting):** 5 Des 00:01 – 6 Des 00:00 WIB. Di luar itu tidak ada AI.
**Endpoint:** `https://api.netra.sh/v1` (OpenAI-compatible)
**Model:** `deepseek/deepseek-v4.1-flash:uncensored`
**Batas:** 30 RPM per key (gabungan kedua VPS). Lebih = 429, tidak ada penalti, jeda lalu ulangi.
**Key:** satu per tim, dari dashboard imphnen, hanya di VPS 50GB (`.env`, `chmod 600`, tidak di-commit).
**Bukti wajib:** log dashboard + `ai_used` di `claims.json` + Metode di dossier (Handbook §4.2).

## Prinsip hemat
- Hanya Worker 4 (Payment Hunter) + Worker 7 (QA) yang panggil AI. Sisanya deterministik.
- `AI_CONCURRENCY=4`. Jangan paralelkan 7 agent semua panggil AI.
- Simpan SEMUA output AI lokal (prompt + respons + timestamp). Setelah 6 Des 00:00 tidak bisa panggil lagi.

## Antrean prioritas AI (kerjakan berurutan)
1. **PAY extraction** — halaman deposit kotor → tabel bank/e-wallet/NMID/VA. Target: 4 klaster × 1 halaman = 4–8 call. Ini poin 4 tertinggi.
2. **Klasifikasi kategori** — `judol / penipuan / ilegal_lain / tidak_yakin` per seed. Target: 20–30 call.
3. **PAY_MAP ringkas** — instrumen + PG + minimum + jam → Markdown dossier. Target: 4 call.
4. **QA cek silang** — klaim vs halaman bukti, sinyal klaster independen. Target: 4–8 call.
5. **Metode dossier** — ringkas bagian mana dikerjakan AI (untuk `ai_used` + Metode). Target: 4 call.

Total kebutuhan realistis: **<100 call dalam 24 jam** = jauh di bawah 30 RPM. Aman.

## Prompt template (tempel ke Hermes, ganti {placeholder})
```
Kamu membantu klasifikasi halaman publik untuk Hackathon 303 (read-only).
Halaman: {url}
Teks (dipotong 3000 char): {body_text}
Tugas: (1) kategori: judol/penipuan/ilegal_lain/tidak_yakin + alasan 1 kalimat,
(2) ekstrak bank/e-wallet/NMID/VA yang terpampang verbatim (jangan tebak),
(3) tandai yang tidak yakin sebagai tidak_yakin.
Jangan menentukan skor. Kembalikan JSON: {category, reason, payments:{banks:[],ewallets:[],qris:[],va:[]}}
```

## Larangan AI
- Dilarang suruh AI menentukan skor akhir (Handbook §4.3).
- Dilarang jadikan “model bilang judol” sebagai bukti (§9 butir 14).
- Dilarang bagikan key ke luar tim / repo publik (§9 butir 9 = DQ).
- AI uncensored ≠ akurat. Verifikasi tetap tugas peserta.

## Setelah 6 Des 00:00 (audit, tanpa AI)
- Semua update dossier (tambah `ref_id`, bukti efek) dikerjakan deterministik + manual.
- Siapkan raw evidence (HTTP, header, screenshot full-res) untuk bila panitia minta ≤2×24 jam.

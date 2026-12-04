# Hackathon 303 — Jadwal & Konflik Sumber (rekonsiliasi jujur)

> Kami **tidak** menjanjikan kompetisi "besok" tanpa memeriksa jam mesin. Kamu
> meralat jadwal; ini catatan pemeriksaan + semua sumber. Verifikasi ulang ke
> dashboard `imphnen.dev` + grup WhatsApp + panitia, dan `date` di mesin.

## Jam sistem saat dicek (VPS ini, UTC + WIB)

```
UTC : (cek `date -u`)
WIB : (cek `TZ=Asia/Jakarta date`)
```
Catatan: pada pemeriksaan terakhir sistem menunjukkan **Sabtu 5 Des 2026 ~01:06 WIB**
(= Jumat 4 Des 2026 ~18:06 UTC), meski koreksi kamu mengatakan **kompetisi besok**.
Jam mesin tetap bisa berbeda dari keputusan panitia. **Panitia + dashboard menang.**

## Empat sumber jadwal (dan konfliknya)

| Sumber | Teks asli | Akibat |
|-|-|-|
| **Handbook v1.0 (§3/§4, resmi; menggantikan imphnen.dev)** | **5 Des 00.00 – 6 Des 00.00 WIB**, 24 jam | Batas submit **6 Des 00.00 WIB** |
| **Deck `Deck Hackathon 303 (revisi).pptx`** | Slide 1/2: hackathon **Sabtu malam 5 Des**, dibuka **00.01 WIB**, ditutup **23.59 WIB hari yang sama**; slide 5 Q&A → start 00.01 WIB **Minggu 6 Des** | **Bertabrakan** dengan Handbook! Slide 1 bilang 5 Des malam; slide 2 bilang 6 Des 00.01. Deck disebut mengikuti handbook, tapi **tidak konsisten** |
| **VPS-DEPLOY-KIT runbook** | "Kompetisi sudah mulai **5 Des 00:03 WIB**"; **jendela AI 5 Des 00:01 – 6 Des 00:00 WIB** (technical meeting) | Catatan operasional, bukan ketentuan resmi; sudah ditandai **arsip/jangan eksekusi** |
| **Koreksi kamu sekarang** | "jadwal kompetisi **besok durasi selama 24 jam**" | Kamu koreksi; **prioritaskan kamu**, tapi tetap verifikasi dashboard + WA |

## Aturan aman yang kami pakai sekarang

- **Jendela submit**: siapkan untuk **24 jam**. **Jangan submit sebelum** waktu pembukaan resmi yang kamu konfirmasi (dashboard + WA). **Batas akhir = jam penutupan resmi**; lewat = tidak diterima.
- **`found_at`** tidak boleh mundur **>24 jam** dari waktu submit.
- **5 menit jeda** per submission; **60** submission berpoin penuh.
- **AI window**: kalau kunci Netra dibagikan saat pembukaan, pakai sebelum batas; kembali cek panitia.
- **Conflict** antara handbook & deck: **handbook v1.0 menang**, tapi **tanya panitia** kalau kritis.

## Yang kami JANGAN asumsikan

- Kami **tidak** auto-submit apa pun ke `imphnen.dev`.
- Kami **tidak** mengklaim jendela pasti; kami melaporkan **konflik** + sumber.
- Kami **tidak** memindahkan/overwrite data aktif tanpa backup.

**Cek cepat hari-H:** `date -u`; `TZ=Asia/Jakarta date`; dashboard; WA; `systemctl status judol-hunter`; `systemctl list-timers 'judol-hunter*'`.

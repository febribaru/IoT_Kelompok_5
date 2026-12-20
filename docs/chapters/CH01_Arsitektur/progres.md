# Progres Chapter 01 — Arsitektur Sistem IoT

**PIC:** Putra (5A)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Integrasi dokumen rancangan arsitektur Bagian 1 (`bab1_konteks_arsitektur.tex` & `.pdf`) dari Putra | [`bab1_konteks_arsitektur.tex`](./bab1_konteks_arsitektur.tex), [`bab1_konteks_arsitektur.pdf`](./bab1_konteks_arsitektur.pdf) | Selesai | Mencakup konteks masalah D2/P2, tujuan `T1`–`T7`, diagram TikZ end-to-end 5A–5C, tabel RACI & PIC, aturan antarmuka `A1`–`A5`, serta batas klaim eksplisit. |

## Dependensi
- Chapter yang dibutuhkan: — (fondasi arsitektur lintas kelas)
- PIC yang perlu dihubungi: Febri (5A), Boy (5C), dan Mel (5C) untuk sinkronisasi status implementasi aktual pada CH07–CH17.

## Kendala dan keputusan
- Kendala: Tidak ada.
- Keputusan: Dokumen Bagian 1 dipertahankan sebagai dokumen **rancangan arsitektur** (sesuai kotak peringatan *status dokumen* di dalamnya). Bukti implementasi & pengujian dirujuk ke masing-masing chapter (`CH04`–`CH13`), dan kontrak final MQTT/OTA merujuk ke `BEKU_V1.0` (`mqtt/kontrak_mqtt_v1.0.md` & `ota/kontrak_ota_v1.0.md`).
- Persetujuan yang diperlukan: Tidak ada untuk CH01 (catatan: dispensasi tanpa sensor gas fisik/mode `live` dicatat terpisah pada `docs/KEPUTUSAN_TEKNIS.md`).

## Riwayat perubahan
- 2026-12-20 — Integrasi `bab1_konteks_arsitektur.tex` dan `bab1_konteks_arsitektur.pdf` dari arsip `bab1_konteks_arsitektur.zip` milik Putra.

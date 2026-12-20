# Chapter 01 — Arsitektur Sistem IoT

**PIC:** Putra (5A)  
**Status:** Selesai  
**Dokumentasi chapter:** `docs/chapters/CH01_Arsitektur/`

## Tujuan
Merangkum konteks masalah, tujuan pembelajaran (`T1`–`T7`), rancangan alur end-to-end Python → model TinyML → ESP32-S3 → MQTT → cloud → OTA → statistik/laporan, pembagian tanggung jawab RACI, dan aturan pengelolaan antarmuka (`A1`–`A5`).

## Checklist pekerjaan
- [x] Buat diagram blok dan aliran data dari awal sampai akhir (TikZ di `bab1_konteks_arsitektur.tex` / `.pdf`).
- [x] Tetapkan batas antarmodul dan dependensi antar-PIC (tabel RACI & PIC 5A/5C).
- [x] Sinkronkan prinsip kontrak topik, muatan, `schema_version`, dan pemisahan data sintetis (`A1`–`A5`).
- [x] Catat batas klaim bahwa diagram arsitektur bukan bukti integrasi selesai (status aktual dirujuk ke CH07–CH13).

## Keluaran yang tersedia
- [bab1_konteks_arsitektur.tex](./bab1_konteks_arsitektur.tex) — Sumber LaTeX lengkap Bagian 1 (TikZ diagram, RACI, PIC, aturan antarmuka).
- [bab1_konteks_arsitektur.pdf](./bab1_konteks_arsitektur.pdf) — Hasil kompilasi PDF Bagian 1.

## Lokasi file
- [docs/arsitektur_alur.md](../../arsitektur_alur.md)
- [docs/KEPUTUSAN_TEKNIS.md](../../KEPUTUSAN_TEKNIS.md)
- [progres.md](./progres.md)

## Catatan, keputusan, dan kendala
Lihat [progres.md](./progres.md) untuk catatan tanggal integrasi dan status sinkronisasi dengan kontrak `BEKU_V1.0` (`CH09`/`CH10`).

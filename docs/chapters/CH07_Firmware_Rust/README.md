# Chapter 07 — Firmware Rust dan Inferensi ESP32-S3

**PIC:** Febri (5A)  
**Status:** Belum dimulai  
**Dokumentasi chapter:** `docs/chapters/CH07_Firmware_Rust/`

## Tujuan
Membangun firmware Rust modular pada ESP32-S3 dan menjalankan inferensi model hasil pelatihan Python.

## Checklist pekerjaan
- [ ] Tetapkan toolchain dan pendekatan firmware yang disepakati tim.
- [ ] Pisahkan modul input, preprocessing, inferensi, jaringan, telemetri, OTA, dan diagnostik.
- [ ] Ekspor bobot serta parameter preprocessing dari Python ke firmware.
- [ ] Bandingkan keluaran board dengan minimal 100 vektor acuan Python.
- [ ] Ukur waktu inferensi sekurang-kurangnya 1.000 pengulangan dan laporkan median, p95, serta maksimum.

## Keluaran yang diharapkan
- [ ] Source firmware dan file lock
- [ ] Skrip ekspor bobot
- [ ] Vektor acuan dan hasil uji board
- [ ] Hasil pengukuran waktu inferensi

## Lokasi pekerjaan
Lihat folder source/hasil pada bagian **Lokasi file** di bawah. Simpan penjelasan dan progres chapter di folder ini; jangan menggandakan source code yang sama ke folder dokumentasi.

## Lokasi file
- [firmware/](../../../firmware/)
- [firmware/src/](../../../firmware/src/)
- [progres.md](./progres.md)

*(Perbarui daftar di atas jika ada file source code, konfigurasi, atau bukti uji baru yang ditambahkan.)*

## Catatan, keputusan, dan kendala
Tuliskan keputusan teknis, dependensi dengan chapter lain, kendala, dan hal yang perlu disetujui dosen di `progres.md`.

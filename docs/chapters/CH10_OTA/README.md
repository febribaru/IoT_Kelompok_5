# Chapter 10 — Over-the-Air Update dan Rollback

**PIC:** Febri  
**Status:** Belum dimulai  
**Dokumentasi chapter:** `docs/chapters/CH10_OTA/`

## Tujuan
Mengembangkan alur OTA aman dengan verifikasi hash, partisi A/B, self-test, konfirmasi firmware, dan rollback.

## Checklist pekerjaan
- [ ] Definisikan manifest dan state machine OTA.
- [ ] Implementasikan unduh bertahap dan penulisan chunk yang idempoten.
- [ ] Verifikasi SHA-256 sebelum boot firmware baru.
- [ ] Uji update berhasil, hash salah, unduh terputus, chunk duplikat, downgrade ditolak, dan rollback.
- [ ] Karena tidak ada sensor fisik, ajukan persetujuan dosen untuk substitusi self-test ADC dengan pemeriksaan board/inferensi/jaringan.

## Keluaran yang diharapkan
- [ ] Desain state machine dan manifest
- [ ] Implementasi OTA
- [ ] Log pengujian sukses/gagal/rollback

## Lokasi pekerjaan
Lihat folder source/hasil pada bagian **Lokasi file** di bawah. Simpan penjelasan dan progres chapter di folder ini; jangan menggandakan source code yang sama ke folder dokumentasi.

## Lokasi file
Perbarui bagian ini dengan tautan relatif menuju source code, konfigurasi, dan hasil uji yang benar-benar dibuat. Contoh: `../../../firmware/` atau `../../../tests/`.

## Catatan, keputusan, dan kendala
Tuliskan keputusan teknis, dependensi dengan chapter lain, kendala, dan hal yang perlu disetujui dosen di `progres.md`.

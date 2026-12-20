# Chapter 06 — Pencegahan Data Leakage

**PIC:** Putra  
**Status:** Belum dimulai  
**Dokumentasi chapter:** `docs/chapters/CH06_Anti_Data_Leakage/`

## Tujuan
Memastikan pemisahan data dan seluruh preprocessing tidak membocorkan informasi dari batch evaluasi ke pelatihan.

## Checklist pekerjaan
- [ ] Gunakan skema pemisahan berbasis batch yang disetujui, bukan random shuffle biasa.
- [ ] Terapkan fit preprocessing hanya pada data train.
- [ ] Catat batch train/validasi/test dan alasan pemilihannya.
- [ ] Audit pipeline dan dokumentasikan potensi leakage.

## Keluaran yang diharapkan
- [ ] Dokumen strategi split
- [ ] Skrip audit leakage
- [ ] Tabel hasil evaluasi per batch

## Lokasi pekerjaan
Lihat folder source/hasil pada bagian **Lokasi file** di bawah. Simpan penjelasan dan progres chapter di folder ini; jangan menggandakan source code yang sama ke folder dokumentasi.

## Lokasi file
Perbarui bagian ini dengan tautan relatif menuju source code, konfigurasi, dan hasil uji yang benar-benar dibuat. Contoh: `../../../firmware/` atau `../../../tests/`.

## Catatan, keputusan, dan kendala
Tuliskan keputusan teknis, dependensi dengan chapter lain, kendala, dan hal yang perlu disetujui dosen di `progres.md`.

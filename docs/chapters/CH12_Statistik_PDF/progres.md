# Chapter 12 — Statistik dan Laporan PDF Otomatis

**PIC:** Mel (5C)  
**Status:** Sedang dikerjakan

## Ringkasan
Chapter ini mengelola pengolahan enam kelompok statistik wajib dari basis data dan rantai pembangkitan laporan PDF otomatis menggunakan `gnuplot` dan `LaTeX`.

## Enam Kelompok Statistik Wajib
1. Kesehatan penerimaan (diterima, ditolak, duplikat dibuang per perangkat/jam).
2. Ketersediaan perangkat (proporsi waktu daring, jumlah dan lama episode luring).
3. Sebaran hasil inferensi (frekuensi label per perangkat).
4. Kelatenan ujung ke ujung (median, p95, maksimum dalam grafik CDF).
5. Kampanye OTA (sasaran, berhasil, gagal, rollback, durasi rata-rata per keadaan).
6. Pembandingan antarperangkat (uji statistik beserta hipotesis, asumsi, ukuran efek, dan selang kepercayaan).

## Alur Pembangkitan Laporan
`query/*.sql` (dengan filter `synthetic = false`) → `agregasi.py` (`dat/*.dat`) → `statistik.py` (`hasil/stat.json` + SHA-256) → `gnuplot` (`gbr/*.pdf`) → `bangkit_nilai.py` (`nilai.tex`) → `pdflatex -no-shell-escape` → PDF laporan + SHA-256.
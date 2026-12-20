# Dashboard Pemantauan (Chapter 11 — Boy 5C)

Antarmuka operasional untuk keenam butir wajib **D1–D6** (Bab 11.4 panduan):
- **D1:** Daftar perangkat dengan 3 keadaan (`daring`, `luring_terberitahu`, `luring_hilang_kontak`).
- **D2:** Versi firmware aktif yang diambil dari **telemetri**, bukan catatan unggahan registri.
- **D3:** Deret waktu inferensi terakhir dengan filter rentang waktu (`15m`, `1j`, `24j`, `all`).
- **D4:** Kemajuan kampanye OTA per perangkat, lama di keadaan saat ini, dan deteksi perangkat mandek (`>= 15 menit`).
- **D5:** Penghitung kesehatan penerimaan (`diterima`, `ditolak`, `duplikat`, laju tolak) + tabel surat mati terbaru.
- **D6:** Daftar alarm aktif & riwayat (pesan sudah disanitasi *allowlist* oleh ingestion).

## Menjalankan
```bash
python cloud/dashboard/server.py --host 127.0.0.1 --port 8050 --db cloud/database/iot5_platform.db
```

> Tangkapan layar dasbor hanya boleh dimasukkan ke **lampiran** laporan sebagai bukti antarmuka, bukan sebagai grafik hasil atau sumber angka laporan akhir.

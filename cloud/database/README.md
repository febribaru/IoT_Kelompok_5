# Database Platform Cloud (Chapter 11 — Boy 5C)

Penyimpanan utama platform menggunakan **SQLite (WAL mode)** untuk memudahkan reproduktibilitas lokal tanpa biaya layanan cloud berbayar (sesuai Bab 2.3 panduan).

## Berkas
- [`skema.sql`](./skema.sql) — Definisi skema lengkap beserta `UNIQUE(device_id, msg_id)` dan indeks.
- [`KONTRAK_DATA_CH12.md`](./KONTRAK_DATA_CH12.md) — Pemetaan resmi tabel & kolom DB ke 6 kelompok statistik Mel (Tabel 12.1) + aturan filter wajib `synthetic = 0`.
- [`ekspor_statistik_ch12.py`](./ekspor_statistik_ch12.py) — Ekspor SQLite → `hasil/stat.json`, `stat.json.sha256`, dan `hasil/dat/*.dat` yang kompatibel langsung dengan `laporan/tools/bangkit_nilai.py` (tanpa butuh `sqlite3.exe`).
- [`migrasi/`](./migrasi/) — Skrip migrasi bertahap (`001_init.sql`, `002_penghitung_dan_indeks.sql`).
- [`contoh_kueri_agregasi.sql`](./contoh_kueri_agregasi.sql) — Contoh kueri agregasi berfilter `synthetic = 0` untuk koordinasi dengan Mel (Chapter 12).

## Pemisahan Tabel & Justifikasi Indeks
1. **Pemisahan beban:** tabel telemetri bervolume tinggi (`telemetri_inference`, `telemetri_raw`, `telemetri_health`) dipisahkan dari tabel kejadian (`kejadian_state_online`, `kejadian_alarm`, `kampanye_ota`, `ota_ack_log`, `surat_mati`).
2. **Batasan keunikan di level DB:** `UNIQUE(device_id, msg_id)` mencegah data duplikat bahkan saat dua proses ingestion berjalan bersamaan (menjawab `T-DB-01`, `T-MQTT-04`, dan Pertanyaan C3).
3. **Indeks utama:**
   - `idx_inf_device_ts(device_id, ts_efektif)` → mempercepat kueri deret waktu per perangkat pada dasbor D3 dan agregasi berjendela waktu (`T-DB-03`).
   - `idx_inf_filter(synthetic, mode, di_luar_rentang, ts_efektif)` → mempercepat penyaringan wajib `synthetic = 0` dan `mode = 'replay'` pada kueri laporan akhir Mel (`T-DB-02`).
   - `idx_audit_ts_status(ts_terima, status, synthetic)` → mempercepat ringkasan kesehatan penerimaan per jam (D5 & Tabel 12.1).
   - `idx_ota_camp_dev(campaign_id, device_id, ts_efektif)` → mempercepat pelacakan status terakhir kampanye OTA & deteksi perangkat mandek (D4).

## Retensi, Akses, dan Pencadangan
- File database runtime (`*.db`, `*.db-wal`, `*.db-shm`) **tidak di-commit** ke Git (masuk `.gitignore`).
- **Akses:** hanya layanan `ingestion`, `ota_server`, dan `dashboard` (read-only operasional) yang mengakses DB; kredensial broker tidak pernah disimpan di DB.
- **Pencadangan:** lakukan backup konsisten saat aktif memakai `sqlite3 cloud/database/iot5_platform.db ".backup backup_YYYYMMDD.db"` sebelum sesi integrasi `I2`–`I6` dan sebelum pembangkitan laporan akhir `M7`/`M8`.
- **Retensi:** selama satu semester seluruh data pengujian nyata (`I2`–`I6`) disimpan utuh agar laporan PDF dapat dibangun ulang kapan pun atas periode yang sama.

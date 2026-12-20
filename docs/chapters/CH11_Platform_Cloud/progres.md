# Progres Chapter 11 — Ingestion, Database, dan Dashboard Cloud

**PIC:** Boy (5C)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Membangun skema SQLite, migrasi, contoh kueri agregasi, & dokumentasi indeks/backup | [`cloud/database/`](../../../cloud/database/) | Selesai (kode) | Menunggu koordinasi kueri final 6 kelompok statistik Mel (CH12) |
| 2026-12-20 | Membangun layanan ingestion deklaratif V1–V8, surat mati, sanitasi allowlist, & deduplikasi DB | [`cloud/ingestion/ingestion_service.py`](../../../cloud/ingestion/ingestion_service.py) | Selesai (kode) | Lulus uji unit host; belum diuji ke broker nyata |
| 2026-12-20 | Membangun web dashboard D1–D6 (3 keadaan, FW dari telemetri, progres OTA & deteksi mandek) | [`cloud/dashboard/`](../../../cloud/dashboard/) | Selesai (kode) | Lulus uji unit host; screenshot UI menyusul setelah data nyata masuk |
| — | Uji integrasi `I2` (replay ≥30 menit) & `T-MQTT-04` (putus jaringan broker nyata) | — | Belum | Menunggu broker aktif + firmware CH09/CH08 Febri |

## Dependensi
- Chapter yang dibutuhkan: CH09 (pembekuan kontrak MQTT M2), CH10 (format `ota/status` & `ota/ack`).
- PIC yang perlu dihubungi: Febri (5A — pengirim telemetri & OTA status), Mel (5C — konsumen SQL untuk statistik & PDF CH12).

## Kendala dan keputusan
- **Stack lokal gratis:** menggunakan SQLite WAL mode + Python standard library + `paho-mqtt` sehingga seluruh platform berjalan lokal tanpa biaya layanan berbayar (sesuai Bab 2.3 panduan).
- **Pemisahan bukti:** unit test host (`tests/cloud/test_boy_5c.py`) tidak diklaim sebagai bukti integrasi broker/perangkat nyata (`hasil/` tetap bersih dari data sintetis).

## Riwayat perubahan
- 2026-12-20 — Membuat komponen database, ingestion, dashboard D1–D6, dan dokumentasi progres CH11.

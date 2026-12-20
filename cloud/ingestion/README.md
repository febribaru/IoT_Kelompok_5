# Layanan Ingestion (Chapter 11 — Boy 5C)

- [`ingestion_service.py`](./ingestion_service.py) — Subscriber MQTT wildcard (`iot5/+/+/telemetry/#`, `event/#`, `state/online`, `ota/status`, `ota/ack`).

## Fitur utama
- Validasi deklaratif membaca [`mqtt/schemas/muatan_v1.0.json`](../../mqtt/schemas/muatan_v1.0.json) (aturan `V1–V8`).
- Pesan tidak sah **tidak dibuang diam-diam**, melainkan disimpan utuh di tabel `surat_mati` beserta alasan penolakan, waktu terima, topik asal, dan versi skema diharapkan.
- Deduplikasi ditegakkan di tingkat basis data (`UNIQUE(device_id, msg_id)`), dicatat di penghitung `duplikat`.
- Penanganan `ts_sync = false`: memakai `ts_terima` sebagai `ts_efektif` dan mengosongkan `latensi_ujung_ms` (`NULL`).
- Sanitasi teks berbasis *allowlist* (Bab 11.5) untuk mencegah injeksi LaTeX maupun perintah shell.
- Nilai di luar rentang disimpan dengan tanda `di_luar_rentang = 1` (`V8`).

## Menjalankan
```bash
python cloud/ingestion/ingestion_service.py --broker 127.0.0.1 --port 1883 --db cloud/database/iot5_platform.db
```
Tambahkan `--export-dir hasil` bila ingin mengekspor `surat_mati.csv` dan `penghitung_penerimaan.csv` saat layanan dihentikan.

> Kredensial dibaca dari variabel lingkungan `MQTT_INGESTION_USER` dan `MQTT_INGESTION_PASS` (lihat `.env.example`).

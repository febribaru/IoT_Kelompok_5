# Progres Chapter 11 — Ingestion, Database, dan Dashboard Cloud

**PIC:** Boy (5C)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Membangun skema SQLite, migrasi, contoh kueri agregasi, & dokumentasi indeks/backup | [`cloud/database/`](../../../cloud/database/) | Selesai (kode) | Menunggu koordinasi kueri final 6 kelompok statistik Mel (CH12) |
| 2026-12-20 | Membangun layanan ingestion deklaratif V1–V8, surat mati, sanitasi allowlist, & deduplikasi DB | [`cloud/ingestion/ingestion_service.py`](../../../cloud/ingestion/ingestion_service.py) | Selesai (kode) | Lulus uji unit host; belum diuji ke broker nyata |
| 2026-12-20 | Membangun web dashboard D1–D6 (3 keadaan, FW dari telemetri, progres OTA & deteksi mandek) | [`cloud/dashboard/`](../../../cloud/dashboard/) | Selesai (kode) | Lulus uji unit host; screenshot UI menyusul setelah data nyata masuk |
| 2026-12-20 | Membangun kontrak data DB → statistik Mel (`KONTRAK_DATA_CH12.md`) dan peluncur lokal 1-perintah (`tools/jalankan_stack_5c.ps1`) | [`cloud/database/KONTRAK_DATA_CH12.md`](../../../cloud/database/KONTRAK_DATA_CH12.md), [`tools/jalankan_stack_5c.ps1`](../../../tools/jalankan_stack_5c.ps1) | Selesai (utilitas) | Mel bisa langsung menyusun SQL 6 kelompok statistik tanpa menunggu `I2–I4` |
| 2026-12-20 | Uji end-to-end sintetis melalui broker Mosquitto 2.1.2 nyata (loopback ACL aktif, DB sementara) | [`tests/cloud/e2e_sintetis_broker.py`](../../../tests/cloud/e2e_sintetis_broker.py) | **LULUS (sintetis)** | 6/6 tahap lulus (`diterima=10`, `ditolak=6`, `duplikat=2`), termasuk real LWT `will`, dedup QoS 1 reconnect, `V1–V6` + tolak `live`, OTA Base64/SHA-256/ack/status, & dashboard `D1–D6`. **Bukan** bukti `I2–I4` hardware |
| 2026-12-20 | Verifikasi live **`I1` di LAN** (`ingestion_service.py` + SQLite + Dashboard `http://127.0.0.1:8050`) menerima publish dari Febri | [`berita_acara_I1.md`](../CH13_Uji_Integrasi/hasil_integrasi/I1/berita_acara_I1.md) (`a9b2e4a`) | **`PASS` (I1 sintetis)** | `diterima=1`, `ditolak=0`, `duplikat=0`, `surat_mati=[]`; layanan sementara telah dihentikan bersih |
| 2026-12-20 | Menambahkan jembatan ekspor SQLite → `hasil/stat.json` & `.dat` (`ekspor_statistik_ch12.py`) kompatibel langsung dengan `laporan/tools/bangkit_nilai.py` | [`cloud/database/ekspor_statistik_ch12.py`](../../../cloud/database/ekspor_statistik_ch12.py) | Selesai (kode) | Lulus uji unit (`synthetic=0` & `ts_sync=1`); dijalankan pada DB nyata setelah `I2–I4` |
| 2026-12-20 | Verifikasi visual full-page Dashboard `D1–D6` dengan DB demo sintetis (`synthetic=1`, bebas kredensial/IP/address bar) | [`tangkapan_dasbor_preview_sintetis.png`](./tangkapan_dasbor_preview_sintetis.png) | Selesai (preview UI) | **Khusus preview sintetis** (`Sintetis=YA`, `DEMO`); screenshot data nyata menyusul setelah `I2–I4`. Server preview & DB demo telah dihapus |
| 2026-12-20 | Uji aktual **`I6` skenario broker Mosquitto restart** (stop → probe `DOWN` → start → auto-reconnect klien 5C tanpa restart manual) | [`hasil/integrasi/bukti_i6_broker_restart.log`](../../../hasil/integrasi/bukti_i6_broker_restart.log) | **LULUS (sebagian `I6`)** | `pelanggan_pencatat.py` & `ingestion_service.py` auto-reconnect (`rc=Success`), `0` baris hilang (`100` inf, `60` dup, `0` surat mati). Skenario putus *in-flight* & ESP32-S3 mati paksa masih `BELUM_DIUJI` |
| — | Uji integrasi `I2` (replay ≥30 menit penuh) & `I3`/`I4`/`I6` perangkat fisik ESP32-S3 | — | Proses | Sesi awal `I2` sudah masuk `100` baris nyata + `60` dup (`0` surat mati, ~3m24d); masih butuh durasi penuh ≥30 menit |

## Dependensi
- Chapter yang dibutuhkan: CH09 (pembekuan kontrak MQTT M2), CH10 (format `ota/status` & `ota/ack`).
- PIC yang perlu dihubungi: Febri (5A — pengirim telemetri & OTA status), Mel (5C — konsumen SQL untuk statistik & PDF CH12).

## Kendala dan keputusan
- **Stack lokal gratis:** menggunakan SQLite WAL mode + Python standard library + `paho-mqtt` sehingga seluruh platform berjalan lokal tanpa biaya layanan berbayar (sesuai Bab 2.3 panduan).
- **Pemisahan bukti:** unit test host (`tests/cloud/test_boy_5c.py`) tidak diklaim sebagai bukti integrasi broker/perangkat nyata (`hasil/` tetap bersih dari data sintetis).

## Riwayat perubahan
- 2026-12-20 — Membuat komponen database, ingestion, dashboard D1–D6, dan dokumentasi progres CH11.

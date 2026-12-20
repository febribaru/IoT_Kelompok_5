# Progres Chapter 09 — Kontrak MQTT dan Broker

**PIC:** Boy (5C)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Menyusun draf kontrak MQTT v1.0 (Lampiran A, disesuaikan D2-only tanpa sensor fisik/ADS1115) | [`mqtt/kontrak_mqtt_v1.0.md`](../../../mqtt/kontrak_mqtt_v1.0.md) | Proses | Menunggu kesepakatan & pembekuan M2 |
| 2026-12-20 | Menyusun skema validasi deklaratif & contoh payload ilustratif/sintetis | [`mqtt/schemas/muatan_v1.0.json`](../../../mqtt/schemas/muatan_v1.0.json) | Selesai (draf) | Perlu sinkronisasi jika ada revisi M2 |
| 2026-12-20 | Menyiapkan konfigurasi Mosquitto, ACL minimum privilege, dan pelanggan pencatat M1–M2 | [`mqtt/broker/`](../../../mqtt/broker/) | Selesai (konfig) | Belum diuji di server/broker nyata |
| 2026-12-20 | Melengkapi seluruh nilai teknis M2 (`tenant=k5`, `device_id=esp32s3-kel5-01`, rate limit, `V6=4096 byte`, `alarm_jenis`, `telemetry/raw` non-aktif, `mode` hanya `replay`, & pemetaan `label_idx` 0–5 dari arsip D2) | [`mqtt/kontrak_mqtt_v1.0.md`](../../../mqtt/kontrak_mqtt_v1.0.md) | Selesai (usulan v1.0) | Disampaikan ke Putra & Febri untuk konfirmasi/tanda tangan akhir |
| 2026-12-20 | Pembekuan resmi Kontrak MQTT v1.0 (`BEKU_V1.0`) setelah disetujui Putra (5A), Febri (5A), dan Boy (5C) | [`mqtt/kontrak_mqtt_v1.0.md`](../../../mqtt/kontrak_mqtt_v1.0.md) | Selesai (M2 beku) | Simpan screenshot/bukti persetujuan chat; lanjutkan penyelarasan kode `telemetri.rs` sebelum `I1`/`I2` |
| 2026-12-20 | Uji broker Mosquitto 2.1.2 lokal (port `18883`) + `paho-mqtt 2.2.0` + `mqtt/broker/acl.conf` | [`tests/cloud/test_acl_broker.py`](../../../tests/cloud/test_acl_broker.py) | **LULUS (lokal)** | Pub/sub positif `telemetry/inference` & `ota/offer` (dari `svc_ota_5c`) lulus; publish terlarang perangkat ke `ota/offer` & `ota/chunk` ditolak |
| 2026-12-20 | Uji silang `contoh_payload_sintetis_I1.json` & `contoh_manifes_lampiran_b.json` (commit `078e478` / `bc35e58` Febri) terhadap `IngestionEngine` & `ota_server.py` | [`docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/I1/`](../CH13_Uji_Integrasi/hasil_integrasi/I1/) | **LULUS (offline)** | `diterima` (`ts_sync=0`, `mode='replay'`, `synthetic=1`, `latensi_ujung_ms=NULL`); manifes OTA 15 field & tipe string cocok |
| 2026-12-20 | Sesi **`I1` live di LAN** (`10.152.93.246:1883`): Febri publish via `mosquitto_pub`, Boy verifikasi di `pelanggan_pencatat.py`, `ingestion_service.py` (DB), & dashboard D1–D6 | [`berita_acara_I1.md`](../CH13_Uji_Integrasi/hasil_integrasi/I1/berita_acara_I1.md) (`a9b2e4a`) | **`PASS` (I1 sintetis)** | `diterima=1`, `ditolak=0`, `duplikat=0`, `surat_mati` kosong; `ts_sync=0` → `ts_efektif=ts_terima`, `latensi_ujung_ms=NULL`. Broker sementara telah dimatikan & password sementara dihapus |
| 2026-12-20 | Cek silang `data/pemetaan_kelas.csv` (CH04 Putra) terhadap `BEKU_V1.0` | [`data/pemetaan_kelas.csv`](../../../data/pemetaan_kelas.csv) | **COCOK** | `1..6` (`Ethanol..Toluene`) identik dengan `label_idx` `0..5` (`etanol..toluena`) |
| — | Uji publish/subscribe nyata dengan ESP32-S3 (`I2`, `T-MQTT-01..06`) | — | Belum | Artefak `CH01–CH08` & `CH10` sudah lengkap di `main`; menunggu sesi `I2` MQTT ≥30 menit & konfirmasi dosen `SELF_TEST` |

## Dependensi
- Chapter yang dibutuhkan: CH04/CH05 (pemetaan `label_idx` 0–5 D2 dari Putra), CH07/CH08 (format JSON `firmware/src/telemetri.rs` dari Febri), CH10 (format manifes/status OTA).
- PIC yang perlu dihubungi: Putra (5A) dan Febri (5A).

## Kendala dan keputusan
- **Temuan perbedaan kontrak awal (untuk diselesaikan di M2):**
  1. `firmware/src/telemetri.rs` memakai nama medan berbeda (`model_ver`, `publish_uptime_ms`, `infer_us`, `pred_idx`, `pred_label`, `max_score`, `scores`) dan belum menyertakan 9 medan wajib bersama Lampiran A (`schema_version`, `msg_id`, `ts`, `ts_sync`, `fw_version`, `mode`, `synthetic`, dll.).
  2. `ota/manifests/contoh_manifes_lampiran_b.json` memakai `schema_version: 1` (integer) dan `ts: 0` (integer), sedangkan Lampiran B memakai string `"1.0"` dan string ISO 8601 UTC.
- **Keputusan D2-only (tanpa mode `live`):** Proyek hanya menjalankan mode `replay` (tidak menggunakan mode `live`). Topik `telemetry/raw` dicantumkan di kontrak sebagai *tidak aktif / opsional* agar struktur Lampiran A tetap utuh tanpa mengklaim akuisisi ADC fisik.
- **Verifikasi label D2:** Pemetaan kelas asli UCI `1..6` ke `label_idx` `0..5` (`etanol`, `etilena`, `amonia`, `asetaldehida`, `aseton`, `toluena`) dicocokkan langsung dengan jumlah sampel (13.910) pada arsip D2. *Catatan tambahan untuk Putra (CH04/K8):* rentang konsentrasi di file aktual (`asetaldehida` maks 300, `toluena` maks 230) sedikit berbeda dari ringkasan Tabel 4.3 panduan — layak dicatat di kartu data D2.
- **Status pembekuan:** Kontrak MQTT v1.0 & OTA v1.0 telah berstatus `BEKU_V1.0` per `2026-12-20`. Perubahan berikutnya wajib lewat usulan tertulis yang disetujui 5A & 5C.

## Riwayat perubahan
- 2026-12-20 — Membuat draf kontrak MQTT v1.0, skema deklaratif, contoh payload sintetis, konfigurasi Mosquitto + ACL, dan pelanggan pencatat M1–M2.

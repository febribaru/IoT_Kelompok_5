# Daftar Dependensi & Status Kesiapan Aktual — Chapter 13

**PIC / Lead Integrasi:** Febri (Kelas 5A)  
**Tanggal Audit Repository:** `2026-12-20`

Status dinilai secara jujur berdasarkan **isi file dan bukti eksekusi aktual di repository** (bukan sekadar keberadaan folder atau dokumentasi).

## Definisi Status
- `NOT_STARTED` — belum ada kode/artefak implementasi (hanya template README starter).
- `IN_PROGRESS` — implementasi sedang dikerjakan namun belum lengkap/belum terverifikasi penuh.
- `BLOCKED` — terhambat karena dependensi dari PIC/chapter lain atau perangkat belum siap.
- `READY` — komponen lengkap, lulus uji mandiri, dan siap masuk sesi uji integrasi bersama.
- `RUNNING` — sesi pengujian integrasi sedang berlangsung.
- `PASS` — pengujian lulus dengan bukti file terverifikasi.
- `FAIL` — pengujian gagal dengan bukti file tersimpan (riwayat tidak boleh dihapus).
- `NEEDS_APPROVAL` — membutuhkan persetujuan dosen atau kesepakatan lintas kelas (5A & 5C).

---

## Matriks Status Komponen Aktual

| Komponen | PIC | Sumber Chapter | Status Aktual | File Referensi Aktual | Dependensi & Kondisi yang Dibutuhkan | Bukti yang Dibutuhkan untuk `READY` | Kendala Saat Ini |
|---|---|---|---|---|---|---|---|
| **Arsitektur Sistem & Batas Modul** | Putra (5A) | CH01 | `NOT_STARTED` | [`docs/chapters/CH01_Arsitektur/README.md`](../CH01_Arsitektur/README.md) | Review lintas PIC terhadap `docs/arsitektur_alur.md` | Diagram blok & kesepakatan antarmuka final | Folder CH01 masih berisi template starter |
| **Dataset UCI (D2)** | Putra (5A) | CH04 | `NOT_STARTED` | [`data/README.md`](../../../data/README.md) | Berkas dataset D2 dari dosen | Metadata terverifikasi, pemetaan fitur/label, checksum | Belum ada file dataset/metadata di `data/` |
| **Model & Preprocessing Python** | Putra (5A) | CH05–CH06 | `NOT_STARTED` | [`python/README.md`](../../../python/README.md) | CH04 selesai; split bebas *data leakage* | Artefak JSON model terlatih, parameter scaler, >= 100 vektor acuan uji | Folder `python/` masih berisi template starter |
| **Firmware Rust ESP32-S3 (`no_std`)** | Febri (5A) | CH07 | `BLOCKED` | [`firmware/src/inferensi.rs`](../../../firmware/src/inferensi.rs), [`firmware/src/model.rs`](../../../firmware/src/model.rs), [`tools/ekspor_bobot.py`](../../../tools/ekspor_bobot.py) | Artefak model CH05 Putra + papan fisik `ESP32-S3 N16R8` | `model.rs` hasil ekspor Putra, `uji_acuan_papan.csv` (>= 100 vektor), `waktu_inferensi.csv` (>= 1.000x) | Fondasi build `xtensa` & 33 unit test host lulus, tetapi terhambat menunggu model Putra & uji papan fisik |
| **Replay Dataset D2 Serial** | Febri (5A) | CH08 | `BLOCKED` | [`firmware/src/replay.rs`](../../../firmware/src/replay.rs), [`tools/replay_d2.py`](../../../tools/replay_d2.py), [`hasil/replay/replay_hasil.csv`](../../../hasil/replay/replay_hasil.csv) | CH04 (dataset D2), CH07 (model aktif), papan fisik | `replay_hasil.csv` berisi hasil nyata dari papan (`mode=replay`) | Protokol & 15 unit test Python lulus, tetapi menunggu dataset/model Putra & papan fisik |
| **Kontrak MQTT & Broker** | Boy (5C) + Febri (5A) | CH09 | `READY` | [`mqtt/kontrak_mqtt_v1.0.md`](../../../mqtt/kontrak_mqtt_v1.0.md), [`mqtt/broker/mosquitto.conf`](../../../mqtt/broker/mosquitto.conf), [`mqtt/broker/acl.conf`](../../../mqtt/broker/acl.conf), [`docs/chapters/CH09_Kontrak_MQTT/progres.md`](../CH09_Kontrak_MQTT/progres.md) | Kesepakatan topik, skema JSON, QoS, deduplikasi, dan `ts_sync` | Dokumen kontrak `BEKU_V1.0` + contoh skema JSON + uji ACL Mosquitto | Sudah dibekukan `BEKU_V1.0` (`71ec1ac`), Mosquitto 2.1.2 ACL C11 terverifikasi (`cf66c03`), dan `telemetri.rs` selaras (`078e478`). Siap untuk sesi **I1**. |
| **OTA Client (A/B + LED Versi)** | Febri (5A) | CH10 | `BLOCKED` | [`firmware/src/ota.rs`](../../../firmware/src/ota.rs), [`firmware/src/led_indicator.rs`](../../../firmware/src/led_indicator.rs), [`ota/konfigurasi_versi_led.json`](../../../ota/konfigurasi_versi_led.json), [`ota/manifests/contoh_manifes_lampiran_b.json`](../../../ota/manifests/contoh_manifes_lampiran_b.json) | Model Putra (`.bin` rilis & `-failtest`), konfirmasi pin LED carrier board, persetujuan dosen `SELF_TEST` tanpa ADC | Uji perangkat `T-OTA-01`..`T-OTA-07` & bukti visual LED | Kontrak `BEKU_V1.0` (`schema_version: "1.0"`, `ts` ISO 8601) sudah selaras (`078e478`); menunggu `.bin` rilis pasca-model Putra & verifikasi pin LED fisik. |
| **Cloud Ingestion, DB, Dashboard & OTA Server** | Boy (5C) | CH11 (+ Server CH10) | `READY` | [`cloud/ingestion/ingestion_service.py`](../../../cloud/ingestion/ingestion_service.py), [`cloud/database/skema.sql`](../../../cloud/database/skema.sql), [`cloud/dashboard/server.py`](../../../cloud/dashboard/server.py), [`ota/server/ota_server.py`](../../../ota/server/ota_server.py) | CH09 (`BEKU_V1.0`) selesai | Broker aktif, layanan ingestion + DB + dashboard berjalan, OTA Server mengirim chunk Base64 | Implementasi & uji unit 5C sudah masuk `main` (`a012f85`, `bce6863`, `cf66c03`); siap untuk sesi I1–I6 begitu sisi 5A (model Putra & papan ESP32-S3) siap. |
| **Statistik & Laporan PDF** | Mel (5C) | CH12 | `NOT_STARTED` | [`tools/reporting/README.md`](../../../tools/reporting/README.md), [`laporan/README.md`](../../../laporan/README.md) | Format data DB dari Boy (CH11) + data nyata I2–I4 | Skrip statistik & generator PDF otomatis yang lulus uji terhadap CSV/DB | Folder `tools/reporting/` dan `laporan/` masih berisi template starter |
| **Dispensasi Live Sensor & Substitusi Self-Test OTA** | Febri (5A) + Mel (5C) + Tim | CH08, CH10, CH13 | `NEEDS_APPROVAL` | [`docs/KEPUTUSAN_TEKNIS.md`](../../KEPUTUSAN_TEKNIS.md), [`docs/chapters/CH10_OTA/rencana_pengujian_ota.md`](../CH10_OTA/rencana_pengujian_ota.md) | Persetujuan dosen pengampu | Catatan/bukti persetujuan dosen atas mode `replay` & substitusi self-test tanpa ADC/sensor fisik | Setup saat ini tidak memiliki sensor gas fisik maupun ADS1115 |
| **Uji Integrasi End-to-End (I1–I6)** | Febri (5A) + Semua PIC | CH13 | `IN_PROGRESS` *(Inisiasi)* | [`hasil_integrasi/matriks_pengujian_integrasi.csv`](./hasil_integrasi/matriks_pengujian_integrasi.csv) | Seluruh komponen di atas berstatus `READY` sesuai prasyarat tiap I1–I6 | Berita acara & bukti terverifikasi I1–I6 dengan status akhir | Kerangka, matriks, validator, dan runbook siap; eksekusi tes belum dimulai |

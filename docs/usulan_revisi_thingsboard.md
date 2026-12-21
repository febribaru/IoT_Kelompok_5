# Analisis Revisi & Dampak Integrasi ThingsBoard vs `BEKU_V1.0`

**Tanggal:** `2026-12-21`  
**Pengusul:** Febri (Kelas 5A)  
**Status:** `USULAN` *(membutuhkan kesepakatan tertulis 5A & 5C sesuai aturan perubahan kontrak `A2` di CH01 / `BEKU_V1.0`)*

> **Catatan Keamanan (`T-SEC-04`):** Kredensial Wi-Fi, ThingsBoard *Access Token*, dan *Device ID* **dilarang keras** ditulis di dokumen atau kode yang masuk Git. Gunakan environment variable / file `.env` lokal (di-ignore `.gitignore`).

---

## 1. Perbandingan Teknis: `BEKU_V1.0` (Mosquitto + Dashboard Boy) vs ThingsBoard

| Aspek | Arsitektur Sekarang (`BEKU_V1.0`) | Arsitektur ThingsBoard | Dampak |
|---|---|---|---|
| **Autentikasi Perangkat** | Username + Password Mosquitto + ACL per topik (`acl.conf`) | *Access Token* perangkat sebagai MQTT username (password kosong) | **Berbeda** — ACL `deny write ota/offer` harus diganti kebijakan sisi server |
| **Topik Telemetri** | `iot5/k5/esp32s3-kel5-01/telemetry/inference` | `v1/devices/me/telemetry` | **Berbeda** — `ingestion_service.py` tidak langsung menerima topik TB |
| **Format Skor Kelas** | Array JSON `"skor": [s0..s5]` + 9 field wajib | Umumnya *key-value* datar (`label`, `label_idx`, `s0..s5`, dll.) | **Perlu adapter/mapping** |
| **Distribusi OTA** | `ota/offer` (manifes JSON) + `ota/chunk` (Base64 + `chunk_sha256`) + `ota/ack` (1/potongan) | Shared Attributes (`fw_title`, `fw_version`, `fw_size`, `fw_checksum`) + `v2/fw/request/{id}/chunk/{idx}` → `v2/fw/response/...` (**byte biner mentah**) | **Berbeda total** — parser JSON Base64 `ota.rs` tidak kompatibel langsung tanpa mode biner TB |
| **State OTA** | 10 state resmi (`IDLE`, `OFFERED`, `DOWNLOADING`, `VERIFYING`, `READY_TO_BOOT`, `REBOOTING`, `SELF_TEST`, `CONFIRMED`, `FAILED`, `ROLLED_BACK`) | 6 state TB (`DOWNLOADING`, `DOWNLOADED`, `VERIFIED`, `UPDATING`, `UPDATED`, `FAILED`) | **Wajib dipetakan** agar tidak melanggar Lampiran B panduan dosen |
| **Penyimpanan & Deduplikasi** | SQLite `iot5_platform.db` (`UNIQUE(device_id, msg_id)`, `surat_mati`, `audit_penerimaan`) | Database internal ThingsBoard | **Berisiko memutus pipeline Mel (`ekspor_statistik_ch12.py`)** jika tidak disinkronkan ke SQLite |

---

## 2. Dampak per PIC & Chapter

### Putra (5A — CH01, CH04, CH05, CH06)
- **CH04, CH05, CH06:** **Tidak terdampak** (dataset D2, training Python, `manifes_uji.json`, & anti-leakage tetap sama).
- **CH01:** Jika ThingsBoard resmi diadopsi, diagram TikZ di `bab1_konteks_arsitektur.tex` perlu diperbarui untuk menambahkan blok ThingsBoard.

### Febri (5A — CH07, CH08, CH10, CH13)
- **CH07 & CH08:** **Tidak terdampak** — inferensi `#![no_std]` dan replay D2 tetap independen dari lapisan jaringan.
- **CH10 (OTA):**
  - Jika langsung memakai protokol OTA bawaan ThingsBoard, klien `firmware/src/ota.rs` harus menambah **handler biner `v2/fw/response/`** & pemetaan state TB → 10 state resmi.
  - **Prasyarat utama tetap sama:** `firmware/src/jaringan.rs` saat ini masih `TransportOfflineTanpaWifi`; diperlukan implementasi Wi-Fi + TCP + MQTT client (`esp-radio` / setara `no_std`) pada ESP32-S3 **atau** adapter gateway lokal selama transisi.
- **CH13 (Integrasi):** `I1` sudah `PASS` terhadap Mosquitto `BEKU_V1.0`. Perubahan broker/topik harus dicatat sebagai revisi kontrak (`v1.1` / `v2.0`) dan diuji ulang (`I1` regresi).

### Boy (5C — CH09, CH11, CH14, CH17)
- **CH09:** Wajib menambah lampiran revisi kontrak jika ThingsBoard digunakan berdampingan dengan Mosquitto.
- **CH11:** Dashboard Upload `.bin` & Deploy Wireless OTA (`5d03570`) sudah berjalan terhadap `BEKU_V1.0` & SQLite. **Jangan menghapus** pipeline SQLite ini agar `I2`, `I5`, dan `I6` yang sudah terverifikasi tidak rusak.
- **CH17:** Wajib memastikan *ThingsBoard Access Token* dan password Wi-Fi **tidak masuk repo** (`scan_secrets.py`).

### Mel (5C — CH02, CH03, CH12, CH15, CH16)
- **CH12 (`I5`):** Pipeline SQL (`01..06_*.sql`) → `ekspor_statistik_ch12.py` → `stat.json` → `bangkit_nilai.py` → `gnuplot` → PDF (`Laporan_IoT_Kelompok5 (4).pdf`) bergantung penuh pada `iot5_platform.db`. Selama data tetap masuk ke SQLite Boy (baik langsung maupun lewat *bridge* ThingsBoard), **pekerjaan Mel tidak terdampak**.

---

## 3. Implementasi Arsitektur Hybrid Minim Risiko (Aktif)

Seluruh jalur konektivitas **Dashboard Upload `.bin` → ThingsBoard Cloud → ESP32-S3 (`#![no_std]` Wi-Fi) → SQLite Platform 5C** telah diimplementasikan tanpa merusak kontrak `BEKU_V1.0` maupun pipeline PDF Mel:

1. **Firmware Bare-Metal `#![no_std]` ESP32-S3 (`firmware/src/bin/wifi_tb.rs`, fitur `wifi-tb`):**
   - Menggunakan `esp-radio 1.0.0-beta.1` + `esp-rtos 0.4.0` + `embassy-net 0.9.1` (DHCPv4, DNS, TCP).
   - Kredensial Wi-Fi & token dibaca murni via `option_env!` (`IOT5_WIFI_SSID`, `IOT5_WIFI_PASS`, `IOT5_TB_TOKEN`, `IOT5_TB_HOST`, `IOT5_TB_PORT`) — **0 kredensial di source code**.
   - Binary dengan kredensial runtime disimpan khusus di `ota/uploads/` (masuk `.gitignore`).
   - Memakai mesin 10-state `KlienOta`, `PenyimpananFlashEsp32S3` (`ota_0`/`ota_1` dual-slot 3 MB + jurnal `ota_meta` `0x12000`), inferensi TinyML `ACTIVE_MODEL` Putra untuk `SELF_TEST` & telemetri periodik, serta indikator LED RGB `GPIO48` (`v0.1.0` Biru → `v0.1.1` Hijau / kedip Merah 3x saat `ROLLED_BACK`).
2. **Relay OTA & Sinkronisasi SQLite (`tools/thingsboard_ota_relay.py` + `cloud/dashboard/server.py`):**
   - Saat `TB_ACCESS_TOKEN` diset di `.env` lokal, tombol **Upload `.bin` & Deploy Wireless OTA** pada Dashboard 5C otomatis memotong firmware ke chunk `BEKU_V1.0` (`iot5_c0..N`, 4 KB Base64 + `chunk_sha256`), menerbitkan `iot5_ota_offer` (15 field Lampiran B) ke ThingsBoard Cloud, dan menyinkronkan `iot5_state_online`, `iot5_telemetry`, serta `iot5_ota_status` kembali ke `IngestionEngine` (`iot5_platform.db`).
   - Saat `TB_ACCESS_TOKEN` kosong, Dashboard tetap berjalan pada mode broker MQTT Mosquitto lokal (seluruh unit test `tests/cloud/test_boy_5c.py` `6/6` & `tests/ota/` `7/7` lulus).

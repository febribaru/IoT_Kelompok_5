# Progres Chapter 10 — Over-the-Air Update, Rollback, & Indikator LED Versi

**PIC:** Febri (Kelas 5A — OTA Client)  
**Target Perangkat Keras:** `ESP32-S3-WROOM-1-N16R8` (`#![no_std]` Rust `esp-hal ~1.2.2`)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Pemeriksaan dukungan partisi, `otadata`, dan rollback pada `esp-bootloader-esp-idf 0.6.0` + `esp-storage 0.10.0` serta perancangan `partisi.csv` 16 MB | [`firmware/partisi.csv`](../../../firmware/partisi.csv), [`arsitektur_ota.md`](./arsitektur_ota.md) | Selesai | Slot `ota_0` & `ota_1` masing-masing 3 MB selaras MMU 64 KB; `otadata` 8 KB (2 sektor ping-pong). |
| 2026-12-20 | Implementasi `ota_crypto.rs` (`SHA-256` FIPS 180-4, Hex, `Base64` RFC 4648) dan mesin keadaan 10-state `KlienOta` sesuai kontrak Lampiran B | [`firmware/src/ota_crypto.rs`](../../../firmware/src/ota_crypto.rs), [`firmware/src/ota.rs`](../../../firmware/src/ota.rs) | Selesai | Penulisan chunk idempoten `offset = seq * chunk_size_byte` ke slot pasif dengan bitmap sektor 4 KB. |
| 2026-12-20 | Implementasi Add-on Indikator LED RGB Berbasis Versi (`led_indicator.rs`, `versi_led.rs`, `konfigurasi_versi_led.json`, `validasi_versi_led.py`) | [`firmware/src/led_indicator.rs`](../../../firmware/src/led_indicator.rs), [`ota/konfigurasi_versi_led.json`](../../../ota/konfigurasi_versi_led.json), [`tools/validasi_versi_led.py`](../../../tools/validasi_versi_led.py), [`indikator_led_versi.md`](./indikator_led_versi.md) | Selesai | Pin GPIO ditandai `PERLU_VERIFIKASI_CARRIER_BOARD` (tidak mengaktifkan GPIO48/38 tanpa verifikasi fisik). |
| 2026-12-20 | Penyusunan rancangan substitusi `SELF_TEST` tanpa sensor gas fisik/ADC dan pengujian unit `T-OTA-01` s.d. `T-OTA-07` | [`rencana_pengujian_ota.md`](./rencana_pengujian_ota.md), [`tests/ota/test_ota_skenario.py`](../../../tests/ota/test_ota_skenario.py), [`hasil/ota/`](../../../hasil/ota/) | Selesai | Seluruh unit test emulator lulus; bukti perangkat fisik dijaga jujur sebagai template kosong. |
| 2026-12-20 | Penyelarasan `telemetri.rs` ke `mqtt/kontrak_mqtt_v1.0.md` (`BEKU_V1.0`: 9 field wajib + `mode: "replay"` + mapping label D2) serta `ota.rs` & `contoh_manifes_lampiran_b.json` ke `ota/kontrak_ota_v1.0.md` (`schema_version: "1.0"`, `ts` UTC ISO 8601) | [`firmware/src/telemetri.rs`](../../../firmware/src/telemetri.rs), [`firmware/src/ota.rs`](../../../firmware/src/ota.rs), [`ota/manifests/contoh_manifes_lampiran_b.json`](../../../ota/manifests/contoh_manifes_lampiran_b.json) | Selesai | Cocok langsung dengan `ingestion_service.py` dan `ota_server.py` Bab 9/11. |
| 2026-12-20 | Penambahan feature opsional driver WS2812 RMT (`led-gpio48`, `led-gpio38`) dan feature `ota-failtest` serta pembuatan 3 artefak binary OTA (`.bin`) terpisah beserta checksum SHA-256 | [`ota/artefak_uji/README.md`](../../../ota/artefak_uji/README.md), [`ota/artefak_uji/checksums_bin.sha256`](../../../ota/artefak_uji/checksums_bin.sha256), [`ota/failtest_terisolasi/README.md`](../../../ota/failtest_terisolasi/README.md), [`ota/failtest_terisolasi/checksums_failtest.sha256`](../../../ota/failtest_terisolasi/checksums_failtest.sha256) | Selesai | `esp32s3_v0.1.0.bin` (`154.400 byte`, Biru), `esp32s3_v0.1.1.bin` (`154.400 byte`, Hijau), dan `esp32s3_v0.1.2-failtest.bin` (`102.160 byte`, terisolasi khusus I4). `v0.1.0` boot serial bersih di `COM6` (`PinStatus=TerverifikasiOnboard { pin_gpio: 48 }`). |
| 2026-12-20 | Konfirmasi visual warna LED RGB fisik onboard (`GPIO48`) untuk `v0.1.0` (Biru) dan `v0.1.1` (Hijau) oleh Febri | [`indikator_led_versi.md`](./indikator_led_versi.md), [`ota/artefak_uji/README.md`](../../../ota/artefak_uji/README.md) | Selesai | **TERVERIFIKASI MATA:** `v0.1.0` (`code=100`) menyala **biru** dan setelah flash USB `v0.1.1` (`code=101`) berubah menyala **hijau** pada `GPIO48` (`COM6`). Catatan: ini uji perubahan versi via flash USB, belum transfer chunk OTA nirkabel via MQTT. |
| 2026-12-20 | Perbaikan checksum SHA-256 terpotong (61 → 64 hex) pada `esp32s3_v0.1.2-failtest.bin` (temuan review R8 dari Boy/Naufal) | [`ota/failtest_terisolasi/checksums_failtest.sha256`](../../../ota/failtest_terisolasi/checksums_failtest.sha256), [`ota/failtest_terisolasi/README.md`](../../../ota/failtest_terisolasi/README.md) | Selesai | Hash penuh 64 karakter cocok bit-demi-bit dengan file binary lokal. |
| Menunggu | Pengujian end-to-end `T-OTA-01`..`T-OTA-07` pada papan fisik ESP32-S3 bersama OTA Server MQTT Kelas 5C (PIC Boy) | [`hasil/ota/bukti_uji_ota.csv`](../../../hasil/ota/bukti_uji_ota.csv) | Belum | Membutuhkan topik/server OTA Boy (CH09/CH11) serta persetujuan dosen atas substitusi `SELF_TEST`. |

## Dependensi
- **Chapter yang dibutuhkan:**
  - **Chapter 7 (`CH07_Firmware_Rust` — Febri):** Pemeriksaan inferensi satu vektor acuan untuk `SELF_TEST`.
  - **Chapter 9 & Komponen Server OTA (`CH09_Kontrak_MQTT` — Boy, Kelas 5C):** Topik publikasi manifes, pengiriman chunk Base64 melalui MQTT, serta penerima status dan ACK perangkat.
- **PIC yang perlu dihubungi:**
  - **Boy (5C):** Sinkronisasi nama topik MQTT (`ota/manifest`, `ota/chunk`, `ota/status`, `ota/ack`) dengan struktur JSON Lampiran B yang sudah diimplementasikan di `firmware/src/ota.rs`.

## Kendala dan keputusan
- **Kendala:**
  1. Model pasti carrier board `ESP32-S3 N16R8` belum dikonfirmasi skematik fisiknya sehingga pin LED RGB tidak boleh diasumsikan berada pada `GPIO48`.
  2. Setup proyek tidak memiliki sensor gas fisik atau ADC eksternal untuk butir sensor pada `SELF_TEST`.
- **Keputusan:**
  1. Menggunakan `esp-bootloader-esp-idf 0.6.0` + `esp-storage 0.10.0` murni `#![no_std]` untuk pengelolaan `otadata` dan penulisan slot pasif tanpa menyentuh `esp-idf-sys`.
  2. Mengisolasi driver fisik LED di balik `DriverLedRgb` dengan default aman `DriverLedBelumTerverifikasi` sampai nomor pin onboard dikonfirmasi.
- **Persetujuan yang diperlukan:**
  - Persetujuan dosen pengampu atas rancangan substitusi `SELF_TEST` pasca-OTA (kesehatan startup + Flash/partisi + LED + inferensi 1 vektor acuan + publikasi MQTT) sebagai pengganti pembacaan sensor gas fisik/ADC.

## Riwayat perubahan
- `2026-12-20` — Implementasi lengkap Chapter 10 (klien OTA A/B 10-state Lampiran B, `ota_crypto.rs`, `partisi.csv` 16 MB, add-on indikator warna LED RGB berbasis versi, `validasi_versi_led.py`, suite uji `T-OTA-01`..`T-OTA-07`, dan dokumentasi teknis).
- `2026-12-20` — Menambahkan feature opsional `led-gpio48`/`led-gpio38` (`DriverLedWs2812Rmt`) dan `ota-failtest`, menghasilkan artefak `esp32s3_v0.1.0.bin`, `esp32s3_v0.1.1.bin`, serta `esp32s3_v0.1.2-failtest.bin` terisolasi beserta SHA-256. Konfirmasi visual LED RGB pada papan fisik masih menunggu verifikasi mata.

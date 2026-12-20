# Kontrak Manifes dan Protokol OTA v1.0

- **Status:** `BEKU_V1.0` *(disetujui bersama oleh Putra (5A), Febri (5A), dan Boy (5C) pada 2026-12-20 — perubahan selanjutnya wajib melalui usulan tertulis dan dicatat di Riwayat Versi)*
- **Acuan utama:** Bab 10 & Lampiran B dokumen penugasan *Sistem IoT Terintegrasi untuk Inferensi Sensor Gas*
- **Pembagian peran:** Klien OTA ESP32-S3 oleh **Febri (5A, CH10)**; Server, registri, pembangkit manifes, pemotong biner, dan pemantau kampanye oleh **Boy (5C)**.

> **Catatan `SELF_TEST` tanpa mode `live` / ADC fisik (`Lampiran B.4` & `docs/KEPUTUSAN_TEKNIS.md`):**
> Proyek Kelompok 5 **tidak menggunakan mode `live`**, sensor gas fisik, maupun ADS1115 (hanya ESP32-S3 dengan Dataset D2 mode `replay`). Oleh karena itu, butir 1 uji mandiri asli (*pembacaan ADC*) tidak dapat dijalankan pada hardware saat ini dan digantikan dengan pemeriksaan kesehatan board, boot, integritas firmware, inferensi vektor acuan, serta konektivitas MQTT. **Jangan pernah mengklaim pengujian ADC fisik telah dilakukan**; penyesuaian substitusi ini tetap dicatat terbuka sampai selaras penuh dengan arahan dosen.

---

## 1. Struktur Manifes OTA (`ota/offer` — Listing B.1)

| Medan | Tipe | Nilai Standar Kelompok 5 / Pemeriksaan Wajib |
|---|---|---|
| `schema_version` | `string` | **`"1.0"`** *(selaraskan dengan draf Febri)* |
| `campaign_id` | `string` | Unik per kampanye; diulang pada `ota/status` dan `ota/ack` |
| `device_id` | `string` | **`"esp32s3-kel5-01"`** (atau perangkat terdaftar lain) |
| `ts` | `string` | UTC ISO 8601 (`YYYY-MM-DDTHH:MM:SSZ`) |
| `fw_version` | `string` | Versi semantik (mis. `"0.1.1"`) |
| `fw_version_code` | `integer` | Monoton naik; harus lebih tinggi kecuali `allow_downgrade: true` |
| `fw_sha256` | `string` | Hash SHA-256 seluruh biner (64 hex) |
| `fw_size_byte` | `integer` | Harus muat di slot pasif |
| `chunk_size_byte` | `integer` | **`1024`** byte mentah sebelum encoding base64 |
| `chunk_count` | `integer` | `ceil(fw_size_byte / chunk_size_byte)` |
| `chunk_encoding` | `string` | **`"base64"`** |
| `min_fw_version_code` | `integer` | Default `100` (baseline `0.1.0`) |
| `allow_downgrade` | `boolean` | Default **`false`** |
| `timeout_unduh_s` | `integer` | **`120`** detik (fase `DOWNLOADING`) |
| `timeout_self_test_s` | `integer` | **`30`** detik (fase `SELF_TEST`, selaras dengan draf CH10 Febri) |

## 2. Muatan Potongan (`ota/chunk` — Listing B.2)
- `schema_version`, `campaign_id`, `device_id`, `seq` (mulai `0`), `total`, `data` (`base64`), `chunk_sha256` (SHA-256 potongan mentah).
- Laju kirim: **maks 20 potongan/detik** (default server: `15 potongan/detik`).
- Kebijakan `ota/ack`: **1 pesan per potongan** (tanpa batching).
- **Wajib idempoten:** perangkat menulis potongan ke offset `seq * chunk_size_byte` agar duplikat QoS 1 atau kedatangan tidak berurutan (`T-OTA-07`) tidak merusak biner.

## 3. Sepuluh Keadaan Resmi `ota/status` (Gambar 10.1 & Tabel B.2)
`IDLE`, `OFFERED`, `DOWNLOADING`, `VERIFYING`, `READY_TO_BOOT`, `REBOOTING`, `SELF_TEST`, `CONFIRMED`, `FAILED`, `ROLLED_BACK`.

Alasan `FAILED`: `manifes_tidak_sah`, `versi_turun`, `ukuran_melebihi_slot`, `unduh_tidak_lengkap`, `hash_tidak_cocok`, `tulis_flash_gagal`.  
Alasan `ROLLED_BACK`: `self_test_gagal`, `self_test_timeout`, `boot_gagal_watchdog`.

## 4. Aturan Keamanan Jalur OTA (Bab 10.4 & 17.2)
- Hanya akun `svc_ota_5c` yang boleh publish ke `ota/offer` dan `ota/chunk` (lihat [`mqtt/broker/acl.conf`](../mqtt/broker/acl.conf)).
- Firmware uji-gagal (`-failtest` untuk skenario `T-OTA-05`) **tidak boleh** diunggah ke registri kampanye biasa.
- Sebelum menjalankan `T-OTA-05` pada papan fisik, pastikan papan dapat di-flash ulang melalui kabel USB.

## 5. Catatan Penyelarasan Lintas-PIC
- Berkas [`ota/manifests/contoh_manifes_lampiran_b.json`](./manifests/contoh_manifes_lampiran_b.json) saat ini memakai `"schema_version": 1` (integer) dan `"ts": 0` (integer) — perlu diselaraskan bersama Febri ke `"schema_version": "1.0"` (string) dan `"ts"` ISO 8601 UTC agar cocok langsung dengan `ota/server/ota_server.py`.

## 6. Riwayat Versi (Tabel B.6)
| Versi | Tanggal | Disetujui oleh | Perubahan |
|---|---|---|---|
| 1.0-draft | 2026-12-20 | Boy (5C) | Draf awal Lampiran B + catatan D2-only & selisih tipe field |
| 1.0-usulan | 2026-12-20 | Boy (5C) | Parameter OTA dilengkapi (`chunk_size_byte=1024`, `timeout_unduh_s=120`, `timeout_self_test_s=30`, `ack` 1/potongan, tanpa mode `live`) |
| 1.0 | 2026-12-20 | Putra (5A), Febri (5A), Boy (5C) | **Pembekuan resmi v1.0 pada Milestone M2** *(dikonfirmasi lintas-PIC; simpan bukti persetujuan chat/PR sebagai arsip)* |

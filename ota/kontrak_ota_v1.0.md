# Kontrak Manifes dan Protokol OTA v1.0 (Draf Pra-M2)

- **Status:** `DRAFT_MENUNGGU_PEMBEKUAN_M2`
- **Acuan utama:** Bab 10 & Lampiran B dokumen penugasan *Sistem IoT Terintegrasi untuk Inferensi Sensor Gas*
- **Pembagian peran:** Klien OTA ESP32-S3 oleh **Febri (5A, CH10)**; Server, registri, pembangkit manifes, pemotong biner, dan pemantau kampanye oleh **Boy (5C)**.

> **Perlu persetujuan dosen (Lampiran B.4 & `docs/KEPUTUSAN_TEKNIS.md`):**
> Syarat `SELF_TEST` butir 1 pada panduan asli mewajibkan *"sekurang-kurangnya satu pembacaan dari pengubah analog ke digital"*. Karena setup Kelompok 5 tidak memakai sensor gas fisik maupun ADS1115, substitusi `SELF_TEST` (pemeriksaan kesehatan board, boot, integritas firmware, inferensi vektor acuan, dan konektivitas MQTT) **harus dikonfirmasi ke dosen** sebelum diklaim lulus pada uji `I3`/`I4`.

---

## 1. Struktur Manifes OTA (`ota/offer` — Listing B.1)

| Medan | Tipe | Pemeriksaan Wajib |
|---|---|---|
| `schema_version` | `string` | `"1.0"` *(lihat catatan selisih lintas-PIC di bawah)* |
| `campaign_id` | `string` | Diulang pada `ota/status` dan `ota/ack` |
| `device_id` | `string` | Perangkat sasaran (mis. `esp32s3-kel5-01`) |
| `ts` | `string` | UTC ISO 8601 (`YYYY-MM-DDTHH:MM:SSZ`) |
| `fw_version` | `string` | Versi semantik (mis. `"0.1.1"`) |
| `fw_version_code` | `integer` | Monoton naik; harus lebih tinggi kecuali `allow_downgrade: true` |
| `fw_sha256` | `string` | Hash SHA-256 seluruh biner (64 hex) |
| `fw_size_byte` | `integer` | Harus muat di slot pasif |
| `chunk_size_byte` | `integer` | Ukuran potongan biner mentah sebelum encoding (usulan: `1024`) |
| `chunk_count` | `integer` | `ceil(fw_size_byte / chunk_size_byte)` |
| `chunk_encoding` | `string` | `"base64"` |
| `min_fw_version_code` | `integer` | Batas versi minimum yang diizinkan |
| `allow_downgrade` | `boolean` | Default `false` |
| `timeout_unduh_s` | `integer` | Pewaktu fase `DOWNLOADING` (usulan: `120`) |
| `timeout_self_test_s` | `integer` | Pewaktu fase `SELF_TEST` (usulan: `30` atau `45` — `[ISI M2]`) |

## 2. Muatan Potongan (`ota/chunk` — Listing B.2)
- `schema_version`, `campaign_id`, `device_id`, `seq` (mulai `0`), `total`, `data` (`base64`), `chunk_sha256` (SHA-256 potongan mentah).
- **Wajib idempoten:** perangkat menulis potongan ke offset `seq * chunk_size_byte` agar duplikat QoS 1 atau kedatangan tidak berurutan (`T-OTA-07`) tidak merusak biner.

## 3. Sepuluh Keadaan Resmi `ota/status` (Gambar 10.1 & Tabel B.2)
`IDLE`, `OFFERED`, `DOWNLOADING`, `VERIFYING`, `READY_TO_BOOT`, `REBOOTING`, `SELF_TEST`, `CONFIRMED`, `FAILED`, `ROLLED_BACK`.

Alasan `FAILED`: `manifes_tidak_sah`, `versi_turun`, `ukuran_melebihi_slot`, `unduh_tidak_lengkap`, `hash_tidak_cocok`, `tulis_flash_gagal`.  
Alasan `ROLLED_BACK`: `self_test_gagal`, `self_test_timeout`, `boot_gagal_watchdog`.

## 4. Aturan Keamanan Jalur OTA (Bab 10.4 & 17.2)
- Hanya akun `svc_ota_5c` yang boleh publish ke `ota/offer` dan `ota/chunk` (lihat [`mqtt/broker/acl.conf`](../mqtt/broker/acl.conf)).
- Firmware uji-gagal (`-failtest` untuk skenario `T-OTA-05`) **tidak boleh** diunggah ke registri kampanye biasa.
- Sebelum menjalankan `T-OTA-05` pada papan fisik, pastikan papan dapat di-flash ulang melalui kabel USB.

## 5. Catatan Selisih Draf Lintas-PIC (Menunggu M2)
- Berkas [`ota/manifests/contoh_manifes_lampiran_b.json`](./manifests/contoh_manifes_lampiran_b.json) saat ini memakai `"schema_version": 1` (integer), `"ts": 0` (integer), dan `"timeout_self_test_s": 30`.
- `ota/server/ota_server.py` memakai `"schema_version": "1.0"` (string) dan `"ts"` ISO 8601 sesuai Listing B.1 panduan.
- Perbedaan ini **wajib disamakan** saat pembekuan kontrak M2 bersama Febri.

## 6. Riwayat Versi (Tabel B.6)
| Versi | Tanggal | Disetujui oleh | Perubahan |
|---|---|---|---|
| 1.0-draft | 2026-12-20 | Boy (5C) — *belum dibekukan* | Draf awal Lampiran B + catatan D2-only & selisih tipe field |
| 1.0 | `[ISI]` | `[5A]` / `[5C]` | Pembekuan resmi pada Milestone M2 |

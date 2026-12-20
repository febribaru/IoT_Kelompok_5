# Arsitektur OTA Dual-Slot A/B, Partisi 16 MB, & Mesin Keadaan 10-State

**PIC:** Febri (Kelas 5A — OTA Client)  
**Mitra Integrasi:** Boy (Kelas 5C — OTA Server & Broker MQTT)  
**Target Perangkat Keras:** `ESP32-S3-WROOM-1-N16R8` (Bare-metal `#![no_std]` Rust `esp-hal ~1.2.2`, `esp-storage 0.10.0`, `esp-bootloader-esp-idf 0.6.0`)

---

## 1. Batas Tanggung Jawab Kelas 5A vs Kelas 5C

| Komponen | Kelas 5A — OTA Client (Febri) | Kelas 5C — OTA Server (Boy) |
|---|---|---|
| **Lingkup Implementasi** | Mesin keadaan 10-state di ESP32-S3 `no_std`, validasi manifes & chunk Base64+SHA-256, penulisan idempoten ke slot pasif, verifikasi SHA-256 penuh, pergantian `otadata`, `SELF_TEST`, rollback, status/ACK JSON, dan indikator LED RGB versi. | Registri binary firmware, manajemen versi rilis, pembentuk manifes & pemotong chunk Base64, pengatur laju publikasi MQTT, pemantau ACK/status perangkat, dan riwayat kampanye. |
| **Lokasi Kode** | `firmware/src/ota.rs`, `ota_crypto.rs`, `led_indicator.rs`, `versi_led.rs`, `partisi.csv` | `ota/server/`, `mqtt/`, `cloud/` |

---

## 2. Desain Partisi Quad SPI Flash 16 MB (`firmware/partisi.csv`)

Seluruh `16.777.216 byte` (`0x1000000`) tidak seluruhnya dipakai untuk binary aplikasi karena harus dibagi untuk 2nd-stage bootloader, tabel partisi, `otadata`, metadata, dua slot firmware independen, dan ruang data replay D2 dengan mematuhi **ukuran sektor erase NOR Flash 4 KB (`0x1000`)** serta **batas pemetaan halaman MMU ESP32-S3 64 KB (`0x10000`)**:

| Nama / Wilayah | Tipe / SubTipe | Offset | Ukuran | Alasan Teknis Penetapan |
|---|---|---|---|---|
| *(2nd-Stage Bootloader)* | Sistem | `0x000000` | `32 KB` (`0x8000`) | Ruang baku bootloader ESP32-S3 sebelum tabel partisi di `0x8000`. |
| *(Partition Table)* | Sistem | `0x008000` | `4 KB` (`0x1000`) | 1 sektor hapus untuk daftar partisi + checksum MD5. |
| `nvs` | `data` / `nvs` | `0x009000` | `24 KB` (`0x6000`) | Penyimpanan parameter non-volatil (6 sektor). |
| `otadata` | `data` / `ota` | `0x00F000` | `8 KB` (`0x2000`) | **Wajib tepat `0x2000` (2 sektor ping-pong @ 4 KB)** untuk 2 salinan `OtaSelectEntry` (32 byte + CRC32) yang dibaca bootloader & `esp_bootloader_esp_idf::ota::Ota`. |
| `phy_init` | `data` / `phy` | `0x011000` | `4 KB` (`0x1000`) | Data kalibrasi radio RF Wi-Fi. |
| `ota_meta` | `data` / `nvs` | `0x012000` | `8 KB` (`0x2000`) | Jurnal persisten `campaign_id`, versi sebelumnya, dan alasan rollback lintas-reboot. |
| **`ota_0` (Slot A)** | `app` / `ota_0` | `0x020000` | **`3 MB` (`0x300000`)** | Selaras 64 KB MMU (`768` sektor 4 KB). Ukuran firmware saat ini ~106 KB (+ anggaran bobot 256 KB + stack Wi-Fi/MQTT ~450 KB = ~812 KB -> margin > 3,7x). |
| **`ota_1` (Slot B)** | `app` / `ota_1` | `0x320000` | **`3 MB` (`0x300000`)** | Selaras 64 KB MMU (`768` sektor 4 KB). Pasangan simetris A/B; firmware yang sedang berjalan tidak pernah ditimpa. |
| `replay_d2` | `data` / `spiffs` | `0x620000` | `9 MB` (`0x900000`) | Penyimpanan rekaman Dataset D2 (Chapter 8). |
| *(Cadangan Akhir Flash)* | — | `0xF20000` | `896 KB` (`0xE0000`) | Ruang aman di ujung Flash 16 MB. |

---

## 3. Analisis Kompatibilitas Bootloader & Rollback pada Jalur `no_std` (`esp-hal`)

Tanpa menggunakan `ESP-IDF` C SDK (`esp-idf-sys`), ekosistem resmi `esp-rs` menyediakan mekanisme dual-slot melalui `esp-bootloader-esp-idf 0.6.0` + `esp-storage 0.10.0`:
1. **Deteksi Slot Aktif di Silikon:** `PartitionTable::booted_partition()` membaca register perangkat keras MMU ESP32-S3 (`0x600C5000`) sehingga firmware mengetahui secara pasti apakah CPU sedang mengeksekusi `ota_0` (`0x020000`) atau `ota_1` (`0x320000`), lalu mengunci penulisan hanya ke pasangan pasifnya.
2. **Pemilihan Boot & Status `otadata`:** `OtaUpdater` memperbarui nomor urut `ota_seq`, menghitung CRC32 hardware ROM, dan menulis `OtaImageState`:
   - `OtaImageState::New` (`0x0`): dipasang saat `READY_TO_BOOT -> REBOOTING`.
   - `OtaImageState::PendingVerify` (`0x1`): menandai firmware baru sedang menjalani `SELF_TEST`.
   - `OtaImageState::Valid` (`0x2`): dipasang hanya setelah seluruh `SELF_TEST` lulus (`CONFIRMED`).
   - `OtaImageState::Invalid` (`0x3`) / `Aborted` (`0x4`): menandai kegagalan sehingga sistem kembali ke slot sebelumnya (`ROLLED_BACK`).
3. **Catatan Teknis Penting tentang Bootloader Prebuilt `espflash` (`T-OTA-05`):**
   - Sebagaimana tercatat pada dokumentasi resmi `esp-bootloader-esp-idf 0.6.0`, *2nd-stage bootloader* bawaan standar `espflash` sudah membaca `otadata` untuk memilih `ota_0` vs `ota_1` (sehingga rollback dari `SELF_TEST` pada **`T-OTA-04`** bekerja langsung), **tetapi** mungkin tidak mengaktifkan opsi `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE=y` secara default.
   - Agar pengujian gagal-boot sebelum `main()` (**`T-OTA-05`**) dapat otomatis memindahkan `New -> PendingVerify -> Aborted` di tingkat bootloader saat terjadi reset watchdog (`RWDT`), gunakan image *2nd-stage bootloader* ESP32-S3 yang dikompilasi dengan `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE=y` melalui argumen `espflash flash --bootloader bootloader_ota_rollback.bin`.

---

## 4. Mesin Keadaan OTA 10-State Wajib

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> OFFERED: Terima Manifes
    CONFIRMED --> OFFERED: Kampanye Baru

    OFFERED --> DOWNLOADING: Manifes Valid
    OFFERED --> FAILED: Manifes Ditolak (versi_turun / device_id / ukuran)

    DOWNLOADING --> VERIFYING: Semua Chunk Lengkap (chunk_diterima == chunk_total)
    DOWNLOADING --> FAILED: Timeout Unduhan (timeout_unduh)

    VERIFYING --> READY_TO_BOOT: SHA-256 Penuh Cocok
    VERIFYING --> FAILED: SHA-256 Penuh Salah (hash_firmware_salah)

    FAILED --> IDLE: Pulih Tanpa Mengubah Slot Aktif

    READY_TO_BOOT --> REBOOTING: Update otadata (OtaImageState::New) & Reset
    REBOOTING --> SELF_TEST: Boot pada Slot Sasaran
    REBOOTING --> ROLLED_BACK: Gagal Boot / Watchdog Bootloader (T-OTA-05)

    SELF_TEST --> CONFIRMED: Semua Self-Test Lulus (OtaImageState::Valid)
    SELF_TEST --> ROLLED_BACK: Self-Test Gagal / Timeout (T-OTA-04)

    ROLLED_BACK --> IDLE: Firmware Lama Aktif Kembali
```

---

## 5. Penulisan Chunk Idempoten & Tidak Berurutan pada NOR Flash

Untuk setiap paket `ota/chunk`:
1. Dekode `data` Base64 ke buffer statis `buf_chunk_biner` (`4.096 byte`, 0 heap) dan cocokkan `SHA-256(chunk)` terhadap `chunk_sha256`.
2. Periksa `bitmap_chunk` (`8.192` bit = `1.024 byte`):
   - Bila bit `seq` **sudah bernilai `1`** (chunk duplikat): penulisan Flash dilewati secara idempoten, `chunk_diterima` tidak ditambah ganda, dan `ACK` tetap dikirim (`diterima: true, chunk_hash_cocok: true`).
   - Bila bit `seq` **masih `0`** (termasuk jika datang tidak berurutan, mis. `seq = 2` sebelum `seq = 0`):
     - Hitung posisi absolut relatif terhadap awal slot pasif: **`offset = seq * chunk_size_byte`**.
     - Periksa `bitmap_sektor_terhapus` (`768` bit = `96 byte`): setiap sektor 4 KB hanya di-*erase* (`0xFF`) **tepat satu kali** pada sentuhan pertama dalam kampanye tersebut, sehingga penulisan sub-sektor tidak berurutan (mis. chunk `1.024 B`) tidak menghapus chunk tetangga di sektor 4 KB yang sama.
3. Setelah `chunk_diterima == chunk_total`, seluruh `0..fw_size_byte` pada slot pasif dibaca ulang per blok 512 byte untuk dihitung `SHA-256` penuhnya dan dicocokkan dengan `manifes.fw_sha256`.

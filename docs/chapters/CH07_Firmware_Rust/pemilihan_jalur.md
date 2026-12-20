# Pemilihan Jalur Firmware Rust — Chapter 7 (`no_std` vs `std` ESP-IDF)

**PIC:** Febri (Kelas 5A)  
**Target Perangkat Keras:** `ESP32-S3-WROOM-1-N16R8` (Dual-core Xtensa LX7 @ 240 MHz, 16 MB Quad SPI Flash, 8 MB Octal SPI PSRAM)

---

## 1. Keputusan Jalur yang Dipilih

Proyek **IoT Kelompok 5** menetapkan jalur **Bare-Metal `#![no_std]` di atas `esp-hal` (`~1.2.2`)** sebagai jalur resmi firmware ESP32-S3. Penggunaan `ESP-IDF`, `esp-idf-hal`, `esp-idf-sys`, maupun pustaka `std` pada target perangkat **tidak digunakan**.

---

## 2. Evaluasi Perbandingan Teknis

| Aspek Evaluasi | Jalur 1: Bare-Metal `#![no_std]` (`esp-hal`) **[DIPILIH]** | Jalur 2: `std` di atas ESP-IDF (`esp-idf-hal` / `esp-idf-sys`) |
|---|---|---|
| **Determinisme Waktu Inferensi (1.000x Benchmark)** | **Sangat tinggi.** Eksekusi berjalan langsung di atas perangkat keras tanpa interupsi scheduler OS latar belakang, sehingga pengukuran `median`, `p95`, dan `maksimum` mencerminkan waktu komputasi model secara murni. | Dipengaruhi *context-switch* FreeRTOS, *tick interrupt*, dan daemon C ESP-IDF yang menambah *jitter* pengukuran mikrodetik. |
| **Kendali Anggaran Memori (SRAM, Flash, Octal PSRAM)** | **Eksplisit saat kompilasi.** `WorkingBuffer` dialokasikan statis (`1.408 byte`), bebas *heap fragmentation*, dan inisialisasi Octal PSRAM `N16R8` dikendalikan langsung lewat `esp_hal::psram`. | Sebagian besar Internal SRAM langsung terpakai oleh runtime C ESP-IDF, Newlib, dan tumpukan task FreeRTOS sejak saat boot. |
| **Kesiapan Toolchain Lokal** | **Tersedia penuh dan terverifikasi** di mesin kerja tanpa unduhan SDK C tambahan (`rustc 1.97.0-nightly (esp)`, target `xtensa-esp32s3-none-elf`, `xtensa-esp32s3-elf-gcc`, `esp-generate 1.4.0`, `espflash 4.6.0`). | Membutuhkan unduhan CMake, Ninja, Python virtualenv ESP-IDF C v5.x (~1,5–2 GB), dan wrapper `embuild` yang rentan gagal lintas-OS. |
| **Uji Unit Inti Inferensi di Host** | **Sangat bersih.** Modul `preprocessing`, `inferensi`, `akuisisi`, `diagnostik`, dan `telemetri` murni `#![no_std]` tanpa simbol C ESP-IDF sehingga `cargo test --lib` berjalan langsung di komputer host. | Sering terikat pada binding `esp-idf-sys` yang memerlukan mock/feature-gating ekstra agar dapat dikompilasi di host x86_64. |
| **Kesiapan Integrasi Tahap Berikutnya (MQTT Ch.9 & OTA Ch.10)** | Ekosistem resmi Espressif `esp-rs` menyediakan `esp-rtos 0.4.0`, `esp-radio 1.0.0-beta.1` (Wi-Fi), `smoltcp` / `embassy-net`, serta `esp-storage 0.10.0` + `esp-bootloader-esp-idf 0.6.0` (akses partisi Flash `ota_0`/`ota_1`/`otadata`). | Matang melalui komponen C `esp_mqtt_client` dan `esp_https_ota`, tetapi mengorbankan kendali penuh `no_std` dan menambah kompleksitas build C/Rust campuran. |

---

## 3. Versi Toolchain dan Crate yang Benar-Benar Digunakan

Seluruh versi di bawah ini diverifikasi langsung dari instalasi aktual workspace dan `firmware/Cargo.lock`:

- **Rust Toolchain (`rust-toolchain.toml`):** channel `esp` — `rustc 1.97.0-nightly (8ea53bcd7 2026-07-08) (1.97.0.0)`
- **Cargo:** `cargo 1.97.0-nightly (c980f4866 2026-06-30) (1.97.0.0)`
- **Target Kompilasi Firmware:** `xtensa-esp32s3-none-elf` (`build-std = ["alloc", "core"]`)
- **Linker Xtensa:** `xtensa-esp32s3-elf-gcc`
- **kakas Flash & Generator:** `espflash 4.6.0`, `espup 0.17.1`, `esp-generate 1.4.0`
- **Crate Inti Target-Independen (`#![no_std]`):**
  - `heapless = "0.8.0"`
  - `libm = "0.2.16"`
- **Crate Perangkat Keras (`cfg(target_arch = "xtensa")`):**
  - `esp-hal = "~1.2.2"` (fitur: `["esp32s3", "unstable"]` untuk modul `psram`)
  - `esp-bootloader-esp-idf = "0.6.0"` (fitur: `["esp32s3"]`, menyediakan makro `esp_app_desc!()`)
  - `esp-alloc = "0.11.0"` (fitur: `["esp32s3"]`)
  - `esp-backtrace = "0.20.0"` (fitur: `["esp32s3", "panic-handler", "println"]`)
  - `esp-println = "0.18.0"` (fitur: `["esp32s3"]`)
  - `critical-section = "1.2.0"`

---

## 4. Strategi Kompatibilitas ke Chapter 8, 9, dan 10

1. **Chapter 8 (Replay Dataset D2):** Tabel partisi `firmware/partisi.csv` telah menyiapkan partisi `replay_d2` sebesar **9 MB** (`0x620000`–`0xF20000`), dan modul `akuisisi.rs` telah menyediakan trait `SumberSampel` serta pengurai CSV `no_std` untuk streaming USB-Serial maupun pembacaan Flash.
2. **Chapter 9 (MQTT & Wi-Fi):** Crate `esp-rtos 0.4.0` dan `esp-radio 1.0.0-beta.1` yang kompatibel dengan `esp-hal ~1.2.2` tersedia pada ekosistem yang sama; modul `jaringan.rs` mengisolasi antarmuka `PengirimTelemetri` sehingga inti inferensi tidak pernah bergantung pada radio Wi-Fi.
3. **Chapter 10 (OTA & Rollback):** `firmware/partisi.csv` telah menyiapkan `otadata` (`0xF000`), `ota_0` (`0x20000`, 3 MB), dan `ota_1` (`0x320000`, 3 MB) yang selaras pada batas halaman MMU 64 KB ESP32-S3, dilengkapi `esp_bootloader_esp_idf::esp_app_desc!()` pada `main.rs`.

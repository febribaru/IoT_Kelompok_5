# Firmware ESP32-S3 (`#![no_std]` Rust — `esp-hal`)

Direktori ini berisi implementasi firmware bare-metal `#![no_std]` untuk modul **`ESP32-S3-WROOM-1-N16R8`** (16 MB Quad SPI Flash, 8 MB Octal SPI PSRAM) menggunakan `esp-hal ~1.2.2`.

## Struktur Modul
- `Cargo.toml` & `Cargo.lock`: Konfigurasi paket dan pengunci versi dependency.
- `rust-toolchain.toml` & `.cargo/config.toml`: Konfigurasi toolchain `esp` dan target `xtensa-esp32s3-none-elf`.
- `partisi.csv`: Tabel partisi Flash 16 MB (`nvs`, `otadata`, `phy_init`, `ota_0`, `ota_1`, `replay_d2`).
- `src/lib.rs`: Pustaka inti `#![no_std]` yang dapat diuji pada host tanpa perangkat keras.
- `src/akuisisi.rs`: Pembacaan vektor acuan & parser CSV rekaman Dataset D2 (tanpa sensor gas fisik/ADC).
- `src/preprocessing.rs`: Validasi dimensi/`NaN`/`Inf`, `StandardScaler`, `MinMaxScaler`, kuantisasi `INT8`.
- `src/inferensi.rs`: Mesin inferensi TinyML bebas Wi-Fi dan bebas heap (`WorkingBuffer` statis `1.408 byte`).
- `src/model.rs`: Konstanta bobot model hasil generator otomatis `../tools/ekspor_bobot.py`.
- `src/diagnostik.rs`: Anggaran memori N16R8 & perhitungan statistik latensi >= 1.000 pengulangan.
- `src/telemetri.rs`: Pemformatan JSON hasil inferensi berbasis `heapless`.
- `src/jaringan.rs` & `src/ota.rs`: Batas antarmuka modular `no_std` untuk integrasi Chapter 9 dan Chapter 10.
- `src/main.rs`: Entrypoint `#![no_main]` ESP32-S3 (clock 240 MHz, reservasi pin Flash/Octal PSRAM, runner serial).

## Perintah Penting
- Pemeriksaan kompilasi target ESP32-S3:
  ```powershell
  cargo check
  ```
- Unit test inti `no_std` di komputer host:
  ```powershell
  cargo +stable test --lib --target x86_64-pc-windows-msvc --config "unstable.build-std=[]"
  ```
- Dokumentasi lengkap tata cara ekspor model, flash, dan pengujian papan tersedia di [`../docs/chapters/CH07_Firmware_Rust/README.md`](../docs/chapters/CH07_Firmware_Rust/README.md).

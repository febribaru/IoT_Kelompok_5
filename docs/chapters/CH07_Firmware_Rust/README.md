# Chapter 07 — Firmware Rust `no_std` dan Inferensi ESP32-S3

**PIC:** Febri (Kelas 5A)  
**Target Hardware:** `ESP32-S3-WROOM-1-N16R8` (16 MB Quad SPI Flash, 8 MB Octal SPI PSRAM)  
**Pendekatan Firmware:** Bare-metal `#![no_std]` + `#![no_main]` di atas `esp-hal ~1.2.2` (tanpa ESP-IDF / `std`)  
**Status:** Fondasi firmware modular, mesin inferensi, generator bobot, dan skrip verifikasi siap; menunggu artefak model terlatih dari PIC Putra (CH05) serta eksekusi papan fisik ESP32-S3.

---

## 1. Tujuan Chapter 7
Membangun firmware Rust bare-metal `no_std` yang modular pada **ESP32-S3-WROOM-1-N16R8**, mengekspor bobot serta parameter preprocessing dari Python ke Rust secara otomatis tanpa penyalinan manual, memverifikasi kesesuaian keluaran inferensi terhadap minimal 100 vektor acuan Python tanpa ketergantungan Wi-Fi, dan mengukur waktu inferensi minimal 1.000 pengulangan pada perangkat.

---

## 2. Fungsi Masing-Masing File

| Lokasi File | Fungsi |
|---|---|
| [`firmware/Cargo.toml`](../../../firmware/Cargo.toml) | Konfigurasi crate Rust `no_std`, fitur `psram-octal`, profil optimasi ukuran/LTO, dan pemisahan dependency murni vs target Xtensa. |
| [`firmware/Cargo.lock`](../../../firmware/Cargo.lock) | Pengunci versi pasti seluruh dependency (`esp-hal 1.2.2`, `heapless 0.8.0`, `libm 0.2.16`, dll.). |
| [`firmware/rust-toolchain.toml`](../../../firmware/rust-toolchain.toml) | Menetapkan channel toolchain Rust `esp` untuk kompilasi Xtensa ESP32-S3. |
| [`firmware/.cargo/config.toml`](../../../firmware/.cargo/config.toml) | Target default `xtensa-esp32s3-none-elf`, `build-std = ["alloc", "core"]`, dan runner `espflash` 16 MB. |
| [`firmware/build.rs`](../../../firmware/build.rs) | Mengaktifkan linker script `-Tlinkall.x` khusus saat mengompilasi arsitektur `xtensa` agar unit test host tetap berjalan mulus. |
| [`firmware/partisi.csv`](../../../firmware/partisi.csv) | Tabel partisi Flash 16 MB (`nvs`, `otadata`, `phy_init`, `ota_0`, `ota_1`, `replay_d2`) selaras MMU 64 KB. |
| [`firmware/src/lib.rs`](../../../firmware/src/lib.rs) | Titik masuk pustaka `#![no_std]` yang menyatukan seluruh modul inti. |
| [`firmware/src/akuisisi.rs`](../../../firmware/src/akuisisi.rs) | Trait `SumberSampel`, penyedia vektor acuan statis, dan parser CSV `#![no_std]` untuk data rekaman D2 (tanpa sensor fisik/ADC). |
| [`firmware/src/preprocessing.rs`](../../../firmware/src/preprocessing.rs) | Validasi dimensi, deteksi `NaN`/`Infinite`, `StandardScaler`, `MinMaxScaler`, dan kuantisasi `INT8`. |
| [`firmware/src/inferensi.rs`](../../../firmware/src/inferensi.rs) | Mesin inferensi `#![no_std]` bebas Wi-Fi dan bebas heap (`WorkingBuffer` statis `1.408 byte`) untuk `MlpInt8`, `LinearF32`, dan `TreeEnsemble`. |
| [`firmware/src/model.rs`](../../../firmware/src/model.rs) | File target hasil generator otomatis `tools/ekspor_bobot.py` (saat ini berstatus `BelumTersedia`, tanpa bobot palsu). |
| [`firmware/src/diagnostik.rs`](../../../firmware/src/diagnostik.rs) | Spesifikasi anggaran memori N16R8 dan kalkulator `#![no_std]` statistik `median`, `p95`, `maksimum` (>= 1.000 ulang). |
| [`firmware/src/telemetri.rs`](../../../firmware/src/telemetri.rs) | Pemformat JSON statis (`heapless::String<512>`) yang memisahkan `publish_uptime_ms` dari metadata sampel D2. |
| [`firmware/src/jaringan.rs`](../../../firmware/src/jaringan.rs) | Kontrak `PengirimTelemetri` dan `TransportOfflineTanpaWifi` (batas integrasi menuju Chapter 9). |
| [`firmware/src/ota.rs`](../../../firmware/src/ota.rs) | Kontrak `ManajerOta`, `SlotPartisiOta`, dan penanda status persetujuan dosen untuk substitusi self-test (menuju Chapter 10). |
| [`firmware/src/main.rs`](../../../firmware/src/main.rs) | Binary `#![no_main]` ESP32-S3: setup clock 240 MHz, penguncian `GPIO27..37`, inisialisasi Octal PSRAM, serta runner serial vektor acuan & benchmark 1.000x. |
| [`tools/ekspor_bobot.py`](../../../tools/ekspor_bobot.py) | Generator otomatis artefak model JSON Python ke `firmware/src/model.rs` lengkap dengan validasi anggaran memori & SHA-256. |
| [`tools/bandingkan_vektor_acuan.py`](../../../tools/bandingkan_vektor_acuan.py) | Pembanding otomatis `hasil/vektor_acuan.csv` vs `hasil/uji_acuan_papan.csv` terhadap ambang toleransi pra-pengujian. |
| [`tools/analisis_waktu_inferensi.py`](../../../tools/analisis_waktu_inferensi.py) | Penghitung statistik `median`, `p95`, `maksimum` dari `hasil/waktu_inferensi.csv` dan pengekspor JSON siap-grafik. |
| [`pemilihan_jalur.md`](./pemilihan_jalur.md) | Evaluasi teknis pemilihan `no_std` (`esp-hal`) dibanding `std` (ESP-IDF) beserta daftar versi toolchain/crate. |
| [`arsitektur.md`](./arsitektur.md) | Diagram alur modul, peta memori & batasan Octal PSRAM N16R8, anggaran memori/waktu, dan tabel perbandingan 3 kondisi model. |
| [`rencana_pengujian.md`](./rencana_pengujian.md) | Protokol uji unit, protokol >= 100 vektor acuan, ambang toleransi pra-pengujian, dan protokol benchmark >= 1.000x. |
| [`progres.md`](./progres.md) | Pencatatan aktivitas aktual, status verifikasi, kendala, dan kebutuhan serah terima dari PIC Putra. |

---

## 3. Panduan Penggunaan Langkah demi Langkah

### A. Pemeriksaan Format dan Build Target ESP32-S3 (`xtensa-esp32s3-none-elf`)
Jalankan dari folder `firmware/`:
```powershell
cd firmware
cargo fmt --check
cargo check
cargo build --release
```
*(Catatan: `.cargo/config.toml` sudah mengarahkan target default ke `xtensa-esp32s3-none-elf` menggunakan toolchain `esp`.)*

### B. Menjalankan Unit Test Inti `no_std` di Komputer Host
Karena target Xtensa tidak dapat dieksekusi langsung oleh CPU Windows x86_64, jalankan unit test pustaka inti pada target host MSVC menggunakan toolchain `stable`:
```powershell
cd firmware
cargo +stable test --lib --target x86_64-pc-windows-msvc --config "unstable.build-std=[]"
```
*(Ingat: Lulus unit test di komputer host hanya membuktikan kebenaran logika perangkat lunak, **bukan** pengganti pengujian papan ESP32-S3.)*

### C. Menambahkan Model dari PIC Putra & Menjalankan Generator Bobot
1. Minta file artefak JSON model terlatih dari PIC Putra (lihat format skema di Bagian 4 di bawah).
2. Validasi terlebih dahulu tanpa menulis file (`--dry-run`):
   ```powershell
   python tools/ekspor_bobot.py --artefak data/artefak_model_putra.json --dry-run
   ```
3. Hasilkan `firmware/src/model.rs` secara otomatis:
   ```powershell
   python tools/ekspor_bobot.py --artefak data/artefak_model_putra.json --out firmware/src/model.rs
   ```
4. Kompilasi ulang firmware ESP32-S3 (`cd firmware; cargo build --release`).

### D. Flash ke Papan `ESP32-S3-WROOM-1-N16R8` dan Monitor Serial
Sambungkan papan ESP32-S3 melalui kabel USB, lalu jalankan dari folder `firmware/`:
```powershell
cd firmware
cargo run --release
```
Perintah ini otomatis memanggil runner di `.cargo/config.toml`:
`espflash flash --monitor --chip esp32s3 --flash-size 16mb --partition-table partisi.csv`.

### E. Menjalankan Uji >= 100 Vektor Acuan & Benchmark >= 1.000x
1. Simpan hasil prediksi Python Putra (>= 100 sampel uji mencakup nilai fitur terkecil, nilai fitur terbesar, dan sampel kelas paling jarang) ke `hasil/vektor_acuan.csv`.
2. Jalankan fungsi `jalankan_uji_vektor_acuan_serial` dan `jalankan_benchmark_1000x_serial` pada papan ESP32-S3 (Wi-Fi mati), lalu simpan blok CSV dari log serial masing-masing ke:
   - `hasil/uji_acuan_papan.csv`
   - `hasil/waktu_inferensi.csv`
3. Jalankan kedua skrip verifikasi otomatis dari root repository:
   ```powershell
   python tools/bandingkan_vektor_acuan.py --python-csv hasil/vektor_acuan.csv --board-csv hasil/uji_acuan_papan.csv --mode int8_sim
   python tools/analisis_waktu_inferensi.py --csv hasil/waktu_inferensi.csv --json-out hasil/ringkasan_waktu_inferensi.json
   ```

---

## 4. Spesifikasi Format Artefak yang Diminta dari PIC Putra (Chapter 5)

Agar `tools/ekspor_bobot.py` dapat langsung memproduksi `firmware/src/model.rs`, PIC Putra perlu menyerahkan:
1. **Berkas JSON artefak model** berisi:
   - `metadata`: `nama_model`, `versi_model`, `arsitektur` (`"mlp_int8"`, `"linear_f32"`, atau `"tree_ensemble"`), `jumlah_fitur` (mis. `128`), `jumlah_kelas` (mis. `6`), `label_kelas` (mis. `[1, 2, 3, 4, 5, 6]`), `nama_kelas`.
   - `preprocessing`: `jenis` (`"standard_scaler"`, `"minmax_scaler"`, atau `"identity"`) beserta array parameter (`mean` & `scale`, atau `data_min` & `scale` & `min_offset`) yang dihitung **hanya dari train split**.
   - `model`: bobot terkuantisasi (`weights` `i8`, `biases` `i32`, `input_quant`, `output_quant`, `effective_scales`, `aktivasi`) untuk `mlp_int8`, atau parameter sesuai arsitektur yang dipilih.
2. **Berkas `hasil/vektor_acuan.csv`** berisi minimal 100 vektor dari **test split** beserta fitur mentahnya dan skor/prediksi referensi Python (mencakup nilai fitur minimum, maksimum, dan kelas paling jarang).

---

## 5. Daftar File Keluaran yang Dikumpulkan untuk Chapter 7
- Source firmware modular & pengunci versi: `firmware/Cargo.toml`, `firmware/Cargo.lock`, `firmware/partisi.csv`, `firmware/src/*.rs`.
- Kakas ekspor & analisis otomatis: `tools/ekspor_bobot.py`, `tools/bandingkan_vektor_acuan.py`, `tools/analisis_waktu_inferensi.py`.
- Berkas data pengujian (saat ini masih berupa template kosong jujur sampai pengujian papan dilakukan):
  - [`hasil/vektor_acuan.csv`](../../../hasil/vektor_acuan.csv)
  - [`hasil/uji_acuan_papan.csv`](../../../hasil/uji_acuan_papan.csv)
  - [`hasil/waktu_inferensi.csv`](../../../hasil/waktu_inferensi.csv)
- Dokumentasi lengkap Chapter 7 di folder `docs/chapters/CH07_Firmware_Rust/`.

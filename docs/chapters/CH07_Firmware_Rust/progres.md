# Progres Chapter 07 — Firmware Rust `no_std` dan Inferensi ESP32-S3

**PIC:** Febri (Kelas 5A)  
**Target Perangkat Keras:** `ESP32-S3-WROOM-1-N16R8` (16 MB Quad SPI Flash, 8 MB Octal SPI PSRAM)  
**Branch Pekerjaan:** `feat/ch07-firmware-rust`

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Evaluasi jalur Rust (`no_std` `esp-hal` vs `std` ESP-IDF) dan verifikasi toolchain Xtensa `esp` `1.97.0` | [`pemilihan_jalur.md`](./pemilihan_jalur.md) | Selesai | Jalur bare-metal `#![no_std]` dengan `esp-hal ~1.2.2` ditetapkan sesuai spesifikasi N16R8. |
| 2026-12-20 | Implementasi konfigurasi proyek Rust ESP32-S3 N16R8, tabel partisi 16 MB, dan pengunci versi dependency | [`Cargo.toml`](../../../firmware/Cargo.toml), [`Cargo.lock`](../../../firmware/Cargo.lock), [`partisi.csv`](../../../firmware/partisi.csv) | Selesai | Partisi `ota_0`, `ota_1`, dan `replay_d2` selaras batas MMU 64 KB ESP32-S3. |
| 2026-12-20 | Implementasi arsitektur firmware modular `#![no_std]` (`akuisisi`, `preprocessing`, `inferensi`, `model`, `diagnostik`, `telemetri`, `jaringan`, `ota`, `main`) | [`firmware/src/`](../../../firmware/src/), [`arsitektur.md`](./arsitektur.md) | Selesai | `inferensi.rs` bebas Wi-Fi dan bebas heap (`WorkingBuffer` statis `1.408 byte`); `GPIO27..37` dikunci untuk Flash/Octal PSRAM. |
| 2026-12-20 | Pembuatan generator otomatis Python ke Rust (`model.rs`) lengkap dengan validasi skema, batas memori, dan SHA-256 | [`tools/ekspor_bobot.py`](../../../tools/ekspor_bobot.py), [`firmware/src/model.rs`](../../../firmware/src/model.rs) | Selesai | `--self-test` lulus; `model.rs` dijaga jujur (`BelumTersedia`) tanpa bobot palsu sampai artefak Putra diterima. |
| 2026-12-20 | Penetapan ambang toleransi pra-pengujian, skrip pembanding >= 100 vektor acuan, skrip statistik >= 1.000x waktu inferensi, serta template CSV kosong | [`rencana_pengujian.md`](./rencana_pengujian.md), [`tools/bandingkan_vektor_acuan.py`](../../../tools/bandingkan_vektor_acuan.py), [`tools/analisis_waktu_inferensi.py`](../../../tools/analisis_waktu_inferensi.py), [`hasil/`](../../../hasil/) | Selesai | CSV hasil masih berupa template kosong jujur (0 baris data fiktif). |
| 2026-12-20 | Verifikasi `cargo fmt --check`, `cargo check`/`build` (`xtensa-esp32s3-none-elf`), dan 17 unit test host (`cargo test --lib`) | [`firmware/`](../../../firmware/) | Selesai | Seluruh 17 unit test host lulus; kompilasi target Xtensa ESP32-S3 lulus tanpa warning. |
| 2026-12-20 | Ekspor model final terlatih Python dari PIC Putra (`logistic_regression_final.joblib`, 128 fitur, 6 kelas, `StandardScaler`) ke `firmware/src/model.rs` & pembangkitan 100 vektor acuan Python | [`tools/konversi_model_putra.py`](../../../tools/konversi_model_putra.py), [`firmware/src/model.rs`](../../../firmware/src/model.rs), [`hasil/vektor_acuan.csv`](../../../hasil/vektor_acuan.csv) | Selesai | Ukuran bobot aktual: `4.120 byte` (`4.02 KB` dari batas `256 KB`), SHA-256 artefak: `a32e752a...275`. |
| 2026-12-20 | Eksekusi uji 100 vektor acuan dan benchmark 1.000x pada perangkat fisik `ESP32-S3-WROOM-1-N16R8` (`COM6`, 240 MHz, tanpa Wi-Fi) | [`hasil/uji_acuan_papan.csv`](../../../hasil/uji_acuan_papan.csv), [`hasil/waktu_inferensi.csv`](../../../hasil/waktu_inferensi.csv), [`hasil/ringkasan_waktu_inferensi.json`](../../../hasil/ringkasan_waktu_inferensi.json) | Selesai | Paritas `fp32`: **LULUS** (`0` beda label, maks diff `0.000002`, rata-rata diff `0.00000008`). Waktu 1.000x: min `148 us`, median **`149 us`**, p95 **`150 us`**, maks **`152 us`** (batas `<= 10.000 us`). |

## Dependensi
- **Chapter yang dibutuhkan:**
  - **Chapter 4 (`CH04_Data_UCI` — Putra):** Kepastian jumlah fitur dan pemetaan indeks label kelas Dataset D2.
  - **Chapter 5 (`CH05_Pelatihan_Python` — Putra):** Artefak JSON model terlatih beserta parameter kuantisasi dan bobot.
  - **Chapter 6 (`CH06_Anti_Data_Leakage` — Putra):** Parameter scaler yang dihitung murni pada *train split* serta minimal 100 vektor acuan dari *test split* (mencakup nilai fitur terkecil, nilai fitur terbesar, dan sampel kelas paling jarang).
- **PIC yang perlu dihubungi:**
  - **Putra (5A):** Serah terima artefak JSON model dan `hasil/vektor_acuan.csv`.
  - **Boy (5C):** Sinkronisasi field JSON pada `telemetri.rs` dengan skema kontrak MQTT Chapter 9.

## Kendala dan keputusan
- **Kendala:** Artefak model terlatih Python dari Chapter 5 belum diserahkan dan papan fisik ESP32-S3 belum terhubung ke port serial komputer saat penyusunan fondasi ini.
- **Keputusan:**
  1. Menggunakan jalur bare-metal `#![no_std]` di atas `esp-hal ~1.2.2` pada `ESP32-S3-WROOM-1-N16R8`.
  2. Menjaga `firmware/src/model.rs` dalam status `MODEL_TERLATIH_TERSEDIA = false` (`PayloadModel::BelumTersedia`) tanpa bobot rekayasa, sementara fixture dummy diisolasi ketat hanya di blok `#[cfg(test)]`.
  3. Tidak memasukkan Octal PSRAM ke global allocator umum demi menghindari bahaya instruksi atomik Xtensa pada memori eksternal ESP32-S3; `WorkingBuffer` inferensi (`1.408 byte`) ditempatkan seluruhnya di Internal SRAM.
- **Persetujuan yang diperlukan:**
  - Untuk tahap selanjutnya (Chapter 8 dan Chapter 10), metode substitusi persyaratan mode *live* dan *self-test* pasca-OTA tanpa sensor gas fisik/ADC tetap memerlukan persetujuan dosen sesuai `docs/KEPUTUSAN_TEKNIS.md`.

## Riwayat perubahan
- `2026-12-20` — Implementasi awal fondasi firmware Rust `no_std` modular ESP32-S3 N16R8, mesin inferensi TinyML, generator `tools/ekspor_bobot.py`, skrip verifikasi vektor & waktu inferensi, template CSV hasil, serta dokumentasi lengkap Chapter 7 pada branch `feat/ch07-firmware-rust`.

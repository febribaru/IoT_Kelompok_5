# Chapter 10 — Over-the-Air (OTA) Update A/B, Rollback, & Indikator LED Versi

**PIC:** Febri (Kelas 5A — OTA Client)  
**Target Perangkat Keras:** `ESP32-S3-WROOM-1-N16R8` (16 MB Quad SPI Flash, 8 MB Octal SPI PSRAM, Bare-metal `#![no_std]` Rust `esp-hal ~1.2.2`)  
**Status:** Implementasi penuh klien OTA 10-state Lampiran B, kriptografi SHA-256 & Base64 `no_std`, penulisan chunk idempoten A/B (`esp-storage` + `esp-bootloader-esp-idf`), add-on indikator LED RGB berbasis versi, validator Python, serta pengujian unit `T-OTA-01`..`T-OTA-07` selesai dan lulus; pengujian end-to-end perangkat menunggu integrasi broker/server OTA Kelas 5C (PIC Boy) dan konfirmasi pin LED carrier board.

---

## 1. Tujuan Chapter 10
Mengimplementasikan **OTA Client** dual-slot A/B (`ota_0` dan `ota_1`) yang aman pada firmware Rust `#![no_std]` ESP32-S3 N16R8 sesuai kontrak Lampiran B panduan dosen, lengkap dengan verifikasi SHA-256 per chunk dan seluruh image, mesin keadaan 10-state wajib, mekanisme `SELF_TEST` dan `ROLLED_BACK`, serta fitur tambahan (add-on) indikator warna LED RGB onboard yang berbeda untuk setiap versi firmware.

---

## 2. Daftar File Chapter 10

| Lokasi File | Fungsi |
|---|---|
| [`firmware/partisi.csv`](../../../firmware/partisi.csv) | Peta partisi Flash 16 MB (`nvs`, `otadata` 8 KB ping-pong, `phy_init`, `ota_meta` 8 KB, `ota_0` 3 MB, `ota_1` 3 MB, `replay_d2` 9 MB) selaras sektor 4 KB & MMU 64 KB. |
| [`firmware/src/ota_crypto.rs`](../../../firmware/src/ota_crypto.rs) | Implementasi murni `#![no_std]` bebas heap untuk streaming **SHA-256** (FIPS 180-4), Hex 64-karakter, dan **Base64** decoder (RFC 4648). |
| [`firmware/src/ota.rs`](../../../firmware/src/ota.rs) | Mesin keadaan 10-state `KlienOta`, parser/formatter JSON Lampiran B (Manifes, Chunk, Status, ACK), penulisan Flash idempoten `offset = seq * chunk_size_byte`, serta adapter hardware `PenyimpananFlashEsp32S3`. |
| [`firmware/src/led_indicator.rs`](../../../firmware/src/led_indicator.rs) | Mesin keadaan non-blocking `PengendaliLedOta`, abstraksi `RgbColor`, `DriverLedRgb`, dan pengaman `StatusPinLedBoard::PerluVerifikasiCarrierBoard`. |
| [`firmware/src/versi_led.rs`](../../../firmware/src/versi_led.rs) | Tabel konstanta pemetaan `(fw_version, fw_version_code) -> RgbColor` pada firmware. |
| [`firmware/src/main.rs`](../../../firmware/src/main.rs) | Deteksi slot boot aktif dari MMU ESP32-S3, inisialisasi `KlienOta` + LED versi, dan pembaruan non-blocking di loop utama. |
| [`ota/konfigurasi_versi_led.json`](../../../ota/konfigurasi_versi_led.json) | Berkas konfigurasi sumber pemetaan versi firmware ke warna RGB unik beserta warna status yang dicadangkan. |
| [`ota/manifests/contoh_manifes_lampiran_b.json`](../../../ota/manifests/contoh_manifes_lampiran_b.json) | Contoh valid struktur 15-field Manifes OTA sesuai Lampiran B (tanpa kredensial/rahasia). |
| [`tools/validasi_versi_led.py`](../../../tools/validasi_versi_led.py) | Validator otomatis anti-duplikasi versi/version_code/warna RGB sekaligus generator `firmware/src/versi_led.rs`. |
| [`tests/ota/test_ota_skenario.py`](../../../tests/ota/test_ota_skenario.py) | Suite pengujian otomatis Python untuk tabel partisi 16 MB, skema Lampiran B, matematika chunk out-of-order/duplikat, dan aturan LED versi. |
| [`hasil/ota/bukti_uji_ota.csv`](../../../hasil/ota/bukti_uji_ota.csv) | Template pencatatan bukti uji perangkat `T-OTA-01` s.d. `T-OTA-07` (0 klaim palsu). |
| [`hasil/ota/ringkasan_uji_ota.md`](../../../hasil/ota/ringkasan_uji_ota.md) | Ringkasan pemisahan hasil uji unit emulator vs status uji perangkat fisik. |
| [`arsitektur_ota.md`](./arsitektur_ota.md) | Desain dual-slot A/B, analisis bootloader `no_std`, diagram 10-state, dan algoritma sektor Flash 4 KB. |
| [`indikator_led_versi.md`](./indikator_led_versi.md) | Dokumentasi add-on LED RGB berbasis versi, alasan status pin `PERLU VERIFIKASI`, dan checklist visual. |
| [`rencana_pengujian_ota.md`](./rencana_pengujian_ota.md) | Rancangan substitusi `SELF_TEST` untuk persetujuan dosen, matriks `T-OTA-01`..`T-OTA-07`, dan peringatan `T-OTA-05`. |
| [`progres.md`](./progres.md) | Catatan progres aktual, dependensi dengan PIC Boy (5C), dan langkah tindak lanjut. |

---

## 3. Cara Menjalankan Pemeriksaan & Pembaruan Versi

### A. Validasi & Ekspor Konfigurasi Warna LED Versi Baru
Setiap kali menyiapkan rilis versi baru di `ota/konfigurasi_versi_led.json`, jalankan:
```powershell
python tools/validasi_versi_led.py --config ota/konfigurasi_versi_led.json --active-version 0.1.0 --export-rust firmware/src/versi_led.rs
```

### B. Jalankan Seluruh Unit Test OTA & LED (Rust `no_std` + Python)
```powershell
# 1. Unit test Rust no_std (mencakup T-OTA-01..07, NIST SHA-256, Base64, dan 6 pola LED)
cd firmware
cargo fmt --check
cargo check
cargo +stable test --lib --target x86_64-pc-windows-msvc --config "unstable.build-std=[]"
cd ..

# 2. Unit test kontrak Lampiran B, partisi 16 MB, & validator LED di Python
python tools/validasi_versi_led.py --self-test
python -m unittest discover -s tests/ota -p "test_*.py" -v
```

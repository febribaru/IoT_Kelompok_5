//! Tabel pemetaan versi firmware ke identitas warna LED RGB (`#![no_std]`).
//!
//! Selaras dengan `ota/konfigurasi_versi_led.json` dan divalidasi oleh `tools/validasi_versi_led.py`.
//! Dapat diperbarui otomatis melalui:
//! `python tools/validasi_versi_led.py --config ota/konfigurasi_versi_led.json --export-rust firmware/src/versi_led.rs`

use crate::led_indicator::{EntriWarnaVersi, RgbColor};

/// Versi semantik firmware yang sedang dikompilasi saat ini.
pub const FW_VERSION_AKTIF_DEFAULT: &str = "0.1.0";

/// Kode numerik monotonik firmware yang sedang dikompilasi saat ini.
pub const FW_VERSION_CODE_AKTIF_DEFAULT: u32 = 100;

/// Daftar resmi pemetaan versi firmware ke warna LED RGB unik.
/// Catatan: Merupakan konfigurasi rilis pengembangan/pengujian OTA, bukan klaim rilis produksi final.
pub const TABEL_VERSI_LED: [EntriWarnaVersi<'static>; 5] = [
    EntriWarnaVersi {
        fw_version: "0.1.0",
        fw_version_code: 100,
        nama_warna: "Biru",
        warna: RgbColor::baru(0, 80, 255),
    },
    EntriWarnaVersi {
        fw_version: "0.1.1",
        fw_version_code: 101,
        nama_warna: "Hijau",
        warna: RgbColor::baru(0, 200, 60),
    },
    EntriWarnaVersi {
        fw_version: "0.1.2",
        fw_version_code: 102,
        nama_warna: "Ungu",
        warna: RgbColor::baru(180, 0, 220),
    },
    EntriWarnaVersi {
        fw_version: "0.2.0",
        fw_version_code: 200,
        nama_warna: "Sian",
        warna: RgbColor::baru(0, 210, 210),
    },
    EntriWarnaVersi {
        fw_version: "0.2.1",
        fw_version_code: 201,
        nama_warna: "Merah",
        warna: RgbColor::baru(220, 20, 20),
    },
];

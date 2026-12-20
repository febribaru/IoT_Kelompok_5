#![no_std]
#![forbid(unsafe_op_in_unsafe_fn)]
#![deny(clippy::mem_forget)]

//! # Pustaka Inti Firmware IoT Kelompok 5 (Chapter 7 — ESP32-S3 `no_std`)
//!
//! Pustaka ini memisahkan secara tegas logika pemrosesan data dan inferensi TinyML
//! dari periferal perangkat keras serta jaringan:
//! - [`akuisisi`]: Kontrak pembacaan sampel rekaman Dataset D2 (tanpa sensor gas fisik/ADC).
//! - [`preprocessing`]: Validasi input (`NaN`/`Inf`/dimensi), normalisasi, dan kuantisasi `INT8`.
//! - [`inferensi`]: Mesin inferensi `#![no_std]` bebas alokasi heap dan bebas ketergantungan jaringan.
//! - [`model`]: Konstanta artefak model hasil generator otomatis `tools/ekspor_bobot.py`.
//! - [`diagnostik`]: Pengukuran latensi inferensi (>= 1.000 ulang) dan anggaran memori N16R8.
//! - [`telemetri`]: Serialisasi hasil inferensi ke payload JSON statis tanpa mengarang timestamp sensor.
//! - [`jaringan`]: Batas antarmuka komunikasi offline/MQTT untuk integrasi Chapter 9.
//! - [`ota`]: Batas antarmuka partisi dual-slot OTA dan status self-test untuk integrasi Chapter 10.

#[cfg(test)]
extern crate std;

pub mod akuisisi;
pub mod diagnostik;
pub mod inferensi;
pub mod jaringan;
pub mod led_indicator;
pub mod model;
pub mod ota;
pub mod ota_crypto;
pub mod preprocessing;
pub mod replay;
pub mod serial_input;
pub mod telemetri;
pub mod versi_led;

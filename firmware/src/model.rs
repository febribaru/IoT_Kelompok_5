//! Konstanta model TinyML untuk ESP32-S3 (`#![no_std]`).
//!
//! **PENTING — JANGAN MENGEDIT BOBOT SECARA MANUAL!**
//! File ini merupakan target keluaran otomatis dari generator:
//! `python tools/ekspor_bobot.py --artefak <path_model_putra.json> --out firmware/src/model.rs`
//!
//! Status saat ini: **MENUNGGU ARTEFAK MODEL TERLATIH DARI PIC PUTRA (CHAPTER 5)**.
//! Tidak ada bobot palsu atau bobot dummy di dalam file ini. Apabila fungsi
//! [`crate::inferensi::jalankan_inferensi`] dipanggil sebelum ekspor dilakukan,
//! sistem akan mengembalikan `Err(InferensiError::ModelBelumTersedia)`.

use crate::inferensi::{ArtefakModel, MetadataModel, PayloadModel};
use crate::preprocessing::PreprocessingSpec;

/// Status kesiapan bobot terlatih pada build saat ini.
pub const MODEL_TERLATIH_TERSEDIA: bool = false;

/// SHA-256 berkas artefak sumber dari Python (diisi otomatis oleh `tools/ekspor_bobot.py`).
pub const MODEL_SOURCE_SHA256: &str = "MENUNGGU_ARTEFAK_PUTRA_CH05";

/// Daftar ID label placeholder (kosong sampai model terlatih diekspor).
pub const LABEL_KELAS: [u8; 0] = [];

/// Daftar nama kelas placeholder (kosong sampai model terlatih diekspor).
pub const NAMA_KELAS: [&str; 0] = [];

/// Artefak model aktif yang dibaca oleh firmware utama.
pub static ACTIVE_MODEL: ArtefakModel<'static> = ArtefakModel {
    metadata: MetadataModel {
        nama_model: "BELUM_DIEKSPOR",
        versi_model: "0.0.0-menunggu-ch05",
        arsitektur: "belum_tersedia",
        sumber_artefak: "MENUNGGU_SERAH_TERIMA_PIC_PUTRA",
        sha256_artefak: MODEL_SOURCE_SHA256,
        jumlah_fitur: 0,
        jumlah_kelas: 0,
        label_kelas: &LABEL_KELAS,
        nama_kelas: &NAMA_KELAS,
        siap_inferensi: MODEL_TERLATIH_TERSEDIA,
    },
    preprocessing: PreprocessingSpec::Identity,
    payload: PayloadModel::BelumTersedia,
};

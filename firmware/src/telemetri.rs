//! Modul pemformatan telemetri hasil inferensi (`#![no_std]`).
//!
//! **Diselaraskan dengan `mqtt/kontrak_mqtt_v1.0.md` (`BEKU_V1.0`):**
//! - Topik aktif: `iot5/k5/{device_id}/telemetry/inference` (QoS 1, non-retained).
//! - Wajib memuat **9 medan bersama (Tabel A.3)**:
//!   `schema_version` (`"1.0"`), `device_id`, `msg_id`, `ts` (UTC ISO 8601),
//!   `ts_sync` (`bool`), `uptime_ms`, `fw_version`, `mode` (`"replay"`), dan `synthetic`.
//! - Memuat medan tambahan `telemetry/inference` Dataset D2:
//!   `model_id`, `model_sha256`, `tugas` (`"klasifikasi"`), `label`, `label_idx` (`0..=5`),
//!   `skor`, `nilai` (`null`), `nilai_satuan` (`null`), `latensi_inferensi_us`, `sumber_cuplikan`.
//! - **Aturan Integritas Timestamp (M4 & `docs/KEPUTUSAN_TEKNIS.md`):**
//!   Jika jam perangkat belum tersinkronisasi, kirim `"ts_sync": false` dan `"ts": "1970-01-01T00:00:00Z"`
//!   (platform akan menggunakan waktu terima broker sebagai `ts_efektif`).
//!   Tidak boleh mengarang timestamp pengukuran sensor gas fisik yang tidak ada pada Dataset D2.

use core::fmt::Write;
use heapless::String;

use crate::inferensi::HasilInferensi;

/// Versi skema kontrak MQTT beku v1.0 (`BEKU_V1.0`).
pub const SCHEMA_VERSION_MQTT: &str = "1.0";

/// Mode operasi baku proyek Kelompok 5 (D2-only, tanpa mode `live` / sensor fisik).
pub const MODE_REPLAY_MQTT: &str = "replay";

/// Kapasitas maksimum buffer JSON telemetri satu sampel di stack (`<= 4096 byte` batas V6).
pub const MAX_TELEMETRI_JSON_LEN: usize = 1024;

/// Timestamp UTC epoch netral yang dikirim saat `ts_sync == false` (M4).
pub const TS_BELUM_SINKRON_ISO: &str = "1970-01-01T00:00:00Z";

/// Pemetaan resmi `label_idx` (`0..=5`) Dataset D2 (UCI #270, kelas asli `1..=6` → `0..=5`).
pub const fn nama_label_d2(label_idx: usize) -> &'static str {
    match label_idx {
        0 => "etanol",
        1 => "etilena",
        2 => "amonia",
        3 => "asetaldehida",
        4 => "aseton",
        5 => "toluena",
        _ => "tidak_dikenal",
    }
}

/// Struktur data telemetri `telemetry/inference` sesuai `mqtt/kontrak_mqtt_v1.0.md` (`BEKU_V1.0`).
#[derive(Debug, Clone, Copy)]
pub struct PesanTelemetri<'a> {
    pub device_id: &'a str,
    /// ID pesan unik per perangkat untuk deduplikasi `UNIQUE(device_id, msg_id)` (M5).
    pub msg_id: &'a str,
    /// Waktu UTC ISO 8601 (`YYYY-MM-DDTHH:MM:SSZ`), atau `None` jika jam belum sinkron (`ts_sync: false`).
    pub ts_utc_iso: Option<&'a str>,
    /// Waktu hidup perangkat sejak boot dalam milidetik.
    pub uptime_ms: u64,
    /// Versi firmware yang sedang berjalan (mis. `"0.1.0"`).
    pub fw_version: &'a str,
    /// Penanda data tiruan/uji sintetis (`false` untuk inferensi nyata di ESP32-S3).
    pub synthetic: bool,
    /// Identitas model TinyML yang dipakai (mis. `"P2-D2-v1"`).
    pub model_id: &'a str,
    /// SHA-256 berkas bobot model dari PIC Putra.
    pub model_sha256: &'a str,
    /// Asal cuplikan Dataset D2 (mis. `"D2:batch08:baris00000"`).
    pub sumber_cuplikan: &'a str,
    /// Durasi inferensi aktual di ESP32-S3 dalam mikrodetik.
    pub latensi_inferensi_us: u32,
    pub hasil: &'a HasilInferensi,
}

/// Galat pemformatan payload telemetri.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TelemetriError {
    /// Panjang string JSON melampaui kapasitas statis `MAX_TELEMETRI_JSON_LEN`.
    BufferPenuh,
}

/// Memformat [`PesanTelemetri`] ke JSON UTF-8 `telemetry/inference` sesuai kontrak `BEKU_V1.0`.
pub fn format_json_telemetri(
    pesan: &PesanTelemetri<'_>,
) -> Result<String<MAX_TELEMETRI_JSON_LEN>, TelemetriError> {
    let mut out: String<MAX_TELEMETRI_JSON_LEN> = String::new();

    let (ts_str, ts_sync) = match pesan.ts_utc_iso {
        Some(t) if !t.is_empty() => (t, true),
        _ => (TS_BELUM_SINKRON_ISO, false),
    };

    let label_str = nama_label_d2(pesan.hasil.indeks_kelas);

    write!(
        &mut out,
        "{{\"schema_version\":\"{}\",\"device_id\":\"{}\",\"msg_id\":\"{}\",\"ts\":\"{}\",\"ts_sync\":{},\"uptime_ms\":{},\"fw_version\":\"{}\",\"mode\":\"{}\",\"synthetic\":{},\"model_id\":\"{}\",\"model_sha256\":\"{}\",\"tugas\":\"klasifikasi\",\"label\":\"{}\",\"label_idx\":{},\"skor\":[",
        SCHEMA_VERSION_MQTT,
        pesan.device_id,
        pesan.msg_id,
        ts_str,
        ts_sync,
        pesan.uptime_ms,
        pesan.fw_version,
        MODE_REPLAY_MQTT,
        pesan.synthetic,
        pesan.model_id,
        pesan.model_sha256,
        label_str,
        pesan.hasil.indeks_kelas
    )
    .map_err(|_| TelemetriError::BufferPenuh)?;

    let n = pesan.hasil.jumlah_kelas;
    for i in 0..n {
        if i > 0 {
            out.push(',').map_err(|_| TelemetriError::BufferPenuh)?;
        }
        write!(&mut out, "{:.6}", pesan.hasil.probabilitas[i])
            .map_err(|_| TelemetriError::BufferPenuh)?;
    }

    write!(
        &mut out,
        "],\"nilai\":null,\"nilai_satuan\":null,\"latensi_inferensi_us\":{},\"sumber_cuplikan\":\"{}\"}}",
        pesan.latensi_inferensi_us, pesan.sumber_cuplikan
    )
    .map_err(|_| TelemetriError::BufferPenuh)?;

    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::inferensi::MAX_CLASSES;

    #[test]
    fn json_telemetri_memenuhi_9_field_wajib_mqtt_v1_0_dan_mode_replay() {
        let mut probs = [0.0_f32; MAX_CLASSES];
        probs[0] = 0.05;
        probs[1] = 0.70;
        probs[2] = 0.05;
        probs[3] = 0.05;
        probs[4] = 0.10;
        probs[5] = 0.05;

        let hasil = HasilInferensi {
            indeks_kelas: 1,
            id_label: 2,
            jumlah_kelas: 6,
            skor_mentah: probs,
            probabilitas: probs,
            skor_maksimum: 0.70,
        };

        let pesan = PesanTelemetri {
            device_id: "esp32s3-kel5-01",
            msg_id: "esp32s3-kel5-01-000000105",
            ts_utc_iso: None,
            uptime_ms: 12345,
            fw_version: "0.1.0",
            synthetic: false,
            model_id: "P2-D2-v1",
            model_sha256: "0000000000000000000000000000000000000000000000000000000000000000",
            sumber_cuplikan: "D2:batch04:baris00105",
            latensi_inferensi_us: 210,
            hasil: &hasil,
        };

        let json = format_json_telemetri(&pesan).unwrap();
        // 9 field wajib bersama kontrak MQTT v1.0 (BEKU_V1.0)
        assert!(json.contains("\"schema_version\":\"1.0\""));
        assert!(json.contains("\"device_id\":\"esp32s3-kel5-01\""));
        assert!(json.contains("\"msg_id\":\"esp32s3-kel5-01-000000105\""));
        assert!(json.contains("\"ts\":\"1970-01-01T00:00:00Z\""));
        assert!(json.contains("\"ts_sync\":false"));
        assert!(json.contains("\"uptime_ms\":12345"));
        assert!(json.contains("\"fw_version\":\"0.1.0\""));
        assert!(json.contains("\"mode\":\"replay\""));
        assert!(json.contains("\"synthetic\":false"));

        // Field khusus telemetry/inference Dataset D2
        assert!(json.contains("\"model_id\":\"P2-D2-v1\""));
        assert!(json.contains("\"tugas\":\"klasifikasi\""));
        assert!(json.contains("\"label\":\"etilena\""));
        assert!(json.contains("\"label_idx\":1"));
        assert!(json.contains("\"nilai\":null"));
        assert!(json.contains("\"nilai_satuan\":null"));
        assert!(json.contains("\"latensi_inferensi_us\":210"));
        assert!(json.contains("\"sumber_cuplikan\":\"D2:batch04:baris00105\""));
        assert!(json.len() <= 4096);
    }

    #[test]
    fn pemetaan_label_d2_sesuai_tabel_kontrak() {
        assert_eq!(nama_label_d2(0), "etanol");
        assert_eq!(nama_label_d2(1), "etilena");
        assert_eq!(nama_label_d2(2), "amonia");
        assert_eq!(nama_label_d2(3), "asetaldehida");
        assert_eq!(nama_label_d2(4), "aseton");
        assert_eq!(nama_label_d2(5), "toluena");
    }
}

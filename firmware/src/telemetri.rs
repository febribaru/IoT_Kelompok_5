//! Modul pemformatan telemetri hasil inferensi (`#![no_std]`).
//!
//! **Aturan Integritas Timestamp (`docs/KEPUTUSAN_TEKNIS.md`):**
//! - Tidak boleh membuat atau mengarang timestamp akuisisi sensor fisik yang tidak ada pada Dataset D2.
//! - Payload memisahkan secara eksplisit `uptime_publikasi_ms` (waktu sejak boot perangkat)
//!   dari metadata rekaman `sample_id` dan `batch_id` Dataset D2.

use core::fmt::Write;
use heapless::String;

use crate::akuisisi::SumberAkuisisi;
use crate::inferensi::HasilInferensi;

/// Kapasitas maksimum buffer JSON telemetri satu sampel di stack (tanpa alokasi heap).
pub const MAX_TELEMETRI_JSON_LEN: usize = 512;

/// Struktur data telemetri hasil inferensi yang siap dikirim oleh lapisan jaringan (Chapter 9).
#[derive(Debug, Clone, Copy)]
pub struct PesanTelemetri<'a> {
    pub device_id: &'a str,
    pub versi_model: &'a str,
    pub sample_id: u32,
    pub batch_id: Option<u8>,
    pub sumber_data: SumberAkuisisi,
    /// Waktu uptime perangkat saat pesan dipublikasikan (bukan waktu pengukuran sensor asli).
    pub uptime_publikasi_ms: u64,
    pub durasi_inferensi_us: u32,
    pub hasil: &'a HasilInferensi,
}

/// Galat pemformatan payload telemetri.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TelemetriError {
    /// Panjang string JSON melampaui kapasitas statis `MAX_TELEMETRI_JSON_LEN`.
    BufferPenuh,
}

/// Memformat [`PesanTelemetri`] menjadi JSON ringkas ke dalam `heapless::String<512>`.
pub fn format_json_telemetri(
    pesan: &PesanTelemetri<'_>,
) -> Result<String<MAX_TELEMETRI_JSON_LEN>, TelemetriError> {
    let mut out: String<MAX_TELEMETRI_JSON_LEN> = String::new();

    write!(
        &mut out,
        "{{\"device_id\":\"{}\",\"model_ver\":\"{}\",\"sample_id\":{},\"batch_id\":",
        pesan.device_id, pesan.versi_model, pesan.sample_id
    )
    .map_err(|_| TelemetriError::BufferPenuh)?;

    match pesan.batch_id {
        Some(b) => write!(&mut out, "{b}").map_err(|_| TelemetriError::BufferPenuh)?,
        None => out
            .push_str("null")
            .map_err(|_| TelemetriError::BufferPenuh)?,
    }

    write!(
        &mut out,
        ",\"source\":\"{}\",\"publish_uptime_ms\":{},\"infer_us\":{},\"pred_idx\":{},\"pred_label\":{},\"max_score\":{:.6},\"scores\":[",
        pesan.sumber_data.sebagai_str(),
        pesan.uptime_publikasi_ms,
        pesan.durasi_inferensi_us,
        pesan.hasil.indeks_kelas,
        pesan.hasil.id_label,
        pesan.hasil.skor_maksimum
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

    out.push_str("]}")
        .map_err(|_| TelemetriError::BufferPenuh)?;
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::inferensi::MAX_CLASSES;

    #[test]
    fn json_telemetri_membedakan_uptime_dan_metadata_sampel() {
        let mut probs = [0.0_f32; MAX_CLASSES];
        probs[0] = 0.10;
        probs[1] = 0.85;
        probs[2] = 0.05;

        let hasil = HasilInferensi {
            indeks_kelas: 1,
            id_label: 2,
            jumlah_kelas: 3,
            skor_mentah: probs,
            probabilitas: probs,
            skor_maksimum: 0.85,
        };

        let pesan = PesanTelemetri {
            device_id: "esp32s3-kel5-01",
            versi_model: "0.1.0-test",
            sample_id: 105,
            batch_id: Some(4),
            sumber_data: SumberAkuisisi::VektorAcuanStatis,
            uptime_publikasi_ms: 12345,
            durasi_inferensi_us: 210,
            hasil: &hasil,
        };

        let json = format_json_telemetri(&pesan).unwrap();
        assert!(json.contains("\"publish_uptime_ms\":12345"));
        assert!(json.contains("\"sample_id\":105"));
        assert!(json.contains("\"batch_id\":4"));
        assert!(json.contains("\"pred_label\":2"));
    }
}

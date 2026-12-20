//! Batas modul komunikasi jaringan & MQTT (`#![no_std]`).
//!
//! **Cakupan Chapter 7:**
//! - Hanya mendefinisikan trait dan batas antarmuka `no_std` agar modul inferensi tetap
//!   100% independen dari Wi-Fi dan broker MQTT.
//! - Pengujian vektor acuan (>= 100 sampel) dan pengukuran waktu (>= 1.000 pengulangan)
//!   pada Chapter 7 dijalankan menggunakan [`TransportOfflineTanpaWifi`] tanpa menyalakan radio Wi-Fi.
//! - Implementasi penuh klien MQTT dan tumpukan `esp-radio` / TCP dikerjakan pada Chapter 9
//!   bersama PIC Boy sesuai kontrak skema di folder `mqtt/`.
//! - **Dilarang menyimpan SSID, password Wi-Fi, atau token broker di dalam source code.**

/// Status ketersediaan lapisan jaringan perangkat.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StatusJaringan {
    /// Radio Wi-Fi sengaja dimatikan (mode pengujian inferensi murni Chapter 7).
    OfflineTanpaWifi,
    /// Sedang menghubungkan ke titik akses atau broker.
    Menghubungkan,
    /// Terhubung dan siap memublikasikan telemetri.
    Terhubung,
    /// Terputus atau mengalami galat transpor.
    Gangguan,
}

/// Galat lapisan komunikasi jaringan.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum JaringanError {
    /// Pengiriman ditolak karena perangkat berada pada mode offline tanpa Wi-Fi.
    ModeOfflineAktif,
    /// Koneksi ke jaringan/broker belum tersedia.
    BelumTerhubung,
    /// Ukuran topik atau payload melampaui batas paket.
    PayloadTerlaluBesar,
}

/// Kontrak abstrak pengirim pesan telemetri agar aplikasi utama tidak terikat langsung ke driver radio.
pub trait PengirimTelemetri {
    /// Mengembalikan status jaringan saat ini.
    fn status(&self) -> StatusJaringan;

    /// Memublikasikan payload UTF-8/JSON ke topik tertentu.
    fn publikasikan(&mut self, topik: &str, payload: &str) -> Result<(), JaringanError>;
}

/// Implementasi tanpa radio Wi-Fi untuk pengujian terisolasi pada Chapter 7.
#[derive(Debug, Default)]
pub struct TransportOfflineTanpaWifi {
    jumlah_percobaan_abaikan: u32,
}

impl TransportOfflineTanpaWifi {
    pub const fn baru() -> Self {
        Self {
            jumlah_percobaan_abaikan: 0,
        }
    }

    pub const fn jumlah_percobaan(&self) -> u32 {
        self.jumlah_percobaan_abaikan
    }
}

impl PengirimTelemetri for TransportOfflineTanpaWifi {
    fn status(&self) -> StatusJaringan {
        StatusJaringan::OfflineTanpaWifi
    }

    fn publikasikan(&mut self, _topik: &str, _payload: &str) -> Result<(), JaringanError> {
        self.jumlah_percobaan_abaikan = self.jumlah_percobaan_abaikan.saturating_add(1);
        Err(JaringanError::ModeOfflineAktif)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn transport_offline_menjaga_isolasi_tanpa_wifi() {
        let mut net = TransportOfflineTanpaWifi::baru();
        assert_eq!(net.status(), StatusJaringan::OfflineTanpaWifi);
        assert_eq!(
            net.publikasikan("iot/kel5/telemetri", "{}"),
            Err(JaringanError::ModeOfflineAktif)
        );
        assert_eq!(net.jumlah_percobaan(), 1);
    }
}

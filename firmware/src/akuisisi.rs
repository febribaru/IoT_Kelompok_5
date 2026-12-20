//! Modul akuisisi dan pembacaan sampel rekaman Dataset D2 (`#![no_std]`).
//!
//! **Batasan Teknis Proyek (`docs/KEPUTUSAN_TEKNIS.md`):**
//! - Setup perangkat **tidak memiliki sensor gas fisik, ADC eksternal, maupun ADS1115**.
//! - Seluruh masukan inferensi berasal dari rekaman Dataset D2 yang disediakan dosen
//!   (melalui array vektor acuan statis di Chapter 7, atau partisi flash / streaming USB
//!   serial di Chapter 8).
//! - Modul ini tidak memalsukan pembacaan ADC atau waktu akuisisi sensor fisik.

use crate::preprocessing::MAX_FEATURES;

/// Asal sumber sampel masukan yang diproses oleh ESP32-S3.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SumberAkuisisi {
    /// Vektor acuan statis (>= 100 sampel uji) untuk verifikasi paritas Python vs ESP32-S3.
    VektorAcuanStatis,
    /// Pembacaan blok dari partisi flash `replay_d2` (disiapkan untuk Chapter 8).
    PartisiFlashReplay,
    /// Penerimaan baris sampel melalui USB-Serial/UART dari PC (disiapkan untuk Chapter 8).
    AliranSerialUsb,
}

impl SumberAkuisisi {
    pub const fn sebagai_str(self) -> &'static str {
        match self {
            Self::VektorAcuanStatis => "vektor_acuan_statis",
            Self::PartisiFlashReplay => "partisi_flash_replay",
            Self::AliranSerialUsb => "aliran_serial_usb",
        }
    }
}

/// Satu sampel fitur rekaman Dataset D2 beserta metadata aslinya (tanpa mengarang timestamp).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct SampelInput<'a> {
    /// Nomor identitas unik sampel pada set vektor acuan atau dataset.
    pub sample_id: u32,
    /// Nomor batch Dataset D2 (1..=10) bila tersedia pada metadata sampel.
    pub batch_id: Option<u8>,
    /// Label kelas aktual (`ground truth`) bila tersedia untuk evaluasi vektor acuan.
    pub label_aktual: Option<u8>,
    /// Asal sumber data sampel.
    pub sumber: SumberAkuisisi,
    /// Slice nilai fitur mentah (`&[f32]`).
    pub fitur: &'a [f32],
}

/// Galat pada proses pembacaan atau penguraian sampel masukan.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AkuisisiError {
    /// Tidak ada lagi sampel tersisa pada sumber data.
    AkhirData,
    /// Format baris CSV tidak memiliki kolom wajib (`sample_id,batch_id,true_label,f0,...`).
    FormatBarisTidakValid,
    /// Gagal mengurai bilangan bulat atau floating-point pada kolom tertentu.
    NilaiKolomTidakValid { kolom: usize },
    /// Jumlah fitur pada baris melebihi kapasitas buffer statis `MAX_FEATURES`.
    FiturMelebihiKapasitas { kapasitas: usize },
    /// Jumlah fitur tidak sesuai dengan dimensi yang diharapkan.
    JumlahFiturTidakSesuai { diharapkan: usize, diterima: usize },
}

/// Antarmuka sumber sampel `#![no_std]` yang dapat dipakai oleh Chapter 7 maupun Chapter 8.
pub trait SumberSampel {
    /// Mengambil sampel berikutnya ke dalam buffer pemanggil, atau `Err(AkuisisiError::AkhirData)`.
    fn berikutnya<'b>(
        &mut self,
        buffer_fitur: &'b mut [f32; MAX_FEATURES],
    ) -> Result<SampelInput<'b>, AkuisisiError>;

    /// Mengembalikan posisi pembacaan ke awal sumber data.
    fn atur_ulang(&mut self);
}

/// Penyedia sampel berbasis slice statis di Flash/ROM untuk pengujian vektor acuan tanpa Wi-Fi.
pub struct PenyediaVektorStatis<'a> {
    daftar: &'a [SampelStatis<'a>],
    indeks: usize,
}

/// Representasi sampel statis di memori program (`.rodata` Flash).
#[derive(Debug, Clone, Copy)]
pub struct SampelStatis<'a> {
    pub sample_id: u32,
    pub batch_id: Option<u8>,
    pub label_aktual: Option<u8>,
    pub fitur: &'a [f32],
}

impl<'a> PenyediaVektorStatis<'a> {
    pub const fn baru(daftar: &'a [SampelStatis<'a>]) -> Self {
        Self { daftar, indeks: 0 }
    }

    pub const fn jumlah_sampel(&self) -> usize {
        self.daftar.len()
    }
}

impl<'a> SumberSampel for PenyediaVektorStatis<'a> {
    fn berikutnya<'b>(
        &mut self,
        buffer_fitur: &'b mut [f32; MAX_FEATURES],
    ) -> Result<SampelInput<'b>, AkuisisiError> {
        if self.indeks >= self.daftar.len() {
            return Err(AkuisisiError::AkhirData);
        }
        let item = &self.daftar[self.indeks];
        let n = item.fitur.len();
        if n > MAX_FEATURES {
            return Err(AkuisisiError::FiturMelebihiKapasitas {
                kapasitas: MAX_FEATURES,
            });
        }
        buffer_fitur[..n].copy_from_slice(item.fitur);
        self.indeks += 1;

        Ok(SampelInput {
            sample_id: item.sample_id,
            batch_id: item.batch_id,
            label_aktual: item.label_aktual,
            sumber: SumberAkuisisi::VektorAcuanStatis,
            fitur: &buffer_fitur[..n],
        })
    }

    fn atur_ulang(&mut self) {
        self.indeks = 0;
    }
}

/// Mengurai satu baris CSV vektor acuan (`sample_id,batch_id,true_label,f0,f1,...`) tanpa `std`.
///
/// Kolom `batch_id` dan `true_label` boleh dikosongkan atau diisi `-1` jika tidak tersedia.
/// Fungsi ini memudahkan pengiriman vektor uji melalui USB-Serial maupun pembacaan partisi Flash.
pub fn parse_baris_vektor_csv<'b>(
    baris: &str,
    diharapkan_fitur: usize,
    sumber: SumberAkuisisi,
    buffer_fitur: &'b mut [f32; MAX_FEATURES],
) -> Result<SampelInput<'b>, AkuisisiError> {
    if diharapkan_fitur == 0 || diharapkan_fitur > MAX_FEATURES {
        return Err(AkuisisiError::FiturMelebihiKapasitas {
            kapasitas: MAX_FEATURES,
        });
    }

    let bersih = baris.trim();
    if bersih.is_empty() || bersih.starts_with('#') {
        return Err(AkuisisiError::FormatBarisTidakValid);
    }

    let mut bagian = bersih.split(',');

    let s_id_str = bagian
        .next()
        .ok_or(AkuisisiError::FormatBarisTidakValid)?
        .trim();
    let sample_id: u32 = s_id_str
        .parse()
        .map_err(|_| AkuisisiError::NilaiKolomTidakValid { kolom: 0 })?;

    let batch_str = bagian
        .next()
        .ok_or(AkuisisiError::FormatBarisTidakValid)?
        .trim();
    let batch_id = if batch_str.is_empty() || batch_str == "-1" {
        None
    } else {
        let b: u8 = batch_str
            .parse()
            .map_err(|_| AkuisisiError::NilaiKolomTidakValid { kolom: 1 })?;
        Some(b)
    };

    let label_str = bagian
        .next()
        .ok_or(AkuisisiError::FormatBarisTidakValid)?
        .trim();
    let label_aktual = if label_str.is_empty() || label_str == "-1" {
        None
    } else {
        let l: u8 = label_str
            .parse()
            .map_err(|_| AkuisisiError::NilaiKolomTidakValid { kolom: 2 })?;
        Some(l)
    };

    let mut hitung_fitur = 0usize;
    for (idx, token) in bagian.enumerate() {
        if hitung_fitur >= MAX_FEATURES {
            return Err(AkuisisiError::FiturMelebihiKapasitas {
                kapasitas: MAX_FEATURES,
            });
        }
        let val: f32 = token
            .trim()
            .parse()
            .map_err(|_| AkuisisiError::NilaiKolomTidakValid { kolom: idx + 3 })?;
        buffer_fitur[hitung_fitur] = val;
        hitung_fitur += 1;
    }

    if hitung_fitur != diharapkan_fitur {
        return Err(AkuisisiError::JumlahFiturTidakSesuai {
            diharapkan: diharapkan_fitur,
            diterima: hitung_fitur,
        });
    }

    Ok(SampelInput {
        sample_id,
        batch_id,
        label_aktual,
        sumber,
        fitur: &buffer_fitur[..diharapkan_fitur],
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parse_csv_tanpa_std_berhasil() {
        let mut buf = [0.0_f32; MAX_FEATURES];
        let baris = "42,7,3,1.25,-0.5,100.0,0.0";
        let sampel =
            parse_baris_vektor_csv(baris, 4, SumberAkuisisi::AliranSerialUsb, &mut buf).unwrap();
        assert_eq!(sampel.sample_id, 42);
        assert_eq!(sampel.batch_id, Some(7));
        assert_eq!(sampel.label_aktual, Some(3));
        assert_eq!(sampel.fitur.len(), 4);
        assert!((sampel.fitur[0] - 1.25).abs() < 1e-6);
        assert!((sampel.fitur[1] - (-0.5)).abs() < 1e-6);
    }

    #[test]
    fn penyedia_vektor_statis_berurutan() {
        const F1: [f32; 2] = [1.0, 2.0];
        const F2: [f32; 2] = [3.0, 4.0];
        const DAFTAR: [SampelStatis<'static>; 2] = [
            SampelStatis {
                sample_id: 1,
                batch_id: Some(1),
                label_aktual: Some(2),
                fitur: &F1,
            },
            SampelStatis {
                sample_id: 2,
                batch_id: Some(2),
                label_aktual: Some(5),
                fitur: &F2,
            },
        ];

        let mut sumber = PenyediaVektorStatis::baru(&DAFTAR);
        let mut buf = [0.0_f32; MAX_FEATURES];

        let s1 = sumber.berikutnya(&mut buf).unwrap();
        assert_eq!(s1.sample_id, 1);
        assert_eq!(s1.fitur, &[1.0, 2.0]);

        let s2 = sumber.berikutnya(&mut buf).unwrap();
        assert_eq!(s2.sample_id, 2);
        assert_eq!(s2.fitur, &[3.0, 4.0]);

        assert_eq!(sumber.berikutnya(&mut buf), Err(AkuisisiError::AkhirData));
        sumber.atur_ulang();
        assert_eq!(sumber.berikutnya(&mut buf).unwrap().sample_id, 1);
    }
}

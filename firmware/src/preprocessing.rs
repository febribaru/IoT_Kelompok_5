//! Modul validasi masukan, normalisasi fitur, dan kuantisasi `INT8` (`#![no_std]`).
//!
//! Modul ini tidak bergantung pada jaringan, Wi-Fi, maupun periferal perangkat keras.
//! Seluruh parameter preprocessing wajib berasal dari artefak pelatihan Python (PIC Putra)
//! yang dihitung hanya pada sisi latih (anti-data leakage, Chapter 6).

use libm::roundf;

/// Kapasitas maksimum jumlah fitur yang didukung oleh working buffer statis.
/// Dataset D2 standar memiliki 128 fitur; batas 256 memberi ruang aman tanpa alokasi heap.
pub const MAX_FEATURES: usize = 256;

/// Galat yang dapat terjadi saat validasi atau transformasi fitur masukan.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PreprocessingError {
    /// Jumlah fitur masukan tidak sama dengan dimensi input model.
    DimensiFiturTidakValid { diharapkan: usize, diterima: usize },
    /// Dimensi fitur bernilai nol atau melampaui `MAX_FEATURES`.
    MelebihiKapasitasFitur { diminta: usize, kapasitas: usize },
    /// Ditemukan nilai `NaN` pada indeks fitur tertentu.
    InputNaN { indeks: usize },
    /// Ditemukan nilai `Infinity` atau `-Infinity` pada indeks fitur tertentu.
    InputInfinite { indeks: usize },
    /// Panjang array parameter scaler tidak sesuai dengan jumlah fitur model.
    PanjangParameterTidakSesuai { diharapkan: usize, aktual: usize },
    /// Nilai pembagi/skala pada parameter scaler bernilai nol, negatif, atau tidak berhingga.
    ParameterSkalaTidakValid { indeks: usize },
    /// Parameter kuantisasi (`scale`) bernilai <= 0 atau tidak berhingga.
    ParameterKuantisasiTidakValid,
    /// Buffer keluaran yang disediakan pemanggil terlalu kecil.
    BufferKeluaranTerlaluKecil { dibutuhkan: usize, tersedia: usize },
}

/// Parameter kuantisasi afin asimetris/simetris untuk tensor `INT8`:
/// `nilai_riil ≈ scale * (nilai_q - zero_point)`.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct QuantParams {
    pub scale: f32,
    pub zero_point: i8,
}

impl QuantParams {
    /// Memvalidasi bahwa faktor skala bernilai positif dan berhingga.
    #[inline]
    pub fn validasi(&self) -> Result<(), PreprocessingError> {
        if !self.scale.is_finite() || self.scale <= 0.0 {
            return Err(PreprocessingError::ParameterKuantisasiTidakValid);
        }
        Ok(())
    }
}

/// Spesifikasi transformasi preprocessing yang diekspor dari pipeline Python.
#[derive(Debug, Clone, Copy)]
pub enum PreprocessingSpec<'a> {
    /// Tanpa transformasi skala (hanya pemeriksaan dimensi, `NaN`, dan `Infinite`).
    Identity,
    /// Standarisasi Z-score: `z[i] = (x[i] - mean[i]) / scale[i]`.
    StandardScaler { mean: &'a [f32], scale: &'a [f32] },
    /// Penyekalaan Min-Max selaras `sklearn.preprocessing.MinMaxScaler`:
    /// `z[i] = (x[i] - data_min[i]) * scale[i] + min_offset`.
    MinMaxScaler {
        data_min: &'a [f32],
        scale: &'a [f32],
        min_offset: f32,
    },
}

/// Memeriksa dimensi fitur dan memastikan tidak ada elemen `NaN` atau `Infinite`.
pub fn validasi_input_mentah(input: &[f32], diharapkan: usize) -> Result<(), PreprocessingError> {
    if diharapkan == 0 || diharapkan > MAX_FEATURES {
        return Err(PreprocessingError::MelebihiKapasitasFitur {
            diminta: diharapkan,
            kapasitas: MAX_FEATURES,
        });
    }
    if input.len() != diharapkan {
        return Err(PreprocessingError::DimensiFiturTidakValid {
            diharapkan,
            diterima: input.len(),
        });
    }
    for (indeks, &nilai) in input.iter().enumerate() {
        if nilai.is_nan() {
            return Err(PreprocessingError::InputNaN { indeks });
        }
        if nilai.is_infinite() {
            return Err(PreprocessingError::InputInfinite { indeks });
        }
    }
    Ok(())
}

/// Menerapkan validasi dan transformasi preprocessing ke `output[..diharapkan]`.
pub fn terapkan_preprocessing(
    input: &[f32],
    diharapkan: usize,
    spec: &PreprocessingSpec<'_>,
    output: &mut [f32],
) -> Result<(), PreprocessingError> {
    validasi_input_mentah(input, diharapkan)?;

    if output.len() < diharapkan {
        return Err(PreprocessingError::BufferKeluaranTerlaluKecil {
            dibutuhkan: diharapkan,
            tersedia: output.len(),
        });
    }

    match *spec {
        PreprocessingSpec::Identity => {
            output[..diharapkan].copy_from_slice(input);
        }
        PreprocessingSpec::StandardScaler { mean, scale } => {
            if mean.len() != diharapkan {
                return Err(PreprocessingError::PanjangParameterTidakSesuai {
                    diharapkan,
                    aktual: mean.len(),
                });
            }
            if scale.len() != diharapkan {
                return Err(PreprocessingError::PanjangParameterTidakSesuai {
                    diharapkan,
                    aktual: scale.len(),
                });
            }
            for i in 0..diharapkan {
                let m = mean[i];
                let s = scale[i];
                if !m.is_finite() || !s.is_finite() || s <= 0.0 {
                    return Err(PreprocessingError::ParameterSkalaTidakValid { indeks: i });
                }
                let hasil = (input[i] - m) / s;
                if !hasil.is_finite() {
                    return Err(PreprocessingError::InputInfinite { indeks: i });
                }
                output[i] = hasil;
            }
        }
        PreprocessingSpec::MinMaxScaler {
            data_min,
            scale,
            min_offset,
        } => {
            if data_min.len() != diharapkan {
                return Err(PreprocessingError::PanjangParameterTidakSesuai {
                    diharapkan,
                    aktual: data_min.len(),
                });
            }
            if scale.len() != diharapkan {
                return Err(PreprocessingError::PanjangParameterTidakSesuai {
                    diharapkan,
                    aktual: scale.len(),
                });
            }
            if !min_offset.is_finite() {
                return Err(PreprocessingError::ParameterSkalaTidakValid { indeks: 0 });
            }
            for i in 0..diharapkan {
                let dmin = data_min[i];
                let s = scale[i];
                if !dmin.is_finite() || !s.is_finite() || s < 0.0 {
                    return Err(PreprocessingError::ParameterSkalaTidakValid { indeks: i });
                }
                let hasil = (input[i] - dmin) * s + min_offset;
                if !hasil.is_finite() {
                    return Err(PreprocessingError::InputInfinite { indeks: i });
                }
                output[i] = hasil;
            }
        }
    }

    Ok(())
}

/// Mengkuantisasi satu nilai `f32` menjadi `i8` dalam rentang `[-128, 127]`.
#[inline]
pub fn kuantisasi_nilai_i8(nilai: f32, params: QuantParams) -> Result<i8, PreprocessingError> {
    params.validasi()?;
    if nilai.is_nan() {
        return Err(PreprocessingError::InputNaN { indeks: 0 });
    }
    if nilai.is_infinite() {
        return Err(PreprocessingError::InputInfinite { indeks: 0 });
    }
    let terukur = roundf(nilai / params.scale) + (params.zero_point as f32);
    let terjepit = if terukur < -128.0 {
        -128
    } else if terukur > 127.0 {
        127
    } else {
        terukur as i8
    };
    Ok(terjepit)
}

/// Mengkuantisasi slice `f32` menjadi `i8` ke dalam buffer statis tanpa alokasi heap.
pub fn kuantisasi_slice_i8(
    input: &[f32],
    params: QuantParams,
    output: &mut [i8],
) -> Result<(), PreprocessingError> {
    params.validasi()?;
    if output.len() < input.len() {
        return Err(PreprocessingError::BufferKeluaranTerlaluKecil {
            dibutuhkan: input.len(),
            tersedia: output.len(),
        });
    }
    for (i, &nilai) in input.iter().enumerate() {
        if nilai.is_nan() {
            return Err(PreprocessingError::InputNaN { indeks: i });
        }
        if nilai.is_infinite() {
            return Err(PreprocessingError::InputInfinite { indeks: i });
        }
        let terukur = roundf(nilai / params.scale) + (params.zero_point as f32);
        output[i] = if terukur < -128.0 {
            -128
        } else if terukur > 127.0 {
            127
        } else {
            terukur as i8
        };
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tolak_nan_dan_infinite() {
        let input_nan = [1.0_f32, f32::NAN, 3.0];
        assert_eq!(
            validasi_input_mentah(&input_nan, 3),
            Err(PreprocessingError::InputNaN { indeks: 1 })
        );

        let input_inf = [1.0_f32, 2.0, f32::NEG_INFINITY];
        assert_eq!(
            validasi_input_mentah(&input_inf, 3),
            Err(PreprocessingError::InputInfinite { indeks: 2 })
        );
    }

    #[test]
    fn tolak_dimensi_salah() {
        let input = [1.0_f32, 2.0, 3.0];
        assert_eq!(
            validasi_input_mentah(&input, 128),
            Err(PreprocessingError::DimensiFiturTidakValid {
                diharapkan: 128,
                diterima: 3,
            })
        );
    }

    #[test]
    fn standard_scaler_dan_kuantisasi_akurat() {
        let input = [10.0_f32, 20.0, 30.0, 40.0];
        let mean = [10.0_f32, 15.0, 30.0, 50.0];
        let scale = [2.0_f32, 5.0, 10.0, 10.0];
        let spec = PreprocessingSpec::StandardScaler {
            mean: &mean,
            scale: &scale,
        };

        let mut norm = [0.0_f32; 4];
        terapkan_preprocessing(&input, 4, &spec, &mut norm).unwrap();
        assert!((norm[0] - 0.0).abs() < 1e-6);
        assert!((norm[1] - 1.0).abs() < 1e-6);
        assert!((norm[2] - 0.0).abs() < 1e-6);
        assert!((norm[3] - (-1.0)).abs() < 1e-6);

        let mut q = [0_i8; 4];
        let qp = QuantParams {
            scale: 0.05,
            zero_point: 0,
        };
        kuantisasi_slice_i8(&norm, qp, &mut q).unwrap();
        assert_eq!(q, [0, 20, 0, -20]);
    }

    #[test]
    fn tolak_standard_scaler_skala_nol() {
        let input = [1.0_f32, 2.0];
        let mean = [0.0_f32, 0.0];
        let scale = [1.0_f32, 0.0];
        let spec = PreprocessingSpec::StandardScaler {
            mean: &mean,
            scale: &scale,
        };
        let mut out = [0.0_f32; 2];
        assert_eq!(
            terapkan_preprocessing(&input, 2, &spec, &mut out),
            Err(PreprocessingError::ParameterSkalaTidakValid { indeks: 1 })
        );
    }
}

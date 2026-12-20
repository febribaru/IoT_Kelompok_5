//! Mesin inferensi TinyML `#![no_std]` untuk ESP32-S3-WROOM-1-N16R8.
//!
//! **Aturan Arsitektur Chapter 7:**
//! - Modul ini **sama sekali tidak bergantung** pada `jaringan`, `telemetri`, `ota`, Wi-Fi, MQTT,
//!   maupun register perangkat keras `esp-hal`.
//! - Seluruh perhitungan memakai `WorkingBuffer` berukuran tetap di stack/SRAM tanpa alokasi heap.
//! - Mendukung arsitektur model TinyML tabular yang umum dilatih di Python untuk Dataset D2:
//!   1. `MlpInt8` — Jaringan saraf / klasifikasi linier terkuantisasi `INT8` (MAC akumulator `i32`).
//!   2. `LinearF32` — Klasifikasi linier / regresi logistik / SVM linier `f32`.
//!   3. `TreeEnsemble` — Decision Tree / Random Forest berbasis array simpul statis tanpa rekursi.

use libm::{expf, roundf};

use crate::preprocessing::{
    MAX_FEATURES, PreprocessingError, PreprocessingSpec, QuantParams, kuantisasi_slice_i8,
    terapkan_preprocessing,
};

/// Batas maksimum neuron pada satu hidden layer di working buffer statis.
pub const MAX_HIDDEN_NEURONS: usize = 128;

/// Batas maksimum jumlah kelas output (Dataset D2 standar memiliki 6 kelas gas).
pub const MAX_CLASSES: usize = 16;

/// Fungsi aktivasi antar-layer pada model `MlpInt8`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum JenisAktivasi {
    Linear,
    Relu,
}

/// Metadata sumber artefak model yang diekspor otomatis oleh `tools/ekspor_bobot.py`.
#[derive(Debug, Clone, Copy)]
pub struct MetadataModel<'a> {
    pub nama_model: &'a str,
    pub versi_model: &'a str,
    pub arsitektur: &'a str,
    pub sumber_artefak: &'a str,
    pub sha256_artefak: &'a str,
    pub jumlah_fitur: usize,
    pub jumlah_kelas: usize,
    pub label_kelas: &'a [u8],
    pub nama_kelas: &'a [&'a str],
    pub siap_inferensi: bool,
}

/// Definisi satu layer dense terkuantisasi `INT8`.
///
/// Perhitungan akumulator menggunakan bilangan bulat 32-bit:
/// `acc[o] = biases[o] + sum_i( (i32(x_q[i]) - i32(in_zp)) * i32(w_q[o * in_dim + i]) )`
///
/// - Untuk hidden layer: `y_q[o] = clamp(round(acc[o] * effective_scale[o]) + out_zp, -128, 127)`
///   dengan ReLU diterapkan terhadap `out_zp` apabila `aktivasi == JenisAktivasi::Relu`.
/// - Untuk layer output terakhir: `logit[o] = acc[o] * effective_scale[o]` (dalam domain `f32` skor kelas).
#[derive(Debug, Clone, Copy)]
pub struct LayerDenseInt8<'a> {
    pub in_dim: usize,
    pub out_dim: usize,
    pub weights: &'a [i8],
    pub biases: &'a [i32],
    pub input_quant: QuantParams,
    pub output_quant: QuantParams,
    /// Panjang `1` (per-tensor) atau `out_dim` (per-channel symmetric weight quantization).
    pub effective_scales: &'a [f32],
    pub aktivasi: JenisAktivasi,
}

/// Simpul pohon keputusan datar tanpa pointer/rekursi.
/// Apabila `feature_index < 0`, simpul adalah daun (`leaf`) yang memilih `leaf_class` dengan bobot `leaf_weight`.
#[derive(Debug, Clone, Copy)]
pub struct TreeNode {
    pub feature_index: i16,
    pub threshold: f32,
    pub left_child: u16,
    pub right_child: u16,
    pub leaf_class: u8,
    pub leaf_weight: f32,
}

/// Bobot dan topologi model yang dihasilkan otomatis ke `firmware/src/model.rs`.
#[derive(Debug, Clone, Copy)]
pub enum PayloadModel<'a> {
    /// Status awal sebelum artefak model terlatih dari PIC Putra diekspor.
    /// Menolak inferensi produksi secara eksplisit (tidak mengarang prediksi palsu).
    BelumTersedia,
    /// Klasifikasi linier presisi penuh `f32`: `skor[c] = bias[c] + dot(w[c], x)`.
    LinearF32 {
        weights: &'a [f32],
        biases: &'a [f32],
        gunakan_softmax: bool,
    },
    /// Jaringan saraf / model dense terkuantisasi `INT8` (1 atau beberapa layer).
    MlpInt8 {
        layers: &'a [LayerDenseInt8<'a>],
        gunakan_softmax: bool,
    },
    /// Hutan pohon keputusan (`Decision Tree` / `Random Forest`) bebas rekursi.
    TreeEnsemble {
        nodes: &'a [TreeNode],
        tree_roots: &'a [u16],
        normalisasi_suara: bool,
    },
}

/// Paket artefak model lengkap (metadata + preprocessing + bobot).
#[derive(Debug, Clone, Copy)]
pub struct ArtefakModel<'a> {
    pub metadata: MetadataModel<'a>,
    pub preprocessing: PreprocessingSpec<'a>,
    pub payload: PayloadModel<'a>,
}

/// Working buffer statis bebas heap untuk satu siklus inferensi.
///
/// Ukuran memori dapat diverifikasi saat kompilasi melalui `core::mem::size_of::<WorkingBuffer>()`.
pub struct WorkingBuffer {
    pub fitur_ternormalisasi: [f32; MAX_FEATURES],
    pub tensor_q_a: [i8; MAX_FEATURES],
    pub tensor_q_b: [i8; MAX_HIDDEN_NEURONS],
}

impl WorkingBuffer {
    /// Membuat working buffer baru berisi nol di stack atau segmen statis SRAM.
    pub const fn baru() -> Self {
        Self {
            fitur_ternormalisasi: [0.0; MAX_FEATURES],
            tensor_q_a: [0; MAX_FEATURES],
            tensor_q_b: [0; MAX_HIDDEN_NEURONS],
        }
    }

    /// Mengembalikan ukuran working buffer dalam byte.
    pub const fn ukuran_byte() -> usize {
        core::mem::size_of::<Self>()
    }
}

impl Default for WorkingBuffer {
    fn default() -> Self {
        Self::baru()
    }
}

/// Hasil lengkap satu kali eksekusi inferensi.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct HasilInferensi {
    /// Indeks kelas terpilih `0..jumlah_kelas` (tie-break ke indeks terkecil, identik `numpy.argmax`).
    pub indeks_kelas: usize,
    /// ID label kelas sesuai metadata model (mis. label gas `1..=6` pada Dataset D2).
    pub id_label: u8,
    /// Jumlah kelas aktif pada model.
    pub jumlah_kelas: usize,
    /// Skor mentah / logit setiap kelas pada elemen `0..jumlah_kelas`.
    pub skor_mentah: [f32; MAX_CLASSES],
    /// Probabilitas atau skor ternormalisasi setiap kelas pada elemen `0..jumlah_kelas`.
    pub probabilitas: [f32; MAX_CLASSES],
    /// Nilai probabilitas/skor tertinggi pada kelas terpilih.
    pub skor_maksimum: f32,
}

/// Galat terstruktur pada proses inferensi.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum InferensiError {
    /// Artefak model dari PIC Putra belum diekspor ke `firmware/src/model.rs`.
    ModelBelumTersedia,
    /// Galat saat validasi input atau preprocessing.
    Preprocessing(PreprocessingError),
    /// Konfigurasi jumlah kelas pada metadata tidak valid (`0` atau `> MAX_CLASSES`).
    JumlahKelasTidakValid { jumlah_kelas: usize },
    /// Dimensi bobot atau layer tidak konsisten dengan metadata model.
    StrukturModelTidakValid,
    /// Indeks simpul atau batas kedalaman pohon pada `TreeEnsemble` tidak valid.
    PohonTidakValid,
    /// Hasil perhitungan menghasilkan nilai non-finite (`NaN`/`Inf`).
    KeluaranTidakBerhingga,
}

impl From<PreprocessingError> for InferensiError {
    fn from(err: PreprocessingError) -> Self {
        Self::Preprocessing(err)
    }
}

/// Menghitung softmax yang stabil secara numerik (`exp(x_i - max_x) / sum`) tanpa `std`.
pub fn softmax_stabil(logits: &[f32], probs: &mut [f32]) -> Result<(), InferensiError> {
    let n = logits.len();
    if n == 0 || probs.len() < n {
        return Err(InferensiError::StrukturModelTidakValid);
    }

    let mut maks = logits[0];
    for &v in &logits[..n] {
        if !v.is_finite() {
            return Err(InferensiError::KeluaranTidakBerhingga);
        }
        if v > maks {
            maks = v;
        }
    }

    let mut jumlah = 0.0_f32;
    for i in 0..n {
        let e = expf(logits[i] - maks);
        if !e.is_finite() {
            return Err(InferensiError::KeluaranTidakBerhingga);
        }
        probs[i] = e;
        jumlah += e;
    }

    if !jumlah.is_finite() || jumlah <= 0.0 {
        return Err(InferensiError::KeluaranTidakBerhingga);
    }

    for p in &mut probs[..n] {
        *p /= jumlah;
    }
    Ok(())
}

/// Menjalankan pipeline penuh: validasi -> preprocessing -> forward pass -> skor & prediksi kelas.
pub fn jalankan_inferensi(
    artefak: &ArtefakModel<'_>,
    fitur_mentah: &[f32],
    buffer: &mut WorkingBuffer,
) -> Result<HasilInferensi, InferensiError> {
    if !artefak.metadata.siap_inferensi || matches!(artefak.payload, PayloadModel::BelumTersedia) {
        return Err(InferensiError::ModelBelumTersedia);
    }

    let n_fitur = artefak.metadata.jumlah_fitur;
    let n_kelas = artefak.metadata.jumlah_kelas;
    if n_kelas == 0 || n_kelas > MAX_CLASSES {
        return Err(InferensiError::JumlahKelasTidakValid {
            jumlah_kelas: n_kelas,
        });
    }
    if artefak.metadata.label_kelas.len() != n_kelas {
        return Err(InferensiError::StrukturModelTidakValid);
    }

    // 1. Validasi dimensi, NaN/Inf, dan terapkan preprocessing ke working buffer.
    terapkan_preprocessing(
        fitur_mentah,
        n_fitur,
        &artefak.preprocessing,
        &mut buffer.fitur_ternormalisasi[..n_fitur],
    )?;

    let mut skor_mentah = [0.0_f32; MAX_CLASSES];
    let mut probabilitas = [0.0_f32; MAX_CLASSES];

    // 2. Eksekusi forward pass sesuai jenis arsitektur model.
    match artefak.payload {
        PayloadModel::BelumTersedia => return Err(InferensiError::ModelBelumTersedia),

        PayloadModel::LinearF32 {
            weights,
            biases,
            gunakan_softmax,
        } => {
            if weights.len() != n_kelas * n_fitur || biases.len() != n_kelas {
                return Err(InferensiError::StrukturModelTidakValid);
            }
            let x = &buffer.fitur_ternormalisasi[..n_fitur];
            for c in 0..n_kelas {
                let mut acc = biases[c];
                let baris = &weights[c * n_fitur..(c + 1) * n_fitur];
                for i in 0..n_fitur {
                    acc += baris[i] * x[i];
                }
                if !acc.is_finite() {
                    return Err(InferensiError::KeluaranTidakBerhingga);
                }
                skor_mentah[c] = acc;
            }
            if gunakan_softmax {
                softmax_stabil(&skor_mentah[..n_kelas], &mut probabilitas[..n_kelas])?;
            } else {
                probabilitas[..n_kelas].copy_from_slice(&skor_mentah[..n_kelas]);
            }
        }

        PayloadModel::MlpInt8 {
            layers,
            gunakan_softmax,
        } => {
            if layers.is_empty() {
                return Err(InferensiError::StrukturModelTidakValid);
            }
            if layers[0].in_dim != n_fitur || layers[layers.len() - 1].out_dim != n_kelas {
                return Err(InferensiError::StrukturModelTidakValid);
            }

            // Kuantisasi fitur ternormalisasi ke tensor_q_a menggunakan parameter input layer pertama.
            kuantisasi_slice_i8(
                &buffer.fitur_ternormalisasi[..n_fitur],
                layers[0].input_quant,
                &mut buffer.tensor_q_a[..n_fitur],
            )?;

            let mut baca_dari_a = true;

            for (idx_layer, layer) in layers.iter().enumerate() {
                let is_last = idx_layer + 1 == layers.len();
                if layer.in_dim == 0 || layer.out_dim == 0 {
                    return Err(InferensiError::StrukturModelTidakValid);
                }
                if layer.weights.len() != layer.out_dim * layer.in_dim
                    || layer.biases.len() != layer.out_dim
                {
                    return Err(InferensiError::StrukturModelTidakValid);
                }
                if layer.effective_scales.len() != 1
                    && layer.effective_scales.len() != layer.out_dim
                {
                    return Err(InferensiError::StrukturModelTidakValid);
                }
                if !is_last && (layer.out_dim > MAX_HIDDEN_NEURONS || layer.out_dim > MAX_FEATURES)
                {
                    return Err(InferensiError::StrukturModelTidakValid);
                }

                let in_zp = layer.input_quant.zero_point as i32;
                let out_zp = layer.output_quant.zero_point as i32;

                for o in 0..layer.out_dim {
                    let mut acc: i32 = layer.biases[o];
                    let baris = &layer.weights[o * layer.in_dim..(o + 1) * layer.in_dim];

                    if baca_dari_a {
                        let x_in = &buffer.tensor_q_a[..layer.in_dim];
                        for i in 0..layer.in_dim {
                            let x_diff = (x_in[i] as i32) - in_zp;
                            acc = acc.saturating_add(x_diff.saturating_mul(baris[i] as i32));
                        }
                    } else {
                        let x_in = &buffer.tensor_q_b[..layer.in_dim];
                        for i in 0..layer.in_dim {
                            let x_diff = (x_in[i] as i32) - in_zp;
                            acc = acc.saturating_add(x_diff.saturating_mul(baris[i] as i32));
                        }
                    }

                    let eff_scale = if layer.effective_scales.len() == 1 {
                        layer.effective_scales[0]
                    } else {
                        layer.effective_scales[o]
                    };
                    if !eff_scale.is_finite() || eff_scale <= 0.0 {
                        return Err(InferensiError::StrukturModelTidakValid);
                    }

                    if is_last {
                        let mut logit = (acc as f32) * eff_scale;
                        if layer.aktivasi == JenisAktivasi::Relu && logit < 0.0 {
                            logit = 0.0;
                        }
                        if !logit.is_finite() {
                            return Err(InferensiError::KeluaranTidakBerhingga);
                        }
                        skor_mentah[o] = logit;
                    } else {
                        let mut q_val = roundf((acc as f32) * eff_scale) as i32 + out_zp;
                        if layer.aktivasi == JenisAktivasi::Relu && q_val < out_zp {
                            q_val = out_zp;
                        }
                        let q_clamped = q_val.clamp(-128, 127) as i8;
                        if baca_dari_a {
                            buffer.tensor_q_b[o] = q_clamped;
                        } else {
                            buffer.tensor_q_a[o] = q_clamped;
                        }
                    }
                }

                baca_dari_a = !baca_dari_a;
            }

            if gunakan_softmax {
                softmax_stabil(&skor_mentah[..n_kelas], &mut probabilitas[..n_kelas])?;
            } else {
                probabilitas[..n_kelas].copy_from_slice(&skor_mentah[..n_kelas]);
            }
        }

        PayloadModel::TreeEnsemble {
            nodes,
            tree_roots,
            normalisasi_suara,
        } => {
            if nodes.is_empty() || tree_roots.is_empty() {
                return Err(InferensiError::StrukturModelTidakValid);
            }
            let x = &buffer.fitur_ternormalisasi[..n_fitur];
            let batas_langkah = nodes.len();

            for &root_idx in tree_roots {
                let mut idx = root_idx as usize;
                let mut langkah = 0usize;

                loop {
                    if idx >= nodes.len() || langkah > batas_langkah {
                        return Err(InferensiError::PohonTidakValid);
                    }
                    let simpul = &nodes[idx];
                    if simpul.feature_index < 0 {
                        let k = simpul.leaf_class as usize;
                        if k >= n_kelas || !simpul.leaf_weight.is_finite() {
                            return Err(InferensiError::PohonTidakValid);
                        }
                        skor_mentah[k] += simpul.leaf_weight;
                        break;
                    }
                    let f_idx = simpul.feature_index as usize;
                    if f_idx >= n_fitur {
                        return Err(InferensiError::PohonTidakValid);
                    }
                    idx = if x[f_idx] <= simpul.threshold {
                        simpul.left_child as usize
                    } else {
                        simpul.right_child as usize
                    };
                    langkah += 1;
                }
            }

            if normalisasi_suara {
                let mut total = 0.0_f32;
                for &s in &skor_mentah[..n_kelas] {
                    total += s;
                }
                if total > 0.0 && total.is_finite() {
                    for c in 0..n_kelas {
                        probabilitas[c] = skor_mentah[c] / total;
                    }
                } else {
                    probabilitas[..n_kelas].copy_from_slice(&skor_mentah[..n_kelas]);
                }
            } else {
                probabilitas[..n_kelas].copy_from_slice(&skor_mentah[..n_kelas]);
            }
        }
    }

    // 3. Argmax deterministik (tie-break ke indeks kelas paling kecil, konsisten dengan numpy.argmax).
    let mut indeks_terbaik = 0usize;
    let mut nilai_terbaik = probabilitas[0];
    for (c, &p) in probabilitas[..n_kelas].iter().enumerate().skip(1) {
        if p > nilai_terbaik {
            nilai_terbaik = p;
            indeks_terbaik = c;
        }
    }

    Ok(HasilInferensi {
        indeks_kelas: indeks_terbaik,
        id_label: artefak.metadata.label_kelas[indeks_terbaik],
        jumlah_kelas: n_kelas,
        skor_mentah,
        probabilitas,
        skor_maksimum: nilai_terbaik,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::ACTIVE_MODEL;

    /// FIXTURE KHUSUS UNIT TEST — BUKAN MODEL TERLATIH PRODUKSI.
    const LABEL_FIXTURE_3: [u8; 3] = [1, 2, 3];
    const NAMA_FIXTURE_3: [&str; 3] = ["Etanol_Fixture", "Etilen_Fixture", "Amonia_Fixture"];

    #[test]
    fn model_aktif_siap_inferensi_sesuai_dimensi_model() {
        let mut buf = WorkingBuffer::baru();
        let dummy_in = [0.0_f32; 128];
        if ACTIVE_MODEL.metadata.siap_inferensi {
            let n_fitur = ACTIVE_MODEL.metadata.jumlah_fitur;
            let n_kelas = ACTIVE_MODEL.metadata.jumlah_kelas;
            let res = jalankan_inferensi(&ACTIVE_MODEL, &dummy_in[..n_fitur], &mut buf).unwrap();
            assert_eq!(res.jumlah_kelas, n_kelas);
            assert!(res.indeks_kelas < n_kelas);
            let sum_p: f32 = res.probabilitas[..n_kelas].iter().sum();
            assert!((sum_p - 1.0).abs() < 1e-4);
        } else {
            let res = jalankan_inferensi(&ACTIVE_MODEL, &dummy_in, &mut buf);
            assert_eq!(res, Err(InferensiError::ModelBelumTersedia));
        }
    }

    #[test]
    fn ukuran_working_buffer_terukur_dan_ringkas() {
        // 256*4 + 256 + 128 = 1408 byte (< 2 KB SRAM).
        assert_eq!(WorkingBuffer::ukuran_byte(), 1408);
    }

    #[test]
    fn fixture_uji_unit_mlp_int8_dua_layer() {
        // FIXTURE UJI UNIT (BUKAN MODEL PRODUKSI): 4 fitur -> 3 hidden (ReLU) -> 3 kelas.
        const W1: [i8; 12] = [
            10, 0, -10, 0, // h0 aktif saat x0 > x2
            0, 10, 0, -10, // h1 aktif saat x1 > x3
            5, 5, 5, 5, // h2 aktif saat rata-rata positif
        ];
        const B1: [i32; 3] = [0, 0, 0];
        const EFF1: [f32; 1] = [0.1];

        const W2: [i8; 9] = [
            20, -5, 0, // kelas 0 memilih h0
            -5, 20, 0, // kelas 1 memilih h1
            -10, -10, 15, // kelas 2 memilih h2 tanpa h0/h1 dominan
        ];
        const B2: [i32; 3] = [0, 0, 0];
        const EFF2: [f32; 1] = [0.05];

        const LAYERS_FIXTURE: [LayerDenseInt8<'static>; 2] = [
            LayerDenseInt8 {
                in_dim: 4,
                out_dim: 3,
                weights: &W1,
                biases: &B1,
                input_quant: QuantParams {
                    scale: 0.1,
                    zero_point: 0,
                },
                output_quant: QuantParams {
                    scale: 0.1,
                    zero_point: 0,
                },
                effective_scales: &EFF1,
                aktivasi: JenisAktivasi::Relu,
            },
            LayerDenseInt8 {
                in_dim: 3,
                out_dim: 3,
                weights: &W2,
                biases: &B2,
                input_quant: QuantParams {
                    scale: 0.1,
                    zero_point: 0,
                },
                output_quant: QuantParams {
                    scale: 1.0,
                    zero_point: 0,
                },
                effective_scales: &EFF2,
                aktivasi: JenisAktivasi::Linear,
            },
        ];

        let fixture_mlp = ArtefakModel {
            metadata: MetadataModel {
                nama_model: "FIXTURE_UJI_UNIT_BUKAN_MODEL_TERLATIH",
                versi_model: "0.0.0-test-fixture",
                arsitektur: "mlp_int8",
                sumber_artefak: "unit_test_only",
                sha256_artefak: "0000000000000000000000000000000000000000000000000000000000000000",
                jumlah_fitur: 4,
                jumlah_kelas: 3,
                label_kelas: &LABEL_FIXTURE_3,
                nama_kelas: &NAMA_FIXTURE_3,
                siap_inferensi: true,
            },
            preprocessing: PreprocessingSpec::Identity,
            payload: PayloadModel::MlpInt8 {
                layers: &LAYERS_FIXTURE,
                gunakan_softmax: true,
            },
        };

        let mut buf = WorkingBuffer::baru();
        let hasil_k0 = jalankan_inferensi(&fixture_mlp, &[2.0, 0.0, -1.0, 0.0], &mut buf).unwrap();
        assert_eq!(hasil_k0.indeks_kelas, 0);
        assert_eq!(hasil_k0.id_label, 1);
        let jumlah_prob: f32 = hasil_k0.probabilitas[..3].iter().sum();
        assert!((jumlah_prob - 1.0).abs() < 1e-5);

        let hasil_k1 = jalankan_inferensi(&fixture_mlp, &[0.0, 2.5, 0.0, -1.0], &mut buf).unwrap();
        assert_eq!(hasil_k1.indeks_kelas, 1);
        assert_eq!(hasil_k1.id_label, 2);
    }

    #[test]
    fn fixture_uji_unit_tree_ensemble() {
        const NODES_FIXTURE: [TreeNode; 3] = [
            TreeNode {
                feature_index: 0,
                threshold: 0.5,
                left_child: 1,
                right_child: 2,
                leaf_class: 0,
                leaf_weight: 0.0,
            },
            TreeNode {
                feature_index: -1,
                threshold: 0.0,
                left_child: 0,
                right_child: 0,
                leaf_class: 0,
                leaf_weight: 1.0,
            },
            TreeNode {
                feature_index: -1,
                threshold: 0.0,
                left_child: 0,
                right_child: 0,
                leaf_class: 2,
                leaf_weight: 1.0,
            },
        ];
        const ROOTS: [u16; 1] = [0];

        let fixture_tree = ArtefakModel {
            metadata: MetadataModel {
                nama_model: "FIXTURE_UJI_UNIT_TREE_BUKAN_MODEL_TERLATIH",
                versi_model: "0.0.0-test-fixture",
                arsitektur: "tree_ensemble",
                sumber_artefak: "unit_test_only",
                sha256_artefak: "0000000000000000000000000000000000000000000000000000000000000000",
                jumlah_fitur: 2,
                jumlah_kelas: 3,
                label_kelas: &LABEL_FIXTURE_3,
                nama_kelas: &NAMA_FIXTURE_3,
                siap_inferensi: true,
            },
            preprocessing: PreprocessingSpec::Identity,
            payload: PayloadModel::TreeEnsemble {
                nodes: &NODES_FIXTURE,
                tree_roots: &ROOTS,
                normalisasi_suara: true,
            },
        };

        let mut buf = WorkingBuffer::baru();
        let h1 = jalankan_inferensi(&fixture_tree, &[0.1, 9.0], &mut buf).unwrap();
        assert_eq!(h1.indeks_kelas, 0);
        assert_eq!(h1.id_label, 1);

        let h2 = jalankan_inferensi(&fixture_tree, &[0.9, -2.0], &mut buf).unwrap();
        assert_eq!(h2.indeks_kelas, 2);
        assert_eq!(h2.id_label, 3);
    }

    #[test]
    fn softmax_stabil_terhadap_logit_ekstrem() {
        let logits = [500.0_f32, 499.0, -500.0];
        let mut probs = [0.0_f32; 3];
        softmax_stabil(&logits, &mut probs).unwrap();
        assert!(probs[0] > probs[1]);
        assert!(probs[2] < 1e-6);
        assert!(((probs[0] + probs[1] + probs[2]) - 1.0).abs() < 1e-5);
    }
}

//! Mesin eksekusi Mode Replay Dataset D2 pada ESP32-S3 (`#![no_std]`).
//!
//! **Prinsip Integrasi Chapter 7 -> Chapter 8:**
//! - Menggunakan langsung [`crate::inferensi::jalankan_inferensi`], [`crate::inferensi::WorkingBuffer`],
//!   dan [`crate::preprocessing`] dari Chapter 7 **tanpa menduplikasi** logika preprocessing
//!   maupun algoritma model.
//! - Bebas ketergantungan pada Wi-Fi, MQTT, maupun `esp-hal` sehingga dapat diuji penuh secara
//!   end-to-end di komputer host (`cargo test`) dan dijalankan secara identik pada silikon ESP32-S3.
//! - Menangani 10 skenario ketahanan sistem: data valid, jumlah fitur salah, `NaN`, `Infinite`,
//!   paket terpotong (timeout), paket rusak (CRC), sampel duplikat, urutan `seq_id` melompat,
//!   komputer berhenti mengirim, serta pelacakan `boot_nonce` untuk deteksi restart perangkat.

use crate::inferensi::{ArtefakModel, InferensiError, WorkingBuffer, jalankan_inferensi};
use crate::preprocessing::{MAX_FEATURES, PreprocessingError};
use crate::serial_input::{
    DekoderFrameSerial, InfoResultAck, KejadianDekoder, KodeNack, MAX_FRAME_LEN, PKT_END_RUN,
    PKT_HELLO, PKT_SAMPLE, SAMPLE_HEADER_LEN, STATUS_FLAG_OK, STATUS_FLAG_OUT_OF_ORDER,
    SaluranSerial, SerialIoError, enkode_end_ack, enkode_hello_ack, enkode_nack, enkode_result_ack,
    urai_payload_sampel,
};

/// Batas waktu tunggu antar-byte untuk mendeteksi bingkai parsial yang terputus (`500 ms`).
pub const BATAS_TIMEOUT_FRAME_MS: u64 = 500;

/// Statistik internal sesi replay yang dicatat langsung pada ESP32-S3.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct StatistikSesiReplay {
    pub diterima: u32,
    pub berhasil: u32,
    pub ditolak_nack: u32,
    pub duplikat: u32,
    pub urutan_salah: u32,
    pub timeout_parsial: u32,
}

/// Mesin keadaan protokol & inferensi replay pada perangkat ESP32-S3.
pub struct MesinReplay {
    boot_nonce: u32,
    sesi_aktif: bool,
    seq_diharapkan: u32,
    sampel_terakhir: Option<(u32, u32)>,
    waktu_byte_terakhir_ms: u64,
    statistik: StatistikSesiReplay,
    dekoder: DekoderFrameSerial,
    fitur_masuk: [f32; MAX_FEATURES],
    tx_buf: [u8; MAX_FRAME_LEN],
}

impl MesinReplay {
    /// Membuat instans [`MesinReplay`] baru dengan `boot_nonce` unik untuk sesi boot ini.
    pub const fn baru(boot_nonce: u32) -> Self {
        Self {
            boot_nonce,
            sesi_aktif: false,
            seq_diharapkan: 0,
            sampel_terakhir: None,
            waktu_byte_terakhir_ms: 0,
            statistik: StatistikSesiReplay {
                diterima: 0,
                berhasil: 0,
                ditolak_nack: 0,
                duplikat: 0,
                urutan_salah: 0,
                timeout_parsial: 0,
            },
            dekoder: DekoderFrameSerial::baru(),
            fitur_masuk: [0.0; MAX_FEATURES],
            tx_buf: [0; MAX_FRAME_LEN],
        }
    }

    pub const fn statistik(&self) -> StatistikSesiReplay {
        self.statistik
    }

    pub const fn boot_nonce(&self) -> u32 {
        self.boot_nonce
    }

    /// Memproses aliran byte serial yang tersedia secara non-blocking, mengukur waktu inferensi
    /// melalui closure `sekarang_us()`, dan memeriksa timeout bingkai parsial melalui `sekarang_ms`.
    pub fn langkah_nonblok<S, F>(
        &mut self,
        serial: &mut S,
        artefak: &ArtefakModel<'_>,
        working_buffer: &mut WorkingBuffer,
        sekarang_ms: u64,
        mut sekarang_us: F,
    ) -> Result<usize, SerialIoError>
    where
        S: SaluranSerial,
        F: FnMut() -> u64,
    {
        let mut frame_diproses = 0usize;

        while let Some(byte) = serial.baca_byte_nonblok()? {
            self.waktu_byte_terakhir_ms = sekarang_ms;

            match self.dekoder.masukkan_byte(byte) {
                KejadianDekoder::MenungguByteBerikutnya => {}
                KejadianDekoder::FrameDitolak { kode, detail } => {
                    self.statistik.diterima = self.statistik.diterima.saturating_add(1);
                    self.statistik.ditolak_nack = self.statistik.ditolak_nack.saturating_add(1);
                    self.kirim_nack(serial, 0, 0, kode, detail)?;
                    frame_diproses += 1;
                }
                KejadianDekoder::FrameSiap { pkt_type, .. } => {
                    self.tangani_paket_siap(
                        serial,
                        artefak,
                        working_buffer,
                        pkt_type,
                        &mut sekarang_us,
                    )?;
                    frame_diproses += 1;
                }
            }
        }

        // Deteksi apabila komputer berhenti mengirim data di tengah paket yang belum utuh.
        if self.dekoder.sedang_parsial()
            && sekarang_ms.saturating_sub(self.waktu_byte_terakhir_ms) >= BATAS_TIMEOUT_FRAME_MS
        {
            if let Some(kode) = self.dekoder.tangani_timeout_parsial() {
                self.statistik.timeout_parsial = self.statistik.timeout_parsial.saturating_add(1);
                self.statistik.ditolak_nack = self.statistik.ditolak_nack.saturating_add(1);
                self.kirim_nack(serial, 0, 0, kode, 0)?;
                frame_diproses += 1;
            }
        }

        Ok(frame_diproses)
    }

    fn tangani_paket_siap<S, F>(
        &mut self,
        serial: &mut S,
        artefak: &ArtefakModel<'_>,
        working_buffer: &mut WorkingBuffer,
        pkt_type: u8,
        sekarang_us: &mut F,
    ) -> Result<(), SerialIoError>
    where
        S: SaluranSerial,
        F: FnMut() -> u64,
    {
        match pkt_type {
            PKT_HELLO => {
                // Memulai sesi replay baru dan mereset penghitung urutan sampel.
                self.sesi_aktif = true;
                self.seq_diharapkan = 0;
                self.sampel_terakhir = None;
                self.statistik = StatistikSesiReplay::default();

                if let Some(n) = enkode_hello_ack(
                    self.boot_nonce,
                    artefak.metadata.siap_inferensi,
                    artefak.metadata.jumlah_fitur as u16,
                    artefak.metadata.jumlah_kelas as u8,
                    &mut self.tx_buf,
                ) {
                    serial.tulis_semua(&self.tx_buf[..n])?;
                }
            }

            PKT_END_RUN => {
                if let Some(n) = enkode_end_ack(
                    self.boot_nonce,
                    self.statistik.diterima,
                    self.statistik.berhasil,
                    self.statistik.ditolak_nack,
                    self.statistik.duplikat,
                    self.statistik.urutan_salah,
                    &mut self.tx_buf,
                ) {
                    serial.tulis_semua(&self.tx_buf[..n])?;
                }
                self.sesi_aktif = false;
            }

            PKT_SAMPLE => {
                self.statistik.diterima = self.statistik.diterima.saturating_add(1);
                let frame = self.dekoder.frame_terakhir();

                // Ekstrak seq_id & sample_id awal bila memungkinkan agar NACK tetap informatif.
                let (seq_awal, sid_awal) = if frame.payload.len() >= SAMPLE_HEADER_LEN {
                    let sq = u32::from_le_bytes([
                        frame.payload[0],
                        frame.payload[1],
                        frame.payload[2],
                        frame.payload[3],
                    ]);
                    let sd = u32::from_le_bytes([
                        frame.payload[7],
                        frame.payload[8],
                        frame.payload[9],
                        frame.payload[10],
                    ]);
                    (sq, sd)
                } else {
                    (0, 0)
                };

                let hdr = match urai_payload_sampel(frame.payload, &mut self.fitur_masuk) {
                    Ok(h) => h,
                    Err((kode, detail)) => {
                        self.statistik.ditolak_nack = self.statistik.ditolak_nack.saturating_add(1);
                        return self.kirim_nack(serial, seq_awal, sid_awal, kode, detail);
                    }
                };

                // 1. Deteksi sampel duplikat berurutan (paket dikirim dua kali).
                if self.sampel_terakhir == Some((hdr.seq_id, hdr.sample_id)) {
                    self.statistik.duplikat = self.statistik.duplikat.saturating_add(1);
                    self.statistik.ditolak_nack = self.statistik.ditolak_nack.saturating_add(1);
                    return self.kirim_nack(
                        serial,
                        hdr.seq_id,
                        hdr.sample_id,
                        KodeNack::SampelDuplikatDitolak,
                        0,
                    );
                }

                // 2. Deteksi lompatan / urutan salah (`out-of-order`).
                let mut status_flags = STATUS_FLAG_OK;
                if !self.sesi_aktif {
                    self.sesi_aktif = true;
                    self.seq_diharapkan = hdr.seq_id;
                }
                if hdr.seq_id != self.seq_diharapkan {
                    self.statistik.urutan_salah = self.statistik.urutan_salah.saturating_add(1);
                    status_flags |= STATUS_FLAG_OUT_OF_ORDER;
                }
                self.seq_diharapkan = hdr.seq_id.wrapping_add(1);

                // 3. Jalankan preprocessing + inferensi Chapter 7 pada ESP32-S3 dan ukur durasinya.
                let n_fitur = hdr.feature_count as usize;
                let t0 = sekarang_us();
                let hasil_inf =
                    jalankan_inferensi(artefak, &self.fitur_masuk[..n_fitur], working_buffer);
                let durasi_us = sekarang_us().saturating_sub(t0) as u32;

                match hasil_inf {
                    Ok(hasil) => {
                        self.sampel_terakhir = Some((hdr.seq_id, hdr.sample_id));
                        self.statistik.berhasil = self.statistik.berhasil.saturating_add(1);
                        let info = InfoResultAck {
                            seq_id: hdr.seq_id,
                            boot_nonce: self.boot_nonce,
                            batch_id: hdr.batch_id,
                            sample_id: hdr.sample_id,
                            actual_label: hdr.actual_label,
                            status_flags,
                            pred_index: hasil.indeks_kelas as u8,
                            pred_label: hasil.id_label,
                            inference_time_us: durasi_us,
                            prediction_score: hasil.skor_maksimum,
                            class_scores: &hasil.probabilitas[..hasil.jumlah_kelas],
                        };
                        if let Some(n) = enkode_result_ack(&info, &mut self.tx_buf) {
                            serial.tulis_semua(&self.tx_buf[..n])?;
                        }
                    }
                    Err(err) => {
                        self.statistik.ditolak_nack = self.statistik.ditolak_nack.saturating_add(1);
                        let (kode, detail) = petakan_galat_inferensi(err);
                        self.kirim_nack(serial, hdr.seq_id, hdr.sample_id, kode, detail)?;
                    }
                }
            }

            lainnya => {
                self.statistik.diterima = self.statistik.diterima.saturating_add(1);
                self.statistik.ditolak_nack = self.statistik.ditolak_nack.saturating_add(1);
                self.kirim_nack(
                    serial,
                    0,
                    0,
                    KodeNack::TipePaketTidakDikenal,
                    lainnya as u16,
                )?;
            }
        }

        Ok(())
    }

    fn kirim_nack<S: SaluranSerial>(
        &mut self,
        serial: &mut S,
        seq_id: u32,
        sample_id: u32,
        kode: KodeNack,
        detail: u16,
    ) -> Result<(), SerialIoError> {
        if let Some(n) = enkode_nack(seq_id, sample_id, kode, detail, &mut self.tx_buf) {
            serial.tulis_semua(&self.tx_buf[..n])?;
        }
        Ok(())
    }
}

fn petakan_galat_inferensi(err: InferensiError) -> (KodeNack, u16) {
    match err {
        InferensiError::ModelBelumTersedia => (KodeNack::ModelBelumSiap, 0),
        InferensiError::Preprocessing(PreprocessingError::DimensiFiturTidakValid {
            diharapkan,
            ..
        }) => (KodeNack::JumlahFiturTidakSesuai, diharapkan as u16),
        InferensiError::Preprocessing(PreprocessingError::MelebihiKapasitasFitur {
            kapasitas,
            ..
        }) => (KodeNack::JumlahFiturTidakSesuai, kapasitas as u16),
        InferensiError::Preprocessing(PreprocessingError::InputNaN { indeks }) => {
            (KodeNack::InputMengandungNaN, indeks as u16)
        }
        InferensiError::Preprocessing(PreprocessingError::InputInfinite { indeks }) => {
            (KodeNack::InputMengandungInfinite, indeks as u16)
        }
        _ => (KodeNack::GalatInferensiInternal, 0),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::inferensi::{MetadataModel, PayloadModel};
    use crate::preprocessing::PreprocessingSpec;
    use crate::serial_input::{
        MODE_REPLAY, PKT_END_ACK, PKT_HELLO_ACK, PKT_NACK, PKT_RESULT_ACK, bungkus_frame,
    };
    use std::collections::VecDeque;
    use std::vec::Vec;

    /// Saluran serial tiruan khusus unit test host (BUKAN pengganti uji papan ESP32-S3).
    struct MockSerial {
        rx: VecDeque<u8>,
        tx: Vec<u8>,
    }

    impl MockSerial {
        fn baru() -> Self {
            Self {
                rx: VecDeque::new(),
                tx: Vec::new(),
            }
        }

        fn antrekan_rx(&mut self, bytes: &[u8]) {
            self.rx.extend(bytes.iter().copied());
        }

        fn ambil_semua_tx(&mut self) -> Vec<u8> {
            core::mem::take(&mut self.tx)
        }
    }

    impl SaluranSerial for MockSerial {
        fn baca_byte_nonblok(&mut self) -> Result<Option<u8>, SerialIoError> {
            Ok(self.rx.pop_front())
        }

        fn tulis_semua(&mut self, data: &[u8]) -> Result<(), SerialIoError> {
            self.tx.extend_from_slice(data);
            Ok(())
        }
    }

    /// FIXTURE UJI UNIT PROTOKOL REPLAY — BUKAN MODEL TERLATIH PRODUKSI.
    const LABEL_UJI: [u8; 3] = [1, 2, 3];
    const NAMA_UJI: [&str; 3] = ["Gas1_Test", "Gas2_Test", "Gas3_Test"];
    const W_UJI: [f32; 6] = [
        2.0, -1.0, // kelas 0
        -1.0, 2.0, // kelas 1
        -1.0, -1.0, // kelas 2
    ];
    const B_UJI: [f32; 3] = [0.0, 0.0, 0.5];

    fn buat_fixture_model() -> ArtefakModel<'static> {
        ArtefakModel {
            metadata: MetadataModel {
                nama_model: "FIXTURE_UJI_REPLAY_BUKAN_PRODUKSI",
                versi_model: "0.0.0-test",
                arsitektur: "linear_f32",
                sumber_artefak: "unit_test_only",
                sha256_artefak: "0000000000000000000000000000000000000000000000000000000000000000",
                jumlah_fitur: 2,
                jumlah_kelas: 3,
                label_kelas: &LABEL_UJI,
                nama_kelas: &NAMA_UJI,
                siap_inferensi: true,
            },
            preprocessing: PreprocessingSpec::Identity,
            payload: PayloadModel::LinearF32 {
                weights: &W_UJI,
                biases: &B_UJI,
                gunakan_softmax: true,
            },
        }
    }

    fn buat_frame_sampel(
        seq_id: u32,
        batch_id: u16,
        sample_id: u32,
        actual_label: i16,
        fitur: &[f32],
    ) -> Vec<u8> {
        let mut p = Vec::with_capacity(SAMPLE_HEADER_LEN + fitur.len() * 4);
        p.extend_from_slice(&seq_id.to_le_bytes());
        p.push(MODE_REPLAY);
        p.extend_from_slice(&batch_id.to_le_bytes());
        p.extend_from_slice(&sample_id.to_le_bytes());
        p.extend_from_slice(&actual_label.to_le_bytes());
        p.extend_from_slice(&(fitur.len() as u16).to_le_bytes());
        p.push(0);
        for &f in fitur {
            p.extend_from_slice(&f.to_le_bytes());
        }
        let mut out = [0_u8; MAX_FRAME_LEN];
        let n = bungkus_frame(PKT_SAMPLE, &p, &mut out).unwrap();
        out[..n].to_vec()
    }

    #[test]
    fn alur_penuh_hello_sampel_duplikat_nan_out_of_order_end() {
        let model = buat_fixture_model();
        let mut buf = WorkingBuffer::baru();
        let mut mesin = MesinReplay::baru(0xCAFE_1234);
        let mut serial = MockSerial::baru();
        let mut jam_us = 1_000_u64;

        // 1. HELLO
        let mut f_hello = [0_u8; 32];
        let n_h = bungkus_frame(PKT_HELLO, &[], &mut f_hello).unwrap();
        serial.antrekan_rx(&f_hello[..n_h]);
        mesin
            .langkah_nonblok(&mut serial, &model, &mut buf, 10, || {
                jam_us += 150;
                jam_us
            })
            .unwrap();
        let tx = serial.ambil_semua_tx();
        assert_eq!(tx[3], PKT_HELLO_ACK);

        // 2. Sampel valid seq=0
        serial.antrekan_rx(&buat_frame_sampel(0, 1, 1001, 1, &[3.0, -1.0]));
        mesin
            .langkah_nonblok(&mut serial, &model, &mut buf, 20, || {
                jam_us += 180;
                jam_us
            })
            .unwrap();
        let tx = serial.ambil_semua_tx();
        assert_eq!(tx[3], PKT_RESULT_ACK);
        // pred_label pada offset frame 6 + 18 = 24 harus label kelas 0 -> id 1.
        assert_eq!(tx[6 + 18], 1);
        assert_eq!(tx[6 + 16], STATUS_FLAG_OK);

        // 3. Duplikat seq=0, sample_id=1001 -> harus ditolak NACK SampelDuplikatDitolak
        serial.antrekan_rx(&buat_frame_sampel(0, 1, 1001, 1, &[3.0, -1.0]));
        mesin
            .langkah_nonblok(&mut serial, &model, &mut buf, 25, || jam_us)
            .unwrap();
        let tx = serial.ambil_semua_tx();
        assert_eq!(tx[3], PKT_NACK);
        assert_eq!(tx[6 + 8], KodeNack::SampelDuplikatDitolak as u8);

        // 4. Urutan melompat (seq=5 padahal diharapkan seq=1) -> diproses dengan flag OUT_OF_ORDER
        serial.antrekan_rx(&buat_frame_sampel(5, 1, 1005, 2, &[-1.0, 4.0]));
        mesin
            .langkah_nonblok(&mut serial, &model, &mut buf, 30, || {
                jam_us += 175;
                jam_us
            })
            .unwrap();
        let tx = serial.ambil_semua_tx();
        assert_eq!(tx[3], PKT_RESULT_ACK);
        assert_eq!(tx[6 + 16], STATUS_FLAG_OUT_OF_ORDER);
        assert_eq!(tx[6 + 18], 2);

        // 5. Data NaN -> NACK InputMengandungNaN pada indeks fitur 1
        serial.antrekan_rx(&buat_frame_sampel(6, 1, 1006, 2, &[1.0, f32::NAN]));
        mesin
            .langkah_nonblok(&mut serial, &model, &mut buf, 35, || jam_us)
            .unwrap();
        let tx = serial.ambil_semua_tx();
        assert_eq!(tx[3], PKT_NACK);
        assert_eq!(tx[6 + 8], KodeNack::InputMengandungNaN as u8);
        assert_eq!(u16::from_le_bytes([tx[6 + 9], tx[6 + 10]]), 1);

        // 6. Dimensi fitur salah (3 fitur untuk model 2 fitur) -> NACK JumlahFiturTidakSesuai
        serial.antrekan_rx(&buat_frame_sampel(7, 1, 1007, 2, &[1.0, 2.0, 3.0]));
        mesin
            .langkah_nonblok(&mut serial, &model, &mut buf, 40, || jam_us)
            .unwrap();
        let tx = serial.ambil_semua_tx();
        assert_eq!(tx[3], PKT_NACK);
        assert_eq!(tx[6 + 8], KodeNack::JumlahFiturTidakSesuai as u8);

        // 7. END_RUN
        let mut f_end = [0_u8; 32];
        let n_e = bungkus_frame(PKT_END_RUN, &[], &mut f_end).unwrap();
        serial.antrekan_rx(&f_end[..n_e]);
        mesin
            .langkah_nonblok(&mut serial, &model, &mut buf, 50, || jam_us)
            .unwrap();
        let tx = serial.ambil_semua_tx();
        assert_eq!(tx[3], PKT_END_ACK);

        let st = mesin.statistik();
        assert_eq!(st.berhasil, 2);
        assert_eq!(st.duplikat, 1);
        assert_eq!(st.urutan_salah, 1);
        assert_eq!(st.ditolak_nack, 3);
    }
}

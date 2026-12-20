//! Protokol komunikasi biner serial berbingkai untuk Replay Dataset D2 (`#![no_std]`).
//!
//! **Spesifikasi Bingkai Biner (Little-Endian):**
//! - `MAGIC`     : 2 byte `[0xA5, 0x5A]`
//! - `VERSION`   : 1 byte `0x01`
//! - `PKT_TYPE`  : 1 byte (`0x10` HELLO, `0x11` SAMPLE, `0x12` END_RUN,
//!                         `0x80` HELLO_ACK, `0x81` RESULT_ACK, `0x82` END_ACK, `0x8F` NACK)
//! - `LEN`       : 2 byte `u16` LE (`0..=MAX_PAYLOAD_LEN`)
//! - `PAYLOAD`   : `LEN` byte
//! - `CRC16`     : 2 byte `u16` LE (`CRC-16/CCITT-FALSE`, polinomial `0x1021`, init `0xFFFF`)
//!                 dihitung atas `[VERSION, PKT_TYPE, LEN_LO, LEN_HI, ...PAYLOAD]`.
//!
//! **Catatan Penting Chapter 8:**
//! - Hanya mendukung **`MODE_REPLAY` (`0x01`)**. Mode live ditiadakan karena tidak ada
//!   sensor gas fisik, ADC eksternal, maupun ADS1115. Paket dengan mode selain `0x01`
//!   ditolak dengan `KodeNack::ModeTidakDidukung`.
//! - Seluruh buffer berukuran tetap (statis/stack), bebas alokasi heap.

use crate::inferensi::MAX_CLASSES;
use crate::preprocessing::MAX_FEATURES;

/// Byte sinkronisasi pertama bingkai serial.
pub const SYNC_BYTE_1: u8 = 0xA5;
/// Byte sinkronisasi kedua bingkai serial.
pub const SYNC_BYTE_2: u8 = 0x5A;
/// Versi protokol komunikasi replay saat ini.
pub const PROTO_VERSION: u8 = 0x01;

/// Nilai identitas satu-satunya mode yang didukung: `replay` (`0x01`).
pub const MODE_REPLAY: u8 = 0x01;

/// Panjang header metadata `PKT_SAMPLE` sebelum array fitur `f32` (16 byte).
pub const SAMPLE_HEADER_LEN: usize = 16;
/// Kapasitas maksimum payload dalam satu bingkai (`16 + 256 * 4 = 1040` byte).
pub const MAX_PAYLOAD_LEN: usize = SAMPLE_HEADER_LEN + (MAX_FEATURES * 4);
/// Kapasitas maksimum bingkai utuh termasuk sync (2B), header (4B), payload, dan CRC16 (2B).
pub const MAX_FRAME_LEN: usize = 2 + 4 + MAX_PAYLOAD_LEN + 2;

/// Tipe paket dari komputer host ke ESP32-S3: inisialisasi sesi & cek kesiapan perangkat.
pub const PKT_HELLO: u8 = 0x10;
/// Tipe paket dari komputer host ke ESP32-S3: kirim satu sampel fitur D2 untuk diinferensi.
pub const PKT_SAMPLE: u8 = 0x11;
/// Tipe paket dari komputer host ke ESP32-S3: akhiri sesi replay dan minta ringkasan perangkat.
pub const PKT_END_RUN: u8 = 0x12;

/// Tipe paket dari ESP32-S3 ke komputer host: balasan kesiapan perangkat & model.
pub const PKT_HELLO_ACK: u8 = 0x80;
/// Tipe paket dari ESP32-S3 ke komputer host: hasil inferensi satu sampel + waktu mikrodetik.
pub const PKT_RESULT_ACK: u8 = 0x81;
/// Tipe paket dari ESP32-S3 ke komputer host: ringkasan akhir sesi replay.
pub const PKT_END_ACK: u8 = 0x82;
/// Tipe paket dari ESP32-S3 ke komputer host: penolakan paket disertai kode alasan.
pub const PKT_NACK: u8 = 0x8F;

/// Flag status tambahan pada `PKT_RESULT_ACK`: urutan normal.
pub const STATUS_FLAG_OK: u8 = 0x00;
/// Flag status tambahan pada `PKT_RESULT_ACK`: nomor urut (`seq_id`) melompat / tidak berurutan.
pub const STATUS_FLAG_OUT_OF_ORDER: u8 = 0x02;

/// Kode alasan penolakan paket (`PKT_NACK`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(u8)]
pub enum KodeNack {
    VersiTidakDidukung = 0x01,
    CrcTidakCocok = 0x02,
    PanjangPaketTidakValid = 0x03,
    TipePaketTidakDikenal = 0x04,
    TimeoutFrameParsial = 0x05,
    ModeTidakDidukung = 0x06,
    ModelBelumSiap = 0x07,
    JumlahFiturTidakSesuai = 0x08,
    InputMengandungNaN = 0x09,
    InputMengandungInfinite = 0x0A,
    SampelDuplikatDitolak = 0x0B,
    GalatInferensiInternal = 0x0C,
}

/// Galat I/O tingkat rendah pada saluran serial perangkat keras atau mock.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SerialIoError {
    GagalBaca,
    GagalTulis,
}

/// Abstraksi saluran serial dua arah `#![no_std]` (kompatibel UART0, USB-Serial-JTAG, dan unit test).
pub trait SaluranSerial {
    /// Membaca 1 byte secara non-blocking (`Ok(None)` jika FIFO kosong).
    fn baca_byte_nonblok(&mut self) -> Result<Option<u8>, SerialIoError>;

    /// Menulis seluruh slice byte secara blocking hingga terkirim ke FIFO/host.
    fn tulis_semua(&mut self, data: &[u8]) -> Result<(), SerialIoError>;
}

/// Menghitung `CRC-16/CCITT-FALSE` (polinomial `0x1021`, nilai awal `0xFFFF`, tanpa XOR akhir).
pub fn hitung_crc16_ccitt(data: &[u8]) -> u16 {
    let mut crc: u16 = 0xFFFF;
    for &byte in data {
        crc ^= (byte as u16) << 8;
        for _ in 0..8 {
            if (crc & 0x8000) != 0 {
                crc = (crc << 1) ^ 0x1021;
            } else {
                crc <<= 1;
            }
        }
    }
    crc
}

/// Header metadata sampel yang diterima pada paket `PKT_SAMPLE`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct HeaderSampelReplay {
    pub seq_id: u32,
    pub mode: u8,
    pub batch_id: u16,
    pub sample_id: u32,
    pub actual_label: i16,
    pub feature_count: u16,
}

/// Bingkai mentah yang telah lolos verifikasi sync, panjang, dan CRC-16.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct FrameTerverifikasi<'a> {
    pub version: u8,
    pub pkt_type: u8,
    pub payload: &'a [u8],
}

/// Hasil langkah mesin keadaan dekoder ketika menerima 1 byte baru.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum KejadianDekoder {
    /// Belum membentuk satu bingkai penuh; menunggu byte berikutnya.
    MenungguByteBerikutnya,
    /// Satu bingkai lengkap berhasil diverifikasi CRC-16 dan siap diambil melalui `ambil_frame()`.
    FrameSiap { pkt_type: u8, payload_len: usize },
    /// Bingkai rusak atau tidak valid dan langsung menghasilkan kode NACK.
    FrameDitolak { kode: KodeNack, detail: u16 },
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum FaseDekoder {
    Sync1,
    Sync2,
    Header,
    Payload,
    Crc,
}

/// Mesin keadaan pembaca bingkai serial bebas heap dengan deteksi timeout parsial.
pub struct DekoderFrameSerial {
    fase: FaseDekoder,
    /// Menyimpan `[version, pkt_type, len_lo, len_hi]` (4 byte).
    header_buf: [u8; 4],
    header_pos: usize,
    payload_buf: [u8; MAX_PAYLOAD_LEN],
    payload_len_target: usize,
    payload_pos: usize,
    crc_buf: [u8; 2],
    crc_pos: usize,
    sedang_menerima_frame: bool,
}

impl DekoderFrameSerial {
    pub const fn baru() -> Self {
        Self {
            fase: FaseDekoder::Sync1,
            header_buf: [0; 4],
            header_pos: 0,
            payload_buf: [0; MAX_PAYLOAD_LEN],
            payload_len_target: 0,
            payload_pos: 0,
            crc_buf: [0; 2],
            crc_pos: 0,
            sedang_menerima_frame: false,
        }
    }

    /// Mengembalikan `true` jika dekoder sedang berada di tengah penerimaan bingkai yang belum selesai.
    pub const fn sedang_parsial(&self) -> bool {
        self.sedang_menerima_frame
    }

    /// Mereset state dekoder kembali mencari byte sinkronisasi `[0xA5, 0x5A]`.
    pub fn atur_ulang(&mut self) {
        self.fase = FaseDekoder::Sync1;
        self.header_pos = 0;
        self.payload_len_target = 0;
        self.payload_pos = 0;
        self.crc_pos = 0;
        self.sedang_menerima_frame = false;
    }

    /// Dipanggil ketika tidak ada byte baru selama melebihi batas timeout bingkai parsial
    /// (mis. komputer berhenti mengirim data di tengah paket terpotong).
    pub fn tangani_timeout_parsial(&mut self) -> Option<KodeNack> {
        if self.sedang_menerima_frame {
            self.atur_ulang();
            Some(KodeNack::TimeoutFrameParsial)
        } else {
            None
        }
    }

    /// Mengambil referensi ke bingkai terakhir yang baru saja menghasilkan `KejadianDekoder::FrameSiap`.
    pub fn frame_terakhir(&self) -> FrameTerverifikasi<'_> {
        FrameTerverifikasi {
            version: self.header_buf[0],
            pkt_type: self.header_buf[1],
            payload: &self.payload_buf[..self.payload_len_target],
        }
    }

    /// Memasukkan satu byte dari FIFO serial ke mesin keadaan dekoder.
    pub fn masukkan_byte(&mut self, byte: u8) -> KejadianDekoder {
        match self.fase {
            FaseDekoder::Sync1 => {
                if byte == SYNC_BYTE_1 {
                    self.fase = FaseDekoder::Sync2;
                    self.sedang_menerima_frame = true;
                }
                KejadianDekoder::MenungguByteBerikutnya
            }
            FaseDekoder::Sync2 => {
                if byte == SYNC_BYTE_2 {
                    self.fase = FaseDekoder::Header;
                    self.header_pos = 0;
                } else if byte == SYNC_BYTE_1 {
                    // Tetap di Sync2 bila terdapat deretan 0xA5 beruntun.
                    self.fase = FaseDekoder::Sync2;
                } else {
                    self.atur_ulang();
                }
                KejadianDekoder::MenungguByteBerikutnya
            }
            FaseDekoder::Header => {
                self.header_buf[self.header_pos] = byte;
                self.header_pos += 1;
                if self.header_pos == 4 {
                    let len = u16::from_le_bytes([self.header_buf[2], self.header_buf[3]]) as usize;
                    if len > MAX_PAYLOAD_LEN {
                        let detail = len.min(u16::MAX as usize) as u16;
                        self.atur_ulang();
                        return KejadianDekoder::FrameDitolak {
                            kode: KodeNack::PanjangPaketTidakValid,
                            detail,
                        };
                    }
                    self.payload_len_target = len;
                    self.payload_pos = 0;
                    self.crc_pos = 0;
                    if len == 0 {
                        self.fase = FaseDekoder::Crc;
                    } else {
                        self.fase = FaseDekoder::Payload;
                    }
                }
                KejadianDekoder::MenungguByteBerikutnya
            }
            FaseDekoder::Payload => {
                self.payload_buf[self.payload_pos] = byte;
                self.payload_pos += 1;
                if self.payload_pos == self.payload_len_target {
                    self.fase = FaseDekoder::Crc;
                    self.crc_pos = 0;
                }
                KejadianDekoder::MenungguByteBerikutnya
            }
            FaseDekoder::Crc => {
                self.crc_buf[self.crc_pos] = byte;
                self.crc_pos += 1;
                if self.crc_pos < 2 {
                    return KejadianDekoder::MenungguByteBerikutnya;
                }

                let crc_diterima = u16::from_le_bytes(self.crc_buf);
                let crc_hitung = hitung_crc16_header_payload(
                    &self.header_buf,
                    &self.payload_buf[..self.payload_len_target],
                );

                let ver = self.header_buf[0];
                let pkt_type = self.header_buf[1];
                let plen = self.payload_len_target;

                // Reset state agar siap menerima bingkai berikutnya, sambil mempertahankan payload_buf
                // hingga pemanggil selesai membaca `frame_terakhir()` pada iterasi ini.
                self.fase = FaseDekoder::Sync1;
                self.sedang_menerima_frame = false;

                if crc_diterima != crc_hitung {
                    return KejadianDekoder::FrameDitolak {
                        kode: KodeNack::CrcTidakCocok,
                        detail: crc_diterima,
                    };
                }
                if ver != PROTO_VERSION {
                    return KejadianDekoder::FrameDitolak {
                        kode: KodeNack::VersiTidakDidukung,
                        detail: ver as u16,
                    };
                }

                KejadianDekoder::FrameSiap {
                    pkt_type,
                    payload_len: plen,
                }
            }
        }
    }
}

impl Default for DekoderFrameSerial {
    fn default() -> Self {
        Self::baru()
    }
}

fn hitung_crc16_header_payload(header_4b: &[u8; 4], payload: &[u8]) -> u16 {
    let mut crc: u16 = 0xFFFF;
    for &byte in header_4b.iter().chain(payload.iter()) {
        crc ^= (byte as u16) << 8;
        for _ in 0..8 {
            if (crc & 0x8000) != 0 {
                crc = (crc << 1) ^ 0x1021;
            } else {
                crc <<= 1;
            }
        }
    }
    crc
}

/// Membungkus `pkt_type` dan `payload` ke dalam buffer bingkai biner lengkap beserta CRC-16.
/// Mengembalikan jumlah byte bingkai yang ditulis ke `out_frame`.
pub fn bungkus_frame(pkt_type: u8, payload: &[u8], out_frame: &mut [u8]) -> Option<usize> {
    if payload.len() > MAX_PAYLOAD_LEN {
        return None;
    }
    let total = 2 + 4 + payload.len() + 2;
    if out_frame.len() < total {
        return None;
    }
    let len_bytes = (payload.len() as u16).to_le_bytes();
    let header = [PROTO_VERSION, pkt_type, len_bytes[0], len_bytes[1]];
    let crc = hitung_crc16_header_payload(&header, payload).to_le_bytes();

    out_frame[0] = SYNC_BYTE_1;
    out_frame[1] = SYNC_BYTE_2;
    out_frame[2..6].copy_from_slice(&header);
    out_frame[6..6 + payload.len()].copy_from_slice(payload);
    out_frame[6 + payload.len()] = crc[0];
    out_frame[6 + payload.len() + 1] = crc[1];
    Some(total)
}

/// Mengurai payload `PKT_SAMPLE` ke [`HeaderSampelReplay`] dan menyalin nilai fitur `f32` Little-Endian.
pub fn urai_payload_sampel(
    payload: &[u8],
    out_fitur: &mut [f32; MAX_FEATURES],
) -> Result<HeaderSampelReplay, (KodeNack, u16)> {
    if payload.len() < SAMPLE_HEADER_LEN {
        return Err((KodeNack::PanjangPaketTidakValid, payload.len() as u16));
    }

    let seq_id = u32::from_le_bytes([payload[0], payload[1], payload[2], payload[3]]);
    let mode = payload[4];
    let batch_id = u16::from_le_bytes([payload[5], payload[6]]);
    let sample_id = u32::from_le_bytes([payload[7], payload[8], payload[9], payload[10]]);
    let actual_label = i16::from_le_bytes([payload[11], payload[12]]);
    let feature_count = u16::from_le_bytes([payload[13], payload[14]]);
    // payload[15] adalah byte reserved (0x00) untuk perataan 16-byte.

    if mode != MODE_REPLAY {
        return Err((KodeNack::ModeTidakDidukung, mode as u16));
    }

    let n_fitur = feature_count as usize;
    if n_fitur == 0 || n_fitur > MAX_FEATURES {
        return Err((KodeNack::JumlahFiturTidakSesuai, feature_count));
    }

    let diharapkan_len = SAMPLE_HEADER_LEN + (n_fitur * 4);
    if payload.len() != diharapkan_len {
        return Err((KodeNack::PanjangPaketTidakValid, payload.len() as u16));
    }

    let fitur_bytes = &payload[SAMPLE_HEADER_LEN..];
    for i in 0..n_fitur {
        let off = i * 4;
        out_fitur[i] = f32::from_le_bytes([
            fitur_bytes[off],
            fitur_bytes[off + 1],
            fitur_bytes[off + 2],
            fitur_bytes[off + 3],
        ]);
    }

    Ok(HeaderSampelReplay {
        seq_id,
        mode,
        batch_id,
        sample_id,
        actual_label,
        feature_count,
    })
}

/// Mengenkode bingkai `PKT_HELLO_ACK` (16 byte payload).
pub fn enkode_hello_ack(
    boot_nonce: u32,
    model_siap: bool,
    jumlah_fitur: u16,
    jumlah_kelas: u8,
    out_frame: &mut [u8],
) -> Option<usize> {
    let mut p = [0_u8; 12];
    p[0] = PROTO_VERSION;
    p[1] = MODE_REPLAY;
    p[2] = u8::from(model_siap);
    p[3] = jumlah_kelas;
    p[4..6].copy_from_slice(&jumlah_fitur.to_le_bytes());
    p[6..8].copy_from_slice(&(MAX_FEATURES as u16).to_le_bytes());
    p[8..12].copy_from_slice(&boot_nonce.to_le_bytes());
    bungkus_frame(PKT_HELLO_ACK, &p, out_frame)
}

/// Parameter untuk mengenkode bingkai `PKT_RESULT_ACK`.
pub struct InfoResultAck<'a> {
    pub seq_id: u32,
    pub boot_nonce: u32,
    pub batch_id: u16,
    pub sample_id: u32,
    pub actual_label: i16,
    pub status_flags: u8,
    pub pred_index: u8,
    pub pred_label: u8,
    pub inference_time_us: u32,
    pub prediction_score: f32,
    pub class_scores: &'a [f32],
}

/// Mengenkode bingkai `PKT_RESULT_ACK` (`28 + 4 * num_classes` byte payload).
pub fn enkode_result_ack(info: &InfoResultAck<'_>, out_frame: &mut [u8]) -> Option<usize> {
    let k = info.class_scores.len();
    if k > MAX_CLASSES {
        return None;
    }
    let mut p = [0_u8; 28 + (MAX_CLASSES * 4)];
    p[0..4].copy_from_slice(&info.seq_id.to_le_bytes());
    p[4..8].copy_from_slice(&info.boot_nonce.to_le_bytes());
    p[8..10].copy_from_slice(&info.batch_id.to_le_bytes());
    p[10..14].copy_from_slice(&info.sample_id.to_le_bytes());
    p[14..16].copy_from_slice(&info.actual_label.to_le_bytes());
    p[16] = info.status_flags;
    p[17] = info.pred_index;
    p[18] = info.pred_label;
    p[19] = k as u8;
    p[20..24].copy_from_slice(&info.inference_time_us.to_le_bytes());
    p[24..28].copy_from_slice(&info.prediction_score.to_le_bytes());
    for (i, &skor) in info.class_scores.iter().enumerate() {
        let off = 28 + i * 4;
        p[off..off + 4].copy_from_slice(&skor.to_le_bytes());
    }
    bungkus_frame(PKT_RESULT_ACK, &p[..28 + k * 4], out_frame)
}

/// Mengenkode bingkai `PKT_END_ACK` (24 byte payload ringkasan sesi perangkat).
pub fn enkode_end_ack(
    boot_nonce: u32,
    diterima: u32,
    berhasil: u32,
    ditolak_nack: u32,
    duplikat: u32,
    urutan_salah: u32,
    out_frame: &mut [u8],
) -> Option<usize> {
    let mut p = [0_u8; 24];
    p[0..4].copy_from_slice(&boot_nonce.to_le_bytes());
    p[4..8].copy_from_slice(&diterima.to_le_bytes());
    p[8..12].copy_from_slice(&berhasil.to_le_bytes());
    p[12..16].copy_from_slice(&ditolak_nack.to_le_bytes());
    p[16..20].copy_from_slice(&duplikat.to_le_bytes());
    p[20..24].copy_from_slice(&urutan_salah.to_le_bytes());
    bungkus_frame(PKT_END_ACK, &p, out_frame)
}

/// Mengenkode bingkai `PKT_NACK` (11 byte payload).
pub fn enkode_nack(
    seq_id: u32,
    sample_id: u32,
    kode: KodeNack,
    detail: u16,
    out_frame: &mut [u8],
) -> Option<usize> {
    let mut p = [0_u8; 11];
    p[0..4].copy_from_slice(&seq_id.to_le_bytes());
    p[4..8].copy_from_slice(&sample_id.to_le_bytes());
    p[8] = kode as u8;
    p[9..11].copy_from_slice(&detail.to_le_bytes());
    bungkus_frame(PKT_NACK, &p, out_frame)
}

// ============================================================================
// Implementasi Adapter Hardware `esp-hal 1.2.2` untuk Target Xtensa ESP32-S3
// ============================================================================

#[cfg(target_arch = "xtensa")]
impl SaluranSerial for esp_hal::uart::Uart<'_, esp_hal::Blocking> {
    fn baca_byte_nonblok(&mut self) -> Result<Option<u8>, SerialIoError> {
        if !self.read_ready() {
            return Ok(None);
        }
        let mut b = [0_u8; 1];
        match self.read_buffered(&mut b) {
            Ok(0) => Ok(None),
            Ok(_) => Ok(Some(b[0])),
            Err(_) => Err(SerialIoError::GagalBaca),
        }
    }

    fn tulis_semua(&mut self, mut data: &[u8]) -> Result<(), SerialIoError> {
        while !data.is_empty() {
            let tertulis = self.write(data).map_err(|_| SerialIoError::GagalTulis)?;
            data = &data[tertulis..];
        }
        self.flush().map_err(|_| SerialIoError::GagalTulis)
    }
}

#[cfg(target_arch = "xtensa")]
impl SaluranSerial for esp_hal::usb::usb_serial_jtag::UsbSerialJtag<'_, esp_hal::Blocking> {
    fn baca_byte_nonblok(&mut self) -> Result<Option<u8>, SerialIoError> {
        match self.read_byte() {
            Ok(b) => Ok(Some(b)),
            // `nb::Error::WouldBlock` menandakan FIFO RX saat ini kosong.
            Err(_) => Ok(None),
        }
    }

    fn tulis_semua(&mut self, data: &[u8]) -> Result<(), SerialIoError> {
        self.write(data).map_err(|_| SerialIoError::GagalTulis)?;
        self.flush_tx().map_err(|_| SerialIoError::GagalTulis)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn vektor_standar_crc16_ccitt_false() {
        // Vektor uji standar ASCII "123456789" untuk CRC-16/CCITT-FALSE adalah 0x29B1.
        assert_eq!(hitung_crc16_ccitt(b"123456789"), 0x29B1);
    }

    #[test]
    fn dekode_frame_valid_dan_abaikan_teks_awal_boot() {
        let mut payload = [0_u8; SAMPLE_HEADER_LEN + 8];
        payload[0..4].copy_from_slice(&7_u32.to_le_bytes()); // seq_id = 7
        payload[4] = MODE_REPLAY;
        payload[5..7].copy_from_slice(&3_u16.to_le_bytes()); // batch_id = 3
        payload[7..11].copy_from_slice(&102_u32.to_le_bytes()); // sample_id = 102
        payload[11..13].copy_from_slice(&5_i16.to_le_bytes()); // actual_label = 5
        payload[13..15].copy_from_slice(&2_u16.to_le_bytes()); // 2 fitur
        payload[16..20].copy_from_slice(&1.5_f32.to_le_bytes());
        payload[20..24].copy_from_slice(&(-2.25_f32).to_le_bytes());

        let mut frame = [0_u8; 64];
        let n = bungkus_frame(PKT_SAMPLE, &payload, &mut frame).unwrap();

        let mut dekoder = DekoderFrameSerial::baru();
        // Umpankan teks banner boot sebelum frame biner untuk memastikan resinkronisasi bersih.
        for &b in b"[BOOT] ESP32-S3 siap\r\n" {
            assert_eq!(
                dekoder.masukkan_byte(b),
                KejadianDekoder::MenungguByteBerikutnya
            );
        }

        let mut kejadian_akhir = KejadianDekoder::MenungguByteBerikutnya;
        for &b in &frame[..n] {
            kejadian_akhir = dekoder.masukkan_byte(b);
        }
        assert_eq!(
            kejadian_akhir,
            KejadianDekoder::FrameSiap {
                pkt_type: PKT_SAMPLE,
                payload_len: SAMPLE_HEADER_LEN + 8,
            }
        );

        let mut fitur = [0.0_f32; MAX_FEATURES];
        let hdr = urai_payload_sampel(dekoder.frame_terakhir().payload, &mut fitur).unwrap();
        assert_eq!(hdr.seq_id, 7);
        assert_eq!(hdr.batch_id, 3);
        assert_eq!(hdr.sample_id, 102);
        assert_eq!(hdr.actual_label, 5);
        assert_eq!(hdr.feature_count, 2);
        assert!((fitur[0] - 1.5).abs() < 1e-6);
        assert!((fitur[1] - (-2.25)).abs() < 1e-6);
    }

    #[test]
    fn deteksi_crc_rusak_dan_timeout_paket_terpotong() {
        let mut frame = [0_u8; 32];
        let n = bungkus_frame(PKT_HELLO, &[], &mut frame).unwrap();
        // Rusak 1 bit pada byte CRC terakhir.
        frame[n - 1] ^= 0x01;

        let mut dekoder = DekoderFrameSerial::baru();
        let mut res = KejadianDekoder::MenungguByteBerikutnya;
        for &b in &frame[..n] {
            res = dekoder.masukkan_byte(b);
        }
        assert!(matches!(
            res,
            KejadianDekoder::FrameDitolak {
                kode: KodeNack::CrcTidakCocok,
                ..
            }
        ));

        // Simulasikan paket terpotong (hanya 4 byte pertama terkirim lalu komputer berhenti).
        for &b in &frame[..4] {
            let _ = dekoder.masukkan_byte(b);
        }
        assert!(dekoder.sedang_parsial());
        assert_eq!(
            dekoder.tangani_timeout_parsial(),
            Some(KodeNack::TimeoutFrameParsial)
        );
        assert!(!dekoder.sedang_parsial());
    }

    #[test]
    fn tolak_mode_selain_replay() {
        let mut payload = [0_u8; SAMPLE_HEADER_LEN + 4];
        payload[4] = 0x02; // bukan MODE_REPLAY (mode live tidak ada / ditolak!)
        payload[13..15].copy_from_slice(&1_u16.to_le_bytes());
        let mut fitur = [0.0_f32; MAX_FEATURES];
        assert_eq!(
            urai_payload_sampel(&payload, &mut fitur),
            Err((KodeNack::ModeTidakDidukung, 0x02))
        );
    }
}

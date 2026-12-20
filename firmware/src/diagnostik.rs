//! Modul diagnostik latensi inferensi dan anggaran memori ESP32-S3-WROOM-1-N16R8 (`#![no_std]`).
//!
//! Menyediakan:
//! 1. Spesifikasi dan pemeriksaan anggaran memori perangkat keras `ESP32-S3-WROOM-1-N16R8`
//!    (512 KB Internal SRAM, 16 MB Quad SPI Flash, 8 MB Octal SPI PSRAM).
//! 2. Pencatatan waktu inferensi minimal 1.000 pengulangan (`MIN_PENGULANGAN_WAKTU = 1000`)
//!    lengkap dengan nomor pengulangan, durasi mikrodetik, frekuensi clock CPU, dan kondisi cache.
//! 3. Perhitungan statistik `median`, persentil ke-95 (`p95`), dan `maksimum` secara `#![no_std]`.

use crate::inferensi::WorkingBuffer;

/// Jumlah pengulangan minimum wajib untuk pengukuran waktu inferensi Chapter 7.
pub const MIN_PENGULANGAN_WAKTU: usize = 1000;

/// Jumlah vektor minimum wajib untuk uji paritas vektor acuan Python vs ESP32-S3.
pub const MIN_VEKTOR_ACUAN: usize = 100;

/// Karakteristik fisik modul ESP32-S3-WROOM-1-N16R8 berdasarkan datasheet resmi Espressif.
pub struct AnggaranMemoriN16R8;

impl AnggaranMemoriN16R8 {
    /// Total Internal SRAM pada SoC ESP32-S3: 512 KB (termasuk RTC FAST/SLOW diluarnya).
    pub const INTERNAL_SRAM_TOTAL_BYTES: usize = 512 * 1024;
    /// Kapasitas Quad SPI Flash pada modul N16R8: 16 MB.
    pub const EXTERNAL_FLASH_TOTAL_BYTES: usize = 16 * 1024 * 1024;
    /// Kapasitas fisik Octal SPI PSRAM pada modul N16R8: 8 MB.
    pub const EXTERNAL_OCTAL_PSRAM_TOTAL_BYTES: usize = 8 * 1024 * 1024;

    /// Ukuran partisi aplikasi per slot (`ota_0` dan `ota_1`) di `partisi.csv`: 3 MB.
    pub const PARTISI_APP_SLOT_BYTES: usize = 3 * 1024 * 1024;
    /// Anggaran maksimum bobot model di `.rodata` Flash: 256 KB
    /// (menyisakan > 2,7 MB di partisi `ota_0`/`ota_1` untuk kode firmware, TCP/IP, dan TLS/MQTT).
    pub const BATAS_MAKS_BOBOT_BYTES: usize = 256 * 1024;
    /// Anggaran maksimum working buffer inferensi di Internal SRAM: 16 KB
    /// (ukuran aktual `WorkingBuffer` saat ini adalah 1.408 byte).
    pub const BATAS_MAKS_WORKING_BUFFER_BYTES: usize = 16 * 1024;
    /// Batas waktu maksimum satu kali inferensi pada ESP32-S3 @ 240 MHz: 10 ms (10.000 us).
    pub const BATAS_MAKS_WAKTU_INFERENSI_US: u32 = 10_000;

    /// Memeriksa apakah ukuran working buffer aktual mematuhi anggaran SRAM internal.
    pub const fn working_buffer_memenuhi_anggaran() -> bool {
        WorkingBuffer::ukuran_byte() <= Self::BATAS_MAKS_WORKING_BUFFER_BYTES
    }
}

/// Kondisi cache instruksi/data saat satu pengulangan inferensi dijalankan.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum KondisiCache {
    /// Iterasi pertama sebelum instruksi/bobot termuat ke ICache/DCache (`cold`).
    Dingin,
    /// Iterasi berulang ketika instruksi dan bobot sudah berada di cache (`warm`).
    Panas,
}

impl KondisiCache {
    pub const fn sebagai_str(self) -> &'static str {
        match self {
            Self::Dingin => "dingin",
            Self::Panas => "panas",
        }
    }
}

/// Satu baris rekaman pengukuran waktu inferensi untuk `hasil/waktu_inferensi.csv`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RekamanWaktuInferensi {
    /// Nomor pengulangan berbasis 1 (`1..=N`).
    pub nomor_pengulangan: u32,
    /// Durasi eksekusi inferensi dalam mikrodetik (`us`).
    pub durasi_us: u32,
    /// Frekuensi clock CPU aktif saat pengukuran dalam MHz (mis. `240`).
    pub frekuensi_clock_mhz: u16,
    /// Kondisi cache (`Dingin` pada pengulangan ke-1, `Panas` pada pengulangan selanjutnya).
    pub kondisi_cache: KondisiCache,
}

/// Ringkasan statistik latensi inferensi dalam mikrodetik (`us`).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct StatistikWaktuInferensi {
    pub jumlah_sampel: usize,
    pub min_us: u32,
    pub median_us: f32,
    pub p95_us: f32,
    pub maksimum_us: u32,
    pub rata_rata_us: f32,
    pub memenuhi_batas_waktu: bool,
}

/// Galat pada perhitungan statistik waktu inferensi.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DiagnostikError {
    /// Buffer sampel kosong.
    DataKosong,
    /// Jumlah pengulangan kurang dari syarat minimum Chapter 7 (1.000 kali) saat mode wajib aktif.
    KurangDariMinimumPengulangan { minimum: usize, diterima: usize },
}

/// Pengurutan penyisipan (`insertion sort`) in-place bebas heap untuk slice `u32` (mis. 1.000 sampel).
fn urutkan_u32_in_place(data: &mut [u32]) {
    let n = data.len();
    for i in 1..n {
        let kunci = data[i];
        let mut j = i;
        while j > 0 && data[j - 1] > kunci {
            data[j] = data[j - 1];
            j -= 1;
        }
        data[j] = kunci;
    }
}

/// Menghitung persentil linier terinterpolasi (`0.0..=100.0`) pada slice yang sudah terurut menaik.
fn persentil_terurut(terurut: &[u32], p: f32) -> f32 {
    let n = terurut.len();
    if n == 1 {
        return terurut[0] as f32;
    }
    let pos = (p / 100.0) * ((n - 1) as f32);
    let bawah = pos as usize;
    let atas = if bawah + 1 < n { bawah + 1 } else { bawah };
    let fraksi = pos - (bawah as f32);
    (terurut[bawah] as f32) + fraksi * ((terurut[atas] as f32) - (terurut[bawah] as f32))
}

/// Menghitung `min`, `median`, `p95`, `maksimum`, dan `rata-rata` dari sampel durasi inferensi (`us`).
///
/// Slice `sampel_us` akan diurutkan secara in-place agar tidak membutuhkan alokasi heap.
pub fn hitung_statistik_waktu(
    sampel_us: &mut [u32],
    wajib_minimal_1000: bool,
) -> Result<StatistikWaktuInferensi, DiagnostikError> {
    let n = sampel_us.len();
    if n == 0 {
        return Err(DiagnostikError::DataKosong);
    }
    if wajib_minimal_1000 && n < MIN_PENGULANGAN_WAKTU {
        return Err(DiagnostikError::KurangDariMinimumPengulangan {
            minimum: MIN_PENGULANGAN_WAKTU,
            diterima: n,
        });
    }

    let mut total: u64 = 0;
    for &v in sampel_us.iter() {
        total += v as u64;
    }

    urutkan_u32_in_place(sampel_us);

    let min_us = sampel_us[0];
    let maksimum_us = sampel_us[n - 1];
    let median_us = persentil_terurut(sampel_us, 50.0);
    let p95_us = persentil_terurut(sampel_us, 95.0);
    let rata_rata_us = (total as f32) / (n as f32);

    Ok(StatistikWaktuInferensi {
        jumlah_sampel: n,
        min_us,
        median_us,
        p95_us,
        maksimum_us,
        rata_rata_us,
        memenuhi_batas_waktu: maksimum_us <= AnggaranMemoriN16R8::BATAS_MAKS_WAKTU_INFERENSI_US,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn anggaran_working_buffer_terpenuhi() {
        const { assert!(AnggaranMemoriN16R8::working_buffer_memenuhi_anggaran()) };
    }

    #[test]
    fn tolak_jika_kurang_dari_1000_saat_mode_wajib() {
        let mut data = [120_u32; 10];
        assert_eq!(
            hitung_statistik_waktu(&mut data, true),
            Err(DiagnostikError::KurangDariMinimumPengulangan {
                minimum: 1000,
                diterima: 10,
            })
        );
    }

    #[test]
    fn statistik_1000_pengulangan_akurat() {
        let mut data = [0_u32; 1000];
        for (i, slot) in data.iter_mut().enumerate() {
            // Isi terbalik 1000..=1 mikrodetik untuk menguji pengurutan in-place.
            *slot = (1000 - i) as u32;
        }
        let stat = hitung_statistik_waktu(&mut data, true).unwrap();
        assert_eq!(stat.jumlah_sampel, 1000);
        assert_eq!(stat.min_us, 1);
        assert_eq!(stat.maksimum_us, 1000);
        assert!((stat.median_us - 500.5).abs() < 1e-3);
        assert!((stat.p95_us - 950.05).abs() < 1e-2);
        assert!(stat.memenuhi_batas_waktu);
    }
}

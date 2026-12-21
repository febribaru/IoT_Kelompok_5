//! Klien Over-the-Air (OTA) Update Dual-Slot A/B & Rollback ESP32-S3 N16R8 (`#![no_std]`).
//!
//! **Tanggung Jawab Kelas 5A — OTA Client (PIC Febri, Chapter 10):**
//! - Mengimplementasikan 10 state wajib sesuai panduan dosen:
//!   `IDLE`, `OFFERED`, `DOWNLOADING`, `VERIFYING`, `READY_TO_BOOT`,
//!   `REBOOTING`, `SELF_TEST`, `CONFIRMED`, `FAILED`, `ROLLED_BACK`.
//! - Memvalidasi kontrak Manifes OTA dan paket `ota/chunk` sesuai Lampiran B.
//! - Menulis potongan Base64 secara **idempoten** (`offset = seq * chunk_size_byte`) hanya ke
//!   **slot pasif** (`ota_0` atau `ota_1`), menangani chunk duplikat maupun tidak berurutan.
//! - Memverifikasi SHA-256 setiap chunk dan SHA-256 seluruh binary firmware di Flash sebelum
//!   mengizinkan transisi ke `READY_TO_BOOT`.
//! - Menjalankan `SELF_TEST` pasca-boot (dengan penanda eksplisit substitusi tanpa sensor gas fisik/ADC
//!   yang menunggu persetujuan dosen) serta memicu rollback otomatis jika gagal atau timeout.
//! - Menghasilkan JSON Status OTA (16 field Lampiran B, `ts_sync: false` bila waktu belum sinkron)
//!   dan JSON ACK Chunk (4 field Lampiran B) tanpa alokasi heap.

use core::fmt::Write;
use heapless::String;

use crate::led_indicator::PengendaliLedOta;
use crate::ota_crypto::{Sha256Hasher, dekode_base64, hitung_sha256, urai_sha256_hex};

/// Versi skema kontrak JSON OTA v1.0 (`BEKU_V1.0`, selaras `ota/kontrak_ota_v1.0.md`).
pub const SCHEMA_VERSION_OTA: &str = "1.0";

/// Timestamp UTC epoch netral yang dipakai saat `ts_sync == false`.
pub const TS_BELUM_SINKRON_ISO: &str = "1970-01-01T00:00:00Z";

/// Ukuran sektor hapus NOR Flash pada ESP32-S3 N16R8 (4 KB = 4.096 byte).
pub const FLASH_SECTOR_SIZE_BYTE: u32 = 4096;

/// Kapasitas satu slot partisi aplikasi (`ota_0` / `ota_1`) sesuai `firmware/partisi.csv` (3 MB).
pub const UKURAN_SLOT_OTA_BYTE: u32 = 0x0030_0000;

/// Jumlah sektor 4 KB dalam satu slot 3 MB (`3.145.728 / 4.096 = 768` sektor).
pub const JUMLAH_SEKTOR_PER_SLOT: usize = (UKURAN_SLOT_OTA_BYTE / FLASH_SECTOR_SIZE_BYTE) as usize;

/// Ukuran maksimum satu potongan `chunk_size_byte` yang didukung di buffer statis (`4.096` byte).
pub const MAX_CHUNK_SIZE_BYTE: usize = 4096;

/// Jumlah maksimum chunk per kampanye OTA yang dilacak di bitmap statis (`8.192` chunk;
/// pada `chunk_size_byte = 512..4096` mencakup hingga seluruh 3 MB slot aplikasi).
pub const MAX_CHUNK_COUNT: u32 = 8192;
const BITMAP_CHUNK_WORDS: usize = (MAX_CHUNK_COUNT as usize) / 32; // 256 kata u32 = 1.024 byte
const BITMAP_SEKTOR_WORDS: usize = JUMLAH_SEKTOR_PER_SLOT / 32; // 24 kata u32 = 96 byte

/// Penanda eksplisit deviasi self-test tanpa sensor gas fisik/ADC yang membutuhkan persetujuan dosen.
pub const CATATAN_DEVIASI_SELF_TEST_SENSOR: &str =
    "substitusi_tanpa_sensor_fisik_menunggu_persetujuan_dosen";

/// Sepuluh state mesin keadaan OTA wajib dengan nama persis sesuai panduan dosen.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[allow(non_camel_case_types)]
pub enum StateOta {
    IDLE,
    OFFERED,
    DOWNLOADING,
    VERIFYING,
    READY_TO_BOOT,
    REBOOTING,
    SELF_TEST,
    CONFIRMED,
    FAILED,
    ROLLED_BACK,
}

impl StateOta {
    pub const fn sebagai_str(self) -> &'static str {
        match self {
            Self::IDLE => "IDLE",
            Self::OFFERED => "OFFERED",
            Self::DOWNLOADING => "DOWNLOADING",
            Self::VERIFYING => "VERIFYING",
            Self::READY_TO_BOOT => "READY_TO_BOOT",
            Self::REBOOTING => "REBOOTING",
            Self::SELF_TEST => "SELF_TEST",
            Self::CONFIRMED => "CONFIRMED",
            Self::FAILED => "FAILED",
            Self::ROLLED_BACK => "ROLLED_BACK",
        }
    }
}

/// Memeriksa apakah perpindahan dari `dari` menuju `ke` diizinkan oleh aturan mesin keadaan OTA.
pub const fn transisi_state_sah(dari: StateOta, ke: StateOta) -> bool {
    matches!(
        (dari, ke),
        // Jalur sukses normal:
        (StateOta::IDLE, StateOta::OFFERED)
            | (StateOta::CONFIRMED, StateOta::OFFERED)
            | (StateOta::CONFIRMED, StateOta::IDLE)
            | (StateOta::OFFERED, StateOta::DOWNLOADING)
            | (StateOta::DOWNLOADING, StateOta::VERIFYING)
            | (StateOta::VERIFYING, StateOta::READY_TO_BOOT)
            | (StateOta::READY_TO_BOOT, StateOta::REBOOTING)
            | (StateOta::REBOOTING, StateOta::SELF_TEST)
            | (StateOta::SELF_TEST, StateOta::CONFIRMED)
            // Jalur gagal sebelum firmware baru di-boot -> kembali ke IDLE:
            | (StateOta::IDLE, StateOta::FAILED)
            | (StateOta::CONFIRMED, StateOta::FAILED)
            | (StateOta::OFFERED, StateOta::FAILED)
            | (StateOta::DOWNLOADING, StateOta::FAILED)
            | (StateOta::VERIFYING, StateOta::FAILED)
            | (StateOta::READY_TO_BOOT, StateOta::FAILED)
            | (StateOta::FAILED, StateOta::IDLE)
            // Jalur gagal setelah firmware baru boot (self-test gagal / watchdog boot gagal):
            | (StateOta::SELF_TEST, StateOta::ROLLED_BACK)
            | (StateOta::REBOOTING, StateOta::ROLLED_BACK)
            | (StateOta::ROLLED_BACK, StateOta::IDLE)
    )
}

/// Slot partisi aplikasi A/B pada Flash 16 MB sesuai `firmware/partisi.csv`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SlotPartisiOta {
    /// Slot A: `ota_0` pada offset `0x0002_0000` (ukuran `0x0030_0000` / 3 MB).
    Ota0,
    /// Slot B: `ota_1` pada offset `0x0032_0000` (ukuran `0x0030_0000` / 3 MB).
    Ota1,
}

impl SlotPartisiOta {
    pub const fn offset_flash(self) -> u32 {
        match self {
            Self::Ota0 => 0x0002_0000,
            Self::Ota1 => 0x0032_0000,
        }
    }

    pub const fn ukuran_byte(self) -> u32 {
        UKURAN_SLOT_OTA_BYTE
    }

    pub const fn sebagai_str(self) -> &'static str {
        match self {
            Self::Ota0 => "ota_0",
            Self::Ota1 => "ota_1",
        }
    }

    /// Mengembalikan pasangan slot pasif yang menjadi tujuan penulisan OTA.
    pub const fn pasangan_pasif(self) -> Self {
        match self {
            Self::Ota0 => Self::Ota1,
            Self::Ota1 => Self::Ota0,
        }
    }
}

/// Status persetujuan substitusi self-test untuk kompatibilitas pelaporan Chapter 7.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StatusSelfTestOta {
    MenungguPersetujuanSubstitusiDosen,
    LulusPemeriksaanInternal,
    GagalWajibRollback,
}

/// Kontrak ringkas informasi OTA (kompatibel dengan Chapter 7 `main.rs`).
pub trait ManajerOta {
    fn slot_aktif(&self) -> SlotPartisiOta;
    fn status_self_test(&self) -> StatusSelfTestOta;
}

/// Stub ringan untuk mode diagnostik awal Chapter 7 sebelum klien OTA penuh dijalankan.
#[derive(Debug, Clone, Copy)]
pub struct StubOtaChapter7 {
    slot: SlotPartisiOta,
}

impl StubOtaChapter7 {
    pub const fn baru(slot: SlotPartisiOta) -> Self {
        Self { slot }
    }
}

impl ManajerOta for StubOtaChapter7 {
    fn slot_aktif(&self) -> SlotPartisiOta {
        self.slot
    }

    fn status_self_test(&self) -> StatusSelfTestOta {
        StatusSelfTestOta::MenungguPersetujuanSubstitusiDosen
    }
}

/// Encoding data potongan chunk pada Lampiran B.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum EncodingChunk {
    Base64,
}

/// Kontrak Manifes OTA sesuai Lampiran B panduan dosen (15 field wajib).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ManifesOta {
    pub schema_version: String<8>,
    pub campaign_id: String<64>,
    pub device_id: String<64>,
    pub ts: String<32>,
    pub fw_version: String<32>,
    pub fw_version_code: u32,
    pub fw_sha256: [u8; 32],
    pub fw_size_byte: u32,
    pub chunk_size_byte: u32,
    pub chunk_count: u32,
    pub chunk_encoding: EncodingChunk,
    pub min_fw_version_code: u32,
    pub allow_downgrade: bool,
    pub timeout_unduh_s: u32,
    pub timeout_self_test_s: u32,
}

/// Kontrak muatan `ota/chunk` sesuai Lampiran B panduan dosen (7 field wajib).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HeaderChunkOta {
    pub schema_version: String<8>,
    pub campaign_id: String<64>,
    pub device_id: String<64>,
    pub seq: u32,
    pub total: u32,
    pub chunk_sha256: [u8; 32],
}

/// Kontrak pesan Acknowledgement per chunk (`ota/ack`) sesuai Lampiran B.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AckChunkOta {
    pub campaign_id: String<64>,
    pub seq: u32,
    pub diterima: bool,
    pub chunk_hash_cocok: bool,
}

/// Kontrak pesan Status OTA (`ota/status`) sesuai Lampiran B (16 field wajib).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LaporanStatusOta {
    pub schema_version: String<8>,
    pub device_id: String<64>,
    pub msg_id: u32,
    /// UTC ISO 8601; bernilai `"1970-01-01T00:00:00Z"` ketika `ts_sync == false`.
    pub ts: String<32>,
    pub ts_sync: bool,
    pub uptime_ms: u64,
    pub campaign_id: String<64>,
    pub state: StateOta,
    pub state_sebelumnya: StateOta,
    pub alasan: String<64>,
    pub chunk_diterima: u32,
    pub chunk_total: u32,
    pub fw_version_berjalan: String<32>,
    pub fw_version_sasaran: String<32>,
    pub slot_aktif: SlotPartisiOta,
    pub slot_sasaran: SlotPartisiOta,
}

/// Hasil pemeriksaan komponen `SELF_TEST` setelah firmware baru di-boot.
///
/// **Penting:** Penggantian uji sensor gas fisik/ADC dengan pemeriksaan kesehatan board,
/// partisi Flash, LED, inferensi vektor acuan, dan publikasi MQTT ditandai sebagai deviasi
/// yang memerlukan persetujuan dosen.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct HasilPemeriksaanSelfTest {
    pub startup_perangkat_ok: bool,
    pub partisi_dan_flash_ok: bool,
    pub indikator_led_ok: bool,
    pub inferensi_vektor_acuan_ok: bool,
    pub wifi_mqtt_publikasi_ok: bool,
    pub substitusi_sensor_disetujui_dosen: bool,
}

impl HasilPemeriksaanSelfTest {
    /// Memeriksa apakah seluruh syarat wajib self-test terpenuhi untuk mengirim `CONFIRMED`.
    pub const fn lulus_semua(&self) -> Result<(), &'static str> {
        if !self.startup_perangkat_ok {
            return Err("self_test_startup_gagal");
        }
        if !self.partisi_dan_flash_ok {
            return Err("self_test_flash_partisi_gagal");
        }
        if !self.indikator_led_ok {
            return Err("self_test_led_gagal");
        }
        if !self.inferensi_vektor_acuan_ok {
            return Err("self_test_inferensi_acuan_gagal");
        }
        if !self.wifi_mqtt_publikasi_ok {
            return Err("self_test_wifi_mqtt_gagal");
        }
        if !self.substitusi_sensor_disetujui_dosen {
            return Err("menunggu_persetujuan_dosen_substitusi_sensor");
        }
        Ok(())
    }
}

/// Galat pada operasi penyimpanan Flash atau transisi mesin keadaan OTA.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OtaError {
    TransisiTidakSah { dari: StateOta, ke: StateOta },
    PelanggaranTulisSlotAktif,
    OffsetDiluarSlot,
    AlignmentFlashTidakValid,
    GagalOperasiFlash,
    FormatJsonTidakValid,
    BufferFormatPenuh,
}

/// Kontrak perangkat penyimpanan Flash A/B & `otadata` bootloader.
pub trait PenyimpananFlashOta {
    /// Mengembalikan slot partisi yang saat ini sedang dieksekusi oleh CPU.
    fn slot_aktif_berjalan(&self) -> SlotPartisiOta;

    /// Menghapus satu sektor 4 KB (`indeks_sektor * 4096`) pada `slot_pasif`.
    /// Wajib menolak apabila `slot_pasif == self.slot_aktif_berjalan()`.
    fn hapus_sektor_pasif(
        &mut self,
        slot_pasif: SlotPartisiOta,
        indeks_sektor: u32,
    ) -> Result<(), OtaError>;

    /// Menulis data biner pada `offset` relatif di dalam `slot_pasif`.
    /// Wajib menolak apabila `slot_pasif == self.slot_aktif_berjalan()`.
    fn tulis_data_pasif(
        &mut self,
        slot_pasif: SlotPartisiOta,
        offset: u32,
        data: &[u8],
    ) -> Result<(), OtaError>;

    /// Membaca kembali data dari `slot_pasif` untuk verifikasi penuh SHA-256 sebelum boot.
    fn baca_data_pasif(
        &mut self,
        slot_pasif: SlotPartisiOta,
        offset: u32,
        out: &mut [u8],
    ) -> Result<(), OtaError>;

    /// Menandai `slot_sasaran` di `otadata` sebagai kandidat boot berikutnya (`OtaImageState::New`).
    fn aktifkan_slot_berikutnya(&mut self, slot_sasaran: SlotPartisiOta) -> Result<(), OtaError>;

    /// Menandai firmware pada slot yang baru di-boot sebagai terkonfirmasi (`OtaImageState::Valid`).
    fn konfirmasi_slot_berjalan(&mut self) -> Result<(), OtaError>;

    /// Membatalkan slot yang gagal `SELF_TEST` (`OtaImageState::Invalid`) dan memulihkan slot lama.
    fn batalkan_dan_pulihkan_slot_lama(&mut self) -> Result<SlotPartisiOta, OtaError>;
}

/// Mesin keadaan penuh Klien OTA Kelas 5A (ESP32-S3 `#![no_std]`).
pub struct KlienOta<'a> {
    device_id: String<64>,
    fw_version_berjalan: String<32>,
    fw_version_code_berjalan: u32,
    slot_aktif: SlotPartisiOta,
    slot_sasaran: SlotPartisiOta,
    state: StateOta,
    state_sebelumnya: StateOta,
    msg_seq: u32,
    manifes_aktif: Option<ManifesOta>,
    waktu_mulai_unduh_ms: u64,
    waktu_mulai_self_test_ms: u64,
    chunk_diterima: u32,
    bitmap_chunk: [u32; BITMAP_CHUNK_WORDS],
    bitmap_sektor_terhapus: [u32; BITMAP_SEKTOR_WORDS],
    buf_chunk_biner: [u8; MAX_CHUNK_SIZE_BYTE],
    led: PengendaliLedOta<'a>,
}

impl<'a> KlienOta<'a> {
    /// Membuat klien OTA dalam kondisi boot normal (`IDLE`) pada firmware yang telah terkonfirmasi.
    pub fn baru(
        device_id: &str,
        fw_version_berjalan: &str,
        fw_version_code_berjalan: u32,
        slot_aktif: SlotPartisiOta,
        tabel_versi_led: &'a [crate::led_indicator::EntriWarnaVersi<'a>],
    ) -> Self {
        let mut dev_id = String::new();
        let _ = dev_id.push_str(device_id);
        let mut fw_ver = String::new();
        let _ = fw_ver.push_str(fw_version_berjalan);

        Self {
            device_id: dev_id,
            fw_version_berjalan: fw_ver,
            fw_version_code_berjalan,
            slot_aktif,
            slot_sasaran: slot_aktif.pasangan_pasif(),
            state: StateOta::IDLE,
            state_sebelumnya: StateOta::IDLE,
            msg_seq: 0,
            manifes_aktif: None,
            waktu_mulai_unduh_ms: 0,
            waktu_mulai_self_test_ms: 0,
            chunk_diterima: 0,
            bitmap_chunk: [0; BITMAP_CHUNK_WORDS],
            bitmap_sektor_terhapus: [0; BITMAP_SEKTOR_WORDS],
            buf_chunk_biner: [0; MAX_CHUNK_SIZE_BYTE],
            led: PengendaliLedOta::baru_terkonfirmasi(tabel_versi_led, fw_version_code_berjalan),
        }
    }

    pub const fn state(&self) -> StateOta {
        self.state
    }

    pub const fn state_sebelumnya(&self) -> StateOta {
        self.state_sebelumnya
    }

    pub const fn slot_aktif(&self) -> SlotPartisiOta {
        self.slot_aktif
    }

    pub const fn slot_sasaran(&self) -> SlotPartisiOta {
        self.slot_sasaran
    }

    pub const fn fw_version_code_berjalan(&self) -> u32 {
        self.fw_version_code_berjalan
    }

    pub fn fw_version_berjalan(&self) -> &str {
        self.fw_version_berjalan.as_str()
    }

    pub const fn chunk_diterima(&self) -> u32 {
        self.chunk_diterima
    }

    pub fn pengendali_led(&mut self) -> &mut PengendaliLedOta<'a> {
        &mut self.led
    }

    fn pindah_state(
        &mut self,
        target: StateOta,
        alasan: &str,
        uptime_ms: u64,
    ) -> Result<LaporanStatusOta, OtaError> {
        if !transisi_state_sah(self.state, target) {
            return Err(OtaError::TransisiTidakSah {
                dari: self.state,
                ke: target,
            });
        }
        self.state_sebelumnya = self.state;
        self.state = target;
        Ok(self.buat_laporan_status(alasan, uptime_ms, None))
    }

    fn buat_laporan_status(
        &mut self,
        alasan: &str,
        uptime_ms: u64,
        ts_tersinkron: Option<&str>,
    ) -> LaporanStatusOta {
        self.msg_seq = self.msg_seq.wrapping_add(1);
        let mut alasan_s = String::new();
        let _ = alasan_s.push_str(alasan);

        let (camp_id, chunk_tot, ver_sasaran) = match &self.manifes_aktif {
            Some(m) => (m.campaign_id.clone(), m.chunk_count, m.fw_version.clone()),
            None => (String::new(), 0, String::new()),
        };

        let mut schema_ver = String::new();
        let _ = schema_ver.push_str(SCHEMA_VERSION_OTA);

        let mut ts_s = String::new();
        let ts_sync = match ts_tersinkron {
            Some(t) if !t.is_empty() => {
                let _ = ts_s.push_str(t);
                true
            }
            _ => {
                let _ = ts_s.push_str(TS_BELUM_SINKRON_ISO);
                false
            }
        };

        LaporanStatusOta {
            schema_version: schema_ver,
            device_id: self.device_id.clone(),
            msg_id: self.msg_seq,
            ts: ts_s,
            ts_sync,
            uptime_ms,
            campaign_id: camp_id,
            state: self.state,
            state_sebelumnya: self.state_sebelumnya,
            alasan: alasan_s,
            chunk_diterima: self.chunk_diterima,
            chunk_total: chunk_tot,
            fw_version_berjalan: self.fw_version_berjalan.clone(),
            fw_version_sasaran: ver_sasaran,
            slot_aktif: self.slot_aktif,
            slot_sasaran: self.slot_sasaran,
        }
    }

    fn gagal_dan_kembali_idle(
        &mut self,
        alasan: &str,
        uptime_ms: u64,
    ) -> Result<(LaporanStatusOta, LaporanStatusOta), OtaError> {
        self.led.tandai_gagal_pra_boot(uptime_ms);
        let st_failed = self.pindah_state(StateOta::FAILED, alasan, uptime_ms)?;
        // Reset state unduhan sementara tanpa mengubah slot_aktif maupun firmware berjalan!
        self.chunk_diterima = 0;
        self.bitmap_chunk.fill(0);
        self.bitmap_sektor_terhapus.fill(0);
        self.manifes_aktif = None;
        let st_idle = self.pindah_state(StateOta::IDLE, "pulih_ke_idle", uptime_ms)?;
        Ok((st_failed, st_idle))
    }

    /// Menerima dan memvalidasi Manifes OTA Lampiran B.
    ///
    /// - Jika valid: berpindah `IDLE/CONFIRMED -> OFFERED -> DOWNLOADING`.
    /// - Jika tidak valid (mis. `versi_turun`, `device_id_tidak_cocok`, ukuran melebihi slot):
    ///   berpindah `-> FAILED` (dengan alasan jelas) lalu `FAILED -> IDLE` tanpa menyentuh slot aktif.
    pub fn terima_manifes(
        &mut self,
        manifes: ManifesOta,
        flash: &PenyimpananFlashOta_<'_>,
        uptime_ms: u64,
    ) -> Result<(LaporanStatusOta, LaporanStatusOta), OtaError> {
        let _ = flash;
        if !matches!(self.state, StateOta::IDLE | StateOta::CONFIRMED) {
            return Err(OtaError::TransisiTidakSah {
                dari: self.state,
                ke: StateOta::OFFERED,
            });
        }

        self.slot_sasaran = self.slot_aktif.pasangan_pasif();
        self.manifes_aktif = Some(manifes.clone());
        let st_offered = self.pindah_state(StateOta::OFFERED, "manifes_diterima", uptime_ms)?;

        if let Err(alasan_tolak) = self.validasi_manifes(&manifes) {
            let (st_failed, _st_idle) = self.gagal_dan_kembali_idle(alasan_tolak, uptime_ms)?;
            return Ok((st_offered, st_failed));
        }

        self.chunk_diterima = 0;
        self.bitmap_chunk.fill(0);
        self.bitmap_sektor_terhapus.fill(0);
        self.waktu_mulai_unduh_ms = uptime_ms;
        self.led.mulai_proses_ota(uptime_ms);

        let st_dl = self.pindah_state(StateOta::DOWNLOADING, "siap_unduh_chunk", uptime_ms)?;
        Ok((st_offered, st_dl))
    }

    fn validasi_manifes(&self, m: &ManifesOta) -> Result<(), &'static str> {
        if m.schema_version.as_str() != SCHEMA_VERSION_OTA {
            return Err("schema_version_tidak_didukung");
        }
        if m.campaign_id.is_empty() || m.fw_version.is_empty() {
            return Err("manifes_field_kosong");
        }
        if m.device_id.as_str() != self.device_id.as_str() {
            return Err("device_id_tidak_cocok");
        }
        if self.fw_version_code_berjalan < m.min_fw_version_code {
            return Err("dibawah_versi_minimum");
        }
        if !m.allow_downgrade {
            if m.fw_version_code < self.fw_version_code_berjalan {
                return Err("versi_turun");
            }
            if m.fw_version_code == self.fw_version_code_berjalan {
                return Err("versi_sama");
            }
        }
        if m.fw_size_byte == 0 || m.fw_size_byte > UKURAN_SLOT_OTA_BYTE {
            return Err("ukuran_melebihi_slot");
        }
        if m.chunk_size_byte == 0
            || (m.chunk_size_byte as usize) > MAX_CHUNK_SIZE_BYTE
            || (m.chunk_size_byte % 4 != 0)
        {
            return Err("ukuran_chunk_tidak_valid");
        }
        let hitung_chunk = m.fw_size_byte.div_ceil(m.chunk_size_byte);
        if m.chunk_count == 0 || m.chunk_count > MAX_CHUNK_COUNT || m.chunk_count != hitung_chunk {
            return Err("jumlah_chunk_tidak_sesuai");
        }
        if m.timeout_unduh_s == 0 || m.timeout_self_test_s == 0 {
            return Err("timeout_manifes_tidak_valid");
        }
        Ok(())
    }

    /// Memeriksa apakah durasi unduhan pada state `DOWNLOADING` telah melewati `timeout_unduh_s`.
    pub fn periksa_timeout_unduh(
        &mut self,
        uptime_ms: u64,
    ) -> Result<Option<(LaporanStatusOta, LaporanStatusOta)>, OtaError> {
        if self.state != StateOta::DOWNLOADING {
            return Ok(None);
        }
        let batas_ms = match &self.manifes_aktif {
            Some(m) => (m.timeout_unduh_s as u64) * 1_000,
            None => return Ok(None),
        };
        if uptime_ms.saturating_sub(self.waktu_mulai_unduh_ms) >= batas_ms {
            let (st_failed, st_idle) = self.gagal_dan_kembali_idle("timeout_unduh", uptime_ms)?;
            return Ok(Some((st_failed, st_idle)));
        }
        Ok(None)
    }

    /// Menerima satu paket `ota/chunk`, memvalidasi Base64 + SHA-256 per chunk, dan menulis secara
    /// **idempoten** ke `offset = seq * chunk_size_byte` pada slot pasif.
    ///
    /// Apabila seluruh chunk telah lengkap, otomatis melanjutkan ke `VERIFYING`, menghitung
    /// SHA-256 seluruh binary di slot pasif, dan berpindah ke `READY_TO_BOOT` (atau `FAILED` jika hash salah).
    pub fn terima_chunk<F: PenyimpananFlashOta>(
        &mut self,
        hdr: &HeaderChunkOta,
        data_base64: &str,
        flash: &mut F,
        uptime_ms: u64,
    ) -> Result<
        (
            AckChunkOta,
            Option<LaporanStatusOta>,
            Option<LaporanStatusOta>,
        ),
        OtaError,
    > {
        if self.state != StateOta::DOWNLOADING {
            return Err(OtaError::TransisiTidakSah {
                dari: self.state,
                ke: StateOta::DOWNLOADING,
            });
        }

        // Pastikan slot aktif tidak pernah sama dengan slot sasaran.
        if flash.slot_aktif_berjalan() == self.slot_sasaran {
            return Err(OtaError::PelanggaranTulisSlotAktif);
        }

        let manifes = match &self.manifes_aktif {
            Some(m) => m.clone(),
            None => {
                return Err(OtaError::TransisiTidakSah {
                    dari: self.state,
                    ke: StateOta::FAILED,
                });
            }
        };

        // Validasi metadata chunk
        if hdr.schema_version.as_str() != SCHEMA_VERSION_OTA
            || hdr.campaign_id != manifes.campaign_id
            || hdr.device_id != self.device_id
            || hdr.total != manifes.chunk_count
            || hdr.seq >= manifes.chunk_count
        {
            let ack = AckChunkOta {
                campaign_id: hdr.campaign_id.clone(),
                seq: hdr.seq,
                diterima: false,
                chunk_hash_cocok: false,
            };
            return Ok((ack, None, None));
        }

        let len_biner = match dekode_base64(data_base64, &mut self.buf_chunk_biner) {
            Ok(n) => n,
            Err(_) => {
                let ack = AckChunkOta {
                    campaign_id: hdr.campaign_id.clone(),
                    seq: hdr.seq,
                    diterima: false,
                    chunk_hash_cocok: false,
                };
                return Ok((ack, None, None));
            }
        };

        // Validasi ukuran byte chunk (chunk terakhir boleh lebih pendek sesuai sisa fw_size_byte).
        let ukuran_diharapkan = if hdr.seq + 1 == manifes.chunk_count {
            (manifes.fw_size_byte - (hdr.seq * manifes.chunk_size_byte)) as usize
        } else {
            manifes.chunk_size_byte as usize
        };

        if len_biner != ukuran_diharapkan {
            let ack = AckChunkOta {
                campaign_id: hdr.campaign_id.clone(),
                seq: hdr.seq,
                diterima: false,
                chunk_hash_cocok: false,
            };
            return Ok((ack, None, None));
        }

        // Validasi SHA-256 chunk
        let digest_chunk = hitung_sha256(&self.buf_chunk_biner[..len_biner]);
        if digest_chunk != hdr.chunk_sha256 {
            let ack = AckChunkOta {
                campaign_id: hdr.campaign_id.clone(),
                seq: hdr.seq,
                diterima: false,
                chunk_hash_cocok: false,
            };
            return Ok((ack, None, None));
        }

        // Cek apakah chunk ini sudah pernah diterima sebelumnya (idempotensi chunk duplikat T-OTA-07).
        let kata_idx = (hdr.seq as usize) / 32;
        let bit_mask = 1_u32 << ((hdr.seq as usize) % 32);
        let sudah_ada = (self.bitmap_chunk[kata_idx] & bit_mask) != 0;

        if !sudah_ada {
            // Hitung offset idempoten: offset = seq * chunk_size_byte (TIDAK bergantung urutan datang!).
            let offset = hdr.seq * manifes.chunk_size_byte;
            let akhir = offset + (len_biner as u32);
            let sektor_awal = offset / FLASH_SECTOR_SIZE_BYTE;
            let sektor_akhir = (akhir.saturating_sub(1)) / FLASH_SECTOR_SIZE_BYTE;

            // Hapus setiap sektor 4 KB paling banyak SATU kali per kampanye agar chunk out-of-order
            // di dalam sektor 4 KB yang sama tidak menghapus chunk tetangga yang sudah ditulis!
            for sek in sektor_awal..=sektor_akhir {
                let sw = (sek as usize) / 32;
                let sb = 1_u32 << ((sek as usize) % 32);
                if (self.bitmap_sektor_terhapus[sw] & sb) == 0 {
                    flash.hapus_sektor_pasif(self.slot_sasaran, sek)?;
                    self.bitmap_sektor_terhapus[sw] |= sb;
                }
            }

            flash.tulis_data_pasif(
                self.slot_sasaran,
                offset,
                &self.buf_chunk_biner[..len_biner],
            )?;

            self.bitmap_chunk[kata_idx] |= bit_mask;
            self.chunk_diterima += 1;
        }

        let ack = AckChunkOta {
            campaign_id: hdr.campaign_id.clone(),
            seq: hdr.seq,
            diterima: true,
            chunk_hash_cocok: true,
        };

        // Apabila seluruh chunk sudah lengkap, lanjutkan otomatis ke VERIFYING -> READY_TO_BOOT / FAILED.
        if self.chunk_diterima == manifes.chunk_count {
            let st_verifying =
                self.pindah_state(StateOta::VERIFYING, "semua_chunk_lengkap", uptime_ms)?;
            let cocok = self.verifikasi_sha256_slot_pasif(&manifes, flash)?;
            if cocok {
                let st_ready =
                    self.pindah_state(StateOta::READY_TO_BOOT, "sha256_firmware_cocok", uptime_ms)?;
                return Ok((ack, Some(st_verifying), Some(st_ready)));
            } else {
                let (st_failed, _st_idle) =
                    self.gagal_dan_kembali_idle("hash_firmware_salah", uptime_ms)?;
                return Ok((ack, Some(st_verifying), Some(st_failed)));
            }
        }

        Ok((ack, None, None))
    }

    fn verifikasi_sha256_slot_pasif<F: PenyimpananFlashOta>(
        &mut self,
        manifes: &ManifesOta,
        flash: &mut F,
    ) -> Result<bool, OtaError> {
        let mut hasher = Sha256Hasher::baru();
        let mut sisa = manifes.fw_size_byte as usize;
        let mut offset = 0_u32;
        let mut buf_baca = [0_u8; 512];

        while sisa > 0 {
            let ambil = sisa.min(buf_baca.len());
            flash.baca_data_pasif(self.slot_sasaran, offset, &mut buf_baca[..ambil])?;
            hasher.perbarui(&buf_baca[..ambil]);
            offset += ambil as u32;
            sisa -= ambil;
        }

        let digest_akhir = hasher.selesaikan();
        Ok(digest_akhir == manifes.fw_sha256)
    }

    /// Menjadwalkan boot ke slot pasif yang sudah terverifikasi (`READY_TO_BOOT -> REBOOTING`).
    pub fn mulai_reboot_ke_firmware_baru<F: PenyimpananFlashOta>(
        &mut self,
        flash: &mut F,
        uptime_ms: u64,
    ) -> Result<LaporanStatusOta, OtaError> {
        if self.state != StateOta::READY_TO_BOOT {
            return Err(OtaError::TransisiTidakSah {
                dari: self.state,
                ke: StateOta::REBOOTING,
            });
        }
        flash.aktifkan_slot_berikutnya(self.slot_sasaran)?;
        self.pindah_state(StateOta::REBOOTING, "boot_ke_slot_sasaran", uptime_ms)
    }

    /// Dipanggil ketika sistem menyala pada firmware baru yang berstatus `PendingVerify` (`REBOOTING -> SELF_TEST`).
    pub fn masuki_fase_self_test_pasca_boot(
        &mut self,
        slot_baru_aktif: SlotPartisiOta,
        fw_version_baru: &str,
        fw_version_code_baru: u32,
        version_code_lama: u32,
        uptime_ms: u64,
    ) -> Result<LaporanStatusOta, OtaError> {
        if self.state != StateOta::REBOOTING {
            self.state = StateOta::REBOOTING;
        }
        self.slot_aktif = slot_baru_aktif;
        self.slot_sasaran = slot_baru_aktif;
        self.fw_version_berjalan.clear();
        let _ = self.fw_version_berjalan.push_str(fw_version_baru);
        self.fw_version_code_berjalan = fw_version_code_baru;
        self.waktu_mulai_self_test_ms = uptime_ms;

        // Pastikan LED berkedip kuning dan TIDAK menampilkan warna versi baru secara stabil!
        let _ = version_code_lama;
        self.led.mulai_self_test(uptime_ms);

        self.pindah_state(StateOta::SELF_TEST, "menjalankan_self_test", uptime_ms)
    }

    /// Mengevaluasi hasil `SELF_TEST` atau batas waktu `timeout_self_test_s`.
    ///
    /// - Jika lulus semua: memanggil `konfirmasi_slot_berjalan`, berpindah `SELF_TEST -> CONFIRMED`,
    ///   dan memicu LED berkedip 3x warna versi baru lalu stabil di warna versi baru.
    /// - Jika salah satu gagal atau timeout: memicu rollback ke slot & versi lama (`SELF_TEST -> ROLLED_BACK`),
    ///   serta memicu LED berkedip merah 3x lalu kembali stabil di warna versi lama.
    pub fn selesaikan_self_test<F: PenyimpananFlashOta>(
        &mut self,
        hasil: &HasilPemeriksaanSelfTest,
        fw_version_lama: &str,
        fw_version_code_lama: u32,
        flash: &mut F,
        uptime_ms: u64,
    ) -> Result<LaporanStatusOta, OtaError> {
        if self.state != StateOta::SELF_TEST {
            return Err(OtaError::TransisiTidakSah {
                dari: self.state,
                ke: StateOta::CONFIRMED,
            });
        }

        let batas_ms = self
            .manifes_aktif
            .as_ref()
            .map(|m| (m.timeout_self_test_s as u64) * 1_000)
            .unwrap_or(30_000);

        if uptime_ms.saturating_sub(self.waktu_mulai_self_test_ms) >= batas_ms {
            return self.eksekusi_rollback(
                "timeout_self_test",
                fw_version_lama,
                fw_version_code_lama,
                flash,
                uptime_ms,
            );
        }

        match hasil.lulus_semua() {
            Ok(()) => {
                flash.konfirmasi_slot_berjalan()?;
                self.led
                    .tandai_ota_confirmed(self.fw_version_code_berjalan, uptime_ms);
                self.pindah_state(StateOta::CONFIRMED, "self_test_lulus", uptime_ms)
            }
            Err(alasan_gagal) => self.eksekusi_rollback(
                alasan_gagal,
                fw_version_lama,
                fw_version_code_lama,
                flash,
                uptime_ms,
            ),
        }
    }

    /// Menangani pemulihan setelah bootloader/watchdog membatalkan firmware baru yang gagal boot (`T-OTA-05`).
    pub fn laporkan_pemulihan_watchdog_gagal_boot<F: PenyimpananFlashOta>(
        &mut self,
        fw_version_lama: &str,
        fw_version_code_lama: u32,
        flash: &mut F,
        uptime_ms: u64,
    ) -> Result<LaporanStatusOta, OtaError> {
        if !matches!(self.state, StateOta::REBOOTING | StateOta::SELF_TEST) {
            return Err(OtaError::TransisiTidakSah {
                dari: self.state,
                ke: StateOta::ROLLED_BACK,
            });
        }
        self.eksekusi_rollback(
            "watchdog_gagal_boot",
            fw_version_lama,
            fw_version_code_lama,
            flash,
            uptime_ms,
        )
    }

    fn eksekusi_rollback<F: PenyimpananFlashOta>(
        &mut self,
        alasan: &str,
        fw_version_lama: &str,
        fw_version_code_lama: u32,
        flash: &mut F,
        uptime_ms: u64,
    ) -> Result<LaporanStatusOta, OtaError> {
        let slot_pulih = flash.batalkan_dan_pulihkan_slot_lama()?;
        self.slot_aktif = slot_pulih;
        self.fw_version_berjalan.clear();
        let _ = self.fw_version_berjalan.push_str(fw_version_lama);
        self.fw_version_code_berjalan = fw_version_code_lama;
        self.led.tandai_rollback(fw_version_code_lama, uptime_ms);
        self.pindah_state(StateOta::ROLLED_BACK, alasan, uptime_ms)
    }
}

/// Alias placeholder referensi ringan apabila `terima_manifes` tidak memutasi Flash.
pub struct PenyimpananFlashOta_<'a>(pub core::marker::PhantomData<&'a ()>);
impl PenyimpananFlashOta_<'_> {
    pub const fn kosong() -> Self {
        Self(core::marker::PhantomData)
    }
}

// ============================================================================
// Pemformat & Pengurai JSON Kontrak Lampiran B (`#![no_std]`, Tanpa Heap)
// ============================================================================

/// Memformat [`LaporanStatusOta`] ke JSON sesuai 16 field wajib Lampiran B + 9 field bersama `BEKU_V1.0`.
pub fn format_json_status_ota(s: &LaporanStatusOta) -> Result<String<768>, OtaError> {
    let mut out: String<768> = String::new();
    write!(
        &mut out,
        "{{\"schema_version\":\"{}\",\"device_id\":\"{}\",\"msg_id\":\"ota-{}-{}-{}\",\"ts\":\"{}\",\"ts_sync\":{},\"uptime_ms\":{},\"fw_version\":\"{}\",\"mode\":\"replay\",\"synthetic\":false,\"campaign_id\":\"{}\",\"state\":\"{}\",\"state_sebelumnya\":\"{}\",\"alasan\":\"{}\",\"chunk_diterima\":{},\"chunk_total\":{},\"fw_version_berjalan\":\"{}\",\"fw_version_sasaran\":\"{}\",\"slot_aktif\":\"{}\",\"slot_sasaran\":\"{}\"}}",
        s.schema_version,
        s.device_id,
        s.campaign_id,
        s.state.sebagai_str(),
        s.msg_id,
        s.ts,
        s.ts_sync,
        s.uptime_ms,
        s.fw_version_berjalan,
        s.campaign_id,
        s.state.sebagai_str(),
        s.state_sebelumnya.sebagai_str(),
        s.alasan,
        s.chunk_diterima,
        s.chunk_total,
        s.fw_version_berjalan,
        s.fw_version_sasaran,
        s.slot_aktif.sebagai_str(),
        s.slot_sasaran.sebagai_str(),
    )
    .map_err(|_| OtaError::BufferFormatPenuh)?;
    Ok(out)
}

/// Memformat [`AckChunkOta`] ke JSON sesuai 4 field wajib Lampiran B.
pub fn format_json_ack_chunk(ack: &AckChunkOta) -> Result<String<256>, OtaError> {
    let mut out: String<256> = String::new();
    write!(
        &mut out,
        "{{\"campaign_id\":\"{}\",\"seq\":{},\"diterima\":{},\"chunk_hash_cocok\":{}}}",
        ack.campaign_id, ack.seq, ack.diterima, ack.chunk_hash_cocok
    )
    .map_err(|_| OtaError::BufferFormatPenuh)?;
    Ok(out)
}

fn ekstrak_nilai_json_mentah<'a>(json: &'a str, kunci: &str) -> Option<&'a str> {
    let mut pola: String<48> = String::new();
    let _ = write!(&mut pola, "\"{}\"", kunci);
    let pos_kunci = json.find(pola.as_str())?;
    let setelah_kunci = &json[pos_kunci + pola.len()..];
    let pos_titik_dua = setelah_kunci.find(':')?;
    let sisa = setelah_kunci[pos_titik_dua + 1..].trim_start();

    if let Some(isi_kutip) = sisa.strip_prefix('"') {
        let akhir = isi_kutip.find('"')?;
        Some(&isi_kutip[..akhir])
    } else {
        let akhir = sisa
            .find(|c: char| c == ',' || c == '}' || c.is_whitespace())
            .unwrap_or(sisa.len());
        Some(&sisa[..akhir])
    }
}

/// Mengurai JSON Manifes OTA Lampiran B secara `#![no_std]` tanpa `serde_json` / alokasi heap.
pub fn urai_manifes_json(json: &str) -> Result<ManifesOta, OtaError> {
    let mut schema_version = String::new();
    schema_version
        .push_str(
            ekstrak_nilai_json_mentah(json, "schema_version")
                .ok_or(OtaError::FormatJsonTidakValid)?,
        )
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let mut campaign_id = String::new();
    campaign_id
        .push_str(
            ekstrak_nilai_json_mentah(json, "campaign_id").ok_or(OtaError::FormatJsonTidakValid)?,
        )
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let mut device_id = String::new();
    device_id
        .push_str(
            ekstrak_nilai_json_mentah(json, "device_id").ok_or(OtaError::FormatJsonTidakValid)?,
        )
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let mut ts = String::new();
    ts.push_str(ekstrak_nilai_json_mentah(json, "ts").ok_or(OtaError::FormatJsonTidakValid)?)
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let mut fw_version = String::new();
    fw_version
        .push_str(
            ekstrak_nilai_json_mentah(json, "fw_version").ok_or(OtaError::FormatJsonTidakValid)?,
        )
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let fw_version_code: u32 = ekstrak_nilai_json_mentah(json, "fw_version_code")
        .ok_or(OtaError::FormatJsonTidakValid)?
        .parse()
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let fw_sha256 = urai_sha256_hex(
        ekstrak_nilai_json_mentah(json, "fw_sha256").ok_or(OtaError::FormatJsonTidakValid)?,
    )
    .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let fw_size_byte: u32 = ekstrak_nilai_json_mentah(json, "fw_size_byte")
        .ok_or(OtaError::FormatJsonTidakValid)?
        .parse()
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let chunk_size_byte: u32 = ekstrak_nilai_json_mentah(json, "chunk_size_byte")
        .ok_or(OtaError::FormatJsonTidakValid)?
        .parse()
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let chunk_count: u32 = ekstrak_nilai_json_mentah(json, "chunk_count")
        .ok_or(OtaError::FormatJsonTidakValid)?
        .parse()
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let enc_str =
        ekstrak_nilai_json_mentah(json, "chunk_encoding").ok_or(OtaError::FormatJsonTidakValid)?;
    let chunk_encoding = if enc_str.eq_ignore_ascii_case("base64") {
        EncodingChunk::Base64
    } else {
        return Err(OtaError::FormatJsonTidakValid);
    };

    let min_fw_version_code: u32 = ekstrak_nilai_json_mentah(json, "min_fw_version_code")
        .ok_or(OtaError::FormatJsonTidakValid)?
        .parse()
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let allow_str =
        ekstrak_nilai_json_mentah(json, "allow_downgrade").ok_or(OtaError::FormatJsonTidakValid)?;
    let allow_downgrade = match allow_str {
        "true" => true,
        "false" => false,
        _ => return Err(OtaError::FormatJsonTidakValid),
    };

    let timeout_unduh_s: u32 = ekstrak_nilai_json_mentah(json, "timeout_unduh_s")
        .ok_or(OtaError::FormatJsonTidakValid)?
        .parse()
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let timeout_self_test_s: u32 = ekstrak_nilai_json_mentah(json, "timeout_self_test_s")
        .ok_or(OtaError::FormatJsonTidakValid)?
        .parse()
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    Ok(ManifesOta {
        schema_version,
        campaign_id,
        device_id,
        ts,
        fw_version,
        fw_version_code,
        fw_sha256,
        fw_size_byte,
        chunk_size_byte,
        chunk_count,
        chunk_encoding,
        min_fw_version_code,
        allow_downgrade,
        timeout_unduh_s,
        timeout_self_test_s,
    })
}

/// Mengurai JSON paket `ota/chunk` Lampiran B secara `#![no_std]`, mengembalikan header dan slice `&str` Base64.
pub fn urai_chunk_json(json: &str) -> Result<(HeaderChunkOta, &str), OtaError> {
    let mut schema_version = String::new();
    schema_version
        .push_str(
            ekstrak_nilai_json_mentah(json, "schema_version")
                .ok_or(OtaError::FormatJsonTidakValid)?,
        )
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let mut campaign_id = String::new();
    campaign_id
        .push_str(
            ekstrak_nilai_json_mentah(json, "campaign_id").ok_or(OtaError::FormatJsonTidakValid)?,
        )
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let mut device_id = String::new();
    device_id
        .push_str(
            ekstrak_nilai_json_mentah(json, "device_id").ok_or(OtaError::FormatJsonTidakValid)?,
        )
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let seq: u32 = ekstrak_nilai_json_mentah(json, "seq")
        .ok_or(OtaError::FormatJsonTidakValid)?
        .parse()
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let total: u32 = ekstrak_nilai_json_mentah(json, "total")
        .ok_or(OtaError::FormatJsonTidakValid)?
        .parse()
        .map_err(|_| OtaError::FormatJsonTidakValid)?;

    let data_b64 = ekstrak_nilai_json_mentah(json, "data").ok_or(OtaError::FormatJsonTidakValid)?;

    let chunk_sha256 = urai_sha256_hex(
        ekstrak_nilai_json_mentah(json, "chunk_sha256").ok_or(OtaError::FormatJsonTidakValid)?,
    )
    .map_err(|_| OtaError::FormatJsonTidakValid)?;

    Ok((
        HeaderChunkOta {
            schema_version,
            campaign_id,
            device_id,
            seq,
            total,
            chunk_sha256,
        },
        data_b64,
    ))
}

// ============================================================================
// Implementasi Adapter Hardware `esp-storage` + `esp-bootloader-esp-idf`
// ============================================================================

#[cfg(target_arch = "xtensa")]
pub struct PenyimpananFlashEsp32S3<'d> {
    flash: esp_storage::FlashStorage<'d>,
    slot_berjalan: SlotPartisiOta,
    pt_buf: [u8; esp_bootloader_esp_idf::partitions::PARTITION_TABLE_MAX_LEN],
}

#[cfg(target_arch = "xtensa")]
impl<'d> PenyimpananFlashEsp32S3<'d> {
    /// Menginisialisasi akses Flash SPI ESP32-S3 dan mendeteksi partisi yang sedang di-boot dari MMU hardware.
    pub fn baru(peri_flash: esp_hal::peripherals::FLASH<'d>) -> Result<Self, OtaError> {
        let mut flash = esp_storage::FlashStorage::new(peri_flash);
        let mut pt_buf = [0_u8; esp_bootloader_esp_idf::partitions::PARTITION_TABLE_MAX_LEN];
        let pt = esp_bootloader_esp_idf::partitions::read_partition_table(&mut flash, &mut pt_buf)
            .map_err(|_| OtaError::GagalOperasiFlash)?;

        let slot_berjalan = match pt.booted_partition().ok().flatten() {
            Some(entry) => match entry.partition_type() {
                esp_bootloader_esp_idf::partitions::PartitionType::App(
                    esp_bootloader_esp_idf::partitions::AppPartitionSubType::Ota1,
                ) => SlotPartisiOta::Ota1,
                _ => SlotPartisiOta::Ota0,
            },
            None => SlotPartisiOta::Ota0,
        };

        Ok(Self {
            flash,
            slot_berjalan,
            pt_buf,
        })
    }

    /// Membaca status image OTA saat ini dari partisi `otadata` (`New` / `PendingVerify` / `Valid` / `Aborted`).
    pub fn baca_ota_image_state(
        &mut self,
    ) -> Result<esp_bootloader_esp_idf::ota::OtaImageState, OtaError> {
        let mut updater =
            esp_bootloader_esp_idf::ota_updater::OtaUpdater::new(&mut self.flash, &mut self.pt_buf)
                .map_err(|_| OtaError::GagalOperasiFlash)?;
        updater
            .current_ota_state()
            .map_err(|_| OtaError::GagalOperasiFlash)
    }

    /// Menyimpan 256 byte jurnal lintas-reboot pada partisi `ota_meta` (`0x12000`, 8 KB di `firmware/partisi.csv`).
    pub fn tulis_jurnal_ota_meta(&mut self, data: &[u8; 256]) -> Result<(), OtaError> {
        const OFFSET_OTA_META: u32 = 0x0001_2000;
        use embedded_storage::Storage;
        use embedded_storage::nor_flash::NorFlash;
        NorFlash::erase(
            &mut self.flash,
            OFFSET_OTA_META,
            OFFSET_OTA_META + FLASH_SECTOR_SIZE_BYTE,
        )
        .map_err(|_| OtaError::GagalOperasiFlash)?;
        Storage::write(&mut self.flash, OFFSET_OTA_META, data)
            .map_err(|_| OtaError::GagalOperasiFlash)
    }

    /// Membaca 256 byte jurnal lintas-reboot dari partisi `ota_meta` (`0x12000`).
    pub fn baca_jurnal_ota_meta(&mut self, out: &mut [u8; 256]) -> Result<(), OtaError> {
        const OFFSET_OTA_META: u32 = 0x0001_2000;
        use embedded_storage::ReadStorage;
        ReadStorage::read(&mut self.flash, OFFSET_OTA_META, out)
            .map_err(|_| OtaError::GagalOperasiFlash)
    }

    /// Menghapus sektor jurnal `ota_meta` (`0x12000`) setelah `CONFIRMED` atau `ROLLED_BACK` tercatat.
    pub fn hapus_jurnal_ota_meta(&mut self) -> Result<(), OtaError> {
        const OFFSET_OTA_META: u32 = 0x0001_2000;
        use embedded_storage::nor_flash::NorFlash;
        NorFlash::erase(
            &mut self.flash,
            OFFSET_OTA_META,
            OFFSET_OTA_META + FLASH_SECTOR_SIZE_BYTE,
        )
        .map_err(|_| OtaError::GagalOperasiFlash)
    }
}

#[cfg(target_arch = "xtensa")]
impl PenyimpananFlashOta for PenyimpananFlashEsp32S3<'_> {
    fn slot_aktif_berjalan(&self) -> SlotPartisiOta {
        self.slot_berjalan
    }

    fn hapus_sektor_pasif(
        &mut self,
        slot_pasif: SlotPartisiOta,
        indeks_sektor: u32,
    ) -> Result<(), OtaError> {
        if slot_pasif == self.slot_berjalan {
            return Err(OtaError::PelanggaranTulisSlotAktif);
        }
        let dari = slot_pasif.offset_flash() + indeks_sektor * FLASH_SECTOR_SIZE_BYTE;
        let sampai = dari + FLASH_SECTOR_SIZE_BYTE;
        if sampai > slot_pasif.offset_flash() + UKURAN_SLOT_OTA_BYTE {
            return Err(OtaError::OffsetDiluarSlot);
        }
        use embedded_storage::nor_flash::NorFlash;
        NorFlash::erase(&mut self.flash, dari, sampai).map_err(|_| OtaError::GagalOperasiFlash)
    }

    fn tulis_data_pasif(
        &mut self,
        slot_pasif: SlotPartisiOta,
        offset: u32,
        data: &[u8],
    ) -> Result<(), OtaError> {
        if slot_pasif == self.slot_berjalan {
            return Err(OtaError::PelanggaranTulisSlotAktif);
        }
        if offset.saturating_add(data.len() as u32) > UKURAN_SLOT_OTA_BYTE {
            return Err(OtaError::OffsetDiluarSlot);
        }
        use embedded_storage::Storage;
        Storage::write(&mut self.flash, slot_pasif.offset_flash() + offset, data)
            .map_err(|_| OtaError::GagalOperasiFlash)
    }

    fn baca_data_pasif(
        &mut self,
        slot_pasif: SlotPartisiOta,
        offset: u32,
        out: &mut [u8],
    ) -> Result<(), OtaError> {
        if offset.saturating_add(out.len() as u32) > UKURAN_SLOT_OTA_BYTE {
            return Err(OtaError::OffsetDiluarSlot);
        }
        use embedded_storage::ReadStorage;
        ReadStorage::read(&mut self.flash, slot_pasif.offset_flash() + offset, out)
            .map_err(|_| OtaError::GagalOperasiFlash)
    }

    fn aktifkan_slot_berikutnya(&mut self, slot_sasaran: SlotPartisiOta) -> Result<(), OtaError> {
        if slot_sasaran == self.slot_berjalan {
            return Err(OtaError::PelanggaranTulisSlotAktif);
        }
        let mut updater =
            esp_bootloader_esp_idf::ota_updater::OtaUpdater::new(&mut self.flash, &mut self.pt_buf)
                .map_err(|_| OtaError::GagalOperasiFlash)?;
        updater
            .activate_next_partition()
            .map_err(|_| OtaError::GagalOperasiFlash)?;
        updater
            .set_current_ota_state(esp_bootloader_esp_idf::ota::OtaImageState::New)
            .map_err(|_| OtaError::GagalOperasiFlash)
    }

    fn konfirmasi_slot_berjalan(&mut self) -> Result<(), OtaError> {
        let mut updater =
            esp_bootloader_esp_idf::ota_updater::OtaUpdater::new(&mut self.flash, &mut self.pt_buf)
                .map_err(|_| OtaError::GagalOperasiFlash)?;
        updater
            .set_current_ota_state(esp_bootloader_esp_idf::ota::OtaImageState::Valid)
            .map_err(|_| OtaError::GagalOperasiFlash)
    }

    fn batalkan_dan_pulihkan_slot_lama(&mut self) -> Result<SlotPartisiOta, OtaError> {
        let slot_lama = self.slot_berjalan.pasangan_pasif();
        let target_sub = match slot_lama {
            SlotPartisiOta::Ota0 => esp_bootloader_esp_idf::partitions::AppPartitionSubType::Ota0,
            SlotPartisiOta::Ota1 => esp_bootloader_esp_idf::partitions::AppPartitionSubType::Ota1,
        };
        let mut updater =
            esp_bootloader_esp_idf::ota_updater::OtaUpdater::new(&mut self.flash, &mut self.pt_buf)
                .map_err(|_| OtaError::GagalOperasiFlash)?;
        let _ = updater.set_current_ota_state(esp_bootloader_esp_idf::ota::OtaImageState::Invalid);
        updater
            .ota_data()
            .map_err(|_| OtaError::GagalOperasiFlash)?
            .set_current_app_partition(target_sub)
            .map_err(|_| OtaError::GagalOperasiFlash)?;
        Ok(slot_lama)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::led_indicator::{DriverLedBelumTerverifikasi, PolaLedOta, RgbColor};
    use crate::versi_led::TABEL_VERSI_LED;
    use std::vec;
    use std::vec::Vec;

    /// Emulator NOR Flash dual-slot 4 KB-sector untuk menguji skenario T-OTA-01 s.d. T-OTA-07 secara presisi.
    struct MockNorFlashDualSlot {
        slot_berjalan: SlotPartisiOta,
        slot_sebelumnya: SlotPartisiOta,
        slot_boot_terjadwal: SlotPartisiOta,
        terkonfirmasi_valid: bool,
        mem_ota0: Vec<u8>,
        mem_ota1: Vec<u8>,
    }

    impl MockNorFlashDualSlot {
        fn baru(kapasitas_simulasi: usize) -> Self {
            Self {
                slot_berjalan: SlotPartisiOta::Ota0,
                slot_sebelumnya: SlotPartisiOta::Ota0,
                slot_boot_terjadwal: SlotPartisiOta::Ota0,
                terkonfirmasi_valid: true,
                mem_ota0: vec![0xAA; kapasitas_simulasi],
                mem_ota1: vec![0x55; kapasitas_simulasi],
            }
        }

        fn simulasikan_reboot_bootloader(&mut self) {
            self.slot_sebelumnya = self.slot_berjalan;
            self.slot_berjalan = self.slot_boot_terjadwal;
            self.terkonfirmasi_valid = false;
        }

        fn buf_mut(&mut self, slot: SlotPartisiOta) -> &mut [u8] {
            match slot {
                SlotPartisiOta::Ota0 => &mut self.mem_ota0,
                SlotPartisiOta::Ota1 => &mut self.mem_ota1,
            }
        }
    }

    impl PenyimpananFlashOta for MockNorFlashDualSlot {
        fn slot_aktif_berjalan(&self) -> SlotPartisiOta {
            self.slot_berjalan
        }

        fn hapus_sektor_pasif(
            &mut self,
            slot_pasif: SlotPartisiOta,
            indeks_sektor: u32,
        ) -> Result<(), OtaError> {
            if slot_pasif == self.slot_berjalan {
                return Err(OtaError::PelanggaranTulisSlotAktif);
            }
            let dari = (indeks_sektor * FLASH_SECTOR_SIZE_BYTE) as usize;
            let sampai = dari + (FLASH_SECTOR_SIZE_BYTE as usize);
            let mem = self.buf_mut(slot_pasif);
            if sampai > mem.len() {
                return Err(OtaError::OffsetDiluarSlot);
            }
            // Fisika NOR Flash: erase mengatur seluruh bit menjadi 1 (0xFF).
            mem[dari..sampai].fill(0xFF);
            Ok(())
        }

        fn tulis_data_pasif(
            &mut self,
            slot_pasif: SlotPartisiOta,
            offset: u32,
            data: &[u8],
        ) -> Result<(), OtaError> {
            if slot_pasif == self.slot_berjalan {
                return Err(OtaError::PelanggaranTulisSlotAktif);
            }
            let off = offset as usize;
            let mem = self.buf_mut(slot_pasif);
            if off + data.len() > mem.len() {
                return Err(OtaError::OffsetDiluarSlot);
            }
            // Fisika NOR Flash: penulisan hanya mengubah bit 1 -> 0 (`old & new`), sehingga
            // wajib telah di-erase ke 0xFF terlebih dahulu!
            for (dst, &src) in mem[off..off + data.len()].iter_mut().zip(data.iter()) {
                if (*dst & src) != src {
                    return Err(OtaError::GagalOperasiFlash);
                }
                *dst &= src;
            }
            Ok(())
        }

        fn baca_data_pasif(
            &mut self,
            slot_pasif: SlotPartisiOta,
            offset: u32,
            out: &mut [u8],
        ) -> Result<(), OtaError> {
            let off = offset as usize;
            let mem = self.buf_mut(slot_pasif);
            if off + out.len() > mem.len() {
                return Err(OtaError::OffsetDiluarSlot);
            }
            out.copy_from_slice(&mem[off..off + out.len()]);
            Ok(())
        }

        fn aktifkan_slot_berikutnya(
            &mut self,
            slot_sasaran: SlotPartisiOta,
        ) -> Result<(), OtaError> {
            if slot_sasaran == self.slot_berjalan {
                return Err(OtaError::PelanggaranTulisSlotAktif);
            }
            self.slot_boot_terjadwal = slot_sasaran;
            Ok(())
        }

        fn konfirmasi_slot_berjalan(&mut self) -> Result<(), OtaError> {
            self.terkonfirmasi_valid = true;
            Ok(())
        }

        fn batalkan_dan_pulihkan_slot_lama(&mut self) -> Result<SlotPartisiOta, OtaError> {
            self.terkonfirmasi_valid = false;
            self.slot_berjalan = self.slot_sebelumnya;
            self.slot_boot_terjadwal = self.slot_sebelumnya;
            Ok(self.slot_berjalan)
        }
    }

    fn enkode_b64_test(data: &[u8]) -> std::string::String {
        const TABEL: &[u8; 64] =
            b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        let mut out = std::string::String::new();
        for c in data.chunks(3) {
            let b0 = c[0] as u32;
            let b1 = if c.len() > 1 { c[1] as u32 } else { 0 };
            let b2 = if c.len() > 2 { c[2] as u32 } else { 0 };
            let t = (b0 << 16) | (b1 << 8) | b2;
            out.push(TABEL[((t >> 18) & 0x3F) as usize] as char);
            out.push(TABEL[((t >> 12) & 0x3F) as usize] as char);
            if c.len() > 1 {
                out.push(TABEL[((t >> 6) & 0x3F) as usize] as char);
            } else {
                out.push('=');
            }
            if c.len() > 2 {
                out.push(TABEL[(t & 0x3F) as usize] as char);
            } else {
                out.push('=');
            }
        }
        out
    }

    fn buat_manifes_uji(
        fw_bytes: &[u8],
        chunk_size: u32,
        fw_ver: &str,
        fw_code: u32,
        sha_override: Option<[u8; 32]>,
    ) -> ManifesOta {
        let mut cid = String::new();
        let _ = cid.push_str("camp-t-ota");
        let mut did = String::new();
        let _ = did.push_str("esp32s3-kel5-01");
        let mut fv = String::new();
        let _ = fv.push_str(fw_ver);

        let mut sv = String::new();
        let _ = sv.push_str("1.0");
        let mut ts_s = String::new();
        let _ = ts_s.push_str("2026-12-20T00:00:00Z");

        ManifesOta {
            schema_version: sv,
            campaign_id: cid,
            device_id: did,
            ts: ts_s,
            fw_version: fv,
            fw_version_code: fw_code,
            fw_sha256: sha_override.unwrap_or_else(|| hitung_sha256(fw_bytes)),
            fw_size_byte: fw_bytes.len() as u32,
            chunk_size_byte: chunk_size,
            chunk_count: (fw_bytes.len() as u32).div_ceil(chunk_size),
            chunk_encoding: EncodingChunk::Base64,
            min_fw_version_code: 100,
            allow_downgrade: false,
            timeout_unduh_s: 60,
            timeout_self_test_s: 20,
        }
    }

    #[test]
    fn offset_partisi_ota_selaras_64kb_mmu_esp32s3() {
        assert_eq!(SlotPartisiOta::Ota0.offset_flash() % 0x10000, 0);
        assert_eq!(SlotPartisiOta::Ota1.offset_flash() % 0x10000, 0);
    }

    #[test]
    fn t_ota_01_dan_07_sukses_penuh_termasuk_chunk_out_of_order_dan_duplikat() {
        // Firmware buatan 2.500 byte dibagi menjadi 3 chunk @ 1.024 byte (1024 + 1024 + 452) di dalam 1 sektor 4 KB!
        let mut image_baru = [0_u8; 2500];
        for (i, b) in image_baru.iter_mut().enumerate() {
            *b = ((i * 37 + 11) & 0xFF) as u8;
        }

        let mut flash = MockNorFlashDualSlot::baru(16 * 1024);
        let mut klien = KlienOta::baru(
            "esp32s3-kel5-01",
            "0.1.0",
            100,
            SlotPartisiOta::Ota0,
            &TABEL_VERSI_LED,
        );
        let mut driver_led = DriverLedBelumTerverifikasi::baru();

        let manifes = buat_manifes_uji(&image_baru, 1024, "0.1.1", 101, None);
        let (st_off, st_dl) = klien
            .terima_manifes(manifes.clone(), &PenyimpananFlashOta_::kosong(), 100)
            .unwrap();
        assert_eq!(st_off.state, StateOta::OFFERED);
        assert_eq!(st_dl.state, StateOta::DOWNLOADING);

        // Kirim TIDAK BERURUTAN: seq 2 -> seq 0 -> seq 0 (DUPLIKAT) -> seq 1 (T-OTA-07!)
        let urutan_kirim = [2_u32, 0, 0, 1];
        let mut st_akhir_unduh = None;
        for &seq in &urutan_kirim {
            let mulai = (seq * 1024) as usize;
            let akhir = ((mulai + 1024).min(image_baru.len())) as usize;
            let potongan = &image_baru[mulai..akhir];
            let hdr = HeaderChunkOta {
                schema_version: manifes.schema_version.clone(),
                campaign_id: manifes.campaign_id.clone(),
                device_id: manifes.device_id.clone(),
                seq,
                total: 3,
                chunk_sha256: hitung_sha256(potongan),
            };
            let b64 = enkode_b64_test(potongan);
            let (ack, _st_ver, st_ready) = klien.terima_chunk(&hdr, &b64, &mut flash, 200).unwrap();
            assert!(ack.diterima && ack.chunk_hash_cocok);
            if st_ready.is_some() {
                st_akhir_unduh = st_ready;
            }
        }

        // Pastikan duplikat tidak dihitung ganda dan SHA-256 penuh cocok -> READY_TO_BOOT!
        assert_eq!(klien.chunk_diterima(), 3);
        assert_eq!(st_akhir_unduh.unwrap().state, StateOta::READY_TO_BOOT);
        assert_eq!(klien.state(), StateOta::READY_TO_BOOT);

        // Reboot ke slot B (ota_1) -> SELF_TEST
        let st_reb = klien
            .mulai_reboot_ke_firmware_baru(&mut flash, 300)
            .unwrap();
        assert_eq!(st_reb.state, StateOta::REBOOTING);
        flash.simulasikan_reboot_bootloader();
        assert_eq!(flash.slot_aktif_berjalan(), SlotPartisiOta::Ota1);

        let st_st = klien
            .masuki_fase_self_test_pasca_boot(SlotPartisiOta::Ota1, "0.1.1", 101, 100, 400)
            .unwrap();
        assert_eq!(st_st.state, StateOta::SELF_TEST);
        // Selama SELF_TEST, LED harus berkedip KUNING, belum hijau!
        assert_eq!(
            klien.pengendali_led().perbarui(420, &mut driver_led),
            RgbColor::KUNING_SELF_TEST
        );

        // Lulus seluruh self-test -> CONFIRMED!
        let cek_ok = HasilPemeriksaanSelfTest {
            startup_perangkat_ok: true,
            partisi_dan_flash_ok: true,
            indikator_led_ok: true,
            inferensi_vektor_acuan_ok: true,
            wifi_mqtt_publikasi_ok: true,
            substitusi_sensor_disetujui_dosen: true,
        };
        let st_conf = klien
            .selesaikan_self_test(&cek_ok, "0.1.0", 100, &mut flash, 500)
            .unwrap();
        assert_eq!(st_conf.state, StateOta::CONFIRMED);
        assert_eq!(klien.slot_aktif(), SlotPartisiOta::Ota1);
        assert_eq!(klien.fw_version_berjalan(), "0.1.1");
        assert!(matches!(
            klien.pengendali_led().pola_aktif(),
            PolaLedOta::KonfirmasiBaruKedip3x { .. }
        ));
        // Setelah 1.300 ms berlalu (3 kedipan selesai), LED stabil pada warna versi 0.1.1 (Hijau).
        let warna_hijau = TABEL_VERSI_LED[1].warna;
        assert_eq!(
            klien.pengendali_led().perbarui(1_900, &mut driver_led),
            warna_hijau
        );
        let json_status = format_json_status_ota(&st_conf).unwrap();
        assert!(json_status.contains("\"ts_sync\":false"));
        assert!(json_status.contains("\"state\":\"CONFIRMED\""));
    }

    #[test]
    fn t_ota_02_manifes_hash_salah_gagal_dan_slot_lama_tetap_aman() {
        let image_baru = [0x42_u8; 1024];
        let mut flash = MockNorFlashDualSlot::baru(8192);
        let mut klien = KlienOta::baru(
            "esp32s3-kel5-01",
            "0.1.0",
            100,
            SlotPartisiOta::Ota0,
            &TABEL_VERSI_LED,
        );

        // Berikan fw_sha256 palsu/salah pada manifes
        let manifes_salah = buat_manifes_uji(&image_baru, 1024, "0.1.1", 101, Some([0xEE; 32]));
        klien
            .terima_manifes(manifes_salah.clone(), &PenyimpananFlashOta_::kosong(), 100)
            .unwrap();

        let hdr = HeaderChunkOta {
            schema_version: manifes_salah.schema_version.clone(),
            campaign_id: manifes_salah.campaign_id.clone(),
            device_id: manifes_salah.device_id.clone(),
            seq: 0,
            total: 1,
            chunk_sha256: hitung_sha256(&image_baru),
        };
        let b64 = enkode_b64_test(&image_baru);
        let (_ack, st_ver, st_fail) = klien.terima_chunk(&hdr, &b64, &mut flash, 200).unwrap();
        assert_eq!(st_ver.unwrap().state, StateOta::VERIFYING);
        let lap_fail = st_fail.unwrap();
        assert_eq!(lap_fail.state, StateOta::FAILED);
        assert_eq!(lap_fail.alasan.as_str(), "hash_firmware_salah");

        // Sistem otomatis pulih ke IDLE, slot aktif tetap Ota0, versi tetap 0.1.0!
        assert_eq!(klien.state(), StateOta::IDLE);
        assert_eq!(klien.slot_aktif(), SlotPartisiOta::Ota0);
        assert_eq!(klien.fw_version_code_berjalan(), 100);
    }

    #[test]
    fn t_ota_03_unduhan_terputus_timeout_kembali_ke_idle() {
        let image_baru = [0x11_u8; 2048];
        let mut klien = KlienOta::baru(
            "esp32s3-kel5-01",
            "0.1.0",
            100,
            SlotPartisiOta::Ota0,
            &TABEL_VERSI_LED,
        );
        let manifes = buat_manifes_uji(&image_baru, 1024, "0.1.1", 101, None); // timeout_unduh_s = 60s
        klien
            .terima_manifes(manifes, &PenyimpananFlashOta_::kosong(), 1_000)
            .unwrap();
        assert_eq!(klien.state(), StateOta::DOWNLOADING);

        // Setelah 61.000 ms tanpa chunk selesai -> FAILED ("timeout_unduh") -> IDLE
        let hasil_to = klien.periksa_timeout_unduh(62_000).unwrap().unwrap();
        assert_eq!(hasil_to.0.state, StateOta::FAILED);
        assert_eq!(hasil_to.0.alasan.as_str(), "timeout_unduh");
        assert_eq!(hasil_to.1.state, StateOta::IDLE);
        assert_eq!(klien.slot_aktif(), SlotPartisiOta::Ota0);
    }

    #[test]
    fn t_ota_04_dan_05_gagal_self_test_serta_gagal_boot_memicu_rolled_back() {
        let mut flash = MockNorFlashDualSlot::baru(8192);
        let mut klien = KlienOta::baru(
            "esp32s3-kel5-01",
            "0.1.0",
            100,
            SlotPartisiOta::Ota0,
            &TABEL_VERSI_LED,
        );
        let mut driver_led = DriverLedBelumTerverifikasi::baru();

        // T-OTA-04: Firmware baru boot ke Ota1 tetapi gagal self-test inferensi/MQTT
        flash
            .aktifkan_slot_berikutnya(SlotPartisiOta::Ota1)
            .unwrap();
        flash.simulasikan_reboot_bootloader();
        klien
            .masuki_fase_self_test_pasca_boot(SlotPartisiOta::Ota1, "0.1.1", 101, 100, 500)
            .unwrap();

        let cek_gagal = HasilPemeriksaanSelfTest {
            startup_perangkat_ok: true,
            partisi_dan_flash_ok: true,
            indikator_led_ok: true,
            inferensi_vektor_acuan_ok: false,
            wifi_mqtt_publikasi_ok: true,
            substitusi_sensor_disetujui_dosen: true,
        };
        let st_rb = klien
            .selesaikan_self_test(&cek_gagal, "0.1.0", 100, &mut flash, 600)
            .unwrap();
        assert_eq!(st_rb.state, StateOta::ROLLED_BACK);
        assert_eq!(st_rb.alasan.as_str(), "self_test_inferensi_acuan_gagal");
        assert_eq!(klien.slot_aktif(), SlotPartisiOta::Ota0);
        assert_eq!(klien.fw_version_berjalan(), "0.1.0");
        // LED berkedip merah lalu kembali ke Biru (0.1.0)
        assert_eq!(
            klien.pengendali_led().perbarui(620, &mut driver_led),
            RgbColor::MERAH_ROLLBACK
        );
        assert_eq!(
            klien.pengendali_led().perbarui(2_000, &mut driver_led),
            TABEL_VERSI_LED[0].warna
        );

        // T-OTA-05: Pemulihan pasca watchdog gagal boot
        let mut klien_wd = KlienOta::baru(
            "esp32s3-kel5-01",
            "0.1.0",
            100,
            SlotPartisiOta::Ota0,
            &TABEL_VERSI_LED,
        );
        flash
            .aktifkan_slot_berikutnya(SlotPartisiOta::Ota1)
            .unwrap();
        flash.simulasikan_reboot_bootloader();
        klien_wd
            .masuki_fase_self_test_pasca_boot(SlotPartisiOta::Ota1, "0.1.2", 102, 100, 100)
            .unwrap();
        let st_wd = klien_wd
            .laporkan_pemulihan_watchdog_gagal_boot("0.1.0", 100, &mut flash, 200)
            .unwrap();
        assert_eq!(st_wd.state, StateOta::ROLLED_BACK);
        assert_eq!(st_wd.alasan.as_str(), "watchdog_gagal_boot");
        assert_eq!(klien_wd.slot_aktif(), SlotPartisiOta::Ota0);
    }

    #[test]
    fn t_ota_06_penurunan_versi_ditolak_dengan_alasan_versi_turun() {
        let image_lama = [0x33_u8; 1024];
        let mut klien = KlienOta::baru(
            "esp32s3-kel5-01",
            "0.1.1",
            101,
            SlotPartisiOta::Ota0,
            &TABEL_VERSI_LED,
        );
        // Kirim manifes versi 0.1.0 (version_code 100 < 101) dengan allow_downgrade = false
        let manifes_turun = buat_manifes_uji(&image_lama, 1024, "0.1.0", 100, None);
        let (_st_off, st_fail) = klien
            .terima_manifes(manifes_turun, &PenyimpananFlashOta_::kosong(), 100)
            .unwrap();
        assert_eq!(st_fail.state, StateOta::FAILED);
        assert_eq!(st_fail.alasan.as_str(), "versi_turun");
        assert_eq!(klien.state(), StateOta::IDLE);
        assert_eq!(klien.fw_version_code_berjalan(), 101);
    }

    #[test]
    fn urai_json_manifes_dan_chunk_lampiran_b_tanpa_heap() {
        let json_m = r#"{
            "schema_version": "1.0",
            "campaign_id": "camp-01",
            "device_id": "esp32s3-kel5-01",
            "ts": "2026-12-20T00:00:00Z",
            "fw_version": "0.1.1",
            "fw_version_code": 101,
            "fw_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            "fw_size_byte": 1024,
            "chunk_size_byte": 1024,
            "chunk_count": 1,
            "chunk_encoding": "base64",
            "min_fw_version_code": 100,
            "allow_downgrade": false,
            "timeout_unduh_s": 90,
            "timeout_self_test_s": 30
        }"#;
        let m = urai_manifes_json(json_m).unwrap();
        assert_eq!(m.campaign_id.as_str(), "camp-01");
        assert_eq!(m.fw_version_code, 101);
        assert!(!m.allow_downgrade);

        let json_c = r#"{
            "schema_version": "1.0",
            "campaign_id": "camp-01",
            "device_id": "esp32s3-kel5-01",
            "seq": 0,
            "total": 1,
            "data": "Zm9vYmFy",
            "chunk_sha256": "c3ab8ff13720e8ad9047dd39466b3c8974e592c2fa383d4a3960714caef0c4f2"
        }"#;
        let (hdr, b64) = urai_chunk_json(json_c).unwrap();
        assert_eq!(hdr.seq, 0);
        assert_eq!(b64, "Zm9vYmFy");
    }
}

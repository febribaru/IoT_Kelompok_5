//! Batas modul Over-the-Air (OTA) Update dan Rollback (`#![no_std]`).
//!
//! **Cakupan Chapter 7:**
//! - Menyiapkan tipe data partisi dual-slot (`ota_0` dan `ota_1`) yang selaras dengan
//!   tabel partisi 16 MB di `firmware/partisi.csv`, serta kontrak pemeriksaan kesehatan boot.
//! - Implementasi unduhan image OTA, verifikasi manifest SHA-256, pergantian `otadata`,
//!   dan pemicu rollback dikerjakan pada **Chapter 10** (PIC Febri).
//! - **Catatan Persetujuan Dosen (`docs/KEPUTUSAN_TEKNIS.md`):**
//!   Karena setup tidak memakai sensor gas fisik atau ADC/ADS1115, metode substitusi
//!   self-test pasca-OTA (pemeriksaan boot, integritas model, inferensi vektor acuan,
//!   dan konektivitas MQTT) **menunggu persetujuan dosen** dan tidak diklaim sebagai uji sensor fisik.

/// Slot partisi aplikasi pada Flash 16 MB sesuai `firmware/partisi.csv`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SlotPartisiOta {
    /// Partisi `ota_0` pada offset `0x020000` (ukuran `0x300000` / 3 MB).
    Ota0,
    /// Partisi `ota_1` pada offset `0x320000` (ukuran `0x300000` / 3 MB).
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
        0x0030_0000
    }
}

/// Status persetujuan dan hasil self-test kesehatan perangkat pasca-boot.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StatusSelfTestOta {
    /// Substitusi self-test tanpa sensor fisik masih menunggu persetujuan dosen & implementasi Chapter 10.
    MenungguPersetujuanSubstitusiDosen,
    /// Pemeriksaan internal (memori + inferensi vektor acuan) lulus.
    LulusPemeriksaanInternal,
    /// Pemeriksaan gagal; Chapter 10 harus memicu rollback ke slot sebelumnya.
    GagalWajibRollback,
}

/// Kontrak manajer OTA yang akan diimplementasikan penuh pada Chapter 10.
pub trait ManajerOta {
    fn slot_aktif(&self) -> SlotPartisiOta;
    fn status_self_test(&self) -> StatusSelfTestOta;
}

/// Stub OTA untuk Chapter 7 sebelum mekanisme update/rollback Chapter 10 diaktifkan.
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn offset_partisi_ota_selaras_64kb_mmu_esp32s3() {
        assert_eq!(SlotPartisiOta::Ota0.offset_flash() % 0x10000, 0);
        assert_eq!(SlotPartisiOta::Ota1.offset_flash() % 0x10000, 0);
        let stub = StubOtaChapter7::baru(SlotPartisiOta::Ota0);
        assert_eq!(
            stub.status_self_test(),
            StatusSelfTestOta::MenungguPersetujuanSubstitusiDosen
        );
    }
}

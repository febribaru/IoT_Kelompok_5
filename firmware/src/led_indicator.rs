//! Add-on Chapter 10 (Febri 5A): Indikator LED RGB Bawaan Berdasarkan Versi Firmware & State OTA (`#![no_std]`).
//!
//! **Keamanan Perangkat Keras (`K.1`):**
//! - `ESP32-S3-WROOM-1-N16R8` adalah identitas modul RF/MCU, bukan jaminan pin LED RGB pada carrier board
//!   (mis. `ESP32-S3-DevKitC-1 v1.0` memakai WS2812 di `GPIO48`, `v1.1` memakai `GPIO38`, sedangkan beberapa
//!   carrier board lain hanya memiliki LED monokrom).
//! - Oleh sebab itu, secara default driver perangkat keras berada pada status
//!   [`StatusPinLedBoard::PerluVerifikasiCarrierBoard`] dan **TIDAK mengaktifkan GPIO yang belum terverifikasi**.
//!
//! **Perilaku State Machine Non-Blocking (`K.3`):**
//! - **Normal (`IDLE` / `CONFIRMED` stabil):** Menyala stabil sesuai warna versi firmware aktif.
//! - **OTA berlangsung (`OFFERED` / `DOWNLOADING` / `VERIFYING` / `READY_TO_BOOT` / `REBOOTING`):**
//!   Berkedip/pulse non-blocking dengan warna versi lama yang masih berjalan (tidak menghambat OTA/watchdog).
//! - **`SELF_TEST`:** Berkedip kuning netral (`255, 180, 0`); **tidak pernah menampilkan warna versi baru
//!   sebagai warna stabil sebelum `CONFIRMED`**.
//! - **OTA berhasil (`CONFIRMED` baru):** Berkedip 3 kali dengan warna versi baru, lalu menyala stabil
//!   dengan warna versi baru.
//! - **OTA gagal sebelum boot (`FAILED`):** Berkedip merah singkat (2 kali), lalu kembali stabil ke warna versi lama.
//! - **Rollback (`ROLLED_BACK`):** Berkedip merah 3 kali (`255, 0, 0`), lalu kembali stabil ke warna versi lama.

/// Representasi warna RGB 8-bit per kanal.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RgbColor {
    pub r: u8,
    pub g: u8,
    pub b: u8,
}

impl RgbColor {
    pub const MATI: Self = Self::baru(0, 0, 0);
    /// Warna status khusus saat firmware baru sedang menjalani `SELF_TEST` (kuning/amber).
    pub const KUNING_SELF_TEST: Self = Self::baru(255, 180, 0);
    /// Warna status khusus saat terjadi `ROLLED_BACK` atau indikasi error singkat (merah).
    pub const MERAH_ROLLBACK: Self = Self::baru(255, 0, 0);

    pub const fn baru(r: u8, g: u8, b: u8) -> Self {
        Self { r, g, b }
    }

    /// Menghasilkan versi redup (25% intensitas) untuk efek pulse saat unduhan OTA berlangsung.
    pub const fn redup_seperempat(self) -> Self {
        Self {
            r: self.r / 4,
            g: self.g / 4,
            b: self.b / 4,
        }
    }
}

/// Satu baris pemetaan versi firmware ke warna LED RGB unik.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct EntriWarnaVersi<'a> {
    pub fw_version: &'a str,
    pub fw_version_code: u32,
    pub nama_warna: &'a str,
    pub warna: RgbColor,
}

/// Status verifikasi skematik pin LED RGB pada carrier board ESP32-S3 N16R8.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StatusPinLedBoard {
    /// Model carrier board / pin GPIO WS2812 belum dikonfirmasi; GPIO fisik TIDAK disentuh.
    PerluVerifikasiCarrierBoard,
    /// Skematik board telah diverifikasi memiliki LED RGB pada nomor GPIO tertentu.
    TerverifikasiOnboard { pin_gpio: u8 },
}

/// Galat validasi tabel konfigurasi warna versi firmware.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ValidasiVersiLedError {
    TabelKosong,
    VersiStringDuplikat { indeks_a: usize, indeks_b: usize },
    VersionCodeDuplikat { indeks_a: usize, indeks_b: usize },
    WarnaRgbDuplikat { indeks_a: usize, indeks_b: usize },
    WarnaMatiAtauDicadangkan { indeks: usize },
    UrutanVersionCodeTidakMonoton { indeks: usize },
}

/// Memvalidasi tabel pemetaan versi ke RGB agar bebas duplikasi versi, kode, maupun warna.
pub fn validasi_tabel_versi_led(
    tabel: &[EntriWarnaVersi<'_>],
) -> Result<(), ValidasiVersiLedError> {
    if tabel.is_empty() {
        return Err(ValidasiVersiLedError::TabelKosong);
    }

    for i in 0..tabel.len() {
        let w = tabel[i].warna;
        if w == RgbColor::MATI || w == RgbColor::KUNING_SELF_TEST || w == RgbColor::MERAH_ROLLBACK {
            return Err(ValidasiVersiLedError::WarnaMatiAtauDicadangkan { indeks: i });
        }
        if i > 0 && tabel[i].fw_version_code <= tabel[i - 1].fw_version_code {
            return Err(ValidasiVersiLedError::UrutanVersionCodeTidakMonoton { indeks: i });
        }
        for j in (i + 1)..tabel.len() {
            if tabel[i].fw_version == tabel[j].fw_version {
                return Err(ValidasiVersiLedError::VersiStringDuplikat {
                    indeks_a: i,
                    indeks_b: j,
                });
            }
            if tabel[i].fw_version_code == tabel[j].fw_version_code {
                return Err(ValidasiVersiLedError::VersionCodeDuplikat {
                    indeks_a: i,
                    indeks_b: j,
                });
            }
            if tabel[i].warna == tabel[j].warna {
                return Err(ValidasiVersiLedError::WarnaRgbDuplikat {
                    indeks_a: i,
                    indeks_b: j,
                });
            }
        }
    }

    Ok(())
}

/// Mencari warna LED RGB berdasarkan `fw_version_code` pada tabel konfigurasi.
pub fn cari_warna_versi<'a>(
    tabel: &'a [EntriWarnaVersi<'a>],
    fw_version_code: u32,
) -> Option<&'a EntriWarnaVersi<'a>> {
    tabel
        .iter()
        .find(|&item| item.fw_version_code == fw_version_code)
}

/// Antarmuka abstrak penggerak perangkat keras LED RGB onboard.
pub trait DriverLedRgb {
    fn status_pin(&self) -> StatusPinLedBoard;
    fn terapkan_warna(&mut self, warna: RgbColor);
    fn warna_terakhir(&self) -> RgbColor;
}

/// Driver default yang aman ketika pin LED RGB carrier board masih berstatus `PERLU VERIFIKASI`.
/// Tidak mengaktifkan GPIO fisik yang belum diverifikasi, namun merekam keluaran warna aktual.
#[derive(Debug, Clone, Copy)]
pub struct DriverLedBelumTerverifikasi {
    terakhir: RgbColor,
}

impl DriverLedBelumTerverifikasi {
    pub const fn baru() -> Self {
        Self {
            terakhir: RgbColor::MATI,
        }
    }
}

impl Default for DriverLedBelumTerverifikasi {
    fn default() -> Self {
        Self::baru()
    }
}

impl DriverLedRgb for DriverLedBelumTerverifikasi {
    fn status_pin(&self) -> StatusPinLedBoard {
        StatusPinLedBoard::PerluVerifikasiCarrierBoard
    }

    fn terapkan_warna(&mut self, warna: RgbColor) {
        self.terakhir = warna;
    }

    fn warna_terakhir(&self) -> RgbColor {
        self.terakhir
    }
}

/// Driver LED RGB addressable WS2812B/SK6812 onboard berbasis periferal RMT `esp-hal 1.2.2`.
/// Hanya mengirim ulang pulsa RMT ketika warna berubah agar tidak memblokir loop utama.
#[cfg(all(
    target_arch = "xtensa",
    any(feature = "led-gpio48", feature = "led-gpio38")
))]
pub struct DriverLedWs2812Rmt<'ch> {
    channel: Option<esp_hal::rmt::Channel<'ch, esp_hal::Blocking, esp_hal::rmt::Tx>>,
    pin_gpio: u8,
    terakhir: RgbColor,
    sudah_kirim: bool,
}

#[cfg(all(
    target_arch = "xtensa",
    any(feature = "led-gpio48", feature = "led-gpio38")
))]
impl<'ch> DriverLedWs2812Rmt<'ch> {
    /// Membangun driver RMT 80 MHz (`1 tick = 12.5 ns`) untuk satu LED WS2812B/SK6812.
    pub fn baru(
        channel: esp_hal::rmt::Channel<'ch, esp_hal::Blocking, esp_hal::rmt::Tx>,
        pin_gpio: u8,
    ) -> Self {
        Self {
            channel: Some(channel),
            pin_gpio,
            terakhir: RgbColor::MATI,
            sudah_kirim: false,
        }
    }
}

#[cfg(all(
    target_arch = "xtensa",
    any(feature = "led-gpio48", feature = "led-gpio38")
))]
impl DriverLedRgb for DriverLedWs2812Rmt<'_> {
    fn status_pin(&self) -> StatusPinLedBoard {
        StatusPinLedBoard::TerverifikasiOnboard {
            pin_gpio: self.pin_gpio,
        }
    }

    fn terapkan_warna(&mut self, warna: RgbColor) {
        if self.sudah_kirim && warna == self.terakhir {
            return;
        }
        use esp_hal::gpio::Level;
        use esp_hal::rmt::PulseCode;

        // WS2812B @ 80 MHz (12.5 ns/tick): T0H=400ns(32), T0L=850ns(68), T1H=800ns(64), T1L=450ns(36)
        let bit0 = PulseCode::new(Level::High, 32, Level::Low, 68);
        let bit1 = PulseCode::new(Level::High, 64, Level::Low, 36);
        let mut pulsa = [PulseCode::end_marker(); 25];

        // Urutan kanal standar WS2812B/SK6812 adalah GRB (MSB terlebih dahulu).
        let bytes = [warna.g, warna.r, warna.b];
        let mut idx = 0usize;
        for byte in bytes {
            for shift in (0..8).rev() {
                pulsa[idx] = if ((byte >> shift) & 1) != 0 {
                    bit1
                } else {
                    bit0
                };
                idx += 1;
            }
        }
        pulsa[24] = PulseCode::end_marker();

        if let Some(ch) = self.channel.take() {
            match ch.transmit(&pulsa) {
                Ok(tx) => match tx.wait() {
                    Ok(ch_back) => self.channel = Some(ch_back),
                    Err((_e, ch_back)) => self.channel = Some(ch_back),
                },
                Err((_e, ch_back)) => self.channel = Some(ch_back),
            }
        }

        self.terakhir = warna;
        self.sudah_kirim = true;
    }

    fn warna_terakhir(&self) -> RgbColor {
        self.terakhir
    }
}

/// Pola perilaku visual LED non-blocking selama siklus hidup firmware dan OTA.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PolaLedOta {
    /// Menyala stabil dengan warna versi firmware yang telah terkonfirmasi aktif.
    NormalStabil,
    /// Berkedip/pulse periodik selama unduhan/verifikasi OTA berlangsung.
    OtaBerlangsung { mulai_ms: u64 },
    /// Berkedip kuning netral selama firmware baru masih diuji (`SELF_TEST`).
    SelfTestKuning { mulai_ms: u64 },
    /// Berkedip 3 kali dengan warna versi baru tepat setelah `CONFIRMED`, lalu menjadi stabil.
    KonfirmasiBaruKedip3x { mulai_ms: u64 },
    /// Indikasi error merah singkat (2 kedipan) saat OTA gagal sebelum boot, lalu kembali warna lama.
    GagalPraBootSingkat { mulai_ms: u64 },
    /// Berkedip merah 3 kali setelah perangkat mengalami `ROLLED_BACK`, lalu kembali warna lama.
    RollbackMerahKedip3x { mulai_ms: u64 },
}

/// Mesin keadaan non-blocking pengendali warna LED berbasis versi firmware dan status OTA.
pub struct PengendaliLedOta<'a> {
    tabel_versi: &'a [EntriWarnaVersi<'a>],
    /// Kode versi firmware lama/terkonfirmasi yang berhak ditampilkan sebagai warna stabil.
    version_code_terkonfirmasi: u32,
    warna_stabil_aktif: RgbColor,
    pola: PolaLedOta,
}

impl<'a> PengendaliLedOta<'a> {
    /// Durasi setengah periode kedipan (`200 ms` menyala + `200 ms` mati = `400 ms` per kedipan).
    pub const HALF_BLINK_MS: u64 = 200;
    /// Durasi setengah periode pulse OTA (`250 ms` terang + `250 ms` redup).
    pub const HALF_PULSE_MS: u64 = 250;

    /// Membuat pengendali LED untuk versi firmware yang sudah terkonfirmasi saat boot normal.
    pub fn baru_terkonfirmasi(
        tabel_versi: &'a [EntriWarnaVersi<'a>],
        fw_version_code: u32,
    ) -> Self {
        let warna = cari_warna_versi(tabel_versi, fw_version_code)
            .map(|e| e.warna)
            .unwrap_or(RgbColor::MATI);
        Self {
            tabel_versi,
            version_code_terkonfirmasi: fw_version_code,
            warna_stabil_aktif: warna,
            pola: PolaLedOta::NormalStabil,
        }
    }

    /// Membuat pengendali LED ketika firmware baru sedang boot pertama kali ke fase `SELF_TEST`.
    /// Warna versi baru **DILARANG** tampil stabil sebelum `tandai_ota_confirmed` dipanggil!
    pub fn baru_saat_self_test(
        tabel_versi: &'a [EntriWarnaVersi<'a>],
        version_code_sebelumnya: u32,
        sekarang_ms: u64,
    ) -> Self {
        let warna_lama = cari_warna_versi(tabel_versi, version_code_sebelumnya)
            .map(|e| e.warna)
            .unwrap_or(RgbColor::MATI);
        Self {
            tabel_versi,
            version_code_terkonfirmasi: version_code_sebelumnya,
            warna_stabil_aktif: warna_lama,
            pola: PolaLedOta::SelfTestKuning {
                mulai_ms: sekarang_ms,
            },
        }
    }

    pub const fn version_code_terkonfirmasi(&self) -> u32 {
        self.version_code_terkonfirmasi
    }

    pub const fn warna_stabil_aktif(&self) -> RgbColor {
        self.warna_stabil_aktif
    }

    pub const fn pola_aktif(&self) -> PolaLedOta {
        self.pola
    }

    /// Memicu pola pulse saat proses OTA dimulai (`OFFERED` / `DOWNLOADING` / `VERIFYING`).
    pub fn mulai_proses_ota(&mut self, sekarang_ms: u64) {
        if !matches!(self.pola, PolaLedOta::OtaBerlangsung { .. }) {
            self.pola = PolaLedOta::OtaBerlangsung {
                mulai_ms: sekarang_ms,
            };
        }
    }

    /// Memicu pola kedip kuning saat memasuki state `SELF_TEST`.
    pub fn mulai_self_test(&mut self, sekarang_ms: u64) {
        self.pola = PolaLedOta::SelfTestKuning {
            mulai_ms: sekarang_ms,
        };
    }

    /// Dipanggil HANYA setelah firmware baru lulus seluruh `SELF_TEST` dan mencapai `CONFIRMED`.
    /// Mengubah identitas warna aktif ke versi baru, berkedip 3 kali, lalu menyala stabil.
    pub fn tandai_ota_confirmed(&mut self, version_code_baru: u32, sekarang_ms: u64) {
        self.version_code_terkonfirmasi = version_code_baru;
        if let Some(entri) = cari_warna_versi(self.tabel_versi, version_code_baru) {
            self.warna_stabil_aktif = entri.warna;
        }
        self.pola = PolaLedOta::KonfirmasiBaruKedip3x {
            mulai_ms: sekarang_ms,
        };
    }

    /// Dipanggil saat OTA gagal sebelum boot (`FAILED`): memberi indikasi error singkat lalu kembali ke warna lama.
    pub fn tandai_gagal_pra_boot(&mut self, sekarang_ms: u64) {
        self.pola = PolaLedOta::GagalPraBootSingkat {
            mulai_ms: sekarang_ms,
        };
    }

    /// Dipanggil saat perangkat boot kembali ke firmware lama akibat `ROLLED_BACK`:
    /// berkedip merah 3 kali lalu kembali stabil ke warna versi lama.
    pub fn tandai_rollback(&mut self, version_code_lama_aktif: u32, sekarang_ms: u64) {
        self.version_code_terkonfirmasi = version_code_lama_aktif;
        if let Some(entri) = cari_warna_versi(self.tabel_versi, version_code_lama_aktif) {
            self.warna_stabil_aktif = entri.warna;
        }
        self.pola = PolaLedOta::RollbackMerahKedip3x {
            mulai_ms: sekarang_ms,
        };
    }

    /// Memperbarui output LED secara non-blocking berdasarkan `sekarang_ms` (tanpa `delay`).
    pub fn perbarui<D: DriverLedRgb>(&mut self, sekarang_ms: u64, driver: &mut D) -> RgbColor {
        let warna_keluar = match self.pola {
            PolaLedOta::NormalStabil => self.warna_stabil_aktif,

            PolaLedOta::OtaBerlangsung { mulai_ms } => {
                let fase = (sekarang_ms.saturating_sub(mulai_ms) / Self::HALF_PULSE_MS) % 2;
                if fase == 0 {
                    self.warna_stabil_aktif
                } else {
                    self.warna_stabil_aktif.redup_seperempat()
                }
            }

            PolaLedOta::SelfTestKuning { mulai_ms } => {
                let fase = (sekarang_ms.saturating_sub(mulai_ms) / Self::HALF_PULSE_MS) % 2;
                if fase == 0 {
                    RgbColor::KUNING_SELF_TEST
                } else {
                    RgbColor::MATI
                }
            }

            PolaLedOta::KonfirmasiBaruKedip3x { mulai_ms } => {
                // 3 kedipan = 6 setengah-periode (ON, OFF, ON, OFF, ON, OFF), lalu stabil.
                let langkah = sekarang_ms.saturating_sub(mulai_ms) / Self::HALF_BLINK_MS;
                if langkah >= 6 {
                    self.pola = PolaLedOta::NormalStabil;
                    self.warna_stabil_aktif
                } else if langkah % 2 == 0 {
                    self.warna_stabil_aktif
                } else {
                    RgbColor::MATI
                }
            }

            PolaLedOta::GagalPraBootSingkat { mulai_ms } => {
                // 2 kedipan merah singkat = 4 setengah-periode, lalu kembali warna versi lama.
                let langkah = sekarang_ms.saturating_sub(mulai_ms) / 150;
                if langkah >= 4 {
                    self.pola = PolaLedOta::NormalStabil;
                    self.warna_stabil_aktif
                } else if langkah % 2 == 0 {
                    RgbColor::MERAH_ROLLBACK
                } else {
                    RgbColor::MATI
                }
            }

            PolaLedOta::RollbackMerahKedip3x { mulai_ms } => {
                // 3 kedipan merah = 6 setengah-periode, lalu kembali stabil ke warna versi lama.
                let langkah = sekarang_ms.saturating_sub(mulai_ms) / Self::HALF_BLINK_MS;
                if langkah >= 6 {
                    self.pola = PolaLedOta::NormalStabil;
                    self.warna_stabil_aktif
                } else if langkah % 2 == 0 {
                    RgbColor::MERAH_ROLLBACK
                } else {
                    RgbColor::MATI
                }
            }
        };

        driver.terapkan_warna(warna_keluar);
        warna_keluar
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::versi_led::TABEL_VERSI_LED;

    #[test]
    fn tabel_versi_default_valid_dan_unik() {
        assert_eq!(validasi_tabel_versi_led(&TABEL_VERSI_LED), Ok(()));
    }

    #[test]
    fn tolak_duplikat_warna_dan_version_code() {
        let tabel_duplikat_warna = [
            EntriWarnaVersi {
                fw_version: "0.1.0",
                fw_version_code: 100,
                nama_warna: "Biru",
                warna: RgbColor::baru(0, 80, 255),
            },
            EntriWarnaVersi {
                fw_version: "0.1.1",
                fw_version_code: 101,
                nama_warna: "BiruSama",
                warna: RgbColor::baru(0, 80, 255),
            },
        ];
        assert_eq!(
            validasi_tabel_versi_led(&tabel_duplikat_warna),
            Err(ValidasiVersiLedError::WarnaRgbDuplikat {
                indeks_a: 0,
                indeks_b: 1,
            })
        );
    }

    #[test]
    fn enam_skenario_perilaku_led_versi_dan_rollback() {
        let warna_v100 = cari_warna_versi(&TABEL_VERSI_LED, 100).unwrap().warna; // Biru
        let warna_v101 = cari_warna_versi(&TABEL_VERSI_LED, 101).unwrap().warna; // Hijau
        let warna_v102 = cari_warna_versi(&TABEL_VERSI_LED, 102).unwrap().warna; // Ungu
        assert_ne!(warna_v100, warna_v101);
        assert_ne!(warna_v101, warna_v102);

        let mut driver = DriverLedBelumTerverifikasi::baru();
        assert_eq!(
            driver.status_pin(),
            StatusPinLedBoard::PerluVerifikasiCarrierBoard
        );

        // 1. Boot versi lama (100): warna lama stabil (Biru)
        let mut led = PengendaliLedOta::baru_terkonfirmasi(&TABEL_VERSI_LED, 100);
        assert_eq!(led.perbarui(0, &mut driver), warna_v100);

        // 2. Firmware sama (100): warna tidak berubah
        assert_eq!(led.perbarui(500, &mut driver), warna_v100);

        // 3. OTA hash salah / gagal pra-boot: indikasi merah singkat lalu warna lama tetap Biru
        led.mulai_proses_ota(1_000);
        assert_eq!(
            led.perbarui(1_300, &mut driver),
            warna_v100.redup_seperempat()
        );
        led.tandai_gagal_pra_boot(2_000);
        assert_eq!(led.perbarui(2_050, &mut driver), RgbColor::MERAH_ROLLBACK);
        assert_eq!(led.perbarui(2_700, &mut driver), warna_v100);
        assert_eq!(led.pola_aktif(), PolaLedOta::NormalStabil);

        // 4. Boot ke firmware baru (101) dalam SELF_TEST: berkedip KUNING, BELUM menampilkan Hijau!
        let mut led_baru = PengendaliLedOta::baru_saat_self_test(&TABEL_VERSI_LED, 100, 3_000);
        assert_eq!(
            led_baru.perbarui(3_050, &mut driver),
            RgbColor::KUNING_SELF_TEST
        );
        assert_eq!(led_baru.perbarui(3_300, &mut driver), RgbColor::MATI);

        // 5. OTA berhasil (CONFIRMED versi 101): kedip Hijau 3x lalu stabil Hijau
        led_baru.tandai_ota_confirmed(101, 4_000);
        assert_eq!(led_baru.perbarui(4_050, &mut driver), warna_v101); // kedip 1 ON
        assert_eq!(led_baru.perbarui(4_250, &mut driver), RgbColor::MATI); // kedip 1 OFF
        assert_eq!(led_baru.perbarui(4_450, &mut driver), warna_v101); // kedip 2 ON
        assert_eq!(led_baru.perbarui(4_850, &mut driver), warna_v101); // kedip 3 ON
        assert_eq!(led_baru.perbarui(5_300, &mut driver), warna_v101); // selesai 3x -> stabil Hijau!
        assert_eq!(led_baru.pola_aktif(), PolaLedOta::NormalStabil);

        // 6. Self-test gagal pada percobaan ke versi 102 -> ROLLBACK kembali ke 101:
        //    kedip MERAH 3x lalu kembali stabil ke warna 101 (Hijau), BUKAN 102 (Ungu)!
        led_baru.tandai_rollback(101, 6_000);
        assert_eq!(
            led_baru.perbarui(6_050, &mut driver),
            RgbColor::MERAH_ROLLBACK
        );
        assert_eq!(led_baru.perbarui(6_250, &mut driver), RgbColor::MATI);
        assert_eq!(
            led_baru.perbarui(6_850, &mut driver),
            RgbColor::MERAH_ROLLBACK
        );
        assert_eq!(led_baru.perbarui(7_300, &mut driver), warna_v101);
        assert_eq!(led_baru.pola_aktif(), PolaLedOta::NormalStabil);
    }
}

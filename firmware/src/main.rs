#![no_std]
#![no_main]
#![deny(
    clippy::mem_forget,
    reason = "mem::forget tidak aman digunakan pada tipe esp_hal yang memegang buffer DMA/periferal."
)]

//! Binary utama firmware bare-metal `no_std` untuk **ESP32-S3-WROOM-1-N16R8** (Chapter 7, 8, & 10).
//!
//! Fungsi binary ini:
//! 1. Menginisialisasi clock CPU ESP32-S3 ke frekuensi maksimum (240 MHz).
//! 2. Mengamankan pin internal modul N16R8 (`GPIO27`..`GPIO37`) untuk 16 MB Flash & 8 MB Octal PSRAM.
//! 3. Menginisialisasi Octal SPI PSRAM (bila fitur `psram-octal` aktif).
//! 4. Membaca tabel partisi Flash 16 MB dan slot aktif (`ota_0`/`ota_1`) melalui `PenyimpananFlashEsp32S3`
//!    (`esp-storage` + `esp-bootloader-esp-idf`), menginisialisasi `KlienOta` 10-state (Chapter 10),
//!    serta mengaktifkan mesin keadaan non-blocking **Indikator Warna LED RGB Berbasis Versi**
//!    (dengan status pin `PERLU_VERIFIKASI_CARRIER_BOARD` agar tidak menyentuh GPIO tak terverifikasi).
//! 5. Menjalankan **Mesin Replay Serial Chapter 8** secara non-blocking menggunakan inti inferensi Chapter 7.

use esp_backtrace as _;
use esp_hal::clock::CpuClock;
use esp_hal::main;
use esp_hal::time::Instant;
use esp_println::println;

#[cfg(feature = "psram-octal")]
use esp_hal::psram::{FlashFreq, Psram, PsramConfig, PsramMode, PsramSize, SpiRamFreq};

#[cfg(not(feature = "serial-usb-jtag"))]
use esp_hal::uart::{Config as UartConfig, Uart};

#[cfg(feature = "serial-usb-jtag")]
use esp_hal::usb::usb_serial_jtag::UsbSerialJtag;

use iot_kelompok5_firmware::akuisisi::{PenyediaVektorStatis, SampelStatis, SumberSampel};
use iot_kelompok5_firmware::diagnostik::{
    AnggaranMemoriN16R8, KondisiCache, MIN_PENGULANGAN_WAKTU, hitung_statistik_waktu,
};
use iot_kelompok5_firmware::inferensi::{
    ArtefakModel, InferensiError, WorkingBuffer, jalankan_inferensi,
};
use iot_kelompok5_firmware::jaringan::{PengirimTelemetri, TransportOfflineTanpaWifi};
#[cfg(not(any(feature = "led-gpio48", feature = "led-gpio38")))]
use iot_kelompok5_firmware::led_indicator::DriverLedBelumTerverifikasi;
#[cfg(any(feature = "led-gpio48", feature = "led-gpio38"))]
use iot_kelompok5_firmware::led_indicator::DriverLedWs2812Rmt;
use iot_kelompok5_firmware::led_indicator::{DriverLedRgb, cari_warna_versi};
use iot_kelompok5_firmware::model::ACTIVE_MODEL;
use iot_kelompok5_firmware::ota::{
    CATATAN_DEVIASI_SELF_TEST_SENSOR, KlienOta, PenyimpananFlashEsp32S3, PenyimpananFlashOta,
    SlotPartisiOta,
};
use iot_kelompok5_firmware::preprocessing::MAX_FEATURES;
use iot_kelompok5_firmware::replay::MesinReplay;
use iot_kelompok5_firmware::versi_led::{
    FW_VERSION_AKTIF_DEFAULT, FW_VERSION_CODE_AKTIF_DEFAULT, TABEL_VERSI_LED,
};

extern crate alloc;

// App descriptor wajib untuk kompatibilitas bootloader ESP-IDF & tabel partisi dual-slot OTA.
esp_bootloader_esp_idf::esp_app_desc!();

/// Identitas perangkat default untuk pencocokan `device_id` pada Manifes OTA Lampiran B.
const DEVICE_ID_DEFAULT: &str = "esp32s3-kel5-01";

/// Frekuensi clock CPU target saat inferensi pada ESP32-S3 (240 MHz).
const FREKUENSI_CPU_MHZ: u16 = 240;

/// Baudrate default komunikasi serial replay pada UART0.
#[cfg(not(feature = "serial-usb-jtag"))]
const SERIAL_REPLAY_BAUDRATE: u32 = 115_200;

/// Menjalankan evaluasi vektor acuan Chapter 7 di papan tanpa Wi-Fi dan mencetak CSV ke serial.
pub fn jalankan_uji_vektor_acuan_serial(
    artefak: &ArtefakModel<'_>,
    vektor_uji: &[SampelStatis<'_>],
    buffer: &mut WorkingBuffer,
) -> Result<(), InferensiError> {
    let mut penyedia = PenyediaVektorStatis::baru(vektor_uji);
    let mut buf_fitur = [0.0_f32; MAX_FEATURES];

    println!("=== MULAI CSV UJI_ACUAN_PAPAN ===");
    println!(
        "sample_id,batch_id,true_label,pred_index,pred_label,max_score,s0,s1,s2,s3,s4,s5,infer_us,model_sha256"
    );

    while let Ok(sampel) = penyedia.berikutnya(&mut buf_fitur) {
        let mulai = Instant::now();
        let hasil = jalankan_inferensi(artefak, sampel.fitur, buffer)?;
        let durasi_us = mulai.elapsed().as_micros() as u32;

        let batch_val: i16 = sampel.batch_id.map_or(-1, i16::from);
        let label_val: i16 = sampel.label_aktual.map_or(-1, i16::from);

        println!(
            "{},{},{},{},{},{:.6},{:.6},{:.6},{:.6},{:.6},{:.6},{:.6},{},{}",
            sampel.sample_id,
            batch_val,
            label_val,
            hasil.indeks_kelas,
            hasil.id_label,
            hasil.skor_maksimum,
            hasil.probabilitas[0],
            hasil.probabilitas[1],
            hasil.probabilitas[2],
            hasil.probabilitas[3],
            hasil.probabilitas[4],
            hasil.probabilitas[5],
            durasi_us,
            artefak.metadata.sha256_artefak
        );
    }

    println!("=== SELESAI CSV UJI_ACUAN_PAPAN ===");
    Ok(())
}

/// Menjalankan benchmark waktu inferensi Chapter 7 minimal 1.000 pengulangan pada ESP32-S3 tanpa Wi-Fi.
pub fn jalankan_benchmark_1000x_serial(
    artefak: &ArtefakModel<'_>,
    sampel_acuan: &[f32],
    buffer: &mut WorkingBuffer,
    rekaman_durasi_us: &mut [u32; MIN_PENGULANGAN_WAKTU],
) -> Result<(), InferensiError> {
    println!("=== MULAI CSV WAKTU_INFERENSI ===");
    println!("nomor_pengulangan,durasi_us,frekuensi_clock_mhz,kondisi_cache");

    for (i, slot_durasi) in rekaman_durasi_us.iter_mut().enumerate() {
        let kondisi = if i == 0 {
            KondisiCache::Dingin
        } else {
            KondisiCache::Panas
        };

        let mulai = Instant::now();
        let hasil = jalankan_inferensi(artefak, sampel_acuan, buffer)?;
        let durasi_us = mulai.elapsed().as_micros() as u32;

        core::hint::black_box(&hasil);

        *slot_durasi = durasi_us;
        println!(
            "{},{},{},{}",
            i + 1,
            durasi_us,
            FREKUENSI_CPU_MHZ,
            kondisi.sebagai_str()
        );
    }

    println!("=== SELESAI CSV WAKTU_INFERENSI ===");

    if let Ok(stat) = hitung_statistik_waktu(rekaman_durasi_us, true) {
        println!(
            "[CH07][STATISTIK] n={}, min={} us, median={:.2} us, p95={:.2} us, maks={} us, rata_rata={:.2} us, lulus_batas={}",
            stat.jumlah_sampel,
            stat.min_us,
            stat.median_us,
            stat.p95_us,
            stat.maksimum_us,
            stat.rata_rata_us,
            stat.memenuhi_batas_waktu
        );
    }

    Ok(())
}

#[allow(
    clippy::large_stack_frames,
    reason = "WorkingBuffer, MesinReplay, dan KlienOta dialokasikan statis sekali di frame utama tanpa rekursi."
)]
#[main]
fn main() -> ! {
    // 1. Konfigurasi clock CPU ESP32-S3 ke maksimum (240 MHz).
    let config = esp_hal::Config::default().with_cpu_clock(CpuClock::max());
    let peripherals = esp_hal::init(config);
    let waktu_boot = Instant::now();

    // 2. Kunci pin internal modul ESP32-S3-WROOM-1-N16R8 (GPIO27..GPIO37 dipakai bus SPI Flash & Octal PSRAM).
    let _gpio27 = peripherals.GPIO27;
    let _gpio28 = peripherals.GPIO28;
    let _gpio29 = peripherals.GPIO29;
    let _gpio30 = peripherals.GPIO30;
    let _gpio31 = peripherals.GPIO31;
    let _gpio32 = peripherals.GPIO32;
    let _gpio33 = peripherals.GPIO33;
    let _gpio34 = peripherals.GPIO34;
    let _gpio35 = peripherals.GPIO35;
    let _gpio36 = peripherals.GPIO36;
    let _gpio37 = peripherals.GPIO37;

    // 3. Inisialisasi heap internal terbatas di RAM reclaimed bootloader.
    esp_alloc::heap_allocator!(#[esp_hal::ram(reclaimed)] size: 73744);

    // KHUSUS BINARY -FAILTEST TERISOLASI (I4 / T-OTA-05): sengaja gagal boot untuk memicu rollback bootloader.
    #[cfg(feature = "ota-failtest")]
    {
        println!(
            "[CH10][FAILTEST] Firmware fail-test terisolasi (I4/T-OTA-05) sengaja panik sebelum SELF_TEST!"
        );
        panic!("CH10 failtest intentional boot failure for rollback verification");
    }

    println!("================================================================");
    println!(" IoT Kelompok 5 - Firmware Rust no_std ESP32-S3 (CH07+08+10)    ");
    println!(" Target Modul : ESP32-S3-WROOM-1-N16R8 (16MB Flash / 8MB PSRAM) ");
    println!(
        " Clock CPU    : {} MHz | Mode Input: REPLAY D2 ONLY",
        FREKUENSI_CPU_MHZ
    );
    println!("================================================================");

    // 4. Inisialisasi dan verifikasi Octal SPI PSRAM.
    #[cfg(feature = "psram-octal")]
    let (_psram_guard, psram_terpetakan_bytes) = {
        let psram_cfg = PsramConfig {
            mode: PsramMode::OctalSpi,
            size: PsramSize::AutoDetect,
            core_clock: None,
            flash_frequency: FlashFreq::FlashFreq80m,
            ram_frequency: SpiRamFreq::Freq40m,
        };
        let psram = Psram::new(peripherals.PSRAM, psram_cfg);
        let (ptr, ukuran) = psram.raw_parts();
        println!(
            "[CH07][MEMORI] Octal PSRAM terpetakan MMU: addr={:p}, ukuran={} byte ({} KB)",
            ptr,
            ukuran,
            ukuran / 1024
        );
        (psram, ukuran)
    };

    #[cfg(not(feature = "psram-octal"))]
    let psram_terpetakan_bytes: usize = 0;

    // 5. Deteksi slot partisi Flash A/B yang sedang berjalan & inisialisasi Klien OTA + LED Versi (Chapter 10).
    let penyimpanan_flash_ota = PenyimpananFlashEsp32S3::baru(peripherals.FLASH);
    let slot_berjalan = match &penyimpanan_flash_ota {
        Ok(f) => f.slot_aktif_berjalan(),
        Err(_) => SlotPartisiOta::Ota0,
    };

    let mut klien_ota = KlienOta::baru(
        DEVICE_ID_DEFAULT,
        FW_VERSION_AKTIF_DEFAULT,
        FW_VERSION_CODE_AKTIF_DEFAULT,
        slot_berjalan,
        &TABEL_VERSI_LED,
    );
    #[cfg(not(any(feature = "led-gpio48", feature = "led-gpio38")))]
    let mut driver_led = DriverLedBelumTerverifikasi::baru();

    #[cfg(feature = "led-gpio48")]
    let mut driver_led = {
        use esp_hal::gpio::Level;
        use esp_hal::rmt::{Rmt, TxChannelConfig, TxChannelCreator};
        use esp_hal::time::Rate;
        let rmt = Rmt::new(peripherals.RMT, Rate::from_mhz(80)).expect("RMT 80 MHz valid");
        let tx_cfg = TxChannelConfig::default()
            .with_clk_divider(1)
            .with_idle_output_level(Level::Low)
            .with_idle_output(true)
            .with_carrier_modulation(false);
        let ch = rmt
            .channel0
            .configure_tx(&tx_cfg)
            .expect("RMT channel0 TX valid")
            .with_pin(peripherals.GPIO48);
        DriverLedWs2812Rmt::baru(ch, 48)
    };

    #[cfg(all(feature = "led-gpio38", not(feature = "led-gpio48")))]
    let mut driver_led = {
        use esp_hal::gpio::Level;
        use esp_hal::rmt::{Rmt, TxChannelConfig, TxChannelCreator};
        use esp_hal::time::Rate;
        let rmt = Rmt::new(peripherals.RMT, Rate::from_mhz(80)).expect("RMT 80 MHz valid");
        let tx_cfg = TxChannelConfig::default()
            .with_clk_divider(1)
            .with_idle_output_level(Level::Low)
            .with_idle_output(true)
            .with_carrier_modulation(false);
        let ch = rmt
            .channel0
            .configure_tx(&tx_cfg)
            .expect("RMT channel0 TX valid")
            .with_pin(peripherals.GPIO38);
        DriverLedWs2812Rmt::baru(ch, 38)
    };

    let warna_awal = klien_ota.pengendali_led().perbarui(0, &mut driver_led);
    let info_warna = cari_warna_versi(&TABEL_VERSI_LED, FW_VERSION_CODE_AKTIF_DEFAULT)
        .map(|e| e.nama_warna)
        .unwrap_or("TidakTerdaftar");

    let jaringan_offline = TransportOfflineTanpaWifi::baru();

    println!(
        "[CH07][MEMORI] WorkingBuffer inferensi: {} byte (batas SRAM: {} byte, PSRAM aktif: {} byte)",
        WorkingBuffer::ukuran_byte(),
        AnggaranMemoriN16R8::BATAS_MAKS_WORKING_BUFFER_BYTES,
        psram_terpetakan_bytes
    );
    println!(
        "[CH10][OTA] Device={}, FW={} (code={}), State={}, SlotAktif={}, SlotSasaran={}",
        DEVICE_ID_DEFAULT,
        klien_ota.fw_version_berjalan(),
        klien_ota.fw_version_code_berjalan(),
        klien_ota.state().sebagai_str(),
        klien_ota.slot_aktif().sebagai_str(),
        klien_ota.slot_sasaran().sebagai_str()
    );
    println!(
        "[CH10][LED] WarnaVersi={} RGB=({},{},{}) | PinStatus={:?} | SelfTestDeviasi={}",
        info_warna,
        warna_awal.r,
        warna_awal.g,
        warna_awal.b,
        driver_led.status_pin(),
        CATATAN_DEVIASI_SELF_TEST_SENSOR
    );
    println!(
        "[CH07][MODEL] Nama={}, Versi={}, Arsitektur={}, SHA256={}, Siap={}, Jaringan={:?}",
        ACTIVE_MODEL.metadata.nama_model,
        ACTIVE_MODEL.metadata.versi_model,
        ACTIVE_MODEL.metadata.arsitektur,
        ACTIVE_MODEL.metadata.sha256_artefak,
        ACTIVE_MODEL.metadata.siap_inferensi,
        jaringan_offline.status()
    );

    // 6. Siapkan saluran serial dua arah untuk protokol biner Replay Dataset D2 (Chapter 8).
    #[cfg(not(feature = "serial-usb-jtag"))]
    let mut saluran_serial = {
        println!(
            "[CH08][REPLAY] Mengaktifkan UART0 (TX=GPIO43, RX=GPIO44, {} baud) untuk frame biner replay v1...",
            SERIAL_REPLAY_BAUDRATE
        );
        let uart_cfg = UartConfig::default().with_baudrate(SERIAL_REPLAY_BAUDRATE);
        Uart::new(peripherals.UART0, uart_cfg)
            .expect("Konfigurasi UART0 valid")
            .with_tx(peripherals.GPIO43)
            .with_rx(peripherals.GPIO44)
    };

    #[cfg(feature = "serial-usb-jtag")]
    let mut saluran_serial = {
        println!(
            "[CH08][REPLAY] Mengaktifkan native USB_SERIAL_JTAG (GPIO19/GPIO20) untuk frame biner replay v1..."
        );
        UsbSerialJtag::new(peripherals.USB_DEVICE)
    };

    let boot_nonce: u32 = (waktu_boot.elapsed().as_micros() as u32) ^ 0x4B45_4C35;
    let mut mesin_replay = MesinReplay::baru(boot_nonce);
    let mut working_buffer = WorkingBuffer::baru();

    println!(
        "[CH08][READY] boot_nonce=0x{:08X} menunggu paket biner replay (MAGIC=0xA55A)...",
        boot_nonce
    );

    loop {
        let sekarang_ms = waktu_boot.elapsed().as_millis();

        // Pembaruan non-blocking indikator LED RGB dan pemeriksaan timeout unduhan OTA.
        let _ = klien_ota
            .pengendali_led()
            .perbarui(sekarang_ms, &mut driver_led);
        let _ = klien_ota.periksa_timeout_unduh(sekarang_ms);

        // Pemrosesan non-blocking frame serial Replay Dataset D2.
        let _ = mesin_replay.langkah_nonblok(
            &mut saluran_serial,
            &ACTIVE_MODEL,
            &mut working_buffer,
            sekarang_ms,
            || waktu_boot.elapsed().as_micros(),
        );
    }
}

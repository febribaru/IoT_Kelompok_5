#![no_std]
#![no_main]
#![deny(
    clippy::mem_forget,
    reason = "mem::forget tidak aman digunakan pada tipe esp_hal yang memegang buffer DMA/periferal."
)]

//! Binary utama firmware bare-metal `no_std` untuk **ESP32-S3-WROOM-1-N16R8** (Chapter 7).
//!
//! Fungsi binary ini pada Chapter 7:
//! 1. Menginisialisasi clock CPU ESP32-S3 ke frekuensi maksimum (240 MHz).
//! 2. Mengamankan pin internal modul N16R8 (`GPIO27`..`GPIO37`) yang terhubung ke
//!    16 MB Quad SPI Flash dan 8 MB Octal SPI PSRAM.
//! 3. Menginisialisasi Octal SPI PSRAM (bila fitur `psram-octal` aktif) dan melaporkan
//!    alamat serta ukuran memori eksternal yang benar-benar terpetakan oleh MMU.
//! 4. Melaporkan anggaran memori statis (`WorkingBuffer`) dan status artefak `model::ACTIVE_MODEL`.
//! 5. Menyediakan fungsi eksekusi uji vektor acuan (>= 100 sampel) dan pengukuran waktu
//!    inferensi (>= 1.000 pengulangan) secara offline **tanpa Wi-Fi** begitu model terlatih
//!    dari PIC Putra diekspor melalui `tools/ekspor_bobot.py`.

use esp_backtrace as _;
use esp_hal::clock::CpuClock;
use esp_hal::main;
use esp_hal::time::{Duration, Instant};
use esp_println::println;

#[cfg(feature = "psram-octal")]
use esp_hal::psram::{FlashFreq, Psram, PsramConfig, PsramMode, PsramSize, SpiRamFreq};

use iot_kelompok5_firmware::akuisisi::{PenyediaVektorStatis, SampelStatis, SumberSampel};
use iot_kelompok5_firmware::diagnostik::{
    AnggaranMemoriN16R8, KondisiCache, MIN_PENGULANGAN_WAKTU, hitung_statistik_waktu,
};
use iot_kelompok5_firmware::inferensi::{
    ArtefakModel, InferensiError, WorkingBuffer, jalankan_inferensi,
};
use iot_kelompok5_firmware::jaringan::{PengirimTelemetri, TransportOfflineTanpaWifi};
use iot_kelompok5_firmware::model::ACTIVE_MODEL;
use iot_kelompok5_firmware::ota::{ManajerOta, SlotPartisiOta, StubOtaChapter7};
use iot_kelompok5_firmware::preprocessing::MAX_FEATURES;

extern crate alloc;

// App descriptor wajib untuk kompatibilitas bootloader ESP-IDF & tabel partisi OTA.
esp_bootloader_esp_idf::esp_app_desc!();

/// Frekuensi clock CPU target saat pengukuran waktu inferensi pada ESP32-S3 (240 MHz).
const FREKUENSI_CPU_MHZ: u16 = 240;

/// Menjalankan evaluasi vektor acuan di papan tanpa Wi-Fi dan mencetak format CSV ke serial
/// agar dapat ditangkap langsung ke `hasil/uji_acuan_papan.csv`.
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

/// Menjalankan benchmark waktu inferensi minimal 1.000 pengulangan pada ESP32-S3 tanpa Wi-Fi
/// dan mencetak baris CSV untuk `hasil/waktu_inferensi.csv`.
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

        // Mencegah kompiler mengeliminasi pemanggilan inferensi pada loop benchmark.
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

#[main]
fn main() -> ! {
    // 1. Konfigurasi clock CPU ESP32-S3 ke maksimum (240 MHz).
    let config = esp_hal::Config::default().with_cpu_clock(CpuClock::max());
    let peripherals = esp_hal::init(config);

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

    // 3. Inisialisasi heap internal terbatas di RAM reclaimed bootloader (inferensi inti tetap 0-heap!).
    esp_alloc::heap_allocator!(#[esp_hal::ram(reclaimed)] size: 73744);

    println!("==========================================================");
    println!(" IoT Kelompok 5 - Chapter 7 Firmware Rust no_std ESP32-S3 ");
    println!(" Target Modul : ESP32-S3-WROOM-1-N16R8 (16MB Flash/8MB PSRAM)");
    println!(" Clock CPU    : {} MHz", FREKUENSI_CPU_MHZ);
    println!("==========================================================");

    // 4. Inisialisasi dan verifikasi Octal SPI PSRAM (tanpa memasukkannya ke global atomic allocator).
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

    // 5. Laporkan anggaran memori statis dan batas modul jaringan/OTA.
    let jaringan_offline = TransportOfflineTanpaWifi::baru();
    let ota_stub = StubOtaChapter7::baru(SlotPartisiOta::Ota0);

    println!(
        "[CH07][MEMORI] WorkingBuffer inferensi: {} byte (batas SRAM: {} byte, PSRAM aktif: {} byte)",
        WorkingBuffer::ukuran_byte(),
        AnggaranMemoriN16R8::BATAS_MAKS_WORKING_BUFFER_BYTES,
        psram_terpetakan_bytes
    );
    println!(
        "[CH07][STATUS] Jaringan={:?}, SlotOTA={:?}, SelfTestOTA={:?}",
        jaringan_offline.status(),
        ota_stub.slot_aktif(),
        ota_stub.status_self_test()
    );
    println!(
        "[CH07][MODEL] Nama={}, Versi={}, Arsitektur={}, SHA256={}, Siap={}",
        ACTIVE_MODEL.metadata.nama_model,
        ACTIVE_MODEL.metadata.versi_model,
        ACTIVE_MODEL.metadata.arsitektur,
        ACTIVE_MODEL.metadata.sha256_artefak,
        ACTIVE_MODEL.metadata.siap_inferensi
    );

    let mut working_buffer = WorkingBuffer::baru();

    if !ACTIVE_MODEL.metadata.siap_inferensi {
        println!(
            "[CH07][INFO] Model terlatih dari PIC Putra (CH05) belum diekspor ke firmware/src/model.rs."
        );
        println!(
            "[CH07][INFO] Jalankan `python tools/ekspor_bobot.py` setelah artefak model tersedia."
        );
    } else {
        // Verifikasi bahwa pemanggilan fungsi runner terhubung dengan bersih saat model aktif tersedia.
        let sampel_nol = [0.0_f32; MAX_FEATURES];
        let n_fitur = ACTIVE_MODEL.metadata.jumlah_fitur;
        if n_fitur > 0 && n_fitur <= MAX_FEATURES {
            match jalankan_inferensi(&ACTIVE_MODEL, &sampel_nol[..n_fitur], &mut working_buffer) {
                Ok(h) => println!(
                    "[CH07][SELF-CHECK] Inferensi uji internal siap (pred_label={}, skor_maks={:.6})",
                    h.id_label, h.skor_maksimum
                ),
                Err(e) => println!("[CH07][GALAT] Self-check inferensi gagal: {:?}", e),
            }
        }
    }

    loop {
        let mulai = Instant::now();
        while mulai.elapsed() < Duration::from_millis(1_000) {}
    }
}

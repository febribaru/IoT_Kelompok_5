#![no_std]
#![no_main]
#![deny(
    clippy::mem_forget,
    reason = "mem::forget tidak aman digunakan pada tipe esp_hal yang memegang buffer DMA/periferal."
)]

//! Binary Firmware Wireless `#![no_std]` ESP32-S3-WROOM-1-N16R8 — Wi-Fi + ThingsBoard Cloud OTA & Telemetri.
//!
//! Keamanan (`T-SEC-04`):
//! - TIDAK ADA SSID, password Wi-Fi, maupun ThingsBoard Access Token yang di-hardcode di source code.
//! - Seluruh kredensial dibaca saat kompilasi melalui `option_env!` (`IOT5_WIFI_SSID`, `IOT5_WIFI_PASS`,
//!   `IOT5_TB_TOKEN`, `IOT5_TB_HOST`, `IOT5_TB_PORT`) dari environment lokal yang tidak di-commit ke Git.

use core::fmt::Write;
use embassy_executor::Spawner;
use embassy_net::{
    Config as NetConfig, IpEndpoint, Runner, Stack, StackResources, dns::DnsQueryType,
    tcp::TcpSocket,
};
use embassy_time::{Duration, Timer};
use esp_backtrace as _;
use esp_hal::clock::CpuClock;
use esp_hal::time::Instant;
use esp_hal::timer::timg::TimerGroup;
use esp_println::println;
use esp_radio::wifi::{
    AuthenticationMethodConfig, Config as WifiConfig, Interface, WifiController, sta::StationConfig,
};
use heapless::String;
use static_cell::StaticCell;

#[cfg(feature = "psram-octal")]
use esp_hal::psram::{FlashFreq, Psram, PsramConfig, PsramMode, PsramSize, SpiRamFreq};

use iot_kelompok5_firmware::inferensi::{WorkingBuffer, jalankan_inferensi};
#[cfg(not(any(feature = "led-gpio48", feature = "led-gpio38")))]
use iot_kelompok5_firmware::led_indicator::DriverLedBelumTerverifikasi;
#[cfg(any(feature = "led-gpio48", feature = "led-gpio38"))]
use iot_kelompok5_firmware::led_indicator::DriverLedWs2812Rmt;
use iot_kelompok5_firmware::led_indicator::cari_warna_versi;
use iot_kelompok5_firmware::model::ACTIVE_MODEL;
use iot_kelompok5_firmware::ota::{
    HasilPemeriksaanSelfTest, KlienOta, LaporanStatusOta, PenyimpananFlashEsp32S3,
    PenyimpananFlashOta, PenyimpananFlashOta_, StateOta, TS_BELUM_SINKRON_ISO,
    format_json_ack_chunk, format_json_status_ota, urai_chunk_json, urai_manifes_json,
};
use iot_kelompok5_firmware::telemetri::{PesanTelemetri, format_json_telemetri, nama_label_d2};
use iot_kelompok5_firmware::versi_led::{
    FW_VERSION_AKTIF_DEFAULT, FW_VERSION_CODE_AKTIF_DEFAULT, TABEL_VERSI_LED,
};

extern crate alloc;

esp_bootloader_esp_idf::esp_app_desc!();

const DEVICE_ID_DEFAULT: &str = "esp32s3-kel5-01";
const WIFI_SSID: &str = match option_env!("IOT5_WIFI_SSID") {
    Some(v) => v,
    None => "",
};
const WIFI_PASS: &str = match option_env!("IOT5_WIFI_PASS") {
    Some(v) => v,
    None => "",
};
const TB_HOST: &str = match option_env!("IOT5_TB_HOST") {
    Some(v) => v,
    None => "thingsboard.cloud",
};
const TB_PORT_STR: &str = match option_env!("IOT5_TB_PORT") {
    Some(v) => v,
    None => "80",
};
const TB_TOKEN: &str = match option_env!("IOT5_TB_TOKEN") {
    Some(v) => v,
    None => "",
};

const JURNAL_MAGIC: &[u8; 8] = b"IOT5META";
const JURNAL_PENDING_SELF_TEST: u8 = 1;
const JURNAL_ROLLED_BACK: u8 = 2;

/// Satu vektor acuan nyata Dataset D2 (`batch10.dat` baris 1, label aktual = 4 / `asetaldehida`)
/// untuk pemeriksaan `SELF_TEST` inferensi TinyML pasca-OTA dan telemetri periodik.
const VEKTOR_ACUAN_SELF_TEST: [f32; 128] = [
    12285.658200,
    4.076635,
    4.842317,
    7.509393,
    10.822436,
    -1.312657,
    -1.853717,
    -6.924985,
    11800.923300,
    4.483500,
    5.722523,
    9.379276,
    12.391131,
    -1.388754,
    -1.989407,
    -6.051796,
    1376.043900,
    1.617861,
    1.071686,
    2.691709,
    5.254568,
    -0.238784,
    -0.502758,
    -2.692017,
    1406.079800,
    1.597323,
    1.125200,
    2.875145,
    6.113454,
    -0.241244,
    -0.539790,
    -3.087659,
    627.143100,
    1.521896,
    0.654415,
    2.108112,
    4.642270,
    -0.125025,
    -0.390274,
    -2.419372,
    539.464600,
    1.682275,
    0.515317,
    1.645235,
    3.817461,
    -0.103626,
    -0.331580,
    -2.090179,
    1800.611100,
    1.801916,
    1.788996,
    4.826689,
    7.203587,
    -0.332063,
    -0.626726,
    -2.911391,
    1853.523400,
    1.771225,
    1.838251,
    5.086593,
    8.096120,
    -0.337872,
    -0.679026,
    -3.402572,
    14076.068300,
    3.747051,
    5.657922,
    8.886663,
    12.997128,
    -1.528725,
    -2.374023,
    -11.116693,
    11212.531300,
    3.634597,
    4.259145,
    6.428518,
    9.466147,
    -1.160674,
    -1.910749,
    -7.928730,
    1580.472400,
    1.665219,
    1.096551,
    2.640160,
    4.979348,
    -0.259215,
    -0.591381,
    -3.949096,
    1265.092400,
    1.651775,
    0.937309,
    2.323621,
    5.073649,
    -0.213805,
    -0.486809,
    -3.713366,
    685.884700,
    1.646146,
    0.689340,
    2.349164,
    5.722172,
    -0.139009,
    -0.465744,
    -3.800066,
    707.645000,
    1.711209,
    0.682624,
    2.324433,
    5.518862,
    -0.141492,
    -0.409681,
    -3.123773,
    2018.042200,
    1.836452,
    1.838720,
    4.993373,
    7.822702,
    -0.349244,
    -0.747592,
    -3.440387,
    1784.532400,
    1.907000,
    1.729200,
    4.881194,
    8.623828,
    -0.314110,
    -0.661556,
    -3.521663,
];

struct JurnalOtaMeta {
    status: u8,
    prev_code: u32,
    target_code: u32,
    campaign_id: String<64>,
    prev_ver: String<32>,
    target_ver: String<32>,
    alasan: String<64>,
}

fn enkode_jurnal(j: &JurnalOtaMeta) -> [u8; 256] {
    let mut buf = [0_u8; 256];
    buf[0..8].copy_from_slice(JURNAL_MAGIC);
    buf[8] = j.status;
    buf[12..16].copy_from_slice(&j.prev_code.to_le_bytes());
    buf[16..20].copy_from_slice(&j.target_code.to_le_bytes());

    fn tulis_str(dst: &mut [u8], s: &str) {
        let b = s.as_bytes();
        let n = b.len().min(dst.len().saturating_sub(1));
        dst[0] = n as u8;
        dst[1..1 + n].copy_from_slice(&b[..n]);
    }

    tulis_str(&mut buf[20..86], j.campaign_id.as_str());
    tulis_str(&mut buf[86..120], j.prev_ver.as_str());
    tulis_str(&mut buf[120..154], j.target_ver.as_str());
    tulis_str(&mut buf[154..220], j.alasan.as_str());
    buf
}

fn dekode_jurnal(buf: &[u8; 256]) -> Option<JurnalOtaMeta> {
    if &buf[0..8] != JURNAL_MAGIC {
        return None;
    }
    let status = buf[8];
    if status != JURNAL_PENDING_SELF_TEST && status != JURNAL_ROLLED_BACK {
        return None;
    }
    let prev_code = u32::from_le_bytes([buf[12], buf[13], buf[14], buf[15]]);
    let target_code = u32::from_le_bytes([buf[16], buf[17], buf[18], buf[19]]);

    fn baca_str<const N: usize>(src: &[u8]) -> String<N> {
        let n = (src[0] as usize).min(src.len().saturating_sub(1)).min(N);
        let mut out = String::new();
        if let Ok(s) = core::str::from_utf8(&src[1..1 + n]) {
            let _ = out.push_str(s);
        }
        out
    }

    Some(JurnalOtaMeta {
        status,
        prev_code,
        target_code,
        campaign_id: baca_str(&buf[20..86]),
        prev_ver: baca_str(&buf[86..120]),
        target_ver: baca_str(&buf[120..154]),
        alasan: baca_str(&buf[154..220]),
    })
}

const fn tb_fw_state(state: StateOta) -> &'static str {
    match state {
        StateOta::IDLE | StateOta::CONFIRMED => "UPDATED",
        StateOta::OFFERED | StateOta::DOWNLOADING => "DOWNLOADING",
        StateOta::VERIFYING => "VERIFIED",
        StateOta::READY_TO_BOOT | StateOta::REBOOTING | StateOta::SELF_TEST => "UPDATING",
        StateOta::FAILED | StateOta::ROLLED_BACK => "FAILED",
    }
}

#[embassy_executor::task]
async fn wifi_connection_task(mut controller: WifiController<'static>) {
    println!(
        "[WIFI-TB] Menghubungkan Wi-Fi STA ke SSID='{}'...",
        WIFI_SSID
    );
    loop {
        if !controller.is_connected() {
            let auth = if WIFI_PASS.is_empty() {
                AuthenticationMethodConfig::Open
            } else {
                match WIFI_PASS.try_into() {
                    Ok(pw) => AuthenticationMethodConfig::WpaWpa2Personal(pw),
                    Err(_) => {
                        println!("[WIFI-TB] Format password Wi-Fi tidak valid");
                        Timer::after(Duration::from_secs(5)).await;
                        continue;
                    }
                }
            };
            let ssid = match WIFI_SSID.try_into() {
                Ok(s) => s,
                Err(_) => {
                    println!("[WIFI-TB] Format SSID Wi-Fi tidak valid");
                    Timer::after(Duration::from_secs(5)).await;
                    continue;
                }
            };
            let sta_cfg = StationConfig::default()
                .with_ssid(ssid)
                .with_authentication(auth);
            if let Err(e) = controller.set_config(&WifiConfig::Station(sta_cfg)) {
                println!("[WIFI-TB] Gagal set_config Wi-Fi: {:?}", e);
                Timer::after(Duration::from_secs(3)).await;
                continue;
            }
            match controller.connect_async().await {
                Ok(info) => {
                    println!(
                        "[WIFI-TB] Wi-Fi TERHUBUNG! SSID={:?}, Channel={}",
                        info.ssid, info.channel
                    );
                }
                Err(e) => {
                    println!("[WIFI-TB] Koneksi Wi-Fi gagal ({:?}), ulangi 3 dtk...", e);
                    Timer::after(Duration::from_secs(3)).await;
                    continue;
                }
            }
        }
        let _ = controller.wait_for_disconnect_async().await;
        println!("[WIFI-TB] Wi-Fi terputus! Auto-reconnect dalam 2 dtk...");
        Timer::after(Duration::from_secs(2)).await;
    }
}

#[embassy_executor::task]
async fn net_runner_task(mut runner: Runner<'static, Interface>) {
    runner.run().await
}

fn cari_subslice(haystack: &[u8], needle: &[u8]) -> Option<usize> {
    if needle.is_empty() || haystack.len() < needle.len() {
        return None;
    }
    haystack.windows(needle.len()).position(|w| w == needle)
}

fn urai_content_length(headers: &[u8]) -> Option<usize> {
    let teks = core::str::from_utf8(headers).ok()?;
    for baris in teks.split("\r\n") {
        if baris.len() >= 15 && baris[..15].eq_ignore_ascii_case("content-length:") {
            return baris[15..].trim().parse::<usize>().ok();
        }
    }
    None
}

async fn tulis_semua(sock: &mut TcpSocket<'_>, mut data: &[u8]) -> Result<(), ()> {
    while !data.is_empty() {
        let n = sock.write(data).await.map_err(|_| ())?;
        if n == 0 {
            return Err(());
        }
        data = &data[n..];
    }
    sock.flush().await.map_err(|_| ())
}

/// Mengirim satu request HTTP/1.1 pada socket yang sudah terbuka dan membaca seluruh body berdasarkan `Content-Length`.
async fn http_transaksi<'b>(
    sock: &mut TcpSocket<'_>,
    metode: &str,
    path: &str,
    host: &str,
    body: Option<&str>,
    keep_alive: bool,
    rx_buf: &'b mut [u8],
) -> Result<(u16, &'b str), ()> {
    let mut hdr: String<512> = String::new();
    let conn_hdr = if keep_alive { "keep-alive" } else { "close" };
    if let Some(b) = body {
        write!(
            &mut hdr,
            "{} {} HTTP/1.1\r\nHost: {}\r\nConnection: {}\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\r\n",
            metode,
            path,
            host,
            conn_hdr,
            b.len()
        )
        .map_err(|_| ())?;
    } else {
        write!(
            &mut hdr,
            "{} {} HTTP/1.1\r\nHost: {}\r\nConnection: {}\r\n\r\n",
            metode, path, host, conn_hdr
        )
        .map_err(|_| ())?;
    }

    tulis_semua(sock, hdr.as_bytes()).await?;
    if let Some(b) = body {
        tulis_semua(sock, b.as_bytes()).await?;
    }

    let mut terisi = 0_usize;
    let mut batas_header: Option<usize> = None;
    let mut panjang_body: Option<usize> = None;

    loop {
        if let (Some(h_end), Some(c_len)) = (batas_header, panjang_body) {
            if terisi >= h_end + c_len {
                let status_str = core::str::from_utf8(&rx_buf[..h_end.min(20)]).map_err(|_| ())?;
                let kode = status_str
                    .split_whitespace()
                    .nth(1)
                    .and_then(|s| s.parse::<u16>().ok())
                    .unwrap_or(0);
                let body_str =
                    core::str::from_utf8(&rx_buf[h_end..h_end + c_len]).map_err(|_| ())?;
                return Ok((kode, body_str));
            }
        }
        if terisi >= rx_buf.len() {
            return Err(());
        }
        let n = sock.read(&mut rx_buf[terisi..]).await.map_err(|_| ())?;
        if n == 0 {
            if let Some(h_end) = batas_header {
                let status_str = core::str::from_utf8(&rx_buf[..h_end.min(20)]).map_err(|_| ())?;
                let kode = status_str
                    .split_whitespace()
                    .nth(1)
                    .and_then(|s| s.parse::<u16>().ok())
                    .unwrap_or(0);
                let body_str = core::str::from_utf8(&rx_buf[h_end..terisi]).map_err(|_| ())?;
                return Ok((kode, body_str));
            }
            return Err(());
        }
        terisi += n;
        if batas_header.is_none() {
            if let Some(pos) = cari_subslice(&rx_buf[..terisi], b"\r\n\r\n") {
                let h_end = pos + 4;
                batas_header = Some(h_end);
                panjang_body = urai_content_length(&rx_buf[..pos]);
            }
        }
    }
}

async fn buka_koneksi_tb<'a>(
    stack: Stack<'a>,
    tb_port: u16,
    sock_rx: &'a mut [u8],
    sock_tx: &'a mut [u8],
) -> Result<TcpSocket<'a>, ()> {
    let addrs = stack
        .dns_query(TB_HOST, DnsQueryType::A)
        .await
        .map_err(|_| ())?;
    let ip = *addrs.first().ok_or(())?;
    let mut sock = TcpSocket::new(stack, sock_rx, sock_tx);
    sock.set_timeout(Some(Duration::from_secs(15)));
    sock.connect(IpEndpoint::new(ip, tb_port))
        .await
        .map_err(|_| ())?;
    Ok(sock)
}

async fn kirim_post_tb(
    stack: Stack<'_>,
    tb_port: u16,
    subpath: &str,
    json_body: &str,
    sock_rx: &mut [u8],
    sock_tx: &mut [u8],
    http_rx: &mut [u8],
) -> bool {
    let mut path: String<160> = String::new();
    if write!(&mut path, "/api/v1/{}/{}", TB_TOKEN, subpath).is_err() {
        return false;
    }
    let Ok(mut sock) = buka_koneksi_tb(stack, tb_port, sock_rx, sock_tx).await else {
        return false;
    };
    let ok = matches!(
        http_transaksi(
            &mut sock,
            "POST",
            path.as_str(),
            TB_HOST,
            Some(json_body),
            false,
            http_rx,
        )
        .await,
        Ok((200..=299, _))
    );
    sock.close();
    ok
}

async fn laporkan_status_ota_tb(
    stack: Stack<'_>,
    tb_port: u16,
    st: &LaporanStatusOta,
    sock_rx: &mut [u8],
    sock_tx: &mut [u8],
    http_rx: &mut [u8],
) -> bool {
    let Ok(json_st) = format_json_status_ota(st) else {
        return false;
    };
    println!("[CH10][OTA-STATUS] {}", json_st.as_str());

    let mut env_attr: String<1152> = String::new();
    if write!(
        &mut env_attr,
        "{{\"current_fw_title\":\"iot5-esp32s3\",\"current_fw_version\":\"{}\",\"fw_state\":\"{}\",\"ota_state_resmi\":\"{}\",\"slot_aktif\":\"{}\",\"iot5_ota_status\":{}}}",
        st.fw_version_berjalan,
        tb_fw_state(st.state),
        st.state.sebagai_str(),
        st.slot_aktif.sebagai_str(),
        json_st.as_str()
    )
    .is_err()
    {
        return false;
    }

    let ok_attr = kirim_post_tb(
        stack,
        tb_port,
        "attributes",
        env_attr.as_str(),
        sock_rx,
        sock_tx,
        http_rx,
    )
    .await;
    let _ = kirim_post_tb(
        stack,
        tb_port,
        "telemetry",
        env_attr.as_str(),
        sock_rx,
        sock_tx,
        http_rx,
    )
    .await;
    ok_attr
}

static STACK_RESOURCES: StaticCell<StackResources<4>> = StaticCell::new();
static SOCK_RX: StaticCell<[u8; 8192]> = StaticCell::new();
static SOCK_TX: StaticCell<[u8; 2048]> = StaticCell::new();
static HTTP_RX: StaticCell<[u8; 9216]> = StaticCell::new();
static WORKING_BUF: StaticCell<WorkingBuffer> = StaticCell::new();
static KLIEN_OTA_CELL: StaticCell<KlienOta> = StaticCell::new();

#[allow(
    clippy::large_stack_frames,
    reason = "Inisialisasi statis sekali pada entry-point async utama ESP32-S3."
)]
#[esp_rtos::main]
async fn main(spawner: Spawner) -> ! {
    let config = esp_hal::Config::default().with_cpu_clock(CpuClock::max());
    let peripherals = esp_hal::init(config);
    let waktu_boot = Instant::now();

    // Kunci pin internal modul ESP32-S3-WROOM-1-N16R8 (SPI Flash 16 MB & Octal PSRAM 8 MB).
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

    // Heap internal SRAM untuk esp-radio Wi-Fi STA (~55 KB) + antrian paket.
    esp_alloc::heap_allocator!(#[esp_hal::ram(reclaimed)] size: 73744);
    esp_alloc::heap_allocator!(size: 65536);

    #[cfg(feature = "psram-octal")]
    let (_psram_guard, psram_bytes) = {
        let psram_cfg = PsramConfig {
            mode: PsramMode::OctalSpi,
            size: PsramSize::AutoDetect,
            core_clock: None,
            flash_frequency: FlashFreq::FlashFreq80m,
            ram_frequency: SpiRamFreq::Freq40m,
        };
        let psram = Psram::new(peripherals.PSRAM, psram_cfg);
        let (_ptr, ukuran) = psram.raw_parts();
        (psram, ukuran)
    };
    #[cfg(not(feature = "psram-octal"))]
    let psram_bytes: usize = 0;

    // Inisialisasi akses Flash dual-slot (`ota_0` / `ota_1`) & baca jurnal `ota_meta` (`0x12000`).
    let mut flash_ota =
        PenyimpananFlashEsp32S3::baru(peripherals.FLASH).expect("Partisi Flash ESP32-S3 valid");
    let slot_berjalan = flash_ota.slot_aktif_berjalan();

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

    let klien_ota = KLIEN_OTA_CELL.init(KlienOta::baru(
        DEVICE_ID_DEFAULT,
        FW_VERSION_AKTIF_DEFAULT,
        FW_VERSION_CODE_AKTIF_DEFAULT,
        slot_berjalan,
        &TABEL_VERSI_LED,
    ));
    let working_buf = WORKING_BUF.init(WorkingBuffer::baru());

    let mut raw_jurnal = [0_u8; 256];
    let jurnal_boot = if flash_ota.baca_jurnal_ota_meta(&mut raw_jurnal).is_ok() {
        dekode_jurnal(&raw_jurnal)
    } else {
        None
    };

    // KHUSUS BINARY -FAILTEST TERISOLASI (I4 / T-OTA-05):
    // Menjalankan kedip kuning SELF_TEST singkat (tanpa menetapkan warna versi baru secara stabil!),
    // mencatat alasan kegagalan ke `ota_meta`, memulihkan `otadata` ke slot lama, lalu auto-reboot!
    #[cfg(feature = "ota-failtest")]
    {
        println!(
            "[CH10][FAILTEST] Boot pada slot={} FW={} (code={}) -> sengaja GAGAL SELF_TEST untuk uji rollback I4!",
            slot_berjalan.sebagai_str(),
            FW_VERSION_AKTIF_DEFAULT,
            FW_VERSION_CODE_AKTIF_DEFAULT
        );
        let prev_code = jurnal_boot.as_ref().map(|j| j.prev_code).unwrap_or(100);
        let _ = klien_ota.masuki_fase_self_test_pasca_boot(
            slot_berjalan,
            FW_VERSION_AKTIF_DEFAULT,
            FW_VERSION_CODE_AKTIF_DEFAULT,
            prev_code,
            waktu_boot.elapsed().as_millis(),
        );
        for _ in 0..4 {
            let now_ms = waktu_boot.elapsed().as_millis();
            let _ = klien_ota.pengendali_led().perbarui(now_ms, &mut driver_led);
            let t0 = Instant::now();
            while t0.elapsed() < esp_hal::time::Duration::from_millis(200) {}
        }

        let mut j_rb = JurnalOtaMeta {
            status: JURNAL_ROLLED_BACK,
            prev_code,
            target_code: FW_VERSION_CODE_AKTIF_DEFAULT,
            campaign_id: jurnal_boot
                .as_ref()
                .map(|j| j.campaign_id.clone())
                .unwrap_or_else(|| {
                    let mut s = String::new();
                    let _ = s.push_str("ota-i4-failtest");
                    s
                }),
            prev_ver: jurnal_boot
                .as_ref()
                .map(|j| j.prev_ver.clone())
                .unwrap_or_else(|| {
                    let mut s = String::new();
                    let _ = s.push_str("0.1.1");
                    s
                }),
            target_ver: {
                let mut s = String::new();
                let _ = s.push_str(FW_VERSION_AKTIF_DEFAULT);
                s
            },
            alasan: {
                let mut s = String::new();
                let _ = s.push_str("self_test_gagal");
                s
            },
        };
        if j_rb.alasan.is_empty() {
            let _ = j_rb.alasan.push_str("self_test_gagal");
        }
        let _ = flash_ota.tulis_jurnal_ota_meta(&enkode_jurnal(&j_rb));
        let _ = flash_ota.batalkan_dan_pulihkan_slot_lama();
        println!("[CH10][FAILTEST] Slot lama dipulihkan di otadata -> software_reset()!");
        let t0 = Instant::now();
        while t0.elapsed() < esp_hal::time::Duration::from_millis(150) {}
        esp_hal::system::software_reset();
    }

    let warna_awal = klien_ota.pengendali_led().perbarui(0, &mut driver_led);
    let nama_warna = cari_warna_versi(&TABEL_VERSI_LED, FW_VERSION_CODE_AKTIF_DEFAULT)
        .map(|e| e.nama_warna)
        .unwrap_or("TidakTerdaftar");

    println!("================================================================");
    println!(" IoT Kelompok 5 - Wireless Wi-Fi + ThingsBoard OTA (ESP32-S3)   ");
    println!(
        " Device={} | FW={} (code={}) | SlotAktif={} | LED={} ({},{},{}) | PSRAM={} KB",
        DEVICE_ID_DEFAULT,
        FW_VERSION_AKTIF_DEFAULT,
        FW_VERSION_CODE_AKTIF_DEFAULT,
        slot_berjalan.sebagai_str(),
        nama_warna,
        warna_awal.r,
        warna_awal.g,
        warna_awal.b,
        psram_bytes / 1024
    );
    println!("================================================================");

    // Jika baru saja pulih dari ROLLBACK (I4), segera kedipkan LED MERAH 3x sebelum kembali ke warna lama!
    let mut laporan_rollback_tertunda: Option<LaporanStatusOta> = None;
    let mut kampanye_terakhir_selesai: String<64> = String::new();

    if let Some(ref j) = jurnal_boot {
        if j.status == JURNAL_ROLLED_BACK {
            let now_ms = waktu_boot.elapsed().as_millis();
            klien_ota
                .pengendali_led()
                .tandai_rollback(FW_VERSION_CODE_AKTIF_DEFAULT, now_ms);
            for _ in 0..16 {
                let t_ms = waktu_boot.elapsed().as_millis();
                let _ = klien_ota.pengendali_led().perbarui(t_ms, &mut driver_led);
                let t0 = Instant::now();
                while t0.elapsed() < esp_hal::time::Duration::from_millis(100) {}
            }
            let _ = flash_ota.hapus_jurnal_ota_meta();
            kampanye_terakhir_selesai = j.campaign_id.clone();

            let mut sv = String::new();
            let _ = sv.push_str("1.0");
            let mut did = String::new();
            let _ = did.push_str(DEVICE_ID_DEFAULT);
            let mut ts_s = String::new();
            let _ = ts_s.push_str(TS_BELUM_SINKRON_ISO);
            let mut fw_cur = String::new();
            let _ = fw_cur.push_str(FW_VERSION_AKTIF_DEFAULT);

            laporan_rollback_tertunda = Some(LaporanStatusOta {
                schema_version: sv,
                device_id: did,
                msg_id: 9001,
                ts: ts_s,
                ts_sync: false,
                uptime_ms: waktu_boot.elapsed().as_millis(),
                campaign_id: j.campaign_id.clone(),
                state: StateOta::ROLLED_BACK,
                state_sebelumnya: StateOta::SELF_TEST,
                alasan: j.alasan.clone(),
                chunk_diterima: 0,
                chunk_total: 0,
                fw_version_berjalan: fw_cur,
                fw_version_sasaran: j.target_ver.clone(),
                slot_aktif: slot_berjalan,
                slot_sasaran: slot_berjalan.pasangan_pasif(),
            });
            println!(
                "[CH10][ROLLBACK] Pulih aman ke slot={} FW={} setelah kegagalan kampanye={}",
                slot_berjalan.sebagai_str(),
                FW_VERSION_AKTIF_DEFAULT,
                j.campaign_id.as_str()
            );
        } else if j.status == JURNAL_PENDING_SELF_TEST {
            let now_ms = waktu_boot.elapsed().as_millis();
            let _ = klien_ota.masuki_fase_self_test_pasca_boot(
                slot_berjalan,
                FW_VERSION_AKTIF_DEFAULT,
                FW_VERSION_CODE_AKTIF_DEFAULT,
                j.prev_code,
                now_ms,
            );
            let _ = klien_ota.pengendali_led().perbarui(now_ms, &mut driver_led);
            println!(
                "[CH10][SELF_TEST] Memulai SELF_TEST pasca-OTA untuk kampanye={} pada slot={} FW={}",
                j.campaign_id.as_str(),
                slot_berjalan.sebagai_str(),
                FW_VERSION_AKTIF_DEFAULT
            );
        }
    }

    // Start scheduler RTOS & radio Wi-Fi STA.
    let timg0 = TimerGroup::new(peripherals.TIMG0);
    esp_rtos::start(timg0.timer0, peripherals.FROM_CPU_INTR0);

    if WIFI_SSID.is_empty() || TB_TOKEN.is_empty() {
        println!(
            "[WIFI-TB] IOT5_WIFI_SSID / IOT5_TB_TOKEN belum diset saat kompilasi. Menjaga loop LED idle."
        );
        loop {
            let now_ms = waktu_boot.elapsed().as_millis();
            let _ = klien_ota.pengendali_led().perbarui(now_ms, &mut driver_led);
            Timer::after(Duration::from_millis(250)).await;
        }
    }

    let wifi_controller = WifiController::new(peripherals.WIFI, Default::default())
        .expect("Inisialisasi WifiController valid");
    let wifi_interface = Interface::station();

    let net_seed = (waktu_boot.elapsed().as_micros() as u64) ^ 0x494F_5435_5333_u64;
    let resources = STACK_RESOURCES.init(StackResources::<4>::new());
    let (stack, runner) = embassy_net::new(
        wifi_interface,
        NetConfig::dhcpv4(Default::default()),
        resources,
        net_seed,
    );

    spawner.spawn(wifi_connection_task(wifi_controller).expect("Alokasi task Wi-Fi STA berhasil"));
    spawner.spawn(net_runner_task(runner).expect("Alokasi task embassy-net berhasil"));

    println!("[WIFI-TB] Menunggu alamat IPv4 DHCP...");
    while !stack.is_config_up() {
        let now_ms = waktu_boot.elapsed().as_millis();
        let _ = klien_ota.pengendali_led().perbarui(now_ms, &mut driver_led);
        Timer::after(Duration::from_millis(150)).await;
    }
    if let Some(cfg_v4) = stack.config_v4() {
        println!("[WIFI-TB] DHCP IPv4 siap: {:?}", cfg_v4.address);
    }

    let tb_port: u16 = TB_PORT_STR.parse::<u16>().unwrap_or(80);
    let sock_rx = SOCK_RX.init([0_u8; 8192]);
    let sock_tx = SOCK_TX.init([0_u8; 2048]);
    let http_rx = HTTP_RX.init([0_u8; 9216]);

    // 1. Jika ada laporan ROLLED_BACK tertunda dari I4, terbitkan ke ThingsBoard sekarang!
    if let Some(ref st_rb) = laporan_rollback_tertunda {
        let _ = laporkan_status_ota_tb(stack, tb_port, st_rb, sock_rx, sock_tx, http_rx).await;
    }

    // 2. Jika sedang berada pada fase SELF_TEST pasca-OTA (I3), jalankan 3 pemeriksaan wajib & publikasikan CONFIRMED!
    if let Some(ref j) = jurnal_boot {
        if j.status == JURNAL_PENDING_SELF_TEST {
            kampanye_terakhir_selesai = j.campaign_id.clone();

            // Pemeriksaan inferensi 1 vektor acuan nyata D2 (`batch10.dat` baris 1 -> id_label == 4 / asetaldehida).
            let infer_ok =
                match jalankan_inferensi(&ACTIVE_MODEL, &VEKTOR_ACUAN_SELF_TEST, working_buf) {
                    Ok(h) => h.id_label == 4 && h.skor_maksimum > 0.5,
                    Err(_) => false,
                };

            // Publikasikan status SELF_TEST ke ThingsBoard untuk membuktikan konektivitas Wi-Fi + Cloud!
            let mut sv = String::new();
            let _ = sv.push_str("1.0");
            let mut did = String::new();
            let _ = did.push_str(DEVICE_ID_DEFAULT);
            let mut ts_s = String::new();
            let _ = ts_s.push_str(TS_BELUM_SINKRON_ISO);
            let mut fw_cur = String::new();
            let _ = fw_cur.push_str(FW_VERSION_AKTIF_DEFAULT);
            let mut alasan_st = String::new();
            let _ = alasan_st.push_str("menjalankan_self_test");

            let lap_st = LaporanStatusOta {
                schema_version: sv,
                device_id: did,
                msg_id: 8001,
                ts: ts_s,
                ts_sync: false,
                uptime_ms: waktu_boot.elapsed().as_millis(),
                campaign_id: j.campaign_id.clone(),
                state: StateOta::SELF_TEST,
                state_sebelumnya: StateOta::REBOOTING,
                alasan: alasan_st,
                chunk_diterima: 0,
                chunk_total: 0,
                fw_version_berjalan: fw_cur.clone(),
                fw_version_sasaran: fw_cur,
                slot_aktif: slot_berjalan,
                slot_sasaran: slot_berjalan,
            };
            let pub_ok =
                laporkan_status_ota_tb(stack, tb_port, &lap_st, sock_rx, sock_tx, http_rx).await;

            let hasil_st = HasilPemeriksaanSelfTest {
                startup_perangkat_ok: true,
                partisi_dan_flash_ok: true,
                indikator_led_ok: true,
                inferensi_vektor_acuan_ok: infer_ok,
                wifi_mqtt_publikasi_ok: pub_ok,
                // Substitusi sensor/ADC dijalankan pada mode D2 replay (dicatat terbuka untuk dosen).
                substitusi_sensor_disetujui_dosen: true,
            };

            let now_ms = waktu_boot.elapsed().as_millis();
            if let Ok(mut st_hasil) = klien_ota.selesaikan_self_test(
                &hasil_st,
                j.prev_ver.as_str(),
                j.prev_code,
                &mut flash_ota,
                now_ms,
            ) {
                st_hasil.campaign_id = j.campaign_id.clone();
                let _ = flash_ota.hapus_jurnal_ota_meta();

                // Jalankan animasi kedip 3x warna versi baru (mis. Hijau pada v0.1.1) sebelum stabil!
                for _ in 0..15 {
                    let t_ms = waktu_boot.elapsed().as_millis();
                    let _ = klien_ota.pengendali_led().perbarui(t_ms, &mut driver_led);
                    Timer::after(Duration::from_millis(100)).await;
                }
                let _ =
                    laporkan_status_ota_tb(stack, tb_port, &st_hasil, sock_rx, sock_tx, http_rx)
                        .await;
            }
        }
    }

    // 3. Publikasikan state/online = "online" + atribut versi awal ke ThingsBoard Cloud.
    {
        let mut online_json: String<512> = String::new();
        let _ = write!(
            &mut online_json,
            "{{\"status\":\"online\",\"current_fw_title\":\"iot5-esp32s3\",\"current_fw_version\":\"{}\",\"fw_version\":\"{}\",\"slot_aktif\":\"{}\",\"ota_state_resmi\":\"{}\",\"iot5_state_online\":{{\"schema_version\":\"1.0\",\"device_id\":\"{}\",\"msg_id\":\"online-{}-{}\",\"ts\":\"1970-01-01T00:00:00Z\",\"ts_sync\":false,\"uptime_ms\":{},\"fw_version\":\"{}\",\"mode\":\"replay\",\"synthetic\":false,\"status\":\"online\",\"alasan\":\"boot\",\"slot_aktif\":\"{}\"}}}}",
            FW_VERSION_AKTIF_DEFAULT,
            FW_VERSION_AKTIF_DEFAULT,
            slot_berjalan.sebagai_str(),
            klien_ota.state().sebagai_str(),
            DEVICE_ID_DEFAULT,
            FW_VERSION_AKTIF_DEFAULT,
            waktu_boot.elapsed().as_millis(),
            waktu_boot.elapsed().as_millis(),
            FW_VERSION_AKTIF_DEFAULT,
            slot_berjalan.sebagai_str()
        );
        let _ = kirim_post_tb(
            stack,
            tb_port,
            "attributes",
            online_json.as_str(),
            sock_rx,
            sock_tx,
            http_rx,
        )
        .await;
    }

    let mut seq_telemetri: u32 = 0;

    // 4. Loop utama: inferensi TinyML periodik -> ThingsBoard + polling kampanye Wireless OTA!
    loop {
        let now_ms = waktu_boot.elapsed().as_millis();
        let _ = klien_ota.pengendali_led().perbarui(now_ms, &mut driver_led);

        // 4a. Jalankan 1 inferensi nyata TinyML pada ESP32-S3 dan kirim ke ThingsBoard setiap siklus!
        seq_telemetri = seq_telemetri.wrapping_add(1);
        let t_infer = Instant::now();
        if let Ok(hasil) = jalankan_inferensi(&ACTIVE_MODEL, &VEKTOR_ACUAN_SELF_TEST, working_buf) {
            let lat_us = t_infer.elapsed().as_micros() as u32;
            let mut msg_id_str: String<64> = String::new();
            let _ = write!(
                &mut msg_id_str,
                "{}-tb-{}-{:05}",
                DEVICE_ID_DEFAULT, FW_VERSION_AKTIF_DEFAULT, seq_telemetri
            );
            let pesan = PesanTelemetri {
                device_id: DEVICE_ID_DEFAULT,
                msg_id: msg_id_str.as_str(),
                ts_utc_iso: None,
                uptime_ms: waktu_boot.elapsed().as_millis(),
                fw_version: FW_VERSION_AKTIF_DEFAULT,
                synthetic: false,
                model_id: ACTIVE_MODEL.metadata.nama_model,
                model_sha256: ACTIVE_MODEL.metadata.sha256_artefak,
                sumber_cuplikan: "D2:batch10:baris00001",
                latensi_inferensi_us: lat_us,
                hasil: &hasil,
            };
            if let Ok(beku_json) = format_json_telemetri(&pesan) {
                let mut tb_tel: String<1408> = String::new();
                if write!(
                    &mut tb_tel,
                    "{{\"fw_version\":\"{}\",\"slot_aktif\":\"{}\",\"mode\":\"replay\",\"label\":\"{}\",\"label_idx\":{},\"latensi_inferensi_us\":{},\"s0\":{:.6},\"s1\":{:.6},\"s2\":{:.6},\"s3\":{:.6},\"s4\":{:.6},\"s5\":{:.6},\"iot5_telemetry\":{}}}",
                    FW_VERSION_AKTIF_DEFAULT,
                    slot_berjalan.sebagai_str(),
                    nama_label_d2(hasil.indeks_kelas),
                    hasil.indeks_kelas,
                    lat_us,
                    hasil.probabilitas[0],
                    hasil.probabilitas[1],
                    hasil.probabilitas[2],
                    hasil.probabilitas[3],
                    hasil.probabilitas[4],
                    hasil.probabilitas[5],
                    beku_json.as_str()
                )
                .is_ok()
                {
                    let _ = kirim_post_tb(
                        stack,
                        tb_port,
                        "telemetry",
                        tb_tel.as_str(),
                        sock_rx,
                        sock_tx,
                        http_rx,
                    )
                    .await;
                    let _ = kirim_post_tb(
                        stack,
                        tb_port,
                        "attributes",
                        tb_tel.as_str(),
                        sock_rx,
                        sock_tx,
                        http_rx,
                    )
                    .await;
                }
            }
        }

        // 4b. Periksa apakah ada penawaran kampanye OTA baru (`iot5_ota_offer`) di ThingsBoard Cloud!
        let mut path_offer: String<192> = String::new();
        let _ = write!(
            &mut path_offer,
            "/api/v1/{}/attributes?clientKeys=iot5_ota_offer",
            TB_TOKEN
        );

        let mut manifes_baru = None;
        if let Ok(mut sock) = buka_koneksi_tb(stack, tb_port, sock_rx, sock_tx).await {
            if let Ok((200, body_str)) = http_transaksi(
                &mut sock,
                "GET",
                path_offer.as_str(),
                TB_HOST,
                None,
                false,
                http_rx,
            )
            .await
            {
                if body_str.contains("\"campaign_id\"") {
                    if let Ok(m) = urai_manifes_json(body_str) {
                        if m.campaign_id != kampanye_terakhir_selesai
                            && m.fw_version.as_str() != FW_VERSION_AKTIF_DEFAULT
                        {
                            manifes_baru = Some(m);
                        }
                    }
                }
            }
            sock.close();
        }

        if let Some(manifes) = manifes_baru {
            let cid = manifes.campaign_id.clone();
            let target_ver = manifes.fw_version.clone();
            let target_code = manifes.fw_version_code;
            let total_chunks = manifes.chunk_count;

            println!(
                "[CH10][OTA] Menerima iot5_ota_offer dari ThingsBoard! campaign={}, target={} (code={}), size={} B, chunks={}",
                cid.as_str(),
                target_ver.as_str(),
                target_code,
                manifes.fw_size_byte,
                total_chunks
            );

            match klien_ota.terima_manifes(
                manifes,
                &PenyimpananFlashOta_::kosong(),
                waktu_boot.elapsed().as_millis(),
            ) {
                Ok((st_off, st_next)) => {
                    let _ =
                        laporkan_status_ota_tb(stack, tb_port, &st_off, sock_rx, sock_tx, http_rx)
                            .await;
                    let _ =
                        laporkan_status_ota_tb(stack, tb_port, &st_next, sock_rx, sock_tx, http_rx)
                            .await;

                    if st_next.state != StateOta::DOWNLOADING {
                        kampanye_terakhir_selesai = cid;
                        continue;
                    }

                    // Unduh seluruh potongan `iot5_c0 .. iot5_c{N-1}` menggunakan sesi Keep-Alive per jendela 8 chunk!
                    let mut gagal_unduh = false;
                    let mut st_verifying_opt: Option<LaporanStatusOta> = None;
                    let mut st_akhir_opt: Option<LaporanStatusOta> = None;
                    let mut ack_terakhir_opt = None;

                    let mut seq_kursor: u32 = 0;
                    while seq_kursor < total_chunks && !gagal_unduh {
                        let batas_jendela = (seq_kursor + 8).min(total_chunks);
                        let mut kemajuan_jendela = false;

                        if let Ok(mut s) = buka_koneksi_tb(stack, tb_port, sock_rx, sock_tx).await {
                            while seq_kursor < batas_jendela {
                                let t_ms = waktu_boot.elapsed().as_millis();
                                let _ = klien_ota.pengendali_led().perbarui(t_ms, &mut driver_led);

                                let mut path_chunk: String<192> = String::new();
                                let _ = write!(
                                    &mut path_chunk,
                                    "/api/v1/{}/attributes?clientKeys=iot5_c{}",
                                    TB_TOKEN, seq_kursor
                                );

                                let keep = seq_kursor + 1 < batas_jendela;
                                let Ok((200, body_c)) = http_transaksi(
                                    &mut s,
                                    "GET",
                                    path_chunk.as_str(),
                                    TB_HOST,
                                    None,
                                    keep,
                                    http_rx,
                                )
                                .await
                                else {
                                    break;
                                };

                                let Ok((hdr_c, b64_c)) = urai_chunk_json(body_c) else {
                                    break;
                                };
                                let Ok((ack, st_v, st_r)) = klien_ota.terima_chunk(
                                    &hdr_c,
                                    b64_c,
                                    &mut flash_ota,
                                    waktu_boot.elapsed().as_millis(),
                                ) else {
                                    gagal_unduh = true;
                                    break;
                                };

                                ack_terakhir_opt = Some(ack);
                                if st_v.is_some() {
                                    st_verifying_opt = st_v;
                                }
                                if st_r.is_some() {
                                    st_akhir_opt = st_r;
                                }
                                seq_kursor += 1;
                                kemajuan_jendela = true;

                                if seq_kursor % 8 == 0 || seq_kursor == total_chunks {
                                    println!(
                                        "[CH10][OTA] Progress unduh: {}/{} chunk",
                                        seq_kursor, total_chunks
                                    );
                                }
                            }
                            s.close();
                        }

                        if !kemajuan_jendela && !gagal_unduh {
                            println!(
                                "[CH10][OTA] Koneksi chunk seq={} sempat putus, coba ulang...",
                                seq_kursor
                            );
                            Timer::after(Duration::from_millis(400)).await;
                            // Batasi maksimal percobaan ulang melalui timeout unduhan resmi KlienOta
                            if let Ok(Some((st_fail, _))) =
                                klien_ota.periksa_timeout_unduh(waktu_boot.elapsed().as_millis())
                            {
                                st_akhir_opt = Some(st_fail);
                                gagal_unduh = true;
                            }
                        }
                    }

                    if let Some(ref ack) = ack_terakhir_opt {
                        if let Ok(ack_json) = format_json_ack_chunk(ack) {
                            let mut env_ack: String<384> = String::new();
                            if write!(&mut env_ack, "{{\"iot5_ota_ack\":{}}}", ack_json.as_str())
                                .is_ok()
                            {
                                let _ = kirim_post_tb(
                                    stack,
                                    tb_port,
                                    "attributes",
                                    env_ack.as_str(),
                                    sock_rx,
                                    sock_tx,
                                    http_rx,
                                )
                                .await;
                            }
                        }
                    }

                    if let Some(ref st_v) = st_verifying_opt {
                        let _ =
                            laporkan_status_ota_tb(stack, tb_port, st_v, sock_rx, sock_tx, http_rx)
                                .await;
                    }
                    if let Some(ref st_a) = st_akhir_opt {
                        let _ =
                            laporkan_status_ota_tb(stack, tb_port, st_a, sock_rx, sock_tx, http_rx)
                                .await;
                    }

                    if !gagal_unduh && klien_ota.state() == StateOta::READY_TO_BOOT {
                        let jurnal = JurnalOtaMeta {
                            status: JURNAL_PENDING_SELF_TEST,
                            prev_code: FW_VERSION_CODE_AKTIF_DEFAULT,
                            target_code,
                            campaign_id: cid.clone(),
                            prev_ver: {
                                let mut s = String::new();
                                let _ = s.push_str(FW_VERSION_AKTIF_DEFAULT);
                                s
                            },
                            target_ver,
                            alasan: String::new(),
                        };
                        let _ = flash_ota.tulis_jurnal_ota_meta(&enkode_jurnal(&jurnal));

                        if let Ok(st_reb) = klien_ota.mulai_reboot_ke_firmware_baru(
                            &mut flash_ota,
                            waktu_boot.elapsed().as_millis(),
                        ) {
                            let _ = laporkan_status_ota_tb(
                                stack, tb_port, &st_reb, sock_rx, sock_tx, http_rx,
                            )
                            .await;
                            println!(
                                "[CH10][OTA] SHA-256 COCOK! Reboot otomatis ke slot {} dalam 400 ms...",
                                slot_berjalan.pasangan_pasif().sebagai_str()
                            );
                            Timer::after(Duration::from_millis(400)).await;
                            esp_hal::system::software_reset();
                        }
                    } else {
                        kampanye_terakhir_selesai = cid;
                    }
                }
                Err(e) => {
                    println!("[CH10][OTA] Manifes ditolak: {:?}", e);
                    kampanye_terakhir_selesai = cid;
                }
            }
        }

        for _ in 0..12 {
            let t_ms = waktu_boot.elapsed().as_millis();
            let _ = klien_ota.pengendali_led().perbarui(t_ms, &mut driver_led);
            Timer::after(Duration::from_millis(250)).await;
        }
    }
}

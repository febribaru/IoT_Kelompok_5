# Rencana Pengujian Wajib T-OTA-01 s.d. T-OTA-07 & Rancangan Substitusi Self-Test

**PIC:** Febri (Kelas 5A)

---

## 1. Rancangan Substitusi `SELF_TEST` Tanpa Sensor Gas Fisik (Menunggu Persetujuan Dosen)

Sesuai panduan dosen, `SELF_TEST` pasca-OTA mencakup pemeriksaan perangkat keras, inferensi satu vektor acuan, serta sambungan Wi-Fi/MQTT dengan satu publikasi status berhasil. Karena setup proyek **tidak memiliki sensor gas fisik, ADC eksternal, maupun ADS1115**, firmware tidak memalsukan pembacaan ADC dan mengusulkan pemeriksaan pengganti berikut pada `HasilPemeriksaanSelfTest` ([`firmware/src/ota.rs`](../../../firmware/src/ota.rs)):

1. **`startup_perangkat_ok`:** Inisialisasi CPU 240 MHz ESP32-S3, penguncian pin Flash/Octal PSRAM (`GPIO27..37`), dan pemeriksaan memori bebas panik.
2. **`partisi_dan_flash_ok`:** Pembacaan tabel partisi 16 MB, kecocokan slot MMU yang di-boot (`ota_0`/`ota_1`), serta akses baca partisi `otadata`.
3. **`indikator_led_ok`:** Mesin keadaan `PengendaliLedOta` aktif pada mode kedip kuning `SELF_TEST`.
4. **`inferensi_vektor_acuan_ok`:** Eksekusi satu kali `inferensi::jalankan_inferensi` Chapter 7 menggunakan satu vektor acuan D2 yang tertanam dan pencocokan label prediksi terhadap ekspektasi.
5. **`wifi_mqtt_publikasi_ok`:** Tersambung ke Wi-Fi serta broker MQTT (integrasi dengan Chapter 9 Boy) dan berhasil memublikasikan minimal satu pesan status.
6. **`substitusi_sensor_disetujui_dosen`:** Flag penjaga eksplisit (`CATATAN_DEVIASI_SELF_TEST_SENSOR`) yang menandai bahwa penghilangan uji ADC/sensor fisik merupakan **deviasi yang wajib disetujui dosen**. Apabila salah satu dari ke-6 butir bernilai `false` atau waktu melewati `timeout_self_test_s`, `KlienOta` **menolak mengirim `CONFIRMED`** dan langsung menjalankan rollback ke `ROLLED_BACK`.

---

## 2. Matriks Skenario Pengujian Wajib (`T-OTA-01` s.d. `T-OTA-07`)

| Kode Uji | Skenario Pengujian | Kriteria Lulus & Bukti Wajib | Status Unit Test Emulator (`cargo test` & Python) | Status Papan Fisik ESP32-S3 + Server MQTT |
|---|---|---|---|---|
| **`T-OTA-01`** | **Pembaruan normal berhasil** | Transisi lengkap `IDLE -> OFFERED -> DOWNLOADING -> VERIFYING -> READY_TO_BOOT -> REBOOTING -> SELF_TEST -> CONFIRMED`; slot berubah (`ota_0 -> ota_1`); versi baru aktif; LED kedip 3x lalu stabil di warna baru. | **Lulus** (`ota::tests::t_ota_01_dan_07_...`) | Menunggu integrasi broker/server Boy & papan |
| **`T-OTA-02`** | **Manifes dengan hash salah** | Transisi `VERIFYING -> FAILED` (`alasan="hash_firmware_salah"`) lalu kembali ke `IDLE`; slot aktif & versi lama tidak berubah; LED tetap di warna lama. | **Lulus** (`ota::tests::t_ota_02_...`) | Menunggu integrasi papan |
| **`T-OTA-03`** | **Unduhan terputus di tengah** | Saat melewati `timeout_unduh_s`, tercatat `FAILED` (`alasan="timeout_unduh"`) lalu pulih ke `IDLE`; firmware lama tetap berjalan normal. | **Lulus** (`ota::tests::t_ota_03_...`) | Menunggu integrasi papan |
| **`T-OTA-04`** | **Firmware baru gagal `SELF_TEST`** | Masuk `SELF_TEST` (LED kuning), gagal salah satu cek / timeout -> `ROLLED_BACK`; slot & versi lama pulih aktif; LED kedip merah 3x lalu kembali ke warna lama. | **Lulus** (`ota::tests::t_ota_04_dan_05_...`) | Menunggu integrasi papan |
| **`T-OTA-05`** | **Firmware baru gagal boot** | Watchdog / bootloader mendeteksi kegagalan sebelum `Valid`, memulihkan slot lama, dan melaporkan `ROLLED_BACK` (`alasan="watchdog_gagal_boot"`). | **Lulus (Logika Pemulihan)** (`ota::tests::t_ota_04_dan_05_...`) | Menunggu papan + kabel USB siaga *(lihat peringatan di bawah)* |
| **`T-OTA-06`** | **Penurunan versi (*downgrade*) ditolak** | Manifes dengan `fw_version_code < berjalan` & `allow_downgrade=false` ditolak ke `FAILED` dengan **`alasan="versi_turun"`** lalu `IDLE`; firmware aktif tidak berubah. | **Lulus** (`ota::tests::t_ota_06_...`) | Menunggu integrasi papan |
| **`T-OTA-07`** | **Chunk duplikat & tidak berurutan** | Pengiriman mis. `seq: 2 -> 0 -> 0 -> 1` ditulis idempoten ke `offset = seq * chunk_size_byte`, duplikat di-ACK tanpa hitung ganda, SHA-256 penuh cocok -> `READY_TO_BOOT`. | **Lulus** (`ota::tests::t_ota_01_dan_07_...` & `test_ota_skenario.py`) | Menunggu integrasi papan |

---

## 3. Peringatan Keselamatan Pengujian `T-OTA-05` (Firmware Fail-Test)

> **PERINGATAN KERAS:**
> 1. Binary *fail-test* untuk `T-OTA-05` (firmware yang sengaja gagal boot / memicu panik awal sebelum `SELF_TEST`) **WAJIB dipisahkan sepenuhnya** dari binary firmware normal dan **DILARANG diunggah ke registri kampanye OTA reguler** milik Boy.
> 2. Hanya jalankan `T-OTA-05` apabila papan `ESP32-S3-WROOM-1-N16R8` terhubung langsung ke komputer dengan kabel USB yang terbukti mampu melakukan *serial flash recovery* (`espflash flash`), serta *2nd-stage bootloader* pada perangkat telah mendukung *app rollback*.

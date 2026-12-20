# Arsitektur Firmware Modular & Anggaran Memori ESP32-S3 N16R8

**PIC:** Febri (Kelas 5A)  
**Modul Target:** `ESP32-S3-WROOM-1-N16R8` (16 MB Quad SPI Flash, 8 MB Octal SPI PSRAM)

---

## 1. Diagram Arsitektur Modular (`#![no_std]`)

```mermaid
flowchart TD
    subgraph HostPython["Tahap Pelatihan & Ekspor (Offline di PC)"]
        P1["Artefak Model Putra (CH05)\nJSON Bobot + Parameter Scaler"]
        P2["tools/ekspor_bobot.py\nValidasi + Hitung SHA-256"]
        P1 --> P2
    end

    subgraph CoreNoStd["Inti Bebas Perangkat Keras & Bebas Wi-Fi (Diuji via cargo test)"]
        A1["akuisisi.rs\nSumberSampel & CSV Parser D2\n(Tanpa Sensor Fisik/ADC)"]
        M1["model.rs\nKonstanta Bobot & Metadata\n(Hasil Generator Otomatis)"]
        PR["preprocessing.rs\nValidasi NaN/Inf/Dimensi\nStandardScaler / MinMax / INT8"]
        IN["inferensi.rs\nLinearF32 / MlpInt8 / TreeEnsemble\nWorkingBuffer Statis 1.408 B"]
        DG["diagnostik.rs\nBenchmark >= 1.000x\nMedian, p95, Maksimum"]
        TL["telemetri.rs\nJSON Statis heapless::String<512>\nuptime_ms != waktu sampel asli"]
    end

    subgraph BoundaryAdapters["Batas Antarmuka Lintas-Chapter (no_std)"]
        JR["jaringan.rs\nPengirimTelemetri\nCh.7: TransportOfflineTanpaWifi"]
        OT["ota.rs\nManajerOta & SlotPartisiOta\n(ota_0 / ota_1 selaras 64 KB)"]
    end

    subgraph HardwareBin["Binary Target Xtensa (src/main.rs — #![no_main])"]
        HW["esp-hal ~1.2.2 @ 240 MHz\nKunci GPIO27..37 (Flash + Octal PSRAM)\nTimer Mikrodetik & USB-Serial Output"]
    end

    P2 -->|"Generate Otomatis"| M1
    A1 --> PR
    M1 --> PR
    M1 --> IN
    PR --> IN
    IN --> DG
    IN --> TL
    TL --> JR
    HW --> A1
    HW --> IN
    HW --> DG
    HW --> JR
    HW --> OT
```

### Aturan Isolasi Modul
1. **`preprocessing.rs`, `model.rs`, dan `inferensi.rs` tidak mengimpor `jaringan.rs`, `ota.rs`, `telemetri.rs`, maupun `esp_hal`.**
2. Seluruh inferensi dapat dijalankan dan diuji **tanpa menyalakan Wi-Fi** sehingga derau arus radio atau latensi TCP/MQTT tidak mencemari pengujian vektor acuan maupun benchmark waktu 1.000x.
3. Tidak ada modul akuisisi ADC/I2C/ADS1115 karena proyek menggunakan rekaman **Dataset D2** dari dosen.

---

## 2. Karakteristik & Peta Memori `ESP32-S3-WROOM-1-N16R8`

Berdasarkan datasheet resmi *ESP32-S3-WROOM-1 & WROOM-1U* serta implementasi driver `esp-hal 1.2.2`:

### A. Pin Internal yang Wajib Dikunci (`GPIO26`–`GPIO37`)
Pada varian **N16R8** (16 MB Flash + 8 MB **Octal** SPI PSRAM), jalur bus SPI0/SPI1 internal menggunakan pin berikut:
- `GPIO26`–`GPIO32`: Jalur SPI Flash & kontrol CS/CLK.
- `GPIO33`–`GPIO37`: Jalur data tambahan **Octal SPI PSRAM** (`SPIIO4`..`SPIIO7`, `SPIDQS`).
- `firmware/src/main.rs` secara eksplisit mengambil kepemilikan `GPIO27`..`GPIO37` dari objek `Peripherals` tepat setelah `esp_hal::init` agar tidak dapat dipakai secara tidak sengaja oleh driver aplikasi lain.

### B. Catatan Kritis Penggunaan 8 MB Octal PSRAM pada ESP32-S3
Seluruh 8 MB PSRAM **tidak boleh diasumsikan otomatis tersedia sebagai heap umum** karena dua batasan arsitektur silikon ESP32-S3:
1. **Jendela Alamat Virtual MMU `EXTMEM` Bersama (32 MB):** Ruang alamat virtual eksternal DCache ESP32-S3 dibagi bersama antara halaman Flash yang dipetakan (`IROM` + `DROM`) dan halaman PSRAM (`MMU_PAGE_SIZE = 64 KB`). Fungsi `psram.raw_parts()` pada `main.rs` membaca ukuran byte aktual yang benar-benar berhasil dipetakan MMU setelah halaman Flash aplikasi ditempatkan.
2. **Larangan Instruksi Atomik di PSRAM (`S32C1I`):** Pada Xtensa LX7 ESP32-S3, instruksi atomik perangkat keras tidak dijamin bekerja dengan benar terhadap alamat memori eksternal PSRAM. Oleh karena itu, firmware **tidak** mendaftarkan PSRAM sebagai global heap umum untuk tipe `Atomic*`; seluruh struktur sinkronisasi, stack, dan `WorkingBuffer` inferensi diletakkan di **Internal SRAM**, sementara PSRAM dicadangkan khusus untuk buffer data besar non-atomik (misalnya staging batch replay Dataset D2 pada Chapter 8).

### C. Tabel Partisi 16 MB Quad SPI Flash (`firmware/partisi.csv`)

| Nama Partisi | Tipe / SubTipe | Offset | Ukuran | Fungsi |
|---|---|---|---|---|
| `nvs` | `data` / `nvs` | `0x009000` | `24 KB` (`0x6000`) | Penyimpanan parameter non-volatil |
| `otadata` | `data` / `ota` | `0x00F000` | `8 KB` (`0x2000`) | Penanda slot aktif & status rollback OTA (Ch.10) |
| `phy_init` | `data` / `phy` | `0x011000` | `4 KB` (`0x1000`) | Kalibrasi radio PHY (Ch.9) |
| `ota_0` | `app` / `ota_0` | `0x020000` | `3 MB` (`0x300000`) | Slot firmware utama (selaras MMU 64 KB) |
| `ota_1` | `app` / `ota_1` | `0x320000` | `3 MB` (`0x300000`) | Slot firmware kedua untuk update OTA (Ch.10) |
| `replay_d2` | `data` / `spiffs` | `0x620000` | `9 MB` (`0x900000`) | Ruang rekaman vektor replay Dataset D2 (Ch.8) |

---

## 3. Anggaran Memori & Komputasi Kuantisasi (Chapter 7)

Anggaran ditetapkan sebelum integrasi model final berdasarkan kapasitas fisik `ESP32-S3-WROOM-1-N16R8`:

| Komponen | Lokasi Memori | Ukuran Aktual Saat Ini | Batas Anggaran Maksimum | Dasar Penetapan |
|---|---|---|---|---|
| **Bobot & Parameter Scaler (`model.rs`)** | `.rodata` Flash (`DROM`) | `0 B` *(menunggu ekspor Putra)* | **`262.144 byte` (256 KB)** | < 8,5% dari slot partisi aplikasi 3 MB (`ota_0`/`ota_1`); untuk model MLP INT8 `128 -> 64 -> 32 -> 6` hanya membutuhkan ~12 KB. |
| **`WorkingBuffer` Inferensi** | Internal SRAM (Stack/Static) | **`1.408 byte`** (`256*4 + 256 + 128`) | **`16.384 byte` (16 KB)** | < 3,2% dari 512 KB Internal SRAM, bebas alokasi heap (`0 byte` malloc saat inferensi). |
| **Buffer Format JSON Telemetri** | Internal SRAM (Stack `heapless`) | **`512 byte`** | **`1.024 byte` (1 KB)** | Cukup untuk ID sampel, metadata batch, waktu inferensi, dan 6 skor kelas tanpa heap. |
| **Heap Internal Reclaimed (`esp-alloc`)** | Bootloader Reclaimed SRAM | `73.744 byte` (~72 KB) | `73.744 byte` | Disiapkan untuk driver sistem masa depan; tidak dipakai oleh jalur inferensi. |
| **Batas Waktu 1x Inferensi (@ 240 MHz)** | Eksekusi CPU Xtensa LX7 | *Menunggu pengukuran papan* | **`<= 10,0 ms` (`10.000 us`)** | Menjamin throughput replay dan menyisakan >90% siklus CPU untuk komunikasi MQTT di tahap berikutnya. |

---

## 4. Kerangka Perbandingan Tiga Kondisi Model

Tabel berikut wajib diisi dengan angka pengukuran nyata setelah artefak model dari PIC Putra diekspor dan dijalankan pada papan ESP32-S3 (dilarang mengisi angka perkiraan/fiktif):

| Kondisi Evaluasi | Presisi Numerik | Lingkungan Eksekusi | Ukuran Bobot (Byte) | Akurasi Set Uji (%) | Maks Selisih Skor vs FP32 | Median Waktu Inferensi (`us`) | p95 Waktu Inferensi (`us`) | Status |
|---|---|---|---|---|---|---|---|---|
| **1. Model Presisi Penuh (Python)** | `float32` / `float64` | Host Python (PIC Putra) | *Menunggu CH05* | *Menunggu CH05* | `0,0` (Acuan) | *N/A (Host)* | *N/A (Host)* | Menunggu artefak Putra |
| **2. Simulasi Model Terkuantisasi (Python)** | `INT8` bobot + akumulator `INT32` | Host Python | *Menunggu CH05* | *Menunggu CH05* | *Menunggu uji* | *N/A (Host)* | *N/A (Host)* | Menunggu artefak Putra |
| **3. Model Terkuantisasi di Perangkat** | `INT8` bobot + akumulator `INT32` (`no_std`) | **ESP32-S3-WROOM-1-N16R8 @ 240 MHz** | *Menunggu ekspor* | *Menunggu uji papan* | *Menunggu `uji_acuan_papan.csv`* | *Menunggu `waktu_inferensi.csv`* | *Menunggu `waktu_inferensi.csv`* | Menunggu perangkat keras |

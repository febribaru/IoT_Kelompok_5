# Chapter 08 — Implementasi Mode Replay Dataset D2 pada ESP32-S3 (`no_std`)

**PIC:** Febri (Kelas 5A)  
**Target Perangkat Keras:** `ESP32-S3-WROOM-1-N16R8` (16 MB Quad SPI Flash, 8 MB Octal SPI PSRAM)  
**Mode yang Diimplementasikan:** Murni **`replay`** (**Mode Live ditiadakan/dihapus** karena sistem tidak memiliki sensor gas fisik, ADC eksternal, maupun ADS1115)  
**Status:** Protokol biner serial, mesin replay firmware `#![no_std]`, parser/pengirim Python `replay_d2.py`, penganalisis CSV, serta 10 skenario uji ketahanan siap dan lulus uji unit; eksekusi pada papan fisik menunggu artefak model terlatih dari PIC Putra (CH05).

---

## 1. Tujuan Chapter 8
Menghubungkan berkas rekaman **Dataset D2** pada komputer ke firmware Rust bare-metal `#![no_std]` pada **ESP32-S3 N16R8** melalui saluran USB-Serial, menjalankan preprocessing serta inferensi model Chapter 7 langsung di atas silikon ESP32-S3 (bukan di Python dan tanpa bergantung pada Wi-Fi/MQTT), mengukur durasi inferensi tiap sampel di perangkat, serta mencatat seluruh hasil ke [`hasil/replay/replay_hasil.csv`](../../../hasil/replay/replay_hasil.csv).

---

## 2. Daftar File Chapter 8

| Lokasi File | Fungsi |
|---|---|
| [`firmware/src/serial_input.rs`](../../../firmware/src/serial_input.rs) | Protokol biner berbingkai v1 (`[0xA5, 0x5A]`, Little-Endian, `CRC-16/CCITT-FALSE`), dekoder non-blocking bebas heap, serta driver `UART0` (`GPIO43`/`GPIO44`) & `UsbSerialJtag` (`esp-hal 1.2.2`). |
| [`firmware/src/replay.rs`](../../../firmware/src/replay.rs) | Mesin keadaan sesi replay `#![no_std]` yang memanggil langsung `inferensi::jalankan_inferensi` dari Chapter 7 tanpa duplikasi kode model/preprocessing. |
| [`firmware/src/main.rs`](../../../firmware/src/main.rs) | Integrasi loop non-blocking `MesinReplay` pada ESP32-S3 @ 240 MHz beserta pelacakan `boot_nonce` dan timeout frame parsial `500 ms`. |
| [`tools/protocol_replay.py`](../../../tools/protocol_replay.py) | Codec protokol biner v1 di sisi Python (`pyserial` transport + endpoint simulasi khusus unit test protokol). |
| [`tools/replay_d2.py`](../../../tools/replay_d2.py) | Parser ketat Dataset D2 (`.dat` UCI & `.csv` set uji Putra), pengirim sampel berurutan via USB-Serial, penangan putus koneksi/timeout, dan penulis `replay_hasil.csv`. |
| [`tools/analisis_replay.py`](../../../tools/analisis_replay.py) | Penghitung ringkasan hasil replay, statistik latensi per sampel, *confusion matrix*, dan akurasi verifikasi tambahan. |
| [`tests/replay/test_protocol.py`](../../../tests/replay/test_protocol.py) | Pengujian otomatis CRC-16, paket rusak/terpotong, penolakan selain mode `replay`, `NaN`/`Inf`/dimensi salah, duplikat, *out-of-order*, dan restart. |
| [`tests/replay/test_parser.py`](../../../tests/replay/test_parser.py) | Pengujian parser `.dat` UCI (format standar & `;konsentrasi`) serta `.csv` Putra tanpa mengacak urutan baris. |
| [`tests/replay/test_replay.py`](../../../tests/replay/test_replay.py) | Pengujian sesi 1 sampel, multi-sampel, penyimpanan parsial saat kabel USB terputus, dan analisis CSV. |
| [`hasil/replay/replay_hasil.csv`](../../../hasil/replay/replay_hasil.csv) | Template CSV keluaran hasil replay ESP32-S3 (0 baris fiktif sebelum uji perangkat nyata). |
| [`hasil/replay/ringkasan_replay.md`](../../../hasil/replay/ringkasan_replay.md) | Ringkasan status pengujian replay perangkat & matriks verifikasi 10 skenario ketahanan. |
| [`arsitektur_replay.md`](./arsitektur_replay.md) | Penjelasan alur end-to-end replay, isolasi modul, dan penggunaan memori statis tanpa heap. |
| [`protokol_serial.md`](./protokol_serial.md) | Spesifikasi tingkat-byte bingkai biner, endianness, tabel kode NACK, dan aturan ACK/timeout. |
| [`pengujian.md`](./pengujian.md) | Rincian 10 skenario ketahanan sistem dan panduan pengujian bertahap (1 sampel -> beberapa sampel -> batch penuh). |
| [`batasan_live.md`](./batasan_live.md) | Dokumentasi resmi penghapusan/peniadaan mode live karena tidak tersedia sensor gas fisik/ADC/ADS1115. |
| [`progres.md`](./progres.md) | Tabel pencatatan progres, dependensi koordinasi dengan PIC Putra, dan tindak lanjut. |

---

## 3. Instruksi Menjalankan Replay dari Awal hingga Selesai

### Langkah 1 — Jalankan Unit Test Firmware & Suite Replay di Komputer
```powershell
# 1. Uji seluruh modul Rust no_std (Chapter 7 + Chapter 8)
cd firmware
cargo fmt --check
cargo check
cargo +stable test --lib --target x86_64-pc-windows-msvc --config "unstable.build-std=[]"
cd ..

# 2. Uji parser D2, protokol serial, dan ketahanan replay di Python
python -m unittest discover -s tests/replay -p "test_*.py" -v
```

### Langkah 2 — Ekspor Model Final dari PIC Putra (Wajib Sebelum Uji Papan)
Pastikan artefak model terlatih dari PIC Putra (Chapter 5) sudah diekspor ke `firmware/src/model.rs`:
```powershell
python tools/ekspor_bobot.py --artefak data/artefak_model_putra.json --out firmware/src/model.rs
```

### Langkah 3 — Build & Flash Firmware ke `ESP32-S3-WROOM-1-N16R8`
- Jika menghubungkan kabel USB ke port bertuliskan **`UART`** (`UART0` `GPIO43`/`GPIO44`, default):
  ```powershell
  cd firmware
  espflash flash --chip esp32s3 --flash-size 16mb --partition-table partisi.csv target/xtensa-esp32s3-none-elf/release/esp32s3_firmware
  ```
  *(Atau `cargo build --release` terlebih dahulu, lalu flash tanpa menahan `--monitor` agar port COM bebas dipakai oleh `tools/replay_d2.py`!)*
- Jika menghubungkan kabel USB ke port native **`USB`** (`USB_SERIAL_JTAG` `GPIO19`/`GPIO20`):
  ```powershell
  cd firmware
  cargo build --release --features serial-usb-jtag
  ```

### Langkah 4 — Validasi Berkas Dataset D2 Tanpa Mengirim ke Perangkat
```powershell
python tools/replay_d2.py --dataset data/batch10.dat --validate-dataset-only
```

### Langkah 5 — Uji Bertahap: 1 Sampel -> 10 Sampel -> Seluruh Sampel Uji
Ganti `COM3` sesuai port serial ESP32-S3 di Device Manager:
```powershell
# A. Uji 1 sampel terlebih dahulu
python tools/replay_d2.py --dataset data/batch10.dat --limit 1 --port COM3 --run-id uji_1_sampel

# B. Uji 10 sampel berurutan
python tools/replay_d2.py --dataset data/batch10.dat --limit 10 --port COM3 --run-id uji_10_sampel

# C. Jalankan replay penuh sesuai batch uji yang disepakati dengan Putra (mis. batch 10)
python tools/replay_d2.py --dataset data/ --batches 10 --port COM3 --run-id replay_d2_batch10 --out hasil/replay/replay_hasil.csv
```

### Langkah 6 — Hasilkan Ringkasan Statistik & Confusion Matrix
```powershell
python tools/analisis_replay.py --csv hasil/replay/replay_hasil.csv --md-out hasil/replay/ringkasan_replay.md
```

---

## 4. Koordinasi Wajib dengan PIC Putra (Chapter 4, 5, 6)
1. Gunakan **pembagian batch / test split yang sama persis** dengan evaluasi Putra (mis. *Leave-One-Batch-Out* berurutan, tanpa *random shuffle* baru).
2. Pastikan urutan fitur (`1..128` atau dimensi final yang disepakati) dan pemetaan label kelas (`1..6`) identik antara `ekspor_bobot.py` dan `replay_d2.py`.

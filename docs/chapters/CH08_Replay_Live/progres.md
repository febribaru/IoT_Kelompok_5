# Progres Chapter 08 — Mode Replay Dataset D2 ESP32-S3

**PIC:** Febri (Kelas 5A)  
**Target Perangkat Keras:** `ESP32-S3-WROOM-1-N16R8` (`#![no_std]` Rust `esp-hal ~1.2.2`)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Pemeriksaan antarmuka Chapter 7 (`preprocessing.rs`, `inferensi.rs`, `model.rs`, `main.rs`) dan driver `UART0` / `UsbSerialJtag` `esp-hal 1.2.2` | [`arsitektur_replay.md`](./arsitektur_replay.md) | Selesai | Menggunakan langsung `jalankan_inferensi` & `WorkingBuffer` Chapter 7 tanpa duplikasi kode. |
| 2026-12-20 | Perancangan dan implementasi protokol biner serial Replay v1 (`CRC-16/CCITT-FALSE`, Little-Endian, bebas heap, murni `MODE_REPLAY`) | [`firmware/src/serial_input.rs`](../../../firmware/src/serial_input.rs), [`tools/protocol_replay.py`](../../../tools/protocol_replay.py), [`protokol_serial.md`](./protokol_serial.md) | Selesai | Mode *live* dihapus/ditolak (`ModeTidakDidukung`) sesuai setup tanpa sensor fisik. |
| 2026-12-20 | Implementasi `MesinReplay` `#![no_std]` dan integrasi loop non-blocking pada `firmware/src/main.rs` | [`firmware/src/replay.rs`](../../../firmware/src/replay.rs), [`firmware/src/main.rs`](../../../firmware/src/main.rs) | Selesai | Mendukung `UART0` (default 115200 baud) dan fitur opsional `serial-usb-jtag`. |
| 2026-12-20 | Pembuatan parser Dataset D2 (`.dat` UCI & `.csv` Putra), klien serial `replay_d2.py`, dan skrip `analisis_replay.py` | [`tools/replay_d2.py`](../../../tools/replay_d2.py), [`tools/analisis_replay.py`](../../../tools/analisis_replay.py) | Selesai | Urutan sampel dipertahankan; tidak ada inferensi pengganti di Python. |
| 2026-12-20 | Verifikasi 10 skenario ketahanan sistem melalui unit test Rust & suite `tests/replay/` serta penyiapan template CSV hasil | [`tests/replay/`](../../../tests/replay/), [`hasil/replay/replay_hasil.csv`](../../../hasil/replay/replay_hasil.csv), [`pengujian.md`](./pengujian.md) | Selesai | CSV dijaga berupa template kosong jujur sampai perangkat fisik & model Putra diuji. |
| 2026-12-20 | Dokumentasi peniadaan mode *live* karena ketiadaan sensor gas fisik/ADC/ADS1115 | [`batasan_live.md`](./batasan_live.md) | Selesai | Seluruh alur memakai `mode = replay`. |
| 2026-12-20 | Eksekusi replay 1.000 sampel `batch10.dat` pada papan fisik `ESP32-S3-WROOM-1-N16R8` (`COM6`, `mode: replay`, tanpa Wi-Fi) | [`hasil/replay/replay_hasil.csv`](../../../hasil/replay/replay_hasil.csv), [`hasil/replay/ringkasan_replay.md`](../../../hasil/replay/ringkasan_replay.md) | Selesai | `1.000/1.000` diproses (`0` NACK, `0` timeout, `0` restart, durasi `111,623 dtk`). *Catatan: akurasi replay `98,40%` bersifat in-sample karena `logistic_regression_final.joblib` di-fit pada 10 batch; evaluasi resmi merujuk LOBO 9 fold CH05.* |

## Dependensi
- **Chapter yang dibutuhkan:**
  - **Chapter 4 (`CH04_Data_UCI` — Putra):** Berkas Dataset D2 resmi dari dosen beserta konfirmasi indeks fitur dan mapping label kelas.
  - **Chapter 5 & 6 (`CH05_Pelatihan_Python` & `CH06_Anti_Data_Leakage` — Putra):** Artefak model terlatih untuk diekspor via `tools/ekspor_bobot.py` serta daftar batch/sampel sisi uji (mis. *Leave-One-Batch-Out*) agar replay menggunakan pembagian data yang sama persis.
  - **Chapter 7 (`CH07_Firmware_Rust` — Febri):** Mesin preprocessing & inferensi `#![no_std]` (sudah terintegrasi langsung).
- **PIC yang perlu dihubungi:**
  - **Putra (5A):** Serah terima artefak model JSON dan batch uji D2.
  - **Boy (5C):** Koordinasi penerusan hasil inferensi replay menuju kontrak topik MQTT pada tahap integrasi berikutnya.

## Kendala dan keputusan
- **Kendala:** Berkas dataset `.dat` mentah dan artefak model terlatih dari PIC Putra belum diunggah ke repository, serta papan fisik ESP32-S3 belum tercolok ke port COM komputer saat implementasi ini dijalankan.
- **Keputusan:**
  1. Menghapus seluruh kode/fitur mode *live* sehingga sistem fokus 100% pada **Mode Replay Dataset D2** yang jujur dan terverifikasi.
  2. Menggunakan protokol biner `IEEE-754 float32` Little-Endian berbingkai `CRC-16/CCITT-FALSE` agar vektor fitur yang diterima ESP32-S3 identik bit-demi-bit dengan Python tanpa galat pembulatan teks ASCII dan tanpa alokasi heap.
- **Persetujuan yang diperlukan:**
  - Konfirmasi dispensasi/persetujuan dosen terkait penggunaan penuh mode *replay* menggantikan pembacaan sensor gas fisik sesuai `docs/KEPUTUSAN_TEKNIS.md`.

## Riwayat perubahan
- `2026-12-20` — Implementasi penuh Chapter 8 (protokol serial biner v1, `serial_input.rs`, `replay.rs`, integrasi `main.rs`, `protocol_replay.py`, `replay_d2.py`, `analisis_replay.py`, suite pengujian `tests/replay/`, template `hasil/replay/`, serta dokumentasi lengkap tanpa mode *live*).

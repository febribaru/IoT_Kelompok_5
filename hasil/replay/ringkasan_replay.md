# Ringkasan Pengujian Replay Dataset D2 (Chapter 8)

**PIC:** Febri (Kelas 5A)  
**Target Perangkat Keras:** `ESP32-S3-WROOM-1-N16R8` (Bare-metal `#![no_std]` Rust `esp-hal ~1.2.2`)  
**Mode Sistem:** Murni **`replay`** (Mode *live* ditiadakan karena setup tidak memiliki sensor gas fisik, ADC eksternal, maupun ADS1115)  
**Status Eksekusi Perangkat Fisik Saat Ini:** `BELUM_DIUJI` *(Menunggu serah terima artefak model final dari PIC Putra serta koneksi papan fisik ESP32-S3)*

---

## 1. Status Berkas `hasil/replay/replay_hasil.csv`

Saat ini berkas [`replay_hasil.csv`](./replay_hasil.csv) sengaja dijaga berupa **template header kosong (0 baris data)** sesuai aturan integritas proyek:
- Tidak ada nilai prediksi, skor kelas, maupun durasi inferensi yang dikarang atau diisi dari hasil simulasi komputer host.
- Seluruh baris data pada `replay_hasil.csv` nantinya wajib berasal dari paket `PKT_RESULT_ACK` yang dihitung langsung oleh firmware Rust `#![no_std]` pada papan **ESP32-S3 N16R8**.

Setelah replay perangkat keras dijalankan melalui `tools/replay_d2.py`, perbarui ringkasan ini secara otomatis dengan perintah:
```powershell
python tools/analisis_replay.py --csv hasil/replay/replay_hasil.csv --md-out hasil/replay/ringkasan_replay.md
```

---

## 2. Hasil Verifikasi Ketahanan Protokol & Mesin Replay (Unit Test Host)

Sebelum pengujian perangkat fisik dilakukan, 10 skenario ketahanan protokol telah diverifikasi secara otomatis pada unit test Rust (`cargo test --lib`) dan suite Python (`tests/replay/`):

| No | Skenario Ketahanan | Mekanisme Penanganan Firmware / Host | Status Uji Unit Host |
|---|---|---|---|
| 1 | Data sampel valid | Diproses melalui preprocessing & inferensi Chapter 7 -> `PKT_RESULT_ACK` (`status=ok`) | Lulus (`cargo test` & Python) |
| 2 | Jumlah fitur salah | Ditolak sebelum inferensi -> `PKT_NACK` (`JumlahFiturTidakSesuai` / `0x08`) | Lulus (`cargo test` & Python) |
| 3 | Data mengandung `NaN` atau `Infinite` | Ditolak oleh `preprocessing::validasi_input_mentah` -> `PKT_NACK` (`0x09` / `0x0A`) disertai indeks fitur | Lulus (`cargo test` & Python) |
| 4 | Paket terpotong (*truncated*) | Terdeteksi panjang payload != `16 + 4*N` atau timeout parsial `500 ms` -> `PKT_NACK` (`0x03` / `0x05`) | Lulus (`cargo test` & Python) |
| 5 | Paket rusak (*bit flip* / korup) | Terdeteksi gagal verifikasi `CRC-16/CCITT-FALSE` -> `PKT_NACK` (`CrcTidakCocok` / `0x02`) | Lulus (`cargo test` & Python) |
| 6 | Koneksi USB-Serial terputus | `replay_d2.py` menangkap `TransportDisconnectedError`, melakukan `flush()` seluruh baris sebelumnya ke CSV, dan mencatat `serial_disconnected` | Lulus (Python) |
| 7 | Sampel dikirim dua kali (duplikat) | `MesinReplay` memeriksa `(seq_id, sample_id)` terakhir -> `PKT_NACK` (`SampelDuplikatDitolak` / `0x0B`) | Lulus (`cargo test` & Python) |
| 8 | Urutan sampel melompat (*out-of-order*) | `MesinReplay` membandingkan `seq_id` terhadap `seq_diharapkan` -> menandai `STATUS_FLAG_OUT_OF_ORDER` (`ok_out_of_order`) | Lulus (`cargo test` & Python) |
| 9 | Komputer berhenti mengirim data | State machine non-blocking melepaskan frame parsial setelah `500 ms` dan kembali mencari sync `[0xA5, 0x5A]` tanpa *hang* | Lulus (`cargo test` & Python) |
| 10 | ESP32-S3 restart saat sesi replay | Setiap boot menghasilkan `boot_nonce` baru; perubahan `boot_nonce` terdeteksi oleh host sebagai `ok_after_device_restart` | Lulus (Python) |

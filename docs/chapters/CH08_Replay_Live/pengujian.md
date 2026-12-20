# Pengujian Ketahanan Sistem & Validasi Replay — Chapter 8

**PIC:** Febri (Kelas 5A)

---

## 1. Pemisahan Tegas Pengujian Host vs Pengujian Perangkat Fisik

- **Unit Test Host (Rust `cargo test` & Python `unittest`):** Menguji kebenaran parser dataset D2, pembingkaian biner, perhitungan `CRC-16/CCITT-FALSE`, pemetaan error Chapter 7 ke NACK, serta ketahanan terhadap gangguan komunikasi menggunakan fixture/endpoint simulasi protokol. **Hasil ini tidak boleh diklaim sebagai hasil inferensi papan ESP32-S3.**
- **Pengujian Perangkat Fisik (`ESP32-S3-WROOM-1-N16R8`):** Wajib dijalankan menggunakan `tools/replay_d2.py --port COMx` setelah model final PIC Putra diekspor ke `firmware/src/model.rs`.

---

## 2. Matriks 10 Skenario Ketahanan Sistem

| No | Kondisi Pengujian | Lokasi Pengujian Otomatis | Respons Sistem yang Diverifikasi | Status Host | Status Papan ESP32-S3 |
|---|---|---|---|---|---|
| 1 | **Data valid** | `replay.rs::tests`, `test_replay.py` | Menghasilkan `PKT_RESULT_ACK` berisi prediksi kelas, skor tiap kelas, dan `inference_time_us`; tercatat `status=ok` di CSV. | **Lulus** | Menunggu papan + model Putra |
| 2 | **Jumlah fitur salah** | `replay.rs::tests`, `test_protocol.py` | Ditolak dengan `PKT_NACK` (`0x08` / `nack_feature_count_mismatch`) tanpa crash/buffer overflow. | **Lulus** | Menunggu papan + model Putra |
| 3 | **Data mengandung `NaN` / `Infinite`** | `replay.rs::tests`, `test_protocol.py` | Ditolak oleh validator Chapter 7 -> `PKT_NACK` (`0x09` / `0x0A`) beserta nomor indeks fitur yang rusak. | **Lulus** | Menunggu papan + model Putra |
| 4 | **Paket terpotong (*truncated*)** | `serial_input.rs::tests`, `test_protocol.py` | Ditolak `PKT_NACK` (`0x03` / `0x05`), buffer dibersihkan dan siap menerima paket berikutnya. | **Lulus** | Menunggu papan |
| 5 | **Paket rusak (*corrupted CRC*)** | `serial_input.rs::tests`, `test_protocol.py` | Gagal cek `CRC-16/CCITT-FALSE` -> `PKT_NACK` (`0x02` / `nack_crc_mismatch`), dekoder kembali berburu sync `0xA55A`. | **Lulus** | Menunggu papan |
| 6 | **Koneksi USB-Serial terputus** | `test_replay.py` | `replay_d2.py` menangkap `TransportDisconnectedError`, memastikan seluruh baris sebelumnya sudah ter-`flush()` di CSV, menulis baris `serial_disconnected`, dan keluar dengan aman. | **Lulus** | Menunggu papan |
| 7 | **Sampel dikirim dua kali (duplikat)** | `replay.rs::tests`, `test_protocol.py` | `MesinReplay` mendeteksi `(seq_id, sample_id)` identik -> `PKT_NACK` (`0x0B` / `nack_duplicate_sample`). | **Lulus** | Menunggu papan |
| 8 | **Urutan salah (*out-of-order*)** | `replay.rs::tests`, `test_protocol.py` | `MesinReplay` mendeteksi `seq_id != seq_diharapkan`, menaikkan penghitung `urutan_salah`, dan menyertakan flag `0x02` (`ok_out_of_order`). | **Lulus** | Menunggu papan |
| 9 | **Komputer berhenti mengirim data** | `serial_input.rs::tests`, `replay.rs` | Setelah `500 ms` tanpa byte baru, `langkah_nonblok` membatalkan frame parsial (`TimeoutFrameParsial`) tanpa mengunci loop utama. | **Lulus** | Menunggu papan |
| 10 | **ESP32-S3 restart saat replay** | `test_protocol.py`, `replay_d2.py` | Pergantian `boot_nonce` pada `PKT_RESULT_ACK` terdeteksi otomatis oleh host dan dicatat sebagai `ok_after_device_restart`. | **Lulus** | Menunggu papan |

---

## 3. Prosedur Verifikasi Bertahap pada Papan ESP32-S3

Ketika papan fisik dan model Putra telah siap, jalankan tahapan berikut secara berurutan:
1. **Tahap A — 1 Sampel (`--limit 1`):** Pastikan jabat tangan `HELLO_ACK` berhasil (`model_ready=True`), nilai `pred_label` masuk akal, dan `inference_time_us > 0`.
2. **Tahap B — 10 Sampel (`--limit 10`):** Pastikan `seq_id` bergerak mulus `0..9` tanpa timeout maupun selisih CRC.
3. **Tahap C — Seluruh Batch Uji D2:** Jalankan pada batch/set uji yang sama persis dengan skema evaluasi Putra (mis. *Leave-One-Batch-Out*), lalu jalankan `tools/analisis_replay.py` untuk memeriksa kelengkapan baris dan menghasilkan *confusion matrix*.

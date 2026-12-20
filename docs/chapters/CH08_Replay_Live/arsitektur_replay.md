# Arsitektur Sistem Replay Dataset D2 — Chapter 8

**PIC:** Febri (Kelas 5A)  
**Target Perangkat Keras:** `ESP32-S3-WROOM-1-N16R8` (`#![no_std]` + `esp-hal ~1.2.2`)

---

## 1. Alur Data End-to-End Replay

```mermaid
sequenceDiagram
    participant D2 as Berkas Dataset D2 (.dat / .csv Putra)
    participant PY as Host Python (tools/replay_d2.py)
    participant SER as Saluran USB-Serial (UART0 / USB-JTAG)
    participant DEC as serial_input.rs (DekoderFrameSerial + CRC16)
    participant REP as replay.rs (MesinReplay no_std)
    participant INF as Chapter 7 (preprocessing.rs + inferensi.rs)
    participant CSV as hasil/replay/replay_hasil.csv

    PY->>D2: Baca & validasi sampel berurutan (tanpa shuffle)
    PY->>SER: PKT_HELLO (0x10)
    SER->>DEC: Verifikasi Sync 0xA55A + CRC-16
    DEC->>REP: Mulai sesi baru, ambil boot_nonce & status ACTIVE_MODEL
    REP-->>PY: PKT_HELLO_ACK (0x80: model_ready, expected_features, boot_nonce)

    loop Untuk setiap sampel uji (seq_id = 0..N-1)
        PY->>SER: PKT_SAMPLE (0x11: mode=replay, batch_id, sample_id, actual_label, f32[] LE)
        SER->>DEC: Verifikasi panjang & CRC-16
        DEC->>REP: Cek mode==replay, duplikat, & out-of-order
        REP->>INF: Mulai timer us -> jalankan_inferensi(&ACTIVE_MODEL, fitur, &mut WorkingBuffer)
        INF-->>REP: HasilInferensi (pred_label, max_score, probabilitas[]) + durasi_us
        REP-->>PY: PKT_RESULT_ACK (0x81) atau PKT_NACK (0x8F)
        PY->>CSV: Tulis 1 baris + flush() (aman terhadap putus kabel mendadak)
    end

    PY->>SER: PKT_END_RUN (0x12)
    REP-->>PY: PKT_END_ACK (0x82: total diterima, berhasil, NACK, duplikat, out_of_order)
```

---

## 2. Pemisahan Tanggung Jawab Tanpa Duplikasi Chapter 7

1. **Komputer Host (`tools/replay_d2.py`):**
   - Hanya bertugas membaca dataset rekaman D2, membungkus nilai fitur `float32` IEEE-754 secara bit-identik (*Little-Endian*), mengirim bingkai satu per satu, memantau keutuhan komunikasi, dan menulis respons perangkat ke CSV.
   - **Sama sekali tidak menjalankan perhitungan model atau preprocessing.**
2. **Lapisan Transpor & Bingkai (`firmware/src/serial_input.rs`):**
   - Mengabstraksikan perangkat keras `UART0` (`GPIO43`/`GPIO44`) dan `USB_SERIAL_JTAG` (`GPIO19`/`GPIO20`) di balik trait `SaluranSerial`.
   - Memverifikasi integritas paket dengan `CRC-16/CCITT-FALSE` di dalam buffer statis `payload_buf: [u8; 1040]` tanpa alokasi heap (`0 byte` malloc).
3. **Pengendali Sesi Replay (`firmware/src/replay.rs`):**
   - Menyimpan konteks sesi (`boot_nonce`, `seq_diharapkan`, deteksi duplikat `(seq_id, sample_id)`, timeout bingkai parsial `500 ms`) serta memetakan setiap galat ke kode `PKT_NACK`.
4. **Inti Preprocessing & Inferensi (`firmware/src/preprocessing.rs` & `inferensi.rs` — Chapter 7):**
   - Dipanggil langsung oleh `replay.rs` memakai `ACTIVE_MODEL` (`firmware/src/model.rs`) dan `WorkingBuffer` statis (`1.408 byte`). Tidak ada salinan kode normalisasi ataupun bobot kedua.
   - Tetap **100% bebas dari Wi-Fi dan MQTT**.

---

## 3. Jejak Memori Statis Tambahan Chapter 8 pada ESP32-S3 N16R8

| Struktur Statis (`no_std`) | Ukuran (Byte) | Lokasi Memori | Keterangan |
|---|---|---|---|
| `DekoderFrameSerial` | `~1.080 B` | Internal SRAM | Menampung 1 bingkai penuh s.d. 256 fitur `f32` |
| `MesinReplay::fitur_masuk` | `1.024 B` | Internal SRAM | Array `[f32; 256]` masukan ke `jalankan_inferensi` |
| `MesinReplay::tx_buf` | `1.048 B` | Internal SRAM | Buffer penyusun bingkai balasan ACK/NACK |
| `WorkingBuffer` (Chapter 7) | `1.408 B` | Internal SRAM | Dipakai bersama secara berulang untuk setiap sampel |
| **Total RAM Pipeline Replay + Inferensi** | **`~4.560 B` (~4,45 KB)** | Internal SRAM (512 KB) | **< 0,9% Internal SRAM**, `0 byte` alokasi heap dinamis |

Streaming sampel satu per satu dari komputer membuat perangkat mampu memproses ribuan sampel Dataset D2 secara kontinu dengan pemakaian RAM konstan ~4,45 KB tanpa perlu memuat keseluruhan dataset ke dalam Flash maupun PSRAM.

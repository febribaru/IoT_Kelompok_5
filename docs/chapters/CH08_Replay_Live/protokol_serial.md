# Spesifikasi Protokol Komunikasi Serial Biner Replay v1

**PIC:** Febri (Kelas 5A)  
**Implementasi Firmware:** [`firmware/src/serial_input.rs`](../../../firmware/src/serial_input.rs)  
**Implementasi Host Python:** [`tools/protocol_replay.py`](../../../tools/protocol_replay.py)

---

## 1. Struktur Bingkai Umum (*Frame Layout*)

Seluruh field multi-byte menggunakan urutan byte **Little-Endian (`LE`)**, selaras secara native dengan arsitektur Xtensa LX7 ESP32-S3 dan x86_64 PC.

| Offset | Nama Field | Tipe | Ukuran | Nilai / Penjelasan |
|---|---|---|---|---|
| `0` | `SYNC_1` | `u8` | `1 B` | Konstanta `0xA5` |
| `1` | `SYNC_2` | `u8` | `1 B` | Konstanta `0x5A` |
| `2` | `VERSION` | `u8` | `1 B` | Versi protokol = `0x01` |
| `3` | `PKT_TYPE` | `u8` | `1 B` | Jenis paket (`0x10..0x12` dari PC; `0x80..0x8F` dari ESP32-S3) |
| `4..6` | `PAYLOAD_LEN` | `u16 LE` | `2 B` | Panjang payload dalam byte (`0..=1040`) |
| `6..6+N` | `PAYLOAD` | `[u8; N]` | `N B` | Isi paket sesuai `PKT_TYPE` |
| `6+N..8+N` | `CRC16` | `u16 LE` | `2 B` | `CRC-16/CCITT-FALSE` atas `[VERSION, PKT_TYPE, LEN_LO, LEN_HI, ...PAYLOAD]` |

- **Parameter CRC-16/CCITT-FALSE:** Polinomial `0x1021`, nilai awal `0xFFFF`, tanpa refleksi bit, tanpa XOR akhir. Vektor uji baku ASCII `"123456789"` menghasilkan `0x29B1`.
- **Resinkronisasi:** Teks banner boot ASCII yang tercetak saat ESP32-S3 menyala otomatis diabaikan oleh dekoder sampai ditemukan pasangan byte `[0xA5, 0x5A]`.

---

## 2. Daftar Tipe Paket (`PKT_TYPE`)

### A. Host Komputer -> ESP32-S3
1. **`PKT_HELLO` (`0x10`)** — Payload `0 byte`. Memulai sesi replay baru, mereset penghitung urutan `seq_id` di perangkat, dan meminta metadata kesiapan model.
2. **`PKT_SAMPLE` (`0x11`)** — Payload `16 + 4 * feature_count` byte:

   | Offset Payload | Field | Tipe | Ukuran | Keterangan |
   |---|---|---|---|---|
   | `0..4` | `seq_id` | `u32 LE` | `4 B` | Nomor urut paket sesi (`0, 1, 2, ...`) |
   | `4` | `mode` | `u8` | `1 B` | Wajib **`0x01` (`replay`)**; nilai lain ditolak NACK `0x06` |
   | `5..7` | `batch_id` | `u16 LE` | `2 B` | Nomor batch Dataset D2 (`1..10`, atau `0` bila tidak ditentukan) |
   | `7..11` | `sample_id` | `u32 LE` | `4 B` | ID sampel asli pada dataset / set uji |
   | `11..13` | `actual_label` | `i16 LE` | `2 B` | Label aktual dataset (`1..6`, atau `-1` jika tanpa label) |
   | `13..15` | `feature_count` | `u16 LE` | `2 B` | Jumlah fitur (`N`, mis. `128`) |
   | `15` | `reserved` | `u8` | `1 B` | `0x00` (perataan batas 16-byte) |
   | `16..16+4N` | `features` | `[f32 LE; N]` | `4*N B` | Nilai fitur IEEE-754 `binary32` bit-identik |

3. **`PKT_END_RUN` (`0x12`)** — Payload `0 byte`. Mengakhiri sesi replay dan meminta penghitung rekonsiliasi dari perangkat.

### B. ESP32-S3 -> Host Komputer
1. **`PKT_HELLO_ACK` (`0x80`)** — Payload `12 byte`:
   - `version: u8`, `mode: u8` (`0x01`), `model_ready: u8` (`0` atau `1`), `num_classes: u8`, `expected_features: u16 LE`, `max_features: u16 LE`, `boot_nonce: u32 LE`.
2. **`PKT_RESULT_ACK` (`0x81`)** — Payload `28 + 4 * num_classes` byte:
   - `seq_id: u32 LE` (`0..4`)
   - `boot_nonce: u32 LE` (`4..8`) — penanda unik sesi boot untuk mendeteksi restart perangkat
   - `batch_id: u16 LE` (`8..10`)
   - `sample_id: u32 LE` (`10..14`)
   - `actual_label: i16 LE` (`14..16`)
   - `status_flags: u8` (`16`) — `0x00` = `ok`, `0x02` = `out_of_order`
   - `pred_index: u8` (`17`)
   - `pred_label: u8` (`18`)
   - `num_classes: u8` (`19`)
   - `inference_time_us: u32 LE` (`20..24`) — diukur langsung pada ESP32-S3
   - `prediction_score: f32 LE` (`24..28`)
   - `class_scores: [f32 LE; num_classes]` (`28..`)
3. **`PKT_END_ACK` (`0x82`)** — Payload `24 byte`:
   - `boot_nonce`, `received_count`, `processed_count`, `nack_count`, `duplicate_count`, `out_of_order_count` (masing-masing `u32 LE`).
4. **`PKT_NACK` (`0x8F`)** — Payload `11 byte`:
   - `seq_id: u32 LE`, `sample_id: u32 LE`, `nack_code: u8`, `detail: u16 LE`.

---

## 3. Tabel Kode Penolakan (`KodeNack`)

| Kode Hex | Nama Enum (`KodeNack`) | Status CSV di Host | Kondisi Pemicu |
|---|---|---|---|
| `0x01` | `VersiTidakDidukung` | `nack_unsupported_version` | `VERSION != 0x01` |
| `0x02` | `CrcTidakCocok` | `nack_crc_mismatch` | Bit korup / gangguan kabel serial |
| `0x03` | `PanjangPaketTidakValid` | `nack_invalid_length` | `PAYLOAD_LEN > 1040` atau `!= 16 + 4*N` |
| `0x04` | `TipePaketTidakDikenal` | `nack_unknown_packet` | `PKT_TYPE` tidak terdaftar |
| `0x05` | `TimeoutFrameParsial` | `nack_partial_frame_timeout` | Pengirim berhenti > `500 ms` di tengah bingkai |
| `0x06` | `ModeTidakDidukung` | `nack_unsupported_mode` | `mode != 0x01` (mode selain `replay` ditolak) |
| `0x07` | `ModelBelumSiap` | `nack_model_not_ready` | `ACTIVE_MODEL` di `model.rs` belum diekspor dari Putra |
| `0x08` | `JumlahFiturTidakSesuai` | `nack_feature_count_mismatch` | `feature_count` != `metadata.jumlah_fitur` (`detail` = fitur diharapkan) |
| `0x09` | `InputMengandungNaN` | `nack_input_nan` | Elemen fitur bernilai `NaN` (`detail` = indeks fitur) |
| `0x0A` | `InputMengandungInfinite` | `nack_input_infinite` | Elemen fitur bernilai `±Inf` (`detail` = indeks fitur) |
| `0x0B` | `SampelDuplikatDitolak` | `nack_duplicate_sample` | Pasangan `(seq_id, sample_id)` sama persis dengan sampel sebelumnya |
| `0x0C` | `GalatInferensiInternal` | `nack_internal_inference_error` | Galat struktur internal atau non-finite saat evaluasi model |

# Binary Fail-Test Terisolasi — Khusus I4 / T-OTA-05

> **PERINGATAN KERAS:**
> Binary di direktori ini **DILARANG** dimasukkan ke registri OTA produksi/normal Kelas 5C maupun dikirim pada kampanye normal.
> Firmware ini sengaja memicu `panic!` saat startup (`#[cfg(feature = "ota-failtest")]`) untuk menguji mekanisme kegagalan boot dan rollback ke slot aktif sebelumnya pada **I4 / T-OTA-05**.

| File | `fw_version` | `fw_version_code` | Ukuran (byte) | Feature Cargo | Warna LED Versi | SHA-256 |
|---|---|---:|---:|---|---|---|
| `esp32s3_v0.1.2-failtest.bin` | `0.1.2` | `102` | `102160` | `psram-octal,led-gpio48,ota-failtest` | Ungu `[180, 0, 220]` | `244d662cf872afac91ac48e58d47d477e58efd3d8309aaa5624b0df5369eb033` |

## Prasyarat Sebelum Uji I4
1. Pastikan papan fisik `ESP32-S3-WROOM-1-N16R8` terhubung ke komputer dengan kabel USB untuk pemulihan darurat (`espflash`).
2. Pastikan slot aktif saat ini sudah berisi `esp32s3_v0.1.0.bin` atau `esp32s3_v0.1.1.bin` yang stabil dan terkonfirmasi.
3. Jangan menetapkan warna versi `0.1.2` (Ungu) sebagai warna stabil di papan. Setelah rollback berhasil, warna LED harus kembali ke warna firmware lama.
4. Dokumentasikan bukti rollback pada [`docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/I4/`](../../docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/I4/).

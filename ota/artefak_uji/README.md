# Artefak Binary Firmware OTA — Kelas 5A (ESP32-S3-WROOM-1-N16R8)

Direktori ini menyimpan artefak `.bin` hasil build bare-metal `#![no_std]` Rust (`esp-hal ~1.2.2`, profil `dev` dengan `opt-level = "s"`) untuk pengujian pembaruan OTA normal (**I3 / T-OTA-01**).

| File | `fw_version` | `fw_version_code` | Ukuran (byte) | Feature Cargo | Warna LED Versi | SHA-256 |
|---|---|---:|---:|---|---|---|
| `esp32s3_v0.1.0.bin` | `0.1.0` | `100` | `154400` | `psram-octal,led-gpio48` | Biru `[0, 80, 255]` | `f92213642353b171a0749bdab63e2c5b31643d46cd6aa26a65be643f4220e1f2` |
| `esp32s3_v0.1.1.bin` | `0.1.1` | `101` | `154400` | `psram-octal,led-gpio48` | Hijau `[0, 200, 60]` | `5edbdd801c5d44a80d68a05ef086d9178c8173698ef71a607d0eea9909f2df15` |

## Catatan Verifikasi
- Ukuran setiap binary (`154,400 byte`) jauh di bawah batas slot partisi `ota_0` / `ota_1` (`3,145,728 byte` / 3 MB di [`firmware/partisi.csv`](../../firmware/partisi.csv)).
- `esp32s3_v0.1.0.bin` telah di-flash ke papan `ESP32-S3-WROOM-1-N16R8` (`COM6`) dan boot serial bersih (`PinStatus=TerverifikasiOnboard { pin_gpio: 48 }`, `WarnaVersi=Biru RGB=(0,80,255)`).
- **Status visual LED:** **TERVERIFIKASI MATA** — Pengguna mengonfirmasi langsung LED RGB fisik onboard (`GPIO48`, silkscreen `RGB`) menyala **biru** pada `esp32s3_v0.1.0.bin` (`code=100`) dan berubah **hijau** setelah di-flash ke `esp32s3_v0.1.1.bin` (`code=101`). *(Verifikasi via flash USB; uji transfer chunk OTA nirkabel/MQTT masih menunggu sesi I3.)*
- Jangan mencampur binary fail-test (`ota/failtest_terisolasi/`) ke direktori ini maupun ke registri OTA normal Kelas 5C.

## Verifikasi Integritas
```powershell
Get-Content ota\artefak_uji\checksums_bin.sha256
```

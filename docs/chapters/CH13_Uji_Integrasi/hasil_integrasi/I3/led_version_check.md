# Pemeriksaan Visual Add-on LED RGB Versi — I3 (Kampanye OTA Berhasil)

> **Catatan:** Ini adalah fitur *add-on* Febri, bukan pengganti persyaratan resmi dosen. **Jangan** mengklaim pemeriksaan ini lulus hanya berdasarkan unit test software. Pin GPIO LED RGB wajib diverifikasi dari fisik carrier board terlebih dahulu.

- **Status pin LED RGB carrier board:** `TERVERIFIKASI_ONBOARD` (`GPIO48` WS2812 RMT, silkscreen `RGB`)
- **Model/revisi carrier board:** `ESP32-S3-WROOM-1-N16R8` (revision v0.2, 16 MB Flash, 8 MB Octal PSRAM)
- **Konfigurasi pemetaan warna acuan:** [`ota/konfigurasi_versi_led.json`](../../../../../ota/konfigurasi_versi_led.json)

| Tahap Pengamatan | Warna Diharapkan | Warna Fisik Diamati | Waktu / Bukti Foto-Video | Status |
|---|---|---|---|---|
| Sebelum OTA (versi lama stabil `v0.1.0`) | Biru `[0, 80, 255]` | Biru (dikonfirmasi mata pengguna pada `GPIO48`) | `2026-12-20` (flash `v0.1.0` `ota_0`) | `PASS` |
| Saat `DOWNLOADING` / `VERIFYING` (`ota-tb-i3-v011-01`) | Pulse warna versi lama | `[belum diamati langsung]` | `ota_status.csv` (`2026-12-21`) | `NOT_STARTED` |
| Saat `SELF_TEST` (`ota-tb-i3-v011-01`) | Kedip kuning netral (belum stabil warna baru) | `[belum diamati langsung]` | `ota_status.csv` (`2026-12-21`) | `NOT_STARTED` |
| Setelah `CONFIRMED` (`v0.1.1` `ota_1`) | Hijau `[0, 200, 60]` (kedip 3x lalu stabil) | `[menunggu konfirmasi mata pasca-OTA wireless; flash USB v0.1.1 sudah terverifikasi Hijau]` | `ota_status.csv` (`2026-12-21`) | `NEEDS_VISUAL_CONFIRM` |

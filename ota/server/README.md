# Server & Registri OTA (Sisi 5C — Boy)

Implementasi tanggung jawab 5C pada Bab 10.3 & Lampiran B (berpasangan dengan klien OTA Febri pada `firmware/` CH10).

## Berkas
- [`ota_server.py`](./ota_server.py) — Registri firmware (SHA-256, ukuran, versi), pembangkit manifes `ota/offer` (termasuk flag `"auto_reboot": true` untuk restart otomatis ESP32-S3), pemotong biner `base64` + `chunk_sha256` dengan pengendalian laju, deteksi perangkat mandek (`>= 15 menit`), dan pengaman penolakan firmware `-failtest` agar tidak masuk registri kampanye biasa. Terintegrasi langsung dengan panel upload `.bin` & tombol deploy wireless di Dashboard (`cloud/dashboard/server.py`).
- [`paket_ota_tiruan.py`](./paket_ota_tiruan.py) — Pembuat paket OTA tiruan (sintetis) untuk serah terima awal M2.

## Contoh perintah (setelah broker MQTT aktif)
```bash
# Buat paket OTA tiruan lokal M2 (bukan firmware produksi)
python ota/server/paket_ota_tiruan.py --out-dir /tmp/ota_m2

# Kirim kampanye OTA normal
python ota/server/ota_server.py --bin /path/firmware.bin --campaign-id ota-0001 --fw-version 0.1.1 --fw-version-code 101 --tenant k5 --device-id esp32s3-kel5-01

# Uji skenario T-OTA-02 (hash salah) atau T-OTA-07 (potongan ganda)
python ota/server/ota_server.py --bin /path/firmware.bin --campaign-id ota-t02 --corrupt-hash
python ota/server/ota_server.py --bin /path/firmware.bin --campaign-id ota-t07 --duplicate-chunk
```

> Kredensial dibaca dari variabel lingkungan `MQTT_OTA_USER` dan `MQTT_OTA_PASS` (akun `svc_ota_5c`). Sebelum menjalankan `T-OTA-05` (`-failtest`) di papan fisik, pastikan pemulihan lewat kabel USB siap.

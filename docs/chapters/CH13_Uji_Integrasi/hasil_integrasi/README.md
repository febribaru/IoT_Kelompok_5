# Pusat Hasil & Bukti Uji Integrasi (I1–I6) — Chapter 13

Folder ini adalah **lokasi tunggal** seluruh bukti resmi pengujian integrasi lintas kelas **5A & 5C**.

## Matriks Resmi
- [`matriks_pengujian_integrasi.csv`](./matriks_pengujian_integrasi.csv) — status resmi **I1–I6** (jangan mengubah status menjadi `PASS` tanpa bukti file nyata, dan jangan menghapus baris `FAIL`).

## Folder Pengujian
| Test ID | Pengujian | Status Awal | Berkas Template Bukti |
|---|---|---|---|
| **I1** | Pemeriksaan silang kontrak MQTT & OTA | `BLOCKED` | [`I1/berita_acara_I1.md`](./I1/berita_acara_I1.md), [`I1/contoh_payload_sintetis_I1.json`](./I1/contoh_payload_sintetis_I1.json) |
| **I2** | Telemetri end-to-end (min. 30 menit, `mode: replay`) | `BLOCKED` | [`I2/berita_acara_I2.md`](./I2/berita_acara_I2.md), [`I2/rekap_telemetri.csv`](./I2/rekap_telemetri.csv) |
| **I3** | Kampanye OTA berhasil (+ LED versi) | `BLOCKED` | [`I3/berita_acara_I3.md`](./I3/berita_acara_I3.md), [`I3/ota_status.csv`](./I3/ota_status.csv), [`I3/led_version_check.md`](./I3/led_version_check.md) |
| **I4** | Kampanye OTA gagal & rollback (+ LED rollback) | `BLOCKED` | [`I4/berita_acara_I4.md`](./I4/berita_acara_I4.md), [`I4/rollback_log.csv`](./I4/rollback_log.csv), [`I4/led_rollback_check.md`](./I4/led_rollback_check.md) |
| **I5** | Laporan PDF dari data nyata I2–I4 | `BLOCKED` | [`I5/berita_acara_I5.md`](./I5/berita_acara_I5.md), [`I5/daftar_sumber_data.md`](./I5/daftar_sumber_data.md) |
| **I6** | Uji ketahanan & pemulihan (jaringan, broker, daya) | `BLOCKED` | [`I6/berita_acara_I6.md`](./I6/berita_acara_I6.md), [`I6/recovery_log.csv`](./I6/recovery_log.csv) |

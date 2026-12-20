# Lembar Verifikasi & Persetujuan Sisi Platform 5C (PIC: Boy / Naufaliano Saputra)

**Tanggal Verifikasi:** `2026-12-21`  
**Verifikator Kelas 5C (MQTT, Cloud, DB, OTA Server, & Keamanan):** `Naufaliano Saputra (Boy — 5C)`  
**Catatan Integritas:** Lembar persetujuan digital ini **hanya menandatangani verifikasi sisi Kelas 5C milik Boy** atas pengujian yang benar-benar telah dijalankan dan memiliki berkas bukti aktual di repositori. Persetujuan perwakilan Kelas 5A (`Febri Firmansyah`, `Rahma Putra`) dan PIC Pelaporan (`Imelda Luthfi K.R`) serta hasil uji perangkat fisik `I3`/`I4` tetap diisi masing-masing PIC pada folder `docs/chapters/CH13_Uji_Integrasi/`.

| Kode Uji | Cakupan Verifikasi Sisi Boy (5C) | Berkas Bukti Aktual | Status Sisi 5C | Persetujuan Verifikator 5C |
|---|---|---|---|---|
| **`I1`** | Pemeriksaan kontrak MQTT & OTA `BEKU_V1.0` di broker LAN `10.152.93.246:1883` (ACL aktif) | [`berita_acara_I1.md`](../CH13_Uji_Integrasi/hasil_integrasi/I1/berita_acara_I1.md) | **`PASS`** | Disetujui — `Naufaliano Saputra (Boy)` (`2026-12-20`) |
| **`I2`** | Penerimaan `100` baris telemetri replay D2 nyata (`synthetic=0`) + penyerapan `60` duplikat QoS 1 (`0` `surat_mati`) | [`rekap_telemetri_db_5c.csv`](../../../hasil/rekap_telemetri_db_5c.csv), [`bukti_dedup.log`](../../../hasil/bukti_dedup.log) | **`TERVERIFIKASI (5C)`** | Disetujui — `Naufaliano Saputra (Boy)` (`2026-12-21`) |
| **`I3` & `I4`** | Kesiapan panel Upload `.bin` & Deploy Wireless OTA (`ota/offer` `auto_reboot=true` + `151` `ota/chunk` via MQTT) | [`cloud/dashboard/server.py`](../../../cloud/dashboard/server.py), [`registri_firmware.csv`](../../../hasil/registri_firmware.csv) | **`SERVER SIAP`** *(menunggu Wi-Fi ESP32-S3 5A)* | *Belum ditandatangani `PASS` sebelum uji fisik papan ESP32-S3 selesai* |
| **`I5`** | Serah terima paket statistik SQLite nyata (`stat.json`, `6` berkas `.dat` selaras SQL/gnuplot Mel, & SHA-256) | [`stat.json`](../../../hasil/stat.json), [`serah_terima_i5_5c.md`](../../../hasil/serah_terima_i5_5c.md) | **`TERVERIFIKASI (5C)`** | Disetujui — `Naufaliano Saputra (Boy)` (`2026-12-21`) |
| **`I6`** | Ketahanan 3 skenario gangguan sisi broker Mosquitto 2.1.2 & platform SQLite WAL (putus jaringan *in-flight*, broker restart, LWT `will` & reboot) | [`recovery_log_5c.csv`](../../../hasil/integrasi/recovery_log_5c.csv), [`bukti_i6_ketahanan_5c.log`](../../../hasil/integrasi/bukti_i6_ketahanan_5c.log), [`bukti_i6_broker_restart.log`](../../../hasil/integrasi/bukti_i6_broker_restart.log) | **`TERVERIFIKASI (5C)`** | Disetujui — `Naufaliano Saputra (Boy)` (`2026-12-21`) |

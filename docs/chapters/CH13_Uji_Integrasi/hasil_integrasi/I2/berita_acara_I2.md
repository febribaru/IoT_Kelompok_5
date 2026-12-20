# Berita Acara Uji Integrasi — I2: Telemetri End-to-End (Minimal 30 Menit)

> **Template kosong.** Jangan mengisi data sebelum sesi pengujian perangkat nyata berlangsung. Replay **tidak boleh** dilabeli sebagai pembacaan *live sensor*.

1. **Judul pengujian:** Telemetri End-to-End dari `ESP32-S3 N16R8` (`mode: "replay"`) menuju Database & Dashboard
2. **Test ID:** `I2`
3. **Tanggal dan waktu:** `[diisi saat sesi]`
4. **Daftar peserta 5A dan 5C:**
   - Kelas 5A: `[nama]`
   - Kelas 5C: `[nama]`
5. **Nomor kontrak MQTT:** `[diisi]`
6. **Nomor kontrak OTA:** `[diisi]`
7. **Device ID:** `[diisi]`
8. **Firmware version:** `[diisi]`
9. **Firmware SHA-256:** `[diisi]`
10. **Konfigurasi pengujian:**
    - Mode data: **`replay`** (Dataset D2 — tanpa sensor gas fisik/ADS1115)
    - Waktu awal: `[diisi]` | Waktu akhir: `[diisi]` (minimal 30 menit)
    - MQTT topic: `[diisi]` | QoS: `[diisi]`
11. **Langkah pengujian:**
    1. Pastikan broker MQTT, cloud ingestion, database, dan dashboard aktif.
    2. Jalankan replay kontinu dari papan `ESP32-S3 N16R8` minimal 30 menit.
    3. Rekap jumlah pesan terbit (5A), diterima broker, tersimpan DB (5C), duplikat, ditolak, dan terlambat ke [`rekap_telemetri.csv`](./rekap_telemetri.csv).
12. **Data yang diamati:** `[diisi saat sesi; jelaskan setiap selisih jumlah pesan berdasarkan QoS/duplikat/keterlambatan]`
13. **Hasil:** `[PASS / FAIL]` *(belum diuji)*
14. **File bukti:** [`rekap_telemetri.csv`](./rekap_telemetri.csv), `[log serial, log broker, ekspor DB, screenshot dashboard]`
15. **Temuan:** `[diisi]`
16. **Kendala:** `[diisi]`
17. **Tindak lanjut:** `[diisi]`
18. **PIC penanggung jawab:** Febri (5A) & Boy (5C)
19. **Persetujuan/verifikasi kedua kelas:**
    - Verifikator 5A: `[nama / paraf / tanggal]`
    - Verifikator 5C: `[nama / paraf / tanggal]`

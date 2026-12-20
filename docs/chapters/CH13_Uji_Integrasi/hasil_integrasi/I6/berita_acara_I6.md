# Berita Acara Uji Integrasi — I6: Uji Ketahanan & Pemulihan Gangguan

> **Template kosong.** Jangan mengisi durasi pemulihan dengan angka perkiraan. Uji hanya dilakukan setelah sistem dasar I2–I4 stabil dan kabel USB pemulihan siap.

1. **Judul pengujian:** Uji Ketahanan & Pemulihan Sistem (Jaringan Putus, Broker Restart, *Power Cut* ESP32-S3)
2. **Test ID:** `I6`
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
    - 3 gangguan wajib: (1) jaringan diputus, (2) broker MQTT dimatikan lalu dihidupkan kembali, (3) `ESP32-S3` dimatikan paksa.
11. **Langkah pengujian:**
    1. Pastikan telemetri berjalan stabil sebelum setiap gangguan.
    2. Lakukan satu gangguan pada satu waktu dan tunggu hingga sistem pulih kembali.
    3. Catat seluruh metrik aktual ke [`recovery_log.csv`](./recovery_log.csv).
12. **Data yang diamati:** `[diisi saat sesi]`
13. **Hasil:** `[PASS / FAIL]` *(belum diuji)*
14. **File bukti:** [`recovery_log.csv`](./recovery_log.csv), `[log serial, log broker, ekspor DB]`
15. **Temuan:** `[diisi]`
16. **Kendala:** `[diisi]`
17. **Tindak lanjut:** `[diisi]`
18. **PIC penanggung jawab:** Febri (5A) & Boy (5C)
19. **Persetujuan/verifikasi kedua kelas:**
    - Verifikator 5A: `[nama / paraf / tanggal]`
    - Verifikator 5C: `[nama / paraf / tanggal]`

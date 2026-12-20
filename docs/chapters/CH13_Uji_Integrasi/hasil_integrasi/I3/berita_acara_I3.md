# Berita Acara Uji Integrasi — I3: Kampanye OTA Berhasil (+ Add-on LED Versi)

> **Template kosong.** Jangan mengisi hasil sebelum pengujian perangkat keras dan server OTA benar-benar selesai.

1. **Judul pengujian:** Kampanye OTA Berhasil (`IDLE` → `CONFIRMED`) & Pemeriksaan Visual LED RGB Versi
2. **Test ID:** `I3`
3. **Tanggal dan waktu:** `[diisi saat sesi]`
4. **Daftar peserta 5A dan 5C:**
   - Kelas 5A: `[nama]`
   - Kelas 5C: `[nama]`
5. **Nomor kontrak MQTT:** `[diisi]`
6. **Nomor kontrak OTA:** `[diisi]`
7. **Device ID:** `[diisi]`
8. **Firmware version:** `[versi awal -> versi baru]`
9. **Firmware SHA-256:** `[SHA-256 firmware baru]`
10. **Konfigurasi pengujian:**
    - Campaign ID: `[diisi]`
    - Slot awal → slot sasaran: `[ota_0 -> ota_1 atau sebaliknya]`
    - Substitusi `SELF_TEST` tanpa sensor fisik: `[sudah/belum disetujui dosen]`
11. **Langkah pengujian:**
    1. Pastikan firmware versi lama aktif dan mengirim telemetri.
    2. Boy mengirim manifes & chunk Base64 OTA melalui MQTT.
    3. Rekam transisi `IDLE → OFFERED → DOWNLOADING → VERIFYING → READY_TO_BOOT → REBOOTING → SELF_TEST → CONFIRMED` pada [`ota_status.csv`](./ota_status.csv).
    4. Pastikan dashboard menampilkan versi firmware baru dan telemetri berlanjut.
    5. Catat pengamatan fisik warna LED RGB pada [`led_version_check.md`](./led_version_check.md) *(add-on Febri)*.
12. **Data yang diamati:** `[diisi saat sesi]`
13. **Hasil:** `[PASS / FAIL]` *(belum diuji)*
14. **File bukti:** [`ota_status.csv`](./ota_status.csv), [`led_version_check.md`](./led_version_check.md), `[log serial, screenshot dashboard, foto/video LED]`
15. **Temuan:** `[diisi]`
16. **Kendala:** `[diisi]`
17. **Tindak lanjut:** `[diisi]`
18. **PIC penanggung jawab:** Febri (5A) & Boy (5C)
19. **Persetujuan/verifikasi kedua kelas:**
    - Verifikator 5A: `[nama / paraf / tanggal]`
    - Verifikator 5C: `[nama / paraf / tanggal]`

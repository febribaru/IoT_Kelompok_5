# Berita Acara Uji Integrasi — I4: Kampanye OTA Gagal & Rollback (+ Add-on LED Rollback)

> **Template kosong.** Firmware *fail-test* wajib terisolasi dari registri kampanye produksi dan kabel USB pemulihan harus siap sebelum sesi dimulai.

1. **Judul pengujian:** Kampanye OTA Gagal (`SELF_TEST` / gagal boot) & Rollback ke Firmware Lama (`ROLLED_BACK`)
2. **Test ID:** `I4`
3. **Tanggal dan waktu:** `[diisi saat sesi]`
4. **Daftar peserta 5A dan 5C:**
   - Kelas 5A: `[nama]`
   - Kelas 5C: `[nama]`
5. **Nomor kontrak MQTT:** `[diisi]`
6. **Nomor kontrak OTA:** `[diisi]`
7. **Device ID:** `[diisi]`
8. **Firmware version:** `[versi lama -> fail-test -> kembali versi lama]`
9. **Firmware SHA-256:** `[SHA-256 fail-test & SHA-256 versi lama]`
10. **Konfigurasi pengujian:**
    - Skenario kegagalan: `[gagal SELF_TEST / gagal boot watchdog]`
    - Kabel USB pemulihan terhubung: `[Ya / Tidak]`
    - Fail-test terisolasi dari registri produksi: `[Ya / Tidak]`
11. **Langkah pengujian:**
    1. Jalankan kampanye dengan firmware *fail-test* terisolasi.
    2. Rekam kejadian kegagalan dan rollback pada [`rollback_log.csv`](./rollback_log.csv).
    3. Pastikan perangkat kembali ke firmware lama, status `ROLLED_BACK` tercatat, dashboard menampilkan kegagalan (bukan sukses), dan telemetri kembali berjalan.
    4. Catat pengamatan fisik LED RGB pada [`led_rollback_check.md`](./led_rollback_check.md).
12. **Data yang diamati:** `[diisi saat sesi]`
13. **Hasil:** `[PASS / FAIL]` *(belum diuji)*
14. **File bukti:** [`rollback_log.csv`](./rollback_log.csv), [`led_rollback_check.md`](./led_rollback_check.md), `[log serial, screenshot dashboard, foto/video LED]`
15. **Temuan:** `[diisi]`
16. **Kendala:** `[diisi]`
17. **Tindak lanjut:** `[diisi]`
18. **PIC penanggung jawab:** Febri (5A) & Boy (5C)
19. **Persetujuan/verifikasi kedua kelas:**
    - Verifikator 5A: `[nama / paraf / tanggal]`
    - Verifikator 5C: `[nama / paraf / tanggal]`

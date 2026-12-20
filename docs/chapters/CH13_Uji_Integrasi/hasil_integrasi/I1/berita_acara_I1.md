# Berita Acara Uji Integrasi — I1: Pemeriksaan Silang Kontrak MQTT & OTA

> **Template kosong.** Jangan mengisi identitas peserta, waktu, tanda tangan, atau hasil sebelum sesi pengujian benar-benar berlangsung.

1. **Judul pengujian:** Pemeriksaan Silang Kontrak MQTT (CH09) dan OTA (CH10)
2. **Test ID:** `I1`
3. **Tanggal dan waktu:** `[diisi saat sesi]`
4. **Daftar peserta 5A dan 5C:**
   - Kelas 5A: `[nama]`
   - Kelas 5C: `[nama]`
5. **Nomor kontrak MQTT:** `[diisi sesuai CH09]`
6. **Nomor kontrak OTA:** `[diisi sesuai Lampiran B / CH10]`
7. **Device ID:** `N/A (pemeriksaan kontrak)`
8. **Firmware version:** `[diisi saat sesi]`
9. **Firmware SHA-256:** `[diisi saat sesi]`
10. **Konfigurasi pengujian:**
    - Payload contoh: [`contoh_payload_sintetis_I1.json`](./contoh_payload_sintetis_I1.json) *(berlabel sintetis, bukan data perangkat nyata)*
    - Checklist: [`../../kontrak_dan_interface.md`](../../kontrak_dan_interface.md)
11. **Langkah pengujian:**
    1. Bandingkan nama topic, field JSON, tipe data, satuan, dan `schema_version` antara 5A dan 5C.
    2. Verifikasi aturan ACK, QoS, retain, `ts_sync`, dan deduplikasi.
    3. Terbitkan satu payload contoh sintetis dari 5A dan verifikasi penguraiannya di 5C.
12. **Data yang diamati:** `[diisi saat sesi]`
13. **Hasil:** `[PASS / FAIL]` *(belum diuji)*
14. **File bukti:** `[tautan log publish/parse & screenshot]`
15. **Temuan:** `[diisi jika ada perbedaan interpretasi]`
16. **Kendala:** `[diisi saat sesi]`
17. **Tindak lanjut:** `[diisi saat sesi]`
18. **PIC penanggung jawab:** Febri (5A) & Boy (5C)
19. **Persetujuan/verifikasi kedua kelas:**
    - Verifikator 5A: `[nama / paraf / tanggal]`
    - Verifikator 5C: `[nama / paraf / tanggal]`

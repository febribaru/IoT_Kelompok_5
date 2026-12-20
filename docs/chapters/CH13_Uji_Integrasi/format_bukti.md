# Format Bukti & Aturan Integritas Pengujian — Chapter 13

---

## 1. Prinsip Wajib Bukti Integrasi
1. **Tidak ada bukti palsu:** Dilarang mengisi timestamp, identitas peserta, tanda tangan, hasil prediksi, durasi pemulihan, ataupun status `PASS` sebelum pengujian benar-benar dijalankan.
2. **Pemisahan data sintetis vs nyata:** Payload contoh untuk **I1** wajib ditandai `"synthetic_test_only": true` dan **dilarang masuk** ke statistik/grafik laporan PDF (**I5**).
3. **Pemisahan simulasi software vs perangkat keras:** Unit test host (`cargo test`, `unittest`) dicatat terpisah dan tidak boleh diklaim sebagai hasil papan fisik `ESP32-S3 N16R8` maupun bukti visual LED.
4. **Keterlacakan penuh:** Setiap baris `PASS`/`FAIL` pada `matriks_pengujian_integrasi.csv` wajib menunjuk ke `file_bukti` yang benar-benar ada di repository.
5. **Bebas rahasia:** Sebelum commit bukti log, pastikan tidak ada password Wi-Fi, token MQTT, API key, atau file `.env`/`.pem`/`.key`.

## 2. Konvensi Penamaan Folder Bukti
Seluruh bukti resmi Chapter 13 disimpan pada **satu lokasi tunggal**:
`docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/`
- `matriks_pengujian_integrasi.csv` — tabel status resmi **I1–I6**.
- `I1/` — `berita_acara_I1.md`, `contoh_payload_sintetis_I1.json`.
- `I2/` — `berita_acara_I2.md`, `rekap_telemetri.csv`.
- `I3/` — `berita_acara_I3.md`, `ota_status.csv`, `led_version_check.md`.
- `I4/` — `berita_acara_I4.md`, `rollback_log.csv`, `led_rollback_check.md`.
- `I5/` — `berita_acara_I5.md`, `daftar_sumber_data.md`.
- `I6/` — `berita_acara_I6.md`, `recovery_log.csv`.

*(Catatan: `hasil/integrasi/README.md` menautkan ke folder ini agar tidak terjadi duplikasi berkas.)*

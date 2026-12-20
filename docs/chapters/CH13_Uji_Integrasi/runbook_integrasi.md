# Runbook Pelaksanaan Sesi Integrasi Bersama (5A & 5C) — Chapter 13

**Lead Integrasi:** Febri (Kelas 5A)

---

## 1. Persiapan Sebelum Sesi Bersama
1. Buka [`daftar_dependensi.md`](./daftar_dependensi.md) dan pastikan prasyarat tes yang akan dijalankan sudah berstatus **`READY`**.
2. Sepakati jadwal bersama Putra, Febri, Boy, dan Mel serta tetapkan siapa pencatat log.
3. Pastikan tidak ada kredensial (password Wi-Fi, token broker, private key) yang masuk ke file log atau Git.

## 2. Checklist Kesiapan Kelas 5A (Putra & Febri)
- [ ] Artefak model Putra (CH05) sudah diekspor otomatis via `tools/ekspor_bobot.py` ke `firmware/src/model.rs`.
- [ ] Nilai `device_id`, `fw_version`, `fw_version_code`, dan SHA-256 firmware yang di-flash ke `ESP32-S3 N16R8` sudah dicatat.
- [ ] Kabel USB data siap untuk pemulihan darurat (*serial flash recovery*) sebelum sesi **I4** dan **I6**.
- [ ] Papan fisik berada dalam pengamatan kamera/langsung untuk verifikasi visual LED pada **I3** dan **I4**.

## 3. Checklist Kesiapan Kelas 5C (Boy & Mel)
- [ ] Dokumen kontrak MQTT (CH09) tersedia dan dapat diverifikasi bersama **I1**.
- [ ] Broker MQTT, layanan cloud ingestion, database, dan dashboard (CH11) aktif serta siap dipantau.
- [ ] OTA Server Boy siap mengirim manifes & chunk Base64 untuk **I3** dan *fail-test* terisolasi untuk **I4**.
- [ ] Generator statistik & PDF Mel (CH12) siap membaca skema keluaran I2–I4 untuk **I5**.

## 4. Urutan Eksekusi Aman
1. Jalankan **I1** terlebih dahulu; jangan mulai **I2** sebelum **I1 = `PASS`**.
2. Jalankan **I2** hanya saat broker & cloud ingestion aktif; rekam durasi >= 30 menit dan ekspor `rekap_telemetri.csv`.
3. Jalankan **I3** hanya setelah **I2 = `PASS`** dan OTA client + server siap.
4. Jalankan **I4** hanya setelah **I3 = `PASS`**, firmware *fail-test* terpisah dari registri produksi, dan kabel USB pemulihan terhubung.
5. Jalankan **I5** hanya setelah data nyata **I2–I4** terkumpul dan cocok dengan database.
6. Jalankan **I6** hanya setelah sistem dasar terbukti stabil dan pemulihan papan terjamin.

## 5. Pengumpulan Log, Pembaruan Matriks & Penetapan `PASS` / `FAIL`
1. Simpan seluruh log mentah, ekspor CSV, dan dokumentasi ke folder `hasil_integrasi/I<n>/` sesuai [`format_bukti.md`](./format_bukti.md).
2. Isi template `berita_acara_I<n>.md` secara lengkap berdasarkan data sesi nyata.
3. Perbarui baris terkait pada [`hasil_integrasi/matriks_pengujian_integrasi.csv`](./hasil_integrasi/matriks_pengujian_integrasi.csv):
   - Jika seluruh kriteria pada [`kriteria_penerimaan.md`](./kriteria_penerimaan.md) terpenuhi dengan bukti nyata → set `PASS`.
   - Jika ada kriteria gagal → set `FAIL`, **jangan hapus baris riwayat gagal**, catat temuan & tindak lanjut.
4. Jalankan validator matriks:
   ```powershell
   python tools/validasi_matriks_integrasi.py --csv docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/matriks_pengujian_integrasi.csv
   ```
5. Untuk item `FAIL`, jadwalkan pengujian ulang setelah PIC terkait memperbaiki akar masalah dan menaikkan status komponennya kembali ke `READY`.

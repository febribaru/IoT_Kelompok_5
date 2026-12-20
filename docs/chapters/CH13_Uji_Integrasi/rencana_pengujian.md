# Rencana Pengujian Integrasi Resmi (I1–I6) — Chapter 13

**Lead Integrasi:** Febri (Kelas 5A)  
**Aturan Urutan:** Pengujian dilaksanakan **berurutan I1 → I2 → I3 → I4 → I5 → I6**. Jangan memulai pengujian berikutnya apabila prasyarat wajibnya belum berstatus `READY` atau pengujian sebelumnya belum tuntas.

---

## I1 — Pemeriksaan Silang Kontrak (MQTT & OTA)
- **Prasyarat:** Kontrak MQTT CH09 (Boy) dan kontrak OTA Lampiran B CH10 (Febri) tersedia.
- **Aktivitas:** Bandingkan nama topic, field JSON, tipe data, satuan, `schema_version`, aturan validasi, ACK, QoS, serta deduplikasi. Terbitkan satu payload contoh berlabel **sintetis** dari 5A (`contoh_payload_sintetis_I1.json`) dan verifikasi penguraiannya di 5C.
- **Bukti:** [`hasil_integrasi/I1/berita_acara_I1.md`](./hasil_integrasi/I1/berita_acara_I1.md) & [`hasil_integrasi/I1/contoh_payload_sintetis_I1.json`](./hasil_integrasi/I1/contoh_payload_sintetis_I1.json).

## I2 — Telemetri End-to-End (Minimal 30 Menit)
- **Prasyarat:** **I1 = `PASS`**, Firmware CH07 & Replay CH08 = `READY`, Broker + Ingestion + DB + Dashboard CH11 = `READY`.
- **Aktivitas:** Alirkan data D2 melalui papan `ESP32-S3 N16R8` dengan **`mode: "replay"`** secara kontinu **minimal 30 menit**. Bandingkan jumlah pesan terbit (5A), diterima broker, tersimpan di database (5C), duplikat, ditolak, dan terlambat.
- **Bukti:** [`hasil_integrasi/I2/berita_acara_I2.md`](./hasil_integrasi/I2/berita_acara_I2.md) & [`hasil_integrasi/I2/rekap_telemetri.csv`](./hasil_integrasi/I2/rekap_telemetri.csv).

## I3 — Kampanye OTA Berhasil (+ Pemeriksaan Visual LED Versi)
- **Prasyarat:** **I2 = `PASS`**, OTA Client CH10 & OTA Server Boy = `READY`, persetujuan dosen atas substitusi `SELF_TEST` (atau catatan status deviasi).
- **Aktivitas:** Jalankan pembaruan versi dari firmware lama (mis. `v0.1.0`) menuju versi baru (mis. `v0.1.1`). Pantau seluruh transisi `IDLE → CONFIRMED`, perubahan slot aktif, versi baru di dashboard, kelanjutan telemetri, serta pengamatan fisik LED RGB berubah ke warna versi baru sesudah `CONFIRMED`.
- **Bukti:** [`hasil_integrasi/I3/berita_acara_I3.md`](./hasil_integrasi/I3/berita_acara_I3.md), [`hasil_integrasi/I3/ota_status.csv`](./hasil_integrasi/I3/ota_status.csv), & [`hasil_integrasi/I3/led_version_check.md`](./hasil_integrasi/I3/led_version_check.md).

## I4 — Kampanye OTA Gagal & Rollback (+ Pemeriksaan Visual LED Rollback)
- **Prasyarat:** **I3 = `PASS`**, firmware *fail-test* terisolasi tersedia (bukan di registri produksi), kabel USB pemulihan terhubung.
- **Aktivitas:** Jalankan pembaruan dengan firmware *fail-test* yang gagal `SELF_TEST` atau gagal boot. Pastikan perangkat kembali ke firmware lama, `ROLLED_BACK` tercatat, dashboard menampilkan kegagalan (bukan sukses), telemetri pulih, dan LED kembali menampilkan warna versi lama (tidak mengunci warna baru).
- **Bukti:** [`hasil_integrasi/I4/berita_acara_I4.md`](./hasil_integrasi/I4/berita_acara_I4.md), [`hasil_integrasi/I4/rollback_log.csv`](./hasil_integrasi/I4/rollback_log.csv), & [`hasil_integrasi/I4/led_rollback_check.md`](./hasil_integrasi/I4/led_rollback_check.md).

## I5 — Laporan PDF dari Data Nyata
- **Prasyarat:** Data nyata **I2, I3, dan I4** tersedia dan telah dicocokkan dengan database, serta generator PDF Mel (CH12) = `READY`.
- **Aktivitas:** Serahkan berkas telemetri I2, log OTA sukses I3, dan log rollback I4 kepada Mel. Pastikan seluruh data sintetis (`I1`) dikecualikan dari statistik dan setiap angka di PDF dapat ditelusuri ke file sumber.
- **Bukti:** [`hasil_integrasi/I5/berita_acara_I5.md`](./hasil_integrasi/I5/berita_acara_I5.md) & [`hasil_integrasi/I5/daftar_sumber_data.md`](./hasil_integrasi/I5/daftar_sumber_data.md).

## I6 — Uji Ketahanan dan Pemulihan
- **Prasyarat:** Sistem dasar (**I2–I4**) stabil dan papan dapat dipulihkan via kabel USB.
- **Aktivitas:** Uji tiga gangguan wajib:
  1. **Jaringan diputus** saat sistem berjalan.
  2. **Broker MQTT dimatikan** lalu dihidupkan kembali.
  3. **ESP32-S3 dimatikan paksa** (*power cut*) lalu dinyalakan ulang.
  Catat waktu gangguan, kondisi awal, durasi pemulihan, data hilang, data terkirim ulang, serta dampak ke firmware/DB.
- **Bukti:** [`hasil_integrasi/I6/berita_acara_I6.md`](./hasil_integrasi/I6/berita_acara_I6.md) & [`hasil_integrasi/I6/recovery_log.csv`](./hasil_integrasi/I6/recovery_log.csv).

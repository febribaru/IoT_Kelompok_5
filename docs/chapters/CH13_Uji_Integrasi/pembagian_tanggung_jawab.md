# Pembagian Tanggung Jawab Integrasi (RACI) — Chapter 13

**Lead Integrasi:** Febri (Kelas 5A)

---

## 1. Peran Tiap Anggota dalam Pengujian Lintas Kelas

| Anggota | Kelas | Chapter Utama | Peran pada Sesi Integrasi I1–I6 |
|---|---|---|---|
| **Putra** | 5A | CH01, CH04, CH05, CH06 | Penyedia arsitektur final, metadata & split Dataset D2, model TinyML + parameter scaler, serta vektor acuan sisi uji. Reviewer kebenaran input/prediksi pada **I1** dan **I2**. |
| **Febri** | 5A | CH07, CH08, CH10, CH13 | **Lead Integrasi**. Pengelola jadwal & berita acara I1–I6, operator papan `ESP32-S3 N16R8`, pelaksana replay (`mode: "replay"`), pelaksana OTA Client & pemeriksaan visual LED versi (**I3**, **I4**), serta pemulihan kabel USB pada **I4** & **I6**. |
| **Boy** | 5C | CH09, CH11, CH14, CH17 | Penyedia kontrak MQTT (CH09), broker MQTT, layanan cloud ingestion, database, dashboard, OTA Server pengirim manifes & chunk Base64 (**I3**, **I4**), serta pengendali restart broker pada **I6**. |
| **Mel** | 5C | CH02, CH03, CH12, CH15, CH16 | Penjaga standar integritas dokumen & penamaan bukti, pelaksana pembuatan statistik & laporan PDF otomatis dari data nyata I2–I4 (**I5**), serta pemetaan bukti integrasi ke rubrik penilaian. |

---

## 2. Matriks Keterlibatan I1–I6 (`R` = Pelaksana, `A` = Penanggung Jawab, `C` = Konsultasi, `I` = Diinformasikan)

| Test ID | Pengujian | Putra (5A) | Febri (5A) | Boy (5C) | Mel (5C) |
|---|---|---|---|---|---|
| **I1** | Pemeriksaan Silang Kontrak MQTT & OTA | C | **R / A** | **R** | I |
| **I2** | Telemetri End-to-End (min. 30 menit, `mode: replay`) | C | **R / A** | **R** | I |
| **I3** | Kampanye OTA Berhasil (+ Cek Visual LED Versi) | I | **R / A** | **R** | I |
| **I4** | Kampanye OTA Gagal & Rollback (+ Cek LED Rollback) | I | **R / A** | **R** | I |
| **I5** | Laporan PDF Otomatis dari Data Nyata I2–I4 | C | **A** | C | **R** |
| **I6** | Uji Ketahanan & Pemulihan (Jaringan, Broker, Daya) | I | **R / A** | **R** | I |

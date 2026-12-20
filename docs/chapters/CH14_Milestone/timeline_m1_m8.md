# Linimasa Delapan Milestone (M1–M8) — Kelompok 5

**PIC:** Boy (5C)  
**Acuan:** Bab 3.4 & Bab 14 panduan penugasan.  
**Catatan:** Kolom **Tenggat Rencana** memuat jadwal target internal semester Kelompok 5 (September–Desember 2026, final `2026-12-21`). Status di bawah mencerminkan **kondisi aktual repositori** per `2026-12-21` sesuai aturan keterbukaan Bab 14.3.

| Kode | Milestone | Titik Sinkronisasi | Tenggat Rencana | Status Aktual (5A / 5C) | Bukti / Catatan Terbuka |
|---|---|---|---|---|---|
| **M1** | Penyiapan data dan lingkungan | — | `2026-09-20` | **Selesai** | Putra (`2b2793d`): `CH01` (`bab1_konteks_arsitektur.pdf`), `CH04` (`data_card_D2.md`, `checksums.sha256`, `pemetaan_kelas.csv`), `CH06` (`manifes_uji.json`, `analisis_leakage.md`, `test_anti_leakage.py`). Febri: firmware `CH07`. Boy: DB, Mosquitto 2.1.2 + ACL `C11`. |
| **M2** | Pembekuan kontrak MQTT dan OTA | **WAJIB** | `2026-10-04` | **Selesai (`BEKU_V1.0` & `I1 PASS`)** | `BEKU_V1.0` + penyelarasan `078e478` + sesi **`I1` live LAN `PASS`** (`a9b2e4a`, `2026-12-20 19:52 WIB`). `data/pemetaan_kelas.csv` cocok dengan `label_idx` `0..5`. |
| **M3** | Model terlatih & ingestion siap | — | `2026-10-18` | **Selesai** | Putra (`9e84e36`, `2ce1c07`, `2b2793d`): model baseline `StandardScaler + LogisticRegression`, Forward LOBO 9-fold, `python/lingkungan.txt`, `distribusi_batch.csv`/`distribusi_kelas.csv` diperbaiki. Boy: ingestion `V1–V8`, surat mati, & skema JSON lulus uji unit + E2E Mosquitto + `I1` LAN. |
| **M4** | Inferensi di papan & DB/dasbor/registri awal | — | `2026-11-01` | **Selesai** | Febri (`b02b632`): `COM6` @ 240 MHz **`100/100` vektor acuan lulus** (maks diff `0.000002`), waktu 1.000x median `149 us` / p95 `150 us` / maks `152 us`. Boy: DB, dasbor `D1–D6`, & `hasil/registri_firmware.csv` (`v0.1.0`, `v0.1.1`) siap. |
| **M5** | Telemetri MQTT ujung ke ujung (`I2`) | — | `2026-11-15` | **Selesai (sisi penerimaan 5C)** | Replay serial `1.000/1.000` `batch10.dat` (`COM6`) lulus (`b02b632`), `100` baris telemetri replay nyata + `60` duplikat QoS 1 tersimpan bersih di DB 5C (`hasil/rekap_telemetri_db_5c.csv`, `hasil/bukti_dedup.log`). |
| **M6** | OTA berhasil & rollback (`I3`, `I4`) | — | `2026-11-29` | **Proses (wireless OTA 5C siap)** | Dashboard 5C mendukung **upload `.bin` + deploy OTA wireless via MQTT (`auto_reboot=true`)**, biner `v0.1.0`/`v0.1.1` terdaftar di `hasil/registri_firmware.csv`, checksum `failtest` cocok (`edd8f84`), LED `GPIO48` terverifikasi. **Tersisa:** koneksi Wi-Fi MQTT pada papan ESP32-S3 Febri untuk eksekusi fisik `I3`/`I4`. |
| **M7** | Laporan PDF otomatis (`I5`) | — | `2026-12-13` | **Proses (data 5C & SQL/gnuplot siap)** | Paket data nyata 5C (`hasil/stat.json`, `hasil/dat/*.dat`, `hasil/serah_terima_i5_5c.md`) sudah selaras penuh dengan 6 query SQL & skrip `gnuplot` Mel (`21f87e3`, `53ea004`). **Tersisa:** kompilasi `hasil/laporan.pdf` oleh Mel (`pdflatex` + `gnuplot`). |
| **M8** | Integrasi, pertahanan, & laporan akhir (`I6`) | **WAJIB** | `2026-12-21` | **Proses (ketahanan `I6` sisi 5C lulus)** | Seluruh 3 skenario ketahanan `I6` sisi broker/platform 5C (`recovery_log_5c.csv`, `bukti_i6_ketahanan_5c.log`, `bukti_i6_broker_restart.log`) **LULUS** + pemindai keamanan `T-SEC-04` **LULUS**. **Tersisa:** penutupan Berita Acara `CH13` bersama 5A & PDF akhir Mel. |

## Laporan Keterbukaan Milestone Sesuai Bab 14.3 (Per `2026-12-21`)
1. **Apa yang sudah berjalan:** Seluruh komponen 5C (Broker Mosquitto + ACL `C11`, Ingestion `V1–V8`, SQLite WAL + dedup, Dashboard `D1–D6` + Wireless OTA Upload & Auto-Reboot, ekspor statistik `I5`, uji ketahanan `I6` sisi 5C, dan audit keamanan `T-SEC-04`) serta training model Putra & inferensi serial/LED ESP32-S3 Febri telah berfungsi penuh.
2. **Apa yang belum selesai:** Eksekusi penerimaan chunk OTA nirkabel (`I3` & `I4`) langsung di radio Wi-Fi papan ESP32-S3 fisik serta kompilasi berkas `hasil/laporan.pdf` final.
3. **Penyebab yang teridentifikasi:** Firmware ESP32-S3 saat ini masih memakai `TransportOfflineTanpaWifi` (perlu pengaktifan klien Wi-Fi MQTT di sisi 5A), serta paket `pdflatex`/`gnuplot` dijalankan di lingkungan PIC CH12 (Mel).
4. **Rencana penanganan:** Menjalankan sesi wireless OTA `I3`/`I4` begitu radio Wi-Fi ESP32-S3 tersambung ke broker `10.152.93.246:1883`, memperbarui `hasil/stat.json` dalam 1 perintah, dan mengompilasi PDF akhir pada `2026-12-21`.

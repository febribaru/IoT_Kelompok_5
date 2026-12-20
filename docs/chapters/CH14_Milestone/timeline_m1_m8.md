# Linimasa Delapan Milestone (M1–M8) — Kelompok 5

**PIC:** Boy (5C)  
**Acuan:** Bab 3.4 & Bab 14 panduan penugasan.  
**Catatan:** Tanggal tenggat resmi bertanda `[ISI]` menunggu penetapan dosen. Status di bawah mencerminkan **kondisi aktual repositori** per `2026-12-20`.

| Kode | Milestone | Titik Sinkronisasi | Tenggat | Status Aktual (5A / 5C) | Bukti / Catatan Terbuka |
|---|---|---|---|---|---|
| **M1** | Penyiapan data dan lingkungan | — | `[ISI]` | **Proses** | Putra: kartu data D2 & SHA-256 belum di repo. Febri: firmware dasar CH07 sudah ada. Boy: skema DB, konfig broker, & logger M1 sudah ada (broker belum dijalankan di server/lab). |
| **M2** | Pembekuan kontrak MQTT dan OTA | **WAJIB** | `[ISI]` | **Proses (siap sahkan)** | Seluruh parameter `[ISI]` di `mqtt/kontrak_mqtt_v1.0.md` & `ota/kontrak_ota_v1.0.md` telah diisi (`tenant=k5`, `device_id=esp32s3-kel5-01`, rate limit, `V6=4096`, `alarm_jenis`, `label_idx` 0–5 D2, tanpa mode `live`); menunggu konfirmasi/tanda tangan Putra & Febri serta penyelarasan `telemetri.rs` dan `contoh_manifes_lampiran_b.json`. |
| **M3** | Model terlatih & ingestion siap | — | `[ISI]` | **Proses** | Putra: pipeline D2/manifes uji belum di repo. Boy: layanan ingestion V1–V8, surat mati, & skema JSON siap (lulus uji unit host; belum diuji broker nyata). |
| **M4** | Inferensi di papan & DB/dasbor/registri awal | — | `[ISI]` | **Proses** | Febri: modul inferensi CH07 ada (uji papan fisik belum). Boy: skema DB final, dasbor D1–D6, & registri OTA siap (uji unit host lulus). |
| **M5** | Telemetri MQTT ujung ke ujung (`I2`) | — | `[ISI]` | **Belum** | Menunggu pembekuan M2, integrasi MQTT ESP32-S3, replay kontinu ≥30 menit, dan bukti dedup nyata (`T-MQTT-04`). |
| **M6** | OTA berhasil & rollback (`I3`, `I4`) | — | `[ISI]` | **Proses (unit host)** | Febri: emulator dual-slot CH10 lulus unit host. Boy: server & registri OTA siap (lulus uji unit host). Uji papan fisik + konfirmasi dosen `SELF_TEST` tanpa ADC masih **terbuka**. |
| **M7** | Laporan PDF otomatis (`I5`) | — | `[ISI]` | **Belum** | Mel: query SQL 6 kelompok, gnuplot, & PDF otomatis belum di repo. Boy: contoh kueri SQL berfilter `synthetic = 0` sudah disiapkan. |
| **M8** | Integrasi, pertahanan, & laporan akhir (`I6`) | **WAJIB** | `[ISI]` | **Belum** | Menunggu `I1–I5` tuntas, uji ketahanan `I6`, berita acara ditandatangani, matriks Lampiran C terisi penuh, dan audit rubrik. |

## Aturan Ketika Milestone Tidak Tercapai (Bab 14.3)
Bila suatu milestone meleset dari tenggat, **laporkan secara terbuka** (bukan disembunyikan) dengan format:
1. Apa yang sudah berjalan.
2. Apa yang belum selesai.
3. Penyebab yang teridentifikasi.
4. Rencana penanganan dan tenggat baru yang diusulkan.

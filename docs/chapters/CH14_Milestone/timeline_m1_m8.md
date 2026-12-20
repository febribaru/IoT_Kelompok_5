# Linimasa Delapan Milestone (M1–M8) — Kelompok 5

**PIC:** Boy (5C)  
**Acuan:** Bab 3.4 & Bab 14 panduan penugasan.  
**Catatan:** Tanggal tenggat resmi bertanda `[ISI]` menunggu penetapan dosen. Status di bawah mencerminkan **kondisi aktual repositori** per `2026-12-20`.

| Kode | Milestone | Titik Sinkronisasi | Tenggat | Status Aktual (5A / 5C) | Bukti / Catatan Terbuka |
|---|---|---|---|---|---|
| **M1** | Penyiapan data dan lingkungan | — | `[ISI]` | **Selesai (inti)** | Putra: `CH04` (`data_card_D2.md`, `checksums.sha256`, `pemetaan_kelas.csv`) & `CH06` (`manifes_uji.json` Forward LOBO) sudah masuk `main`. Febri: firmware dasar `CH07`. Boy: skema DB, konfig broker, Mosquitto 2.1.2 + ACL `C11` teruji. |
| **M2** | Pembekuan kontrak MQTT dan OTA | **WAJIB** | `[ISI]` | **Selesai (`BEKU_V1.0` & `I1 PASS`)** | `BEKU_V1.0` + penyelarasan `078e478` + sesi **`I1` live LAN `PASS`** (`a9b2e4a`, `2026-12-20 19:52 WIB`). `data/pemetaan_kelas.csv` cocok dengan `label_idx` `0..5`. |
| **M3** | Model terlatih & ingestion siap | — | `[ISI]` | **Proses** | Putra: `CH06` manifes uji sudah beku; **menunggu skrip training & artefak model `CH05` + `>= 100` vektor acuan**. Boy: layanan ingestion `V1–V8`, surat mati, & skema JSON lulus uji unit + E2E Mosquitto + `I1` LAN. |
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

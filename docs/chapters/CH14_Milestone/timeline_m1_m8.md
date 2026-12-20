# Linimasa Delapan Milestone (M1–M8) — Kelompok 5

**PIC:** Boy (5C)  
**Acuan:** Bab 3.4 & Bab 14 panduan penugasan.  
**Catatan:** Tanggal tenggat resmi bertanda `[ISI]` menunggu penetapan dosen. Status di bawah mencerminkan **kondisi aktual repositori** per `2026-12-20`.

| Kode | Milestone | Titik Sinkronisasi | Tenggat | Status Aktual (5A / 5C) | Bukti / Catatan Terbuka |
|---|---|---|---|---|---|
| **M1** | Penyiapan data dan lingkungan | — | `[ISI]` | **Selesai** | Putra (`2b2793d`): `CH01` (`bab1_konteks_arsitektur.pdf`), `CH04` (`data_card_D2.md`, `checksums.sha256`, `pemetaan_kelas.csv`), `CH06` (`manifes_uji.json`, `analisis_leakage.md`, `test_anti_leakage.py`). Febri: firmware `CH07`. Boy: DB, Mosquitto 2.1.2 + ACL `C11`. |
| **M2** | Pembekuan kontrak MQTT dan OTA | **WAJIB** | `[ISI]` | **Selesai (`BEKU_V1.0` & `I1 PASS`)** | `BEKU_V1.0` + penyelarasan `078e478` + sesi **`I1` live LAN `PASS`** (`a9b2e4a`, `2026-12-20 19:52 WIB`). `data/pemetaan_kelas.csv` cocok dengan `label_idx` `0..5`. |
| **M3** | Model terlatih & ingestion siap | — | `[ISI]` | **Selesai** | Putra (`9e84e36`, `2ce1c07`, `2b2793d`): model baseline `StandardScaler + LogisticRegression`, Forward LOBO 9-fold, `python/lingkungan.txt`, `distribusi_batch.csv`/`distribusi_kelas.csv` diperbaiki. Boy: ingestion `V1–V8`, surat mati, & skema JSON lulus uji unit + E2E Mosquitto + `I1` LAN. |
| **M4** | Inferensi di papan & DB/dasbor/registri awal | — | `[ISI]` | **Selesai** | Febri (`b02b632`): `COM6` @ 240 MHz **`100/100` vektor acuan lulus** (maks diff `0.000002`), waktu 1.000x median `149 us` / p95 `150 us` / maks `152 us`. Boy: DB, dasbor `D1–D6`, & `hasil/registri_firmware.csv` (`v0.1.0`, `v0.1.1`) siap. |
| **M5** | Telemetri MQTT ujung ke ujung (`I2`) | — | `[ISI]` | **Proses (siap uji `I2`)** | Replay serial `1.000/1.000` `batch10.dat` (`COM6`) sudah lulus (`b02b632`). **Tersisa:** replay MQTT kontinu ≥30 menit, bukti dedup nyata (`T-MQTT-04`), & Berita Acara `I2`. |
| **M6** | OTA berhasil & rollback (`I3`, `I4`) | — | `[ISI]` | **Proses (siap uji `I3`/`I4`)** | Biner `v0.1.0`/`v0.1.1` terdaftar di `hasil/registri_firmware.csv`, manifes `I3` siap (`manifes_i3_v0.1.1.json`), checksum `failtest` sudah diperbaiki & cocok (`edd8f84`), dan LED biru `GPIO48` terverifikasi mata. **Tersisa:** konfirmasi dosen `SELF_TEST` tanpa ADC/mode `live` & eksekusi nyata `I3`/`I4`. |
| **M7** | Laporan PDF otomatis (`I5`) | — | `[ISI]` | **Proses (PR #2 merged)** | PR #2 Mel (`198f447`) sudah **di-merge ke `main`** (`SQLite`, `escape_latex()`, `timeout 120`, `-output-directory "$KERJA"`). Boy menyediakan `cloud/database/ekspor_statistik_ch12.py` (jembatan ke `bangkit_nilai.py`). **Tersisa:** 5 query SQL & gnuplot Mel, pasang `pdflatex`/`gnuplot`, & tunggu data nyata `I2–I4`. |
| **M8** | Integrasi, pertahanan, & laporan akhir (`I6`) | **WAJIB** | `[ISI]` | **Belum** | Menunggu `I1–I5` tuntas, uji ketahanan `I6`, berita acara ditandatangani, matriks Lampiran C terisi penuh, dan audit rubrik. |

## Aturan Ketika Milestone Tidak Tercapai (Bab 14.3)
Bila suatu milestone meleset dari tenggat, **laporkan secara terbuka** (bukan disembunyikan) dengan format:
1. Apa yang sudah berjalan.
2. Apa yang belum selesai.
3. Penyebab yang teridentifikasi.
4. Rencana penanganan dan tenggat baru yang diusulkan.

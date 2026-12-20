# Kontrak Data Database → Statistik & Laporan PDF (Boy CH11 ↔ Mel CH12)

Dokumen ini menjadi acuan resmi bagi **Mel (5C — CH12)** untuk membangun 6 kelompok kueri SQL, skrip agregasi/statistik, grafik `gnuplot`, dan laporan PDF otomatis dari basis data platform **tanpa harus menunggu data nyata `I2–I4` masuk**.

- **Engine:** SQLite 3 (WAL mode)
- **Definisi skema sumber:** [`skema.sql`](./skema.sql)
- **Contoh kueri siap pakai:** [`contoh_kueri_agregasi.sql`](./contoh_kueri_agregasi.sql)
- **Konfigurasi proyek:** Dataset D2, **hanya `mode = 'replay'`** (tanpa sensor gas fisik / mode `'live'`).

---

## Aturan Penyaringan Wajib (Integritas Data)
Seluruh kueri statistik resmi **wajib** menyertakan filter berikut:
```sql
WHERE synthetic = 0
  AND di_luar_rentang = 0   -- pada tabel yang memiliki kolom ini
  AND mode = 'replay'       -- pada telemetri_inference / telemetri_health
```
- Data dari penerbit tiruan / pengujian `I1` memiliki **`synthetic = 1`** dan **dilarang** masuk ke angka laporan akhir `I5`.
- Baris dengan **`ts_sync = 0`** menggunakan `ts_terima` sebagai `ts_efektif` dan memiliki **`latensi_ujung_ms IS NULL`** — wajib dikecualikan dari statistik kelatenan ujung ke ujung (lihat Pertanyaan C4 Lampiran E).

---

## Pemetaan Tabel ke 6 Kelompok Statistik Wajib (Tabel 12.1)

| # | Kelompok Statistik | Tabel Sumber | Kolom Kunci |
|---|---|---|---|
| **1** | **Kesehatan penerimaan** | `audit_penerimaan`, `surat_mati` | `ts_terima`, `device_id`, `status` (`diterima`/`ditolak`/`duplikat`), `alasan_tolak`, `synthetic` |
| **2** | **Ketersediaan perangkat** | `kejadian_state_online` | `device_id`, `ts_efektif`, `status` (`online`/`offline`), `alasan` (`boot`/`shutdown`/`will`), `synthetic` |
| **3** | **Sebaran hasil inferensi** | `telemetri_inference` | `device_id`, `ts_efektif`, `mode`, `label`, `label_idx` (`0..5`), `skor_json`, `latensi_inferensi_us`, `sumber_cuplikan`, `synthetic`, `di_luar_rentang` |
| **4** | **Kelatenan ujung ke ujung** | `telemetri_inference` | `device_id`, `ts_efektif`, `ts_sync` (`= 1`), `latensi_ujung_ms` (`IS NOT NULL`), `synthetic`, `di_luar_rentang` |
| **5** | **Kampanye OTA** | `kampanye_ota_header`, `kampanye_ota`, `registri_firmware` | `campaign_id`, `device_id`, `fw_version_sasaran`, `status_akhir`, `state`, `alasan`, `ts_efektif`, `chunk_diterima`, `chunk_total`, `synthetic` |
| **6** | **Pembandingan antarperangkat** | `telemetri_inference` | `device_id`, `fw_version`, `label_idx`, `latensi_inferensi_us` *(catatan: jika hanya 1 papan ESP32-S3 fisik `esp32s3-kel5-01` yang tersedia, catat keterbatasan tersebut secara jujur di laporan CH12)* |

---

## Nilai Baku untuk Verifikasi Laporan (`CH12` / `I5`)
- `schema_version`: `"1.0"`
- `mode`: `"replay"`
- `label_idx` D2: `0=etanol`, `1=etilena`, `2=amonia`, `3=asetaldehida`, `4=aseton`, `5=toluena`
- `T-SEC-03`: skrip pembangkit laporan PDF wajib menjalankan `pdflatex -no-shell-escape`, dengan batas waktu (`timeout`), di direktori kerja sementara.

## Skrip Ekspor Tanpa `sqlite3.exe`
Gunakan [`ekspor_statistik_ch12.py`](./ekspor_statistik_ch12.py) untuk menghasilkan `hasil/stat.json`, `hasil/stat.json.sha256`, dan seluruh berkas `.dat` di `hasil/dat/` dengan nama kunci yang **langsung kompatibel** dengan `laporan/tools/bangkit_nilai.py`:
```bash
python cloud/database/ekspor_statistik_ch12.py --db cloud/database/iot5_platform.db --out hasil
```
*(Jalankan hanya terhadap basis data nyata hasil `I2–I4`, bukan basis data uji sintetis.)*

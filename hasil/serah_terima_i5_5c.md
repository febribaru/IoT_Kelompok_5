# Paket Serah Terima Data Nyata I5 (Boy CH11 → Mel CH12)

**PIC Pengirim:** Boy / Naufaliano Saputra (Kelas 5C — CH09, CH11, CH14, CH17)  
**PIC Penerima:** Mel / Imelda Luthfi K.R (Kelas 5C — CH12 Statistik & Laporan PDF LaTeX)  
**Waktu Pembangkitan (`stat.json`):** `2026-12-20T17:42:23Z`  
**Sumber Basis Data:** `cloud/database/iot5_platform.db` (`SHA-256: 128a52259f949faa0a11c1d034cc12fd6195e719f5e4619423421b9d9171a2f6`; hanya baris nyata `synthetic = 0`, `mode = 'replay'`; payload sintetis `I1` dan uji ketahanan terisolasi `I6` **dikecualikan 100%**)

---

## 1. Berkas Bukti & Sumber Statistik yang Diserahkan di `hasil/`

Seluruh berkas di bawah ini dibangkitkan otomatis menggunakan [`cloud/database/ekspor_statistik_ch12.py`](../cloud/database/ekspor_statistik_ch12.py) dan langsung kompatibel dengan [`laporan/tools/bangkit_nilai.py`](../laporan/tools/bangkit_nilai.py):

| Berkas di Repositori | Fungsi pada Pipeline `I5` / CH12 | Checksum SHA-256 / Keterangan |
|---|---|---|
| [`hasil/stat.json`](./stat.json) | Sumber gabungan `bangkit_nilai.py` & `statistik.py` | File SHA-256: `4d217e4faf886e65c94c76b2b59d9a75b4ea0ac14bc615f568dd79f5fe1eda49`<br>`sha256_stat` kanonik: `f27ec16c8918fa502b6a42328542545a5150a20a88e8249ca992246733d93951` |
| [`hasil/rekap_telemetri_db_5c.csv`](./rekap_telemetri_db_5c.csv) | Jejak audit 100 baris `telemetri_inference` nyata dari SQLite (pengganti `.db` yang di-ignore git) | File SHA-256: `02115201b418719cb6c2c7e6447e8fa9968eef203fafbe7fff015cc7bbfc5fcc` |
| [`hasil/penghitung_penerimaan.csv`](./penghitung_penerimaan.csv) | Rekap `audit_penerimaan` (`diterima=100, ditolak=0, duplikat=60`) | Cocok dengan `stat.json` |
| [`hasil/surat_mati.csv`](./surat_mati.csv) | Rekap penolakan `surat_mati` pada sesi nyata (`0` baris ditolak) | Kosong (header saja) |
| [`hasil/registri_firmware.csv`](./registri_firmware.csv) | Registri firmware normal (`v0.1.0` code 100 & `v0.1.1` code 101; bebas `-failtest`) | Cocok dengan SHA-256 biner `ota/artefak_uji/` |
| [`hasil/dat/penerimaan.dat`](./dat/penerimaan.dat) & [`penerimaan_waktu.dat`](./dat/penerimaan_waktu.dat) | Kelompok 1 Tabel 12.1 — Kesehatan penerimaan (`01_kesehatan_penerimaan.sql`) | `diterima=100, ditolak=0, duplikat=60` |
| [`hasil/dat/ketersediaan.dat`](./dat/ketersediaan.dat) & [`ketersediaan_perangkat.dat`](./dat/ketersediaan_perangkat.dat) | Kelompok 2 Tabel 12.1 — Ketersediaan perangkat (`02_ketersediaan_perangkat.sql`) | Kosong hingga perangkat fisik mengirim `state/online` non-sintetis |
| [`hasil/dat/sebaran_inferensi.dat`](./dat/sebaran_inferensi.dat) | Kelompok 3 Tabel 12.1 — Distribusi prediksi kelas D2 (`03_sebaran_inferensi.sql`) | `etilena=4`, `amonia=46`, `asetaldehida=50` (total `100` baris, rerata `149.07 us`) |
| [`hasil/dat/latensi_cdf.dat`](./dat/latensi_cdf.dat) | Kelompok 4 Tabel 12.1 — 6 kolom ECDF kelatenan ujung ke ujung (`04_latensi_ujung_ke_ujung.sql` & `latensi_cdf.gp`) | `100` baris (`median=26362.259 ms`, `p95=48367.089 ms`) |
| [`hasil/dat/ota_timeline.dat`](./dat/ota_timeline.dat) | Kelompok 5 Tabel 12.1 — 10 kolom transisi kampanye OTA (`05_kampanye_ota.sql` & `ota_timeline.gp`) | Menunggu eksekusi papan fisik `I3` & `I4` (`ota_berhasil=0`, `ota_rollback=0`) |
| [`hasil/dat/pembandingan_perangkat.dat`](./dat/pembandingan_perangkat.dat) | Kelompok 6 Tabel 12.1 — Pembandingan perangkat (`06_pembandingan_perangkat.sql`) | `1` perangkat (`esp32s3-kel5-01`, `100` sampel, `0.149 ms`) |

---

## 2. Isian Spesifikasi Boy untuk Tabel Inventaris `laporan/laporan.tex` (Baris 47–48)

Mel dapat langsung menyalin spesifikasi aktual berikut ke `laporan/laporan.tex`:
- **Broker MQTT:** `Eclipse Mosquitto 2.1.2 (LAN lokal port 1883 TCP, allow_anonymous false, autentikasi password hash + ACL per-perangkat aktif; tanpa TLS publik sesuai lingkungan LAN lokal CH17)`
- **Basis data & Platform:** `SQLite 3 (WAL mode, kendala UNIQUE(device_id, msg_id)) + Python 3.13 (paho-mqtt 2.2.0, layanan ingestion deklaratif V1-V8, Dashboard Web D1-D6 & Wireless OTA Server)`

---

## 3. Catatan Audit Jujur atas Angka Aktual Saat Ini
1. **Kelatenan Ujung ke Ujung (`latensi_median_ms = 26362.259 ms`, `p95 = 48367.089 ms`):** Angka ini berasal murni dari selisih `ts_terima` (broker) terhadap `ts` pada 100 pesan sesi `bridge_replay_mqtt.py`, di mana seluruh payload dibangkitkan penanda waktunya sekali di awal batch sebelum dikirim berurutan dengan jeda `0.5 s` per pesan (~50 detik untuk 100 pesan). Latensi inferensi di chip ESP32-S3 sendiri sangat cepat dengan rata-rata **`149.07 us`**.
2. **Pembaruan Otomatis Setelah `I3` & `I4` Fisik Selesai:** Saat ini `ota_berhasil = 0` dan `ota_rollback = 0` karena belum memanipulasi hasil `I3`/`I4` sebelum papan ESP32-S3 menjalankan OTA wireless. Begitu `I3` dan `I4` selesai dijalankan, cukup jalankan ulang:
   ```bash
   python cloud/database/ekspor_statistik_ch12.py --db cloud/database/iot5_platform.db --out hasil
   ```
   lalu di komputer Mel (yang memiliki `gnuplot` dan `pdflatex`) jalankan:
   ```bash
   cd laporan && ./jalankan.sh
   ```
   untuk memperbarui `laporan/nilai.tex`, grafik `gnuplot`, dan `hasil/laporan.pdf` secara otomatis.

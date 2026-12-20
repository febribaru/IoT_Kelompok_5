# Kontrak Topik dan Muatan MQTT v1.0

- **Status:** `BEKU_V1.0` *(disetujui bersama oleh Putra (5A), Febri (5A), dan Boy (5C) pada 2026-12-20 — perubahan selanjutnya wajib melalui usulan tertulis dan dicatat di Riwayat Versi)*
- **Acuan utama:** Bab 9 & Lampiran A dokumen penugasan *Sistem IoT Terintegrasi untuk Inferensi Sensor Gas*
- **Konfigurasi proyek:** Dataset D2 (*Gas Sensor Array Drift Dataset at Different Concentrations*), **hanya mode `replay` (tidak menggunakan mode `live`)**, perangkat fisik **hanya ESP32-S3** (tanpa sensor gas fisik maupun ADS1115 — lihat [`docs/KEPUTUSAN_TEKNIS.md`](../docs/KEPUTUSAN_TEKNIS.md)).
- **PIC Kontrak:** Boy (5C) — untuk disepakati bersama Putra (5A) dan Febri (5A).

> **Catatan integritas:** Contoh payload pada folder `mqtt/schemas/` diberi label **(ilustratif)** / **(sintetis)** dan `"synthetic": true`, bukan hasil pengukuran aktual.

---

## 1. Pola Ruang Nama Topik

```text
iot5/{tenant}/{device_id}/{kategori}/{subtopik}
```

| Komponen | Nilai / Bentuk | Keterangan |
|---|---|---|
| `iot5` | `iot5` (tetap) | Awalan tetap seluruh mata kuliah |
| `{tenant}` | **`k5`** | Pengenal Kelompok 5 (huruf kecil, tanpa spasi) |
| `{device_id}` | **`esp32s3-kel5-01`** | Unik per papan, tidak dipakai ulang (selaras dengan `firmware/src/telemetri.rs` & `ota/manifests/contoh_manifes_lampiran_b.json`). Papan cadangan bila ada: `esp32s3-kel5-02`. |
| `{kategori}` | `telemetry`, `event`, `ota`, `state` | Tidak boleh menambah kategori tanpa usulan perubahan tertulis |
| `{subtopik}` | lihat Tabel 2 | Tetap per kategori |

---

## 2. Daftar Subtopik Baku (Tabel A.2)

| Subtopik | Penerbit | QoS | Retained | Laju Maksimum | Status pada Konfigurasi Kelompok 5 (D2-Only, Tanpa `live`) |
|---|---|---|---|---|---|
| `telemetry/inference` | 5A | 1 | Tidak | **1 pesan/detik** | **Aktif** (`mode: "replay"`) |
| `telemetry/raw` | 5A | 0 | Tidak | Non-aktif (batas kompatibilitas: 10/detik) | **Tidak aktif / opsional** (tidak ada sensor gas fisik & ADS1115; tetap dicatat agar struktur Lampiran A utuh) |
| `telemetry/health` | 5A | 1 | Tidak | **1 pesan/menit** | **Aktif** |
| `event/alarm` | 5A | 1 | Tidak | Jeda minimum **10 detik** per jenis alarm | **Aktif** |
| `ota/status` | 5A | 1 | Tidak | Dipicu transisi keadaan | **Aktif** |
| `ota/ack` | 5A | 1 | Tidak | **1 per potongan** (tanpa batching) | **Aktif** |
| `ota/offer` | 5C (Boy) | 1 | Tidak | Dipicu kampanye | **Aktif** (*5A dilarang publish*) |
| `ota/chunk` | 5C (Boy) | 1 | Tidak | **Maks 20 potongan/detik** (default server: 15/detik) | **Aktif** (*5A dilarang publish*) |
| `state/online` | 5A | 1 | **Ya** | Saat sambung dan putus | **Aktif** (LWT wajib) |

---

## 3. Aturan Rancangan Mengikat (M1–M7)

- **M1:** Satu perangkat satu `device_id` tetap (`esp32s3-kel5-01`), unik, tidak dipakai ulang, dan hadir di topik **sekaligus** di dalam muatan.
- **M2:** Medan `schema_version` (`"1.0"`) wajib ada; penerima menolak versi tak dikenal dan mencatat penolakannya di `surat_mati`.
- **M3:** Satuan dinyatakan eksplisit di kontrak (`us`, `ms`, `byte`, `dBm`, `ppm`).
- **M4:** Penanda waktu menggunakan UTC ISO 8601 (`YYYY-MM-DDTHH:MM:SSZ`). Jika jam perangkat belum sinkron, wajib kirim `"ts_sync": false` — platform memakai waktu terima (`ts_terima`) sebagai `ts_efektif` dan mengosongkan `latensi_ujung_ms` (`NULL`).
- **M5:** `msg_id` unik per perangkat untuk deduplikasi di basis data (`UNIQUE(device_id, msg_id)`).
- **M6:** Laju publikasi dibatasi di perangkat (dan pemotongan OTA dibatasi di server).
- **M7:** Tidak ada kredensial, token, atau kunci privat di dalam muatan MQTT.

---

## 4. Medan Wajib Bersama (Tabel A.3)

Seluruh muatan berformat JSON UTF-8 dan wajib memuat 9 medan berikut:

| Medan | Tipe | Keterangan |
|---|---|---|
| `schema_version` | `string` | **`"1.0"`** |
| `device_id` | `string` | Harus identik dengan segmen `{device_id}` di topik |
| `msg_id` | `string` | Unik per perangkat (kunci deduplikasi) |
| `ts` | `string` | UTC ISO 8601 dengan zona eksplisit (`Z` atau offset) |
| `ts_sync` | `boolean` | `false` bila jam perangkat belum sinkron |
| `uptime_ms` | `integer` | Waktu hidup perangkat sejak boot dalam milidetik |
| `fw_version` | `string` | Versi firmware yang sedang berjalan (mis. `"0.1.0"`) |
| `mode` | `string` | **`"replay"`** *(Kelompok 5 **tidak menggunakan mode `"live"`**)* |
| `synthetic` | `boolean` | `true` **khusus** penerbit tiruan dan uji beban; wajib disaring keluar dari statistik laporan akhir |

---

## 5. Medan Tambahan & Pemetaan Baku

### A. `telemetry/inference`
- Medan wajib: `model_id` (`string`), `model_sha256` (`string`), `tugas` (`"klasifikasi"`), `latensi_inferensi_us` (`integer`).
- Medan hasil klasifikasi D2: `label` (`string`), `label_idx` (`integer` `0..5`), `skor` (`array` 6 float), `nilai` (`null`), `nilai_satuan` (`null`), `sumber_cuplikan` (`string`, mis. `"D2:batch08:baris00000"`).

**Pemetaan resmi `label_idx` Dataset D2 (UCI #270, kelas asli `1..6` → indeks `0..5`):**

| `label_idx` | Kelas Asli UCI | Nama Label Baku (`label`) | Nama Bahasa Inggris | Jumlah Sampel (verifikasi arsip) |
|---|---|---|---|---|
| `0` | `1` | **`etanol`** | Ethanol | 2.565 |
| `1` | `2` | **`etilena`** | Ethylene | 2.926 |
| `2` | `3` | **`amonia`** | Ammonia | 1.641 |
| `3` | `4` | **`asetaldehida`** | Acetaldehyde | 1.936 |
| `4` | `5` | **`aseton`** | Acetone | 3.009 |
| `5` | `6` | **`toluena`** | Toluene | 1.833 |

*(Total 13.910 sampel dari `batch1.dat`–`batch10.dat`.)*

### B. `telemetry/raw` *(Tidak Aktif pada D2-Only)*
- Tetap terdefinisi di skema untuk kepatuhan struktur Lampiran A (`kanal`, `nilai_adc`, `nilai_satuan`, `resistansi_kohm`, `suhu_c`, `kelembapan_rh`), namun **tidak dipublikasikan** pada sistem Kelompok 5 karena tidak memakai sensor gas fisik maupun ADS1115.

### C. `telemetry/health`
- `heap_bebas_byte`, `rssi_dbm`, `reconnect_count`, `publish_gagal_count`, `reset_reason`, `slot_aktif`.

### D. `event/alarm`
- `jenis` (**daftar nilai resmi**):
  - `"anomali_skor"` — skor prediksi/kepercayaan di luar ambang wajar
  - `"memori_rendah"` — sisa heap ESP32-S3 di bawah ambang
  - `"mqtt_disconnect_berulang"` — frekuensi putus sambung MQTT melampaui ambang
  - `"ota_gagal"` — kegagalan atau rollback pada kampanye OTA
  - `"inferensi_lambat"` — waktu inferensi melampaui anggaran desain
- `tingkat`: `"info"`, `"peringatan"`, atau `"kritis"`
- `nilai_pemicu` (`number`), `ambang` (`number`), `pesan` (`string`, dibersihkan *allowlist* oleh platform)

### E. `state/online` *(retained + LWT)*
- `status` (`"online"`/`"offline"`), `alasan` (`"boot"`, `"shutdown"`, `"will"`), `slot_aktif` (`"A"`/`"B"`).
- Membedakan **3 keadaan perangkat**: daring (`online`/`boot`), luring terkendali (`offline`/`shutdown`), dan luring hilang kontak (`offline`/`will`).

### F. `ota/offer`, `ota/chunk`, `ota/status`, `ota/ack`
- Merujuk [`ota/kontrak_ota_v1.0.md`](../ota/kontrak_ota_v1.0.md).

---

## 6. Aturan Validasi Sisi Platform (V1–V8, Lampiran A.4)

Implementasi deklaratif berada di [`mqtt/schemas/muatan_v1.0.json`](./schemas/muatan_v1.0.json) dan [`cloud/ingestion/ingestion_service.py`](../cloud/ingestion/ingestion_service.py).

| Kode | Kondisi | Aksi | Alasan Tercatat |
|---|---|---|---|
| V1 | Bukan JSON objek sah | Tolak ke `surat_mati` | `json_tidak_sah` |
| V2 | `schema_version` selain `"1.0"` | Tolak ke `surat_mati` | `versi_tidak_dikenal` |
| V3 | Medan wajib hilang / `null` | Tolak ke `surat_mati` | `medan_hilang:<nama>` |
| V4 | Tipe data, enum (`mode`, `jenis`, `tingkat`, `status`, `state`), atau format `ts` tidak sesuai | Tolak ke `surat_mati` | `tipe_salah:<nama>` |
| V5 | `device_id` muatan ≠ topik | Tolak ke `surat_mati` | `id_tidak_cocok` |
| V6 | Ukuran > **`4096 byte`** | Tolak ke `surat_mati` | `terlalu_besar` |
| V7 | `(device_id, msg_id)` sudah ada di DB | Buang sebagai duplikat | Dicatat di `audit_penerimaan` (`duplikat`) |
| V8 | Nilai numerik di luar rentang | Simpan dengan tanda | `di_luar_rentang = 1` |

---

## 7. Status Penyelarasan Lintas-PIC (`078e478`)

1. **`firmware/src/telemetri.rs` (Febri CH07)** — **SELESAI (`078e478`)**: sudah memuat 9 medan wajib bersama Lampiran A, `mode: "replay"`, pemetaan `nama_label_d2` (`0..5`), dan fallback `ts_sync: false` (`1970-01-01T00:00:00Z`).
2. **`ota/manifests/contoh_manifes_lampiran_b.json` (Febri CH10)** — **SELESAI (`078e478`)**: sudah memakai `"schema_version": "1.0"` (string) dan `"ts"` ISO 8601 UTC (string), cocok 100% dengan `ota_server.py`.
3. **Batas `4096 byte` (V6)** aman untuk telemetri (`MAX_TELEMETRI_JSON_LEN = 1024`) dan potongan OTA `chunk_size_byte = 1024` (~1,6 KB setelah encoding base64 + overhead JSON).
4. **Uji silang `I1` (offline):** `docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/I1/contoh_payload_sintetis_I1.json` lulus `IngestionEngine` (`diterima`, `ts_sync=0`, `synthetic=1`, `latensi_ujung_ms=NULL`).

---

## 8. Riwayat Versi Kontrak (Tabel A.5)

| Versi | Tanggal | Disetujui oleh | Perubahan |
|---|---|---|---|
| 1.0-draft | 2026-12-20 | Boy (5C) | Draf awal sesuai Lampiran A + penyesuaian D2-only + catatan selisih lintas-PIC |
| 1.0-usulan | 2026-12-20 | Boy (5C) | Seluruh nilai `[ISI]` dilengkapi (`tenant=k5`, `device_id=esp32s3-kel5-01`, rate limit, `V6=4096`, `alarm_jenis`, `telemetry/raw` non-aktif, `label_idx` 0–5 D2, tanpa mode `live`) |
| 1.0 | 2026-12-20 | Putra (5A), Febri (5A), Boy (5C) | **Pembekuan resmi v1.0 pada Milestone M2** *(dikonfirmasi lintas-PIC; simpan bukti persetujuan chat/PR sebagai arsip)* |

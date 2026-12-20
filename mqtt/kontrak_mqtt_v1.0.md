# Kontrak Topik dan Muatan MQTT v1.0 (Draf Pra-M2)

- **Status:** `DRAFT_MENUNGGU_PEMBEKUAN_M2` *(belum ditandatangani lintas-PIC 5A & 5C)*
- **Acuan utama:** Bab 9 & Lampiran A dokumen penugasan *Sistem IoT Terintegrasi untuk Inferensi Sensor Gas*
- **Konfigurasi proyek:** Dataset D2 (*Gas Sensor Array Drift Dataset at Different Concentrations*), mode utama `replay`, perangkat fisik **hanya ESP32-S3** (tanpa sensor gas fisik maupun ADS1115 — lihat [`docs/KEPUTUSAN_TEKNIS.md`](../docs/KEPUTUSAN_TEKNIS.md)).
- **PIC Kontrak:** Boy (5C) — wajib disepakati bersama Putra (5A) dan Febri (5A).

> **Catatan integritas:** Contoh payload pada dokumen ini diberi label **(ilustratif)** / **(sintetis)** dan bukan hasil pengukuran aktual.

---

## 1. Pola Ruang Nama Topik

```text
iot5/{tenant}/{device_id}/{kategori}/{subtopik}
```

| Komponen | Bentuk | Keterangan |
|---|---|---|
| `iot5` | tetap | Awalan tetap seluruh mata kuliah |
| `{tenant}` | huruf kecil, angka, tanda hubung | `[ISI — usulan: k5, ditetapkan bersama pada M1/M2]` |
| `{device_id}` | huruf kecil, angka, tanda hubung, panjang tetap | Unik per papan, tidak dipakai ulang. Contoh yang digunakan firmware CH07–CH10: `esp32s3-kel5-01` (`[KONFIRMASI M2]`) |
| `{kategori}` | `telemetry`, `event`, `ota`, `state` | Tidak boleh menambah kategori tanpa usulan perubahan tertulis |
| `{subtopik}` | lihat Tabel 2 | Tetap per kategori |

---

## 2. Daftar Subtopik Baku (Tabel A.2)

| Subtopik | Penerbit | QoS | Retained | Laju Maksimum | Status pada Konfigurasi D2-Only |
|---|---|---|---|---|---|
| `telemetry/inference` | 5A | 1 | Tidak | `[ISI — usulan: 1/detik]` | Aktif (`mode: "replay"`) |
| `telemetry/raw` | 5A | 0 | Tidak | `[ISI — usulan: 10/detik]` | `[KONFIRMASI M2 — usulan: opsional / tidak aktif karena tanpa sensor & ADS1115]` |
| `telemetry/health` | 5A | 1 | Tidak | `[ISI — usulan: 1/menit]` | Aktif |
| `event/alarm` | 5A | 1 | Tidak | `[ISI — jeda minimum, usulan: 10 detik]` | Aktif |
| `ota/status` | 5A | 1 | Tidak | Dipicu transisi keadaan | Aktif |
| `ota/ack` | 5A | 1 | Tidak | 1 per potongan (atau batching `[ISI]`) | Aktif |
| `ota/offer` | 5C (Boy) | 1 | Tidak | Dipicu kampanye | Aktif (*5A dilarang publish*) |
| `ota/chunk` | 5C (Boy) | 1 | Tidak | `[ISI — usulan: 20/detik]` | Aktif (*5A dilarang publish*) |
| `state/online` | 5A | 1 | **Ya** | Saat sambung dan putus | Aktif (LWT wajib) |

---

## 3. Aturan Rancangan Mengikat (M1–M7)

- **M1:** Satu perangkat satu `device_id` tetap, unik, tidak dipakai ulang, dan hadir di topik **sekaligus** di dalam muatan.
- **M2:** Medan `schema_version` wajib ada; penerima menolak versi tak dikenal dan mencatat penolakannya di surat mati.
- **M3:** Satuan dinyatakan eksplisit di kontrak.
- **M4:** Penanda waktu menggunakan UTC ISO 8601 (`YYYY-MM-DDTHH:MM:SSZ`). Jika jam perangkat belum sinkron, wajib kirim `"ts_sync": false` — platform memakai waktu terima (`ts_terima`) sebagai `ts_efektif` dan mengosongkan `latensi_ujung_ms` (`NULL`).
- **M5:** `msg_id` unik per perangkat untuk deduplikasi di basis data (`UNIQUE(device_id, msg_id)`).
- **M6:** Laju publikasi dibatasi di perangkat (dan pemotongan OTA dibatasi di server).
- **M7:** Tidak ada kredensial, token, atau kunci privat di dalam muatan MQTT.

---

## 4. Medan Wajib Bersama (Tabel A.3)

Seluruh muatan berformat JSON UTF-8 dan wajib memuat 9 medan berikut:

| Medan | Tipe | Keterangan |
|---|---|---|
| `schema_version` | `string` | Versi kontrak, mis. `"1.0"` |
| `device_id` | `string` | Harus identik dengan segmen `{device_id}` di topik |
| `msg_id` | `string` | Unik per perangkat (kunci deduplikasi) |
| `ts` | `string` | UTC ISO 8601 dengan zona eksplisit (`Z` atau offset) |
| `ts_sync` | `boolean` | `false` bila jam perangkat belum sinkron |
| `uptime_ms` | `integer` | Waktu hidup perangkat sejak boot dalam milidetik |
| `fw_version` | `string` | Versi firmware yang sedang berjalan |
| `mode` | `string` | `"replay"` atau `"live"` (proyek D2-only: `"replay"`) |
| `synthetic` | `boolean` | `true` **khusus** penerbit tiruan dan uji beban; wajib disaring keluar dari statistik laporan akhir |

---

## 5. Medan Tambahan per Subtopik

1. **`telemetry/inference`** — `model_id` (`string`), `model_sha256` (`string`), `tugas` (`"klasifikasi"` / `"regresi"`), `label` (`string|null`), `label_idx` (`integer|null`), `skor` (`array|null`, 6 elemen untuk D2), `nilai` (`object|null`), `nilai_satuan` (`string|null`), `latensi_inferensi_us` (`integer`), `sumber_cuplikan` (`string`, mis. `"D2:batch08:baris00000"`).
   - `[ISI M2 — konfirmasi Putra]` Pemetaan tepat `label_idx` `0..5` ke 6 nama gas D2 (`etanol`, `etilena`, `amonia`, `asetaldehida`, `aseton`, `toluena`).
2. **`telemetry/raw`** *(opsional/non-aktif pada D2-only)* — `kanal`, `nilai_adc`, `nilai_satuan`, `resistansi_kohm`, `suhu_c`, `kelembapan_rh`.
3. **`telemetry/health`** — `heap_bebas_byte`, `rssi_dbm`, `reconnect_count`, `publish_gagal_count`, `reset_reason`, `slot_aktif`.
4. **`event/alarm`** — `jenis` (`[ISI M2 — daftar nilai resmi]`), `tingkat` (`"info"`, `"peringatan"`, `"kritis"`), `nilai_pemicu`, `ambang`, `pesan` (dibersihkan dengan *allowlist* oleh platform sebelum disimpan/ditampilkan).
5. **`state/online`** *(retained + LWT)* — `status` (`"online"`/`"offline"`), `alasan` (`"boot"`, `"shutdown"`, `"will"`), `slot_aktif`.
   - Membedakan **3 keadaan perangkat**: daring (`online`/`boot`), luring terkendali (`offline`/`shutdown`), dan luring hilang kontak (`offline`/`will`).
6. **`ota/offer`, `ota/chunk`, `ota/status`, `ota/ack`** — merujuk [`ota/kontrak_ota_v1.0.md`](../ota/kontrak_ota_v1.0.md).

Contoh JSON ilustratif tersedia di folder [`mqtt/schemas/`](./schemas/).

---

## 6. Aturan Validasi Sisi Platform (V1–V8, Lampiran A.4)

Implementasi deklaratif berada di [`mqtt/schemas/muatan_v1.0.json`](./schemas/muatan_v1.0.json) dan [`cloud/ingestion/ingestion_service.py`](../cloud/ingestion/ingestion_service.py).

| Kode | Kondisi | Aksi | Alasan Tercatat |
|---|---|---|---|
| V1 | Bukan JSON objek sah | Tolak ke `surat_mati` | `json_tidak_sah` |
| V2 | `schema_version` tidak dikenal | Tolak ke `surat_mati` | `versi_tidak_dikenal` |
| V3 | Medan wajib hilang / `null` | Tolak ke `surat_mati` | `medan_hilang:<nama>` |
| V4 | Tipe data atau enum/format `ts` tidak sesuai | Tolak ke `surat_mati` | `tipe_salah:<nama>` |
| V5 | `device_id` muatan ≠ topik | Tolak ke `surat_mati` | `id_tidak_cocok` |
| V6 | Ukuran > batas maks (`[ISI M2 — usulan: 4096 byte]`) | Tolak ke `surat_mati` | `terlalu_besar` |
| V7 | `(device_id, msg_id)` sudah ada di DB | Buang sebagai duplikat | Dicatat di `audit_penerimaan` (`duplikat`) |
| V8 | Nilai numerik di luar rentang | Simpan dengan tanda | `di_luar_rentang = 1` |

---

## 7. Catatan Perbedaan Tafsir Lintas-PIC (Wajib Diselesaikan pada M2)

Pemeriksaan silang awal terhadap kode repo `main` menemukan perbedaan berikut yang **wajib disepakati** pada sesi I1/M2 (berguna juga untuk bahan pertahanan teknis B1):

1. **`firmware/src/telemetri.rs` (draf Febri CH07)** saat ini memformat field `model_ver`, `sample_id`, `batch_id`, `source`, `publish_uptime_ms`, `infer_us`, `pred_idx`, `pred_label`, `max_score`, `scores` (tanpa `schema_version`, `msg_id`, `ts`, `ts_sync`, `fw_version`, `mode`, `synthetic`).
   - **Tindak lanjut M2:** selaraskan `telemetri.rs` atau tambahkan *wrapper* pembentuk envelope Lampiran A sebelum pengujian `I1`/`I2`.
2. **`ota/manifests/contoh_manifes_lampiran_b.json` (draf Febri CH10)** memakai `"schema_version": 1` (integer) dan `"ts": 0` (integer), sedangkan Lampiran B memakai `"schema_version": "1.0"` (string) dan `"ts": "YYYY-MM-DDTHH:MM:SSZ"` (string UTC).
   - **Tindak lanjut M2:** pilih satu tipe baku untuk `schema_version` dan `ts` pada kedua kontrak sebelum pembekuan.
3. **Batas `max_payload_bytes` (V6):** `4096 byte` aman untuk telemetri & potongan OTA `chunk_size_byte=1024` (sekitar ~1368 byte base64 + overhead JSON ≈ ~1,6 KB). Jika `chunk_size_byte` diperbesar, batas V6 harus disesuaikan.

---

## 8. Riwayat Versi Kontrak (Tabel A.5)

| Versi | Tanggal | Disetujui oleh | Perubahan |
|---|---|---|---|
| 1.0-draft | 2026-12-20 | Boy (5C) — *belum dibekukan* | Draf awal sesuai Lampiran A + penyesuaian D2-only + catatan selisih lintas-PIC |
| 1.0 | `[ISI]` | `[5A]` / `[5C]` | Pembekuan resmi pada Milestone M2 |

# Rencana Pengujian & Ambang Toleransi — Chapter 7

**PIC:** Febri (Kelas 5A)  
**Prinsip Utama:** Pengujian unit di komputer host (`cargo test`) hanya memverifikasi kebenaran logika perangkat lunak dan **tidak boleh diklaim** sebagai hasil pengujian perangkat keras ESP32-S3. Seluruh ambang toleransi di bawah ini dikunci **sebelum** pengujian papan dilakukan.

---

## 1. Pengujian Unit Host (Tanpa Perangkat Keras)

Memverifikasi modul `#![no_std]` secara terisolasi pada komputer pengembang:
- Penolakan inferensi ketika `ACTIVE_MODEL` masih berstatus `BelumTersedia`.
- Penolakan input berdimensi salah, mengandung `NaN`, atau mengandung `Infinity` / `-Infinity`.
- Penolakan parameter `StandardScaler` dengan simpangan baku `<= 0`.
- Akurasi transformasi `StandardScaler`, `MinMaxScaler`, dan kuantisasi `INT8`.
- Kebenaran perhitungan `MlpInt8`, `TreeEnsemble`, dan `softmax_stabil` menggunakan fixture pengujian berlabel `FIXTURE_UJI_UNIT_BUKAN_MODEL_TERLATIH`.
- Kebenaran pengurutan in-place dan interpolasi `median`/`p95` pada 1.000 sampel waktu di `diagnostik.rs`.
- Pemisahan `publish_uptime_ms` dari `sample_id`/`batch_id` pada `telemetri.rs`.

---

## 2. Pengujian Paritas >= 100 Vektor Acuan (Python vs ESP32-S3 Tanpa Wi-Fi)

### A. Syarat Pemilihan Vektor Acuan (`hasil/vektor_acuan.csv`)
Vektor acuan disiapkan bersama PIC Putra dari **sisi uji (test split)** yang sah (bebas *data leakage*, Chapter 6) dengan ketentuan wajib:
1. Jumlah total sekurang-kurangnya **100 vektor input** (`N >= 100`).
2. Menyertakan sampel yang memuat **nilai fitur terkecil** pada sisi uji (`kategori_vektor = min_fitur`).
3. Menyertakan sampel yang memuat **nilai fitur terbesar** pada sisi uji (`kategori_vektor = maks_fitur`).
4. Menyertakan sampel dari **kelas gas paling jarang** (`kategori_vektor = kelas_jarang`).
5. Vektor fitur mentah yang diumpankan ke Python dan ESP32-S3 harus **identik persis** sebelum preprocessing.
6. Pengujian pada ESP32-S3 dijalankan dengan `TransportOfflineTanpaWifi` (radio Wi-Fi mati).

### B. Ambang Toleransi Pra-Pengujian (Dikunci di `tools/bandingkan_vektor_acuan.py`)

Ambang ini ditentukan sebelum pengujian berdasarkan karakteristik aritmetika `IEEE-754 binary32` dan kuantisasi `INT8`:

| Mode Perbandingan (`--mode`) | Kondisi yang Dibandingkan | Maks. Selisih Skor Absolut (`max_abs_diff`) | Rata-rata Selisih Skor Absolut (`mean_abs_diff`) | Maks. Ketidaksepakatan Label |
|---|---|---|---|---|
| **`int8_sim`** *(Utama untuk model INT8)* | Simulasi kuantisasi `INT8` Python vs `INT8` ESP32-S3 | **`<= 1,0 x 10^-4`** | **`<= 2,0 x 10^-5`** | **`0` vektor (`0,0%`)** |
| **`int8_vs_fp32`** *(Evaluasi degradasi kuantisasi)* | Model `FP32` penuh Python vs `INT8` ESP32-S3 | **`<= 0,05`** (skala probabilitas `0..1`) | **`<= 0,015`** | **`<= 2%`** (maks. 2 dari 100 vektor tepat di batas keputusan) |
| **`fp32`** *(Jika model final `LinearF32`/`TreeEnsemble`)* | Model `FP32` Python vs `FP32` ESP32-S3 | **`<= 1,0 x 10^-5`** | **`<= 1,0 x 10^-6`** | **`0` vektor (`0,0%`)** |

### C. Prosedur Eksekusi & Verifikasi
1. Simpan keluaran referensi Python pada `hasil/vektor_acuan.csv`.
2. Jalankan `jalankan_uji_vektor_acuan_serial` pada ESP32-S3 dan tangkap blok CSV serial ke `hasil/uji_acuan_papan.csv`.
3. Jalankan pembanding otomatis:
   ```powershell
   python tools/bandingkan_vektor_acuan.py --python-csv hasil/vektor_acuan.csv --board-csv hasil/uji_acuan_papan.csv --mode int8_sim
   ```

---

## 3. Pengukuran Waktu Inferensi >= 1.000 Pengulangan di Perangkat

### A. Protokol Pengukuran (`hasil/waktu_inferensi.csv`)
1. Dijalankan langsung pada perangkat keras **ESP32-S3-WROOM-1-N16R8** dengan frekuensi CPU terkunci pada **240 MHz** (`CpuClock::max()`) dan Wi-Fi nonaktif.
2. Menggunakan fungsi `jalankan_benchmark_1000x_serial` yang memakai pewaktu perangkat keras `esp_hal::time::Instant::now()` dalam satuan mikrodetik (`us`) serta `core::hint::black_box` agar loop tidak dieliminasi optimasi LTO kompiler.
3. Jumlah pengulangan minimal **1.000 kali**:
   - Pengulangan ke-1 dicatat sebagai `kondisi_cache = dingin` (*cold cache*).
   - Pengulangan ke-2 s.d. ke-1.000 dicatat sebagai `kondisi_cache = panas` (*warm cache*).

### B. Kriteria Kelulusan Waktu
- Statistik wajib dilaporkan: **`median` (`p50`)**, **persentil ke-95 (`p95`)**, dan **`maksimum`**, dipisahkan pula antara kondisi cache dingin dan panas.
- Kriteria lulus anggaran waktu: **`maksimum <= 10.000 us` (`10,0 ms`)**.
- Analisis dijalankan otomatis menggunakan:
  ```powershell
  python tools/analisis_waktu_inferensi.py --csv hasil/waktu_inferensi.csv --json-out hasil/ringkasan_waktu_inferensi.json
  ```

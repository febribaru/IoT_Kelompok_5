# Analisis Pencegahan Data Leakage — Chapter 06

**PIC:** Putra (5A)  
**Dataset:** UCI Gas Sensor Array Drift (`D2`, 10 batch, 13.910 sampel, 128 fitur, 6 kelas)  
**Manifes Uji:** [`data/manifes_uji.json`](../../../data/manifes_uji.json) (`random_split: false`)

---

## 1. Risiko Data Leakage pada Dataset D2

| Risiko Leakage | Penyebab | Pencegahan yang Diterapkan |
|---|---|---|
| **Temporal / Batch Drift Leakage** | Membagi sampel secara acak (`train_test_split`) membuat sampel dari batch waktu yang sama masuk ke train dan test sekaligus, sehingga akurasi terkesan tinggi secara semu. | Menggunakan **Forward Leave-One-Batch-Out (LOBO)** 9 fold (`train_batches < test_batch`), tanpa pengacakan (`random_split: false`). |
| **Preprocessing / Scaler Leakage** | Menjalankan `StandardScaler().fit(X_all)` sebelum pembagian train/test membocorkan mean & varians data uji ke pelatihan. | Di [`python/src/latih_baseline.py`](../../../python/src/latih_baseline.py), `Pipeline([("scaler", StandardScaler()), ("classifier", LogisticRegression(...))])` di-*fit* **hanya** pada `X_train` tiap fold. |
| **Duplikasi / Overlap Baris** | Indeks atau baris sampel muncul di lebih dari satu split fold. | Setiap `test_batch` hanya diuji saat seluruh `train_batches` memiliki nomor batch lebih kecil (`max(train_batches) < test_batch`), sehingga irisan train-test = himpunan kosong ($\emptyset$). |
| **Klaim Out-of-Sample pada Model Deployment** | `logistic_regression_final.joblib` di-*fit* pada seluruh 10 batch untuk deployment. | Evaluasi bebas *data leakage* resmi **hanya** merujuk hasil *out-of-fold* LOBO 9 fold di [`hasil/data_uci/hasil_baseline_per_fold.csv`](../../../hasil/data_uci/hasil_baseline_per_fold.csv). File `hasil/vektor_acuan.csv` (`batch10.dat`) digunakan **khusus untuk uji paritas numerik Python vs ESP32-S3** (CH07), bukan klaim akurasi *out-of-sample*. |

---

## 2. Verifikasi Otomatis

1. **Validasi G1 (`python python/src/validasi_g1.py`):** memeriksa jumlah sampel (`13.910`), jumlah batch (`10`), jumlah fold (`9`), dan urutan `train_batches < test_batch`.
2. **Unit Test Anti-Leakage (`python -m unittest tests/unit/test_anti_leakage.py`):**
   - Memastikan `random_split` bernilai `False`.
   - Memastikan tidak ada irisan batch antara `train_batches` dan `test_batch` di seluruh 9 fold.
   - Memastikan `max(train_batches) < test_batch` (Forward LOBO ketat).
   - Memastikan konfigurasi `fit_only_on_training_fold: true` di [`python/configs/konfigurasi_d2.yaml`](../../../python/configs/konfigurasi_d2.yaml).
   - Memastikan `latih_baseline.py` membungkus `StandardScaler` di dalam `Pipeline` per fold.
   - Memastikan checksum SHA-256 `data/manifes_uji.json` cocok dengan `data/manifes_uji.sha256`.

---

## 3. Batasan & Catatan Lanjutan
- Model deployment saat ini (`logistic_regression_final.joblib`) mencakup `batch1`–`batch10`. Jika kelompok ingin menjadikan hasil replay `batch10.dat` pada CH08 sekaligus sebagai metrik *out-of-sample* resmi, latih dan simpan artefak terpisah **Fold 9** (`train batch 1–9 → test batch 10`).

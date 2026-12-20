# Progres Chapter 06 — Pencegahan Data Leakage

**PIC:** Putra (5A)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Penyusunan manifes pengujian Forward Leave-One-Batch-Out (9 fold, `random_split: false`) & checksum SHA-256 | [`data/manifes_uji.json`](../../../data/manifes_uji.json), [`data/manifes_uji.sha256`](../../../data/manifes_uji.sha256), [`python/src/buat_manifest_uji.py`](../../../python/src/buat_manifest_uji.py) | Selesai | Mencegah *data leakage* temporal antar-batch (*sensor drift*). |
| 2026-12-20 | Verifikasi otomatis `validasi_g1.py` (total sampel, jumlah batch, 9 fold, urutan `train_batches < test_batch`) | [`python/src/validasi_g1.py`](../../../python/src/validasi_g1.py) | Selesai | `G1 VALIDATION BERHASIL` (13.910 sampel, 10 batch, 9 fold, urutan train-test sesuai). |
| 2026-12-20 | Audit pipeline preprocessing pada evaluasi baseline (`Pipeline([StandardScaler, LogisticRegression])` di-*fit* hanya pada `X_train` tiap fold) | [`python/src/latih_baseline.py`](../../../python/src/latih_baseline.py), [`hasil/data_uci/hasil_baseline_per_fold.csv`](../../../hasil/data_uci/hasil_baseline_per_fold.csv) | Selesai | `fit_only_on_training_fold: true` di [`konfigurasi_d2.yaml`](../../../python/configs/konfigurasi_d2.yaml). |
| 2026-12-20 | Catatan audit `simpan_model_final.py` & `hasil/vektor_acuan.csv` | [`python/src/simpan_model_final.py`](../../../python/src/simpan_model_final.py), [`hasil/vektor_acuan.csv`](../../../hasil/vektor_acuan.csv) | Selesai (Catatan Penting) | Model deployment di-*fit* pada seluruh 10 batch. Oleh karena itu, `vektor_acuan.csv` (`batch10.dat`) **hanya sah untuk uji paritas numerik Python vs ESP32-S3** (CH07), bukan klaim akurasi *out-of-sample*. |
| 2026-12-20 | Penyusunan analisis naratif pencegahan leakage (`analisis_leakage.md`) & unit test otomatis anti-leakage | [`analisis_leakage.md`](./analisis_leakage.md), [`tests/unit/test_anti_leakage.py`](../../../tests/unit/test_anti_leakage.py) | Selesai | Menutup celah dokumentasi & pengujian otomatis irisan train-test, urutan kausal Forward LOBO, checksum manifes, dan `Pipeline` per fold (`5/5 OK`). |

## Dependensi
- Chapter yang dibutuhkan: CH04 (`data/manifes_uji.json`) & CH05 (`latih_baseline.py`, `simpan_model_final.py`)
- PIC yang perlu dihubungi: Putra (5A) jika ingin menambahkan dokumen naratif potensi leakage & model Fold 9 (`train 1–9 -> test 10`) khusus uji *out-of-sample* replay `batch10`.

## Kendala dan keputusan
- Kendala: Belum ada file terpisah `analisis_leakage.md` / uji unit otomatis di `tests/unit/` untuk memeriksa irisan indeks train-test saat preprocessing.
- Keputusan: Metrik evaluasi bebas *data leakage* resmi **hanya** merujuk hasil *out-of-fold* LOBO 9 fold (`hasil_baseline_per_fold.csv`), bukan performa pada `logistic_regression_final.joblib` terhadap `batch10.dat`.
- Persetujuan yang diperlukan: Tidak ada.

## Riwayat perubahan
- 2026-12-20 — Integrasi `buat_manifest_uji.py`, `manifes_uji.json`, dan `manifes_uji.sha256` dari arsip Putra.
- 2026-12-20 — Audit & verifikasi `validasi_g1.py` (`G1 VALIDATION BERHASIL`), audit `latih_baseline.py` (`Pipeline` per fold), serta pencatatan batasan `simpan_model_final.py`.

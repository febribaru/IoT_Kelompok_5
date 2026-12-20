# Progres Chapter 05 — Pelatihan Model di Python

**PIC:** Putra (5A)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Implementasi konfigurasi, loader D2, dan validasi G1 | [`python/configs/konfigurasi_d2.yaml`](../../../python/configs/konfigurasi_d2.yaml), [`python/src/muat.py`](../../../python/src/muat.py), [`python/src/validasi_g1.py`](../../../python/src/validasi_g1.py) | Selesai | 13.910 sampel, 10 batch, 128 fitur, 6 kelas tervalidasi. |
| 2026-12-20 | Pelatihan baseline `StandardScaler` + `LogisticRegression` (Forward Leave-One-Batch-Out 9 fold) & analisis batch drift | [`python/src/latih_baseline.py`](../../../python/src/latih_baseline.py), [`hasil/data_uci/hasil_baseline_per_fold.csv`](../../../hasil/data_uci/hasil_baseline_per_fold.csv), [`hasil/data_uci/confusion_matrix_baseline.csv`](../../../hasil/data_uci/confusion_matrix_baseline.csv), [`hasil/data_uci/analisis_batch_drift.csv`](../../../hasil/data_uci/analisis_batch_drift.csv) | Selesai | Grafik `grafik_macro_f1.png` & `grafik_balanced_accuracy.png` tersedia. |
| 2026-12-20 | Penyimpanan model final (`logistic_regression_final.joblib` & `metadata_model.json`) | [`python/src/simpan_model_final.py`](../../../python/src/simpan_model_final.py), [`hasil/model/logistic_regression_final.joblib`](../../../hasil/model/logistic_regression_final.joblib), [`hasil/model/metadata_model.json`](../../../hasil/model/metadata_model.json) | Selesai | **Catatan integritas:** model final di-*fit* pada seluruh 10 batch untuk deployment; metrik evaluasi utama tetap merujuk hasil *out-of-fold* LOBO 9 fold (`hasil_baseline_per_fold.csv`). |
| 2026-12-20 | Ekspor model `joblib` → `artefak_model_putra.json` → `firmware/src/model.rs`, pembuatan `hasil/vektor_acuan.csv` (100 sampel uji), & pencatatan `python/lingkungan.txt` | [`tools/ekspor_bobot.py`](../../../tools/ekspor_bobot.py), [`hasil/model/artefak_model_putra.json`](../../../hasil/model/artefak_model_putra.json), [`firmware/src/model.rs`](../../../firmware/src/model.rs), [`hasil/vektor_acuan.csv`](../../../hasil/vektor_acuan.csv), [`python/lingkungan.txt`](../../../python/lingkungan.txt) | Selesai | Model `StandardScaler + LogisticRegression` (`fp32`, `4.120 byte`) telah diverifikasi di ESP32-S3 (`COM6`). Versi training `scikit-learn==1.9.1` & versi mesin verifikasi terdokumentasi di `lingkungan.txt`. |

## Dependensi
- Chapter yang dibutuhkan: CH04 (`data/data_card_D2.md`) & CH06 (`data/manifes_uji.json`)
- PIC yang perlu dihubungi: Febri (5A) untuk ekspor bobot ke Rust & pengujian pada ESP32-S3 N16R8.

## Kendala dan keputusan
- Kendala: Arsip `Kelompok4_IOT_(2).zip` masih belum menyertakan model terkuantisasi `INT8` maupun file `vektor_acuan.csv` & `lingkungan.txt` (`scikit-learn` versi 1.9.1 saat training).
- Keputusan: Memanfaatkan pipeline `StandardScaler + LogisticRegression` (`linear_f32` dengan `softmax`) untuk ekspor langsung ke `firmware/src/model.rs` agar presisi penuh terverifikasi dulu di ESP32-S3.
- Persetujuan yang diperlukan: Konfirmasi apakah Putra akan menyerahkan versi model `INT8` / MLP tambahan atau memakai `LogisticRegression` sebagai model final P2.

## Riwayat perubahan
- 2026-12-20 — Integrasi pekerjaan CH05 dari arsip `Kelompok4_IOT_(2).zip` Putra ke `python/configs/`, `python/src/`, `hasil/data_uci/`, dan `hasil/model/`.

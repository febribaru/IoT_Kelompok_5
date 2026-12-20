# Ringkasan Pengujian Replay Dataset D2 (Chapter 8)

- **Jumlah sampel tercatat:** `1000`
- **Jumlah sampel berhasil diproses ESP32-S3:** `1000`
- **Jumlah sampel gagal total:** `0`
- **Jumlah sampel input tidak valid (NACK):** `0`
- **Jumlah respons hilang (timeout):** `0`
- **Kejadian putus koneksi serial:** `0`
- **Sampel urutan melompat (out-of-order):** `0`
- **Deteksi restart ESP32-S3:** `0`
- **Akurasi hasil replay (metrik verifikasi tambahan):** `98.40%` (`1000` sampel berlabel) — *catatan: angka ini bersifat in-sample untuk `logistic_regression_final.joblib` (di-fit pada 10 batch); metrik evaluasi bebas leakage resmi merujuk `hasil/data_uci/hasil_baseline_per_fold.csv` (LOBO 9 fold).*

## Statistik Waktu Inferensi pada ESP32-S3
- Minimum: `148.00 us`
- Median: `149.00 us`
- p95: `150.00 us`
- Maksimum: `152.00 us`
- Rata-rata: `149.12 us`

## Confusion Matrix (Baris = Label Aktual, Kolom = Prediksi ESP32-S3)

| Aktual \ Prediksi | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| **1** | 80 | 0 | 0 | 0 | 0 | 0 |
| **2** | 0 | 313 | 3 | 0 | 4 | 0 |
| **3** | 0 | 4 | 175 | 1 | 0 | 0 |
| **4** | 0 | 0 | 0 | 180 | 0 | 0 |
| **5** | 0 | 0 | 0 | 0 | 0 | 0 |
| **6** | 0 | 0 | 0 | 4 | 0 | 236 |

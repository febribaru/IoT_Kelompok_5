# Progres Chapter 06 — Pencegahan Data Leakage

**PIC:** Putra (5A)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Penyusunan manifes pengujian Forward Leave-One-Batch-Out (9 fold, `random_split: false`) & checksum SHA-256 | [`data/manifes_uji.json`](../../../data/manifes_uji.json), [`data/manifes_uji.sha256`](../../../data/manifes_uji.sha256), [`python/src/buat_manifest_uji.py`](../../../python/src/buat_manifest_uji.py) | Selesai | Mencegah *data leakage* temporal antar-batch (*sensor drift*). |
| Menunggu | Bukti verifikasi scaler/preprocessing hanya di-*fit* pada *train split* & uji kebocoran otomatis saat pelatihan CH05 | `python/` | Belum | Menunggu skrip training model CH05 dari Putra. |

## Dependensi
- Chapter yang dibutuhkan: CH04 (`data/manifes_uji.json`)
- PIC yang perlu dihubungi: Febri (5A) untuk serah terima parameter scaler bebas leakage & >= 100 vektor acuan uji.

## Kendala dan keputusan
- Kendala: Skrip pelatihan dan artefak model CH05 belum termasuk dalam arsip `Kelompok4_IOT.zip`.
- Keputusan: Menetapkan strategi evaluasi `Forward Leave-One-Batch-Out` 9 fold tanpa `random_split`.
- Persetujuan yang diperlukan: Tidak ada.

## Riwayat perubahan
- 2026-12-20 — Integrasi `buat_manifest_uji.py`, `manifes_uji.json`, dan `manifes_uji.sha256` dari arsip Putra.

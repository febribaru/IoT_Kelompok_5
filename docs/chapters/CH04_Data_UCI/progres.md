# Progres Chapter 04 — Akuisisi dan Pemahaman Dataset UCI (D2)

**PIC:** Putra (5A)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Integrasi arsip Dataset D2 (`batch1.dat`–`batch10.dat`, 13.910 sampel, 128 fitur, 6 kelas) & checksum SHA-256 | [`data/checksums.sha256`](../../../data/checksums.sha256), [`data/data_card_D2.md`](../../../data/data_card_D2.md) | Selesai | File mentah `.dat` disimpan lokal di `data/raw/` (di-ignore Git via `.gitignore`). |
| 2026-12-20 | Audit kualitas data & pemetaan kelas resmi (`1..6` → `Ethanol..Toluene`) | [`hasil/data_uci/audit_kualitas_data.json`](../../../hasil/data_uci/audit_kualitas_data.json), [`data/pemetaan_kelas.csv`](../../../data/pemetaan_kelas.csv), [`python/src/audit_kualitas_data.py`](../../../python/src/audit_kualitas_data.py) | Selesai | 13.910 baris valid, 0 baris bermasalah, seluruh 1.780.480 nilai fitur finite. |
| 2026-12-20 | Analisis distribusi batch/kelas/konsentrasi, statistik 128 fitur, & identifikasi fitur bermasalah | [`hasil/data_uci/`](../../../hasil/data_uci/), [`python/src/`](../../../python/src/) | Selesai | Catatan: `audit_data.py` lama masih parsing `parts[1]` sebagai konsentrasi sehingga `distribusi_batch.csv` & `distribusi_kelas.csv` perlu dijalankan ulang memakai format `kode;konsentrasi`. |

## Dependensi
- Chapter yang dibutuhkan: — (data dasar dari dosen)
- PIC yang perlu dihubungi: Febri (5A) untuk replay CH08 & Boy (5C) untuk keselarasan label CH09

## Kendala dan keputusan
- Kendala: Arsip sumber asli dari Putra masih berada di folder lokal bernama `Kelompok4_IOT`; file `.dat` besar tidak di-commit ke Git dan dilacak melalui `data/checksums.sha256`.
- Keputusan: Gunakan `audit_kualitas_data.json` sebagai rujukan audit yang benar (`kode_kelas;konsentrasi`), dan selaraskan nama label ke Bahasa Indonesia (`etanol..toluena`) pada `mqtt/kontrak_mqtt_v1.0.md`.
- Persetujuan yang diperlukan: Tidak ada untuk audit CH04.

## Riwayat perubahan
- 2026-12-20 — Integrasi pekerjaan CH04 dari arsip `Kelompok4_IOT.zip` Putra ke `data/`, `python/src/`, dan `hasil/data_uci/`.

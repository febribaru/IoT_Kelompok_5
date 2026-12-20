# Chapter 13 — Uji Integrasi Sistem End-to-End (Kelas 5A & 5C)

**PIC / Lead Integrasi:** Febri (Kelas 5A)  
**Cakupan:** Pengujian lintas kelas yang mempertemukan seluruh subsistem **Kelas 5A** (Putra & Febri) dan **Kelas 5C** (Boy & Mel)  
**Target Perangkat Keras:** `ESP32-S3-WROOM-1-N16R8` (16 MB Quad SPI Flash, 8 MB Octal SPI PSRAM, Rust `#![no_std]` + `esp-hal ~1.2.2`, tanpa ESP-IDF/`std`)  
**Sumber Data:** Dataset D2 (data rekaman dosen — **tanpa sensor gas fisik, ADS1115, maupun ADC eksternal**)  
**Status Saat Ini:** **`IN_PROGRESS` (Fase Inisiasi & Persiapan Kerangka Integrasi)** — Pengujian end-to-end **I1–I6 belum dijalankan** karena dependensi Chapter 4–6 (Putra), Chapter 9 & 11 (Boy), Chapter 12 (Mel), serta eksekusi perangkat fisik Chapter 7–10 belum seluruhnya selesai.

---

## 1. Peran Chapter 13
Chapter 13 adalah **pusat pembuktian sistem secara menyeluruh** untuk menjawab 9 pertanyaan integrasi utama:
1. Apakah kontrak MQTT (CH09) dan kontrak OTA (CH10) antara Kelas 5A dan 5C sudah sama?
2. Apakah `ESP32-S3 N16R8` dapat mengirim telemetri inferensi ke platform?
3. Apakah data benar-benar tersimpan di database platform (CH11)?
4. Apakah OTA server 5C dapat memperbarui firmware perangkat 5A (CH10)?
5. Apakah rollback bekerja aman ketika firmware baru gagal?
6. Apakah dashboard menampilkan versi firmware aktif yang benar?
7. *(Add-on Febri)* Apakah LED RGB onboard berubah mengikuti versi firmware setelah `CONFIRMED` dan kembali ke warna lama saat `ROLLED_BACK`?
8. Apakah laporan PDF (CH12) benar-benar dihitung dari data hasil pengujian nyata?
9. Apakah sistem dapat pulih ketika jaringan, broker MQTT, atau perangkat mengalami gangguan?

---

## 2. Daftar Dokumen Pusat Chapter 13

| Dokumen | Fungsi |
|---|---|
| [`arsitektur_integrasi.md`](./arsitektur_integrasi.md) | Diagram alur end-to-end lintas kelas 5A ↔ 5C serta batas modul & deviasi tanpa sensor fisik. |
| [`daftar_dependensi.md`](./daftar_dependensi.md) | Pelacak status aktual komponen (`NOT_STARTED` s.d. `NEEDS_APPROVAL`) berdasarkan bukti file nyata di repo. |
| [`pembagian_tanggung_jawab.md`](./pembagian_tanggung_jawab.md) | RACI / pembagian peran Putra, Febri, Boy, dan Mel pada sesi integrasi. |
| [`rencana_pengujian.md`](./rencana_pengujian.md) | Rincian urutan pengujian resmi **I1 → I2 → I3 → I4 → I5 → I6** beserta prasyaratnya. |
| [`kriteria_penerimaan.md`](./kriteria_penerimaan.md) | Kriteria lulus/gagal (`PASS`/`FAIL`) terukur untuk I1–I6, termasuk pemeriksaan add-on LED dan catatan deviasi live sensor. |
| [`runbook_integrasi.md`](./runbook_integrasi.md) | Panduan langkah demi langkah pelaksanaan sesi integrasi bersama, pengumpulan log, dan uji ulang. |
| [`kontrak_dan_interface.md`](./kontrak_dan_interface.md) | Perbandingan titik temu kontrak MQTT (CH09), Replay (CH08), OTA Lampiran B (CH10), Cloud (CH11), dan PDF (CH12). |
| [`format_bukti.md`](./format_bukti.md) | Aturan penamaan bukti, larangan data palsu, pemisahan data sintetis vs nyata, dan checklist validator. |
| [`hasil_integrasi/README.md`](./hasil_integrasi/README.md) | Pusat **matriks resmi** (`matriks_pengujian_integrasi.csv`) dan folder template bukti `I1/` s.d. `I6/`. |
| [`progres.md`](./progres.md) | Catatan progres aktual inisiasi dan pelaksanaan Chapter 13. |

---

## 3. Urutan Pengujian Resmi (I1–I6)
Pengujian **wajib** mengikuti urutan berikut dan tidak boleh dipaksa berjalan sebelum dependensi wajibnya berstatus `READY`:
1. **I1 — Pemeriksaan Silang Kontrak** (`MQTT` CH09 & `OTA` CH10)
2. **I2 — Telemetri End-to-End** (`ESP32-S3` mode `replay` → `Broker` → `Ingestion` → `Database` → `Dashboard`, minimal 30 menit)
3. **I3 — Kampanye OTA Berhasil** (`IDLE` → `CONFIRMED` + cek visual LED warna versi baru)
4. **I4 — Kampanye OTA Gagal & Rollback** (firmware *fail-test* terisolasi → `ROLLED_BACK` + cek visual LED kembali warna lama)
5. **I5 — Laporan PDF dari Data Nyata** (sumber data I2–I4, tanpa data sintetis)
6. **I6 — Uji Ketahanan & Pemulihan** (putus jaringan, restart broker MQTT, matikan paksa ESP32-S3)

---

## 4. Alat Bantu Validasi Matriks
Gunakan validator otomatis untuk memastikan kelengkapan kolom matriks, status yang valid, serta ketersediaan file bukti (validator **tidak pernah** mengubah status menjadi `PASS` secara otomatis):
```powershell
python tools/validasi_matriks_integrasi.py --csv docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/matriks_pengujian_integrasi.csv
```

## 5. Lokasi file terkait
- [`docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/`](./hasil_integrasi/) — lokasi tunggal matriks & bukti I1–I6.
- [`hasil/integrasi/`](../../../hasil/integrasi/) — tautan indeks ke pusat bukti Chapter 13.
- [`tests/integration/`](../../../tests/integration/) — lokasi skrip uji integrasi otomatis saat komponen lintas kelas sudah siap.
- [`tools/validasi_matriks_integrasi.py`](../../../tools/validasi_matriks_integrasi.py) — skrip validator matriks & tautan bukti.

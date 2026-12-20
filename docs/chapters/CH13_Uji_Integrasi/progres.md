# Progres Chapter 13 — Uji Integrasi Sistem End-to-End (Kelas 5A & 5C)

**PIC / Lead Integrasi:** Febri (Kelas 5A)  
**Branch Pekerjaan:** `feat/ch13-integration`

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Audit isi repository aktual untuk seluruh komponen Putra (5A), Febri (5A), Boy (5C), dan Mel (5C) | [`daftar_dependensi.md`](./daftar_dependensi.md) | Selesai | Status ditetapkan jujur dari file nyata (bukan keberadaan folder). |
| 2026-12-20 | Penyusunan pusat dokumentasi Chapter 13 (arsitektur, RACI, rencana I1–I6, kriteria penerimaan, runbook, kontrak, format bukti) | [`README.md`](./README.md), [`runbook_integrasi.md`](./runbook_integrasi.md) | Selesai | Siap dipakai saat seluruh dependensi lintas kelas `READY`. |
| 2026-12-20 | Pembuatan matriks resmi `I1`–`I6`, template 19-poin berita acara I1–I6, CSV kosong, template cek visual LED I3/I4, dan payload sintetis I1 | [`hasil_integrasi/matriks_pengujian_integrasi.csv`](./hasil_integrasi/matriks_pengujian_integrasi.csv), [`hasil_integrasi/`](./hasil_integrasi/README.md) | Selesai | Seluruh I1–I6 diawali `BLOCKED`; 0 data fiktif. |
| 2026-12-20 | Pembuatan dan pengujian validator kelengkapan matriks, status valid, serta keberadaan file bukti | [`tools/validasi_matriks_integrasi.py`](../../../tools/validasi_matriks_integrasi.py) | Selesai | Validator tidak pernah memberi `PASS` otomatis. |
| Menunggu | Pelaksanaan sesi **I1** (Pemeriksaan silang kontrak MQTT & OTA) | [`hasil_integrasi/I1/berita_acara_I1.md`](./hasil_integrasi/I1/berita_acara_I1.md) | `BLOCKED` | Menunggu kontrak MQTT CH09 dari Boy (5C). |
| Menunggu | Pelaksanaan sesi **I2**–**I6** end-to-end | [`hasil_integrasi/matriks_pengujian_integrasi.csv`](./hasil_integrasi/matriks_pengujian_integrasi.csv) | `BLOCKED` | Menunggu dependensi CH04–CH06 (Putra), CH09 & CH11 (Boy), CH12 (Mel), dan papan fisik `ESP32-S3 N16R8`. |

## Dependensi
Lihat tabel lengkap di [`daftar_dependensi.md`](./daftar_dependensi.md).

## Kendala dan keputusan
- **Kendala:** Kontrak MQTT (CH09), platform cloud/OTA server (CH11), model Python (CH04–CH06), generator PDF (CH12), serta pengujian papan fisik belum tersedia.
- **Keputusan:**
  1. Seluruh bukti resmi dipusatkan pada satu lokasi tunggal `docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/`.
  2. Data contoh I1 wajib diberi label eksplisit `"synthetic_test_only": true` dan dikecualikan dari laporan PDF I5.
  3. Pengujian *add-on* LED RGB versi pada I3 & I4 dipisahkan dari unit test software.
- **Persetujuan yang diperlukan (`NEEDS_APPROVAL`):**
  - Persetujuan dosen pengampu atas penggunaan **`mode: "replay"`** Dataset D2 sebagai pengganti *live sensor* serta substitusi *self-test* OTA tanpa sensor gas fisik/ADC.

## Riwayat perubahan
- `2026-12-20` — Inisiasi kerangka Chapter 13 (dokumentasi integrasi, pelacak dependensi, matriks I1–I6, template berita acara & bukti, payload sintetis I1, dan validator otomatis) pada branch `feat/ch13-integration`.

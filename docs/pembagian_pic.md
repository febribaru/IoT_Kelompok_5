# Pembagian 17 Chapter dan PIC

| Chapter | Judul | PIC | Lokasi source/hasil utama |
|---|---|---|---|
| 01 | Arsitektur Sistem IoT | Putra | docs/ |
| 02 | Ketentuan Integritas dan Standar Dokumen | Mel | docs/ |
| 03 | Administratif dan Manajemen Proyek | Mel | docs/ |
| 04 | Akuisisi dan Pemahaman Dataset UCI | Putra | data/ |
| 05 | Pelatihan Model di Python | Putra | python/ |
| 06 | Pencegahan Data Leakage | Putra | python/, tests/ |
| 07 | Firmware Rust dan Inferensi ESP32-S3 | Febri | firmware/ |
| 08 | Mode Replay dan Persyaratan Live | Febri | firmware/, tests/ |
| 09 | Kontrak MQTT dan Broker | Boy | mqtt/ |
| 10 | Over-the-Air Update dan Rollback | Febri | firmware/, ota/, tests/ota/ |
| 11 | Ingestion, Database, dan Dashboard Cloud | Boy | cloud/ |
| 12 | Statistik dan Laporan PDF Otomatis | Mel | tools/, laporan/ |
| 13 | Uji Integrasi End-to-End | Febri (Lead integrasi) | tests/integration/, hasil/ |
| 14 | Milestone dan Jadwal Proyek | Boy | docs/ |
| 15 | Keluaran dan Paket Pengumpulan | Mel | laporan/, hasil/ |
| 16 | Pemetaan Rubrik Penilaian | Mel | docs/ |
| 17 | Keamanan Sistem | Boy | docs/, tests/ |

## Pembagian PIC
- **Putra (5A):** Chapter 1, 4, 5, 6.
- **Febri (5A):** Chapter 7, 8, 10, 13; koordinator uji integrasi.
- **Boy (5C):** Chapter 9, 11, 14, 17.
- **Mel (5C):** Chapter 2, 3, 12, 15, 16.

## Cara membaca pembagian
Folder `docs/chapters/CHxx_.../` adalah pusat dokumentasi dan progres chapter. Kode/program diletakkan di folder fungsi sistem yang disebut pada kolom terakhir atau pada README chapter. Satu file program tidak perlu digandakan ke folder chapter.

## Review lintas-PIC
- Putra perlu menyepakati format data, fitur, label, dan split dengan Febri.
- Febri perlu menyepakati payload MQTT dengan Boy.
- Boy perlu menyediakan format data tersimpan yang dibutuhkan Mel.
- Febri memimpin pengujian integrasi Chapter 13 dengan seluruh PIC.

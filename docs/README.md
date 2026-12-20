# Dokumentasi Proyek — IoT_Kelompok_5

Dokumen utama proyek **Sistem IoT Terintegrasi untuk Inferensi Sensor Gas (Python → TinyML ESP32-S3 → MQTT → Cloud → OTA → Pelaporan Statistik)**.

## Dokumen Referensi Utama
- [Pembagian 17 Chapter dan PIC](./pembagian_pic.md) — daftar lengkap penanggung jawab dan batas review lintas-PIC.
- [Alur Sistem Tingkat Tinggi](./arsitektur_alur.md) — diagram arsitektur end-to-end dan batas antarmodul.
- [Keputusan Teknis dan Batasan Implementasi](./KEPUTUSAN_TEKNIS.md) — batasan hardware (ESP32-S3 saja, tanpa sensor gas fisik/ADC/ADS1115), mode replay D2, dan status persetujuan dosen.

## Daftar 17 Chapter
| Chapter | Judul | PIC | Dokumentasi | Progres | Lokasi Source / Hasil |
|---|---|---|---|---|---|
| 01 | Arsitektur Sistem IoT | Putra (5A) | [README](./chapters/CH01_Arsitektur/README.md) | [progres](./chapters/CH01_Arsitektur/progres.md) | [docs/](../docs/) |
| 02 | Ketentuan Integritas dan Standar Dokumen | Mel (5C) | [README](./chapters/CH02_Integritas/README.md) | [progres](./chapters/CH02_Integritas/progres.md) | [docs/](../docs/) |
| 03 | Administratif dan Manajemen Proyek | Mel (5C) | [README](./chapters/CH03_Administratif/README.md) | [progres](./chapters/CH03_Administratif/progres.md) | [docs/](../docs/) |
| 04 | Akuisisi dan Pemahaman Dataset UCI | Putra (5A) | [README](./chapters/CH04_Data_UCI/README.md) | [progres](./chapters/CH04_Data_UCI/progres.md) | [data/](../data/) |
| 05 | Pelatihan Model di Python | Putra (5A) | [README](./chapters/CH05_Pelatihan_Python/README.md) | [progres](./chapters/CH05_Pelatihan_Python/progres.md) | [python/](../python/) |
| 06 | Pencegahan Data Leakage | Putra (5A) | [README](./chapters/CH06_Anti_Data_Leakage/README.md) | [progres](./chapters/CH06_Anti_Data_Leakage/progres.md) | [python/](../python/), [tests/](../tests/) |
| 07 | Firmware Rust dan Inferensi ESP32-S3 | Febri (5A) | [README](./chapters/CH07_Firmware_Rust/README.md) | [progres](./chapters/CH07_Firmware_Rust/progres.md) | [firmware/](../firmware/) |
| 08 | Mode Replay dan Persyaratan Live | Febri (5A) | [README](./chapters/CH08_Replay_Live/README.md) | [progres](./chapters/CH08_Replay_Live/progres.md) | [firmware/](../firmware/), [tests/](../tests/), [hasil/replay/](../hasil/replay/) |
| 09 | Kontrak MQTT dan Broker | Boy (5C) | [README](./chapters/CH09_Kontrak_MQTT/README.md) | [progres](./chapters/CH09_Kontrak_MQTT/progres.md) | [mqtt/](../mqtt/) |
| 10 | Over-the-Air Update dan Rollback | Febri (5A) | [README](./chapters/CH10_OTA/README.md) | [progres](./chapters/CH10_OTA/progres.md) | [firmware/](../firmware/), [ota/](../ota/), [tests/ota/](../tests/ota/), [hasil/ota/](../hasil/ota/) |
| 11 | Ingestion, Database, dan Dashboard Cloud | Boy (5C) | [README](./chapters/CH11_Platform_Cloud/README.md) | [progres](./chapters/CH11_Platform_Cloud/progres.md) | [cloud/](../cloud/) |
| 12 | Statistik dan Laporan PDF Otomatis | Mel (5C) | [README](./chapters/CH12_Statistik_PDF/README.md) | [progres](./chapters/CH12_Statistik_PDF/progres.md) | [tools/](../tools/), [laporan/](../laporan/) |
| 13 | Uji Integrasi End-to-End | Febri (5A) — Lead Integrasi | [README](./chapters/CH13_Uji_Integrasi/README.md) | [progres](./chapters/CH13_Uji_Integrasi/progres.md) | [tests/integration/](../tests/integration/), [hasil/integrasi/](../hasil/integrasi/) |
| 14 | Milestone dan Jadwal Proyek | Boy (5C) | [README](./chapters/CH14_Milestone/README.md) | [progres](./chapters/CH14_Milestone/progres.md) | [docs/](../docs/) |
| 15 | Keluaran dan Paket Pengumpulan | Mel (5C) | [README](./chapters/CH15_Keluaran/README.md) | [progres](./chapters/CH15_Keluaran/progres.md) | [laporan/](../laporan/), [hasil/](../hasil/) |
| 16 | Pemetaan Rubrik Penilaian | Mel (5C) | [README](./chapters/CH16_Rubrik/README.md) | [progres](./chapters/CH16_Rubrik/progres.md) | [docs/](../docs/) |
| 17 | Keamanan Sistem | Boy (5C) | [README](./chapters/CH17_Keamanan/README.md) | [progres](./chapters/CH17_Keamanan/progres.md) | [docs/](../docs/), [tests/](../tests/) |

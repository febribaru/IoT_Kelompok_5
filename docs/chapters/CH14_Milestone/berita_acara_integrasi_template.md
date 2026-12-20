# Template Berita Acara Sesi Integrasi (`I1`–`I6`) — Kelompok 5

**Acuan:** Bab 13.3 (kotak *Berita acara integrasi*) panduan penugasan.  
*Salin template ini menjadi satu berkas per sesi (mis. `berita_acara_integrasi_I1.md` .. `I6.md`) dan isi hanya dengan angka serta bukti aktual hasil pengujian.*

---

## Identitas Sesi
| Butir | Isi |
|---|---|
| Kode Uji Integrasi | `I[1/2/3/4/5/6]` |
| Tanggal & Waktu (UTC/WIB) | `[ISI]` |
| Peserta (5A & 5C) | Putra (5A), Febri (5A), Boy (5C), Mel (5C) |
| Versi Kontrak MQTT & OTA | `v1.0` (`BEKU_V1.0` — 2026-12-20) |
| `tenant` / `device_id` | `k5` / `esp32s3-kel5-01` |
| Mode Pengujian | `replay` (Dataset D2 — tanpa sensor gas fisik/ADS1115/mode `live`) |
| Versi & SHA-256 Biner Firmware | `[ISI fw_version]` / `[ISI fw_sha256]` |
| Status Sesi | `[LULUS / GAGAL / BELUM_DIUJI]` |

## Ringkasan Pengukuran & Rekonsiliasi Pesan *(khususnya `I2`)*
| Metrik | Nilai Aktual | Sumber Berkas Bukti |
|---|---|---|
| Durasi sesi (menit) | `[ISI]` | `[ISI]` |
| Jumlah pesan unik diterbitkan (5A) | `[ISI]` | `[ISI log 5A]` |
| Jumlah baris tersimpan di DB (5C) | `[ISI]` | `[ISI penghitung_penerimaan.csv]` |
| Jumlah duplikat dibuang (QoS 1) | `[ISI]` | `[ISI bukti_dedup.log]` |
| Jumlah penolakan (`surat_mati`) | `[ISI]` | `[ISI surat_mati.csv]` |
| Selisih & penjelasan berbasis angka | `[ISI — mis. duplikat QoS 1 / pesan setelah jendela ditutup]` | — |

## Ringkasan Gangguan & Pemulihan *(khususnya `I6`)*
| Skenario | Apa yang Terjadi | Lama Pemulihan | Data Hilang | Bukti |
|---|---|---|---|---|
| Jaringan diputus di tengah sesi | `[ISI]` | `[ISI]` | `[ISI]` | `[ISI]` |
| Broker MQTT dimatikan lalu dihidupkan | `[ISI]` | `[ISI]` | `[ISI]` | `[ISI]` |
| ESP32-S3 dimatikan paksa | `[ISI]` | `[ISI]` | `[ISI]` | `[ISI]` |

## Daftar Temuan & Pihak yang Menangani
| No | Temuan | PIC Penanggung Jawab | Status | Tindak Lanjut |
|---|---|---|---|---|
| 1 | `[ISI]` | `[ISI]` | `[Terbuka / Selesai]` | `[ISI]` |

## Daftar Butir yang Belum Selesai
- `[ISI — bila tidak ada, tulis "Tidak ada" setelah benar-benar terverifikasi]`

## Persetujuan / Tanda Tangan Perwakilan Kelas
| Nama | Kelas | Peran | Tanda Tangan / Tanggal |
|---|---|---|---|
| Putra | 5A | Dataset & Training Python | `[TTD / Tanggal]` |
| Febri | 5A | Firmware Rust, OTA Klien, & Lead Integrasi | `[TTD / Tanggal]` |
| Boy | 5C | MQTT, Cloud, DB, OTA Server, & Keamanan | `[TTD / Tanggal]` |
| Mel | 5C | Administrasi, Statistik, & Laporan PDF | `[TTD / Tanggal]` |

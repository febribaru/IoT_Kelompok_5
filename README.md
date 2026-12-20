# Sistem IoT Terintegrasi untuk Inferensi Sensor Gas

**Alur proyek:** Python → TinyML ESP32-S3 → MQTT → Cloud → OTA → Pelaporan Statistik

Repository ini menjadi tempat kerja bersama untuk 4 PIC dan 17 chapter. Dokumentasi chapter disimpan terpisah dari source code agar tidak terjadi duplikasi program.

## Mulai dari sini
1. Baca [`docs/pembagian_pic.md`](docs/pembagian_pic.md) untuk mengetahui pembagian 4 PIC dan 17 chapter.
2. Baca [`docs/arsitektur_alur.md`](docs/arsitektur_alur.md) untuk memahami alur sistem end-to-end.
3. Baca [`docs/KEPUTUSAN_TEKNIS.md`](docs/KEPUTUSAN_TEKNIS.md) untuk memahami batasan hardware dan pengujian.
4. Baca [`CONTRIBUTING.md`](CONTRIBUTING.md) sebelum membuat branch, commit, atau Pull Request.
5. Lihat indeks lengkap 17 chapter di [`docs/README.md`](docs/README.md).
6. Simpan **dokumentasi/progres** di `docs/chapters/CHxx_.../`, tetapi simpan **source code** di folder fungsi sistem yang sesuai.
7. Ajukan Pull Request dari `feat/...` ke `develop`; jangan langsung mengubah atau merge ke `main`.

## Batasan teknis proyek
- **Hardware target:** hanya **ESP32-S3** (tidak ada sensor gas fisik, ADC eksternal, atau ADS1115 pada setup saat ini).
- **Dataset:** menggunakan **Dataset D2** yang diberikan dosen.
- **Pengujian utama:** menggunakan **mode replay** (bukan pembacaan sensor gas live).
- **Persetujuan dosen:** persyaratan mode live dan substitusi self-test OTA harus ditandai untuk **persetujuan dosen**, bukan diklaim sudah terpenuhi.
- **Integritas data:** dilarang mengarang data, timestamp, hasil pengujian, atau bukti yang tidak benar-benar ada.

## Struktur repository
| Folder | Isi |
|---|---|
| `docs/chapters/` | Penjelasan, progres, dan bukti per chapter |
| `data/` | Metadata dan petunjuk dataset |
| `python/` | Parsing data, preprocessing, training, evaluasi, ekspor |
| `firmware/` | Firmware Rust untuk ESP32-S3 |
| `mqtt/` | Kontrak topik/payload dan konfigurasi terkait MQTT |
| `cloud/` | Ingestion, database, dan dashboard |
| `ota/` | Manifest, dokumentasi server/update, dan artefak OTA |
| `tests/` | Pengujian unit, board, OTA, dan integrasi |
| `tools/` | Skrip bantu, generator, dan ekspor |
| `hasil/` | Hasil pengujian dan eksperimen yang layak dibagikan |
| `laporan/` | Statistik dan laporan otomatis/final |

## Prinsip penting
- Satu source code disimpan di satu lokasi utama; chapter cukup menautkannya.
- Jangan mengunggah kredensial, token, password, private key, atau data pribadi.
- Jangan mengarang hasil pengujian. Simpan log dan bukti dari pengujian nyata.
- Jangan memasukkan dataset mentah berukuran besar sebelum tim menyepakati cara distribusi dan ketentuan lisensinya.
- Perubahan kontrak antarmodul harus diberitahukan kepada PIC terkait.

## Status
Repository ini adalah **starter structure**. Folder dan template sudah disiapkan; source code, dataset, hasil eksperimen, dan bukti pengujian harus diisi oleh PIC masing-masing.

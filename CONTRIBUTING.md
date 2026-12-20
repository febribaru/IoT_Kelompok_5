# Panduan Kolaborasi GitHub

## 1. Branch
- `main`: versi final/stabil. **Dilarang merge langsung ke `main` atau melakukan `force push`.**
- `develop`: tempat integrasi pekerjaan seluruh anggota.
- `feat/<nama-chapter-atau-fitur>`: branch sementara untuk satu pekerjaan.

Contoh:
- `feat/setup-repository`
- `feat/ch04-data-uci`
- `feat/ch07-firmware-rust`
- `feat/ch09-kontrak-mqtt`
- `feat/ch12-statistik-pdf`

**Tidak perlu membuat 17 branch permanen.** Buat branch `feat/...` ketika mulai mengerjakan fitur/chapter, lalu gabungkan ke `develop` melalui Pull Request.

## 2. Alur kerja Pull Request
1. Ambil/sinkronkan branch `develop`: `git checkout develop && git pull origin develop`.
2. Buat branch `feat/...` dari `develop`: `git checkout -b feat/chXX-nama-fitur develop`.
3. Kerjakan perubahan dan commit dengan format commit yang konsisten.
4. Push branch ke GitHub: `git push -u origin feat/chXX-nama-fitur`.
5. Buat Pull Request dari `feat/...` menuju `develop`.
6. Minta PIC terkait memeriksa, jalankan pengujian, lalu merge ke `develop`.
7. Setelah integrasi dan pemeriksaan final disetujui tim, buat Pull Request dari `develop` ke `main`.

## 3. Aturan lokasi file
- Dokumentasi, progres, dan bukti chapter: `docs/chapters/CHxx_.../`.
- Source code: folder fungsi sistem seperti `python/`, `firmware/`, `mqtt/`, `cloud/`, `ota/`, atau `tools/`.
- Hasil uji: `tests/` dan/atau `hasil/`.
- Laporan: `laporan/`.

Jangan menyalin source code yang sama ke folder chapter. Tautkan lokasi source code dari README chapter.

## 4. Format commit
Gunakan pola sederhana:
- `docs: add chapter 04 dataset notes`
- `feat: add ESP32-S3 replay input`
- `fix: correct MQTT payload field`
- `test: add OTA rollback test`
- `refactor: separate inference module`

## 5. Checklist sebelum Pull Request
- [ ] Perubahan hanya menyentuh file yang diperlukan.
- [ ] Tidak ada token, password, atau rahasia di commit.
- [ ] README/progres chapter diperbarui.
- [ ] Pengujian yang relevan dijalankan atau alasan belum diuji dijelaskan.
- [ ] Perubahan kontrak atau antarmuka diberitahukan kepada PIC terkait.
- [ ] Tidak ada hasil pengujian atau data yang direkayasa.

## 6. Pemeriksaan dan kepemilikan
PIC chapter memeriksa isi teknis bagiannya. Untuk perubahan lintas-modul, minta review dari PIC yang terdampak. Chapter 13 mengoordinasikan bukti pengujian integrasi end-to-end.

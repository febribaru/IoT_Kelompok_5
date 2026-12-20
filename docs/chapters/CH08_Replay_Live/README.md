# Chapter 08 — Mode Replay dan Persyaratan Live

**PIC:** Febri (5A)  
**Status:** Belum dimulai  
**Dokumentasi chapter:** `docs/chapters/CH08_Replay_Live/`

## Tujuan
Menguji inferensi memakai data D2 yang sudah direkam melalui mode replay; memetakan persyaratan live sesuai arahan dosen.

## Checklist pekerjaan
- [ ] Implementasikan replay dari flash atau streaming USB serial/PC.
- [ ] Pastikan preprocessing replay identik dengan pipeline Python.
- [ ] Simpan label aktual, prediksi, skor, dan waktu inferensi.
- [ ] Bedakan metadata sampel/batch dari waktu publikasi telemetri.
- [ ] Catat bahwa proyek ini tidak memakai sensor gas fisik; persyaratan live/ADC perlu persetujuan dosen untuk substitusi yang sah.

## Keluaran yang diharapkan
- [ ] Program replay
- [ ] CSV hasil replay
- [ ] Bukti uji dan catatan batasan live

## Lokasi pekerjaan
Lihat folder source/hasil pada bagian **Lokasi file** di bawah. Simpan penjelasan dan progres chapter di folder ini; jangan menggandakan source code yang sama ke folder dokumentasi.

## Lokasi file
- [firmware/](../../../firmware/)
- [tests/reference/](../../../tests/reference/)
- [hasil/replay/](../../../hasil/replay/)
- [progres.md](./progres.md)

*(Perbarui daftar di atas jika ada file source code, konfigurasi, atau bukti uji baru yang ditambahkan.)*

## Catatan, keputusan, dan kendala
Tuliskan keputusan teknis, dependensi dengan chapter lain, kendala, dan hal yang perlu disetujui dosen di `progres.md`.

# Chapter 13 — Uji Integrasi End-to-End

**PIC:** Febri (5A) — Lead Integrasi  
**Status:** Belum dimulai  
**Dokumentasi chapter:** `docs/chapters/CH13_Uji_Integrasi/`

## Tujuan
Mengkoordinasikan pengujian kontrak MQTT, replay telemetry, OTA berhasil/gagal, pelaporan, serta pemulihan gangguan.

## Checklist pekerjaan
- [ ] Lakukan review kontrak antarmodul sebelum uji end-to-end.
- [ ] Jalankan replay telemetri minimal 30 menit dan bandingkan jumlah publish dengan baris tersimpan.
- [ ] Uji OTA sukses dan pastikan firmware baru terkonfirmasi serta telemetri berlanjut.
- [ ] Uji OTA gagal/rollback dan pastikan versi lama pulih.
- [ ] Uji gangguan jaringan/broker/daya dan catat pemulihan serta kehilangan data.
- [ ] Catat tanggal, peserta, versi kontrak, device_id, hash firmware, jumlah data, temuan, dan tindak lanjut.

## Keluaran yang diharapkan
- [ ] Rencana dan log uji integrasi
- [ ] Bukti I1–I6
- [ ] Ringkasan temuan dan tindakan

## Lokasi pekerjaan
Lihat folder source/hasil pada bagian **Lokasi file** di bawah. Simpan penjelasan dan progres chapter di folder ini; jangan menggandakan source code yang sama ke folder dokumentasi.

## Lokasi file
- [tests/integration/](../../../tests/integration/)
- [hasil/integrasi/](../../../hasil/integrasi/)
- [progres.md](./progres.md)

*(Perbarui daftar di atas jika ada file source code, konfigurasi, atau bukti uji baru yang ditambahkan.)*

## Catatan, keputusan, dan kendala
Tuliskan keputusan teknis, dependensi dengan chapter lain, kendala, dan hal yang perlu disetujui dosen di `progres.md`.

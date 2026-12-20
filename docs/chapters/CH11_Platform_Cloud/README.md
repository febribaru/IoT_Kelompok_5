# Chapter 11 — Ingestion, Database, dan Dashboard Cloud

**PIC:** Boy (5C)  
**Status:** Belum dimulai  
**Dokumentasi chapter:** `docs/chapters/CH11_Platform_Cloud/`

## Tujuan
Menerima telemetri MQTT, memvalidasi dan menyimpan data, serta menyajikan status perangkat dan hasil inferensi.

## Checklist pekerjaan
- [ ] Bangun alur broker ke layanan ingestion.
- [ ] Validasi skema dan versi payload.
- [ ] Simpan data dengan mekanisme deduplikasi yang jelas.
- [ ] Tampilkan tren inferensi, status perangkat, dan status OTA.
- [ ] Dokumentasikan retensi, akses, dan pencadangan data.

## Keluaran yang diharapkan
- [ ] Layanan ingestion
- [ ] Skema database
- [ ] Dashboard dan bukti uji

## Lokasi pekerjaan
Lihat folder source/hasil pada bagian **Lokasi file** di bawah. Simpan penjelasan dan progres chapter di folder ini; jangan menggandakan source code yang sama ke folder dokumentasi.

## Lokasi file
- [cloud/ingestion/](../../../cloud/ingestion/)
- [cloud/database/](../../../cloud/database/)
- [cloud/dashboard/](../../../cloud/dashboard/)
- [progres.md](./progres.md)

*(Perbarui daftar di atas jika ada file source code, konfigurasi, atau bukti uji baru yang ditambahkan.)*

## Catatan, keputusan, dan kendala
Tuliskan keputusan teknis, dependensi dengan chapter lain, kendala, dan hal yang perlu disetujui dosen di `progres.md`.

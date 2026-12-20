# Chapter 09 — Kontrak MQTT dan Broker

**PIC:** Boy (5C)  
**Status:** Belum dimulai  
**Dokumentasi chapter:** `docs/chapters/CH09_Kontrak_MQTT/`

## Tujuan
Menetapkan kontrak topik, payload, QoS, identitas perangkat, timestamp, dan aturan deduplikasi.

## Checklist pekerjaan
- [ ] Sepakati nama topik dan skema payload dengan firmware serta cloud.
- [ ] Definisikan device_id, message_id, model/fw version, mode replay, dan metadata sampel.
- [ ] Tentukan QoS, retain, retry, dan kebijakan reconnect.
- [ ] Uji validasi payload dan dokumentasikan versi kontrak.

## Keluaran yang diharapkan
- [ ] Dokumen kontrak MQTT
- [ ] Contoh payload JSON
- [ ] Hasil uji publish/subscribe

## Lokasi pekerjaan
Lihat folder source/hasil pada bagian **Lokasi file** di bawah. Simpan penjelasan dan progres chapter di folder ini; jangan menggandakan source code yang sama ke folder dokumentasi.

## Lokasi file
- [mqtt/](../../../mqtt/)
- [mqtt/schemas/](../../../mqtt/schemas/)
- [progres.md](./progres.md)

*(Perbarui daftar di atas jika ada file source code, konfigurasi, atau bukti uji baru yang ditambahkan.)*

## Catatan, keputusan, dan kendala
Tuliskan keputusan teknis, dependensi dengan chapter lain, kendala, dan hal yang perlu disetujui dosen di `progres.md`.

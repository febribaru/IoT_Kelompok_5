# Chapter 09 — Kontrak MQTT dan Broker

**PIC:** Boy (5C)  
**Status:** Proses (draf kontrak, skema deklaratif, contoh payload, dan konfigurasi broker siap — menunggu pembekuan bersama M2 dengan Putra & Febri)  
**Dokumentasi chapter:** `docs/chapters/CH09_Kontrak_MQTT/`

## Tujuan
Menetapkan kontrak topik, payload, QoS, identitas perangkat, timestamp, LWT, aturan validasi V1–V8, dan aturan deduplikasi.

## Checklist pekerjaan
- [x] Siapkan draf kontrak MQTT v1.0 sesuai Lampiran A dan penyesuaian D2-only (tanpa sensor fisik/ADS1115).
- [x] Definisikan skema deklaratif (`muatan_v1.0.json`) beserta contoh payload ilustratif/sintetis.
- [x] Siapkan konfigurasi broker Eclipse Mosquitto, ACL hak akses minimum, dan skrip pelanggan pencatat M1–M2.
- [x] Identifikasi perbedaan draf skema lintas-PIC terhadap `firmware/src/telemetri.rs` dan `ota/manifests/contoh_manifes_lampiran_b.json`.
- [ ] Sepakati nilai `[ISI]` & bekukan `kontrak_mqtt_v1.0.md` bersama Putra dan Febri pada Milestone M2 (`tenant`, `device_id`, rate limit, batas ukuran V6, daftar `jenis` alarm, status `telemetry/raw`, mapping `label_idx` 0–5).
- [ ] Jalankan uji publish/subscribe nyata dengan broker Mosquitto dan firmware ESP32-S3 (`I1`, `I2`, `T-MQTT-01..06`).

## Keluaran yang diharapkan
- [x] Draf dokumen kontrak MQTT (`mqtt/kontrak_mqtt_v1.0.md`) — *menunggu tanda tangan M2*
- [x] Skema JSON & contoh payload JSON (`mqtt/schemas/`)
- [x] Konfigurasi broker, ACL, dan pelanggan pencatat (`mqtt/broker/`)
- [ ] Hasil uji publish/subscribe nyata pada broker & perangkat fisik (`BELUM_DIUJI`)

## Lokasi pekerjaan
Lihat folder source/hasil pada bagian **Lokasi file** di bawah. Simpan penjelasan dan progres chapter di folder ini; jangan menggandakan source code yang sama ke folder dokumentasi.

## Lokasi file
- [mqtt/](../../../mqtt/)
- [mqtt/kontrak_mqtt_v1.0.md](../../../mqtt/kontrak_mqtt_v1.0.md)
- [mqtt/schemas/](../../../mqtt/schemas/)
- [mqtt/broker/](../../../mqtt/broker/)
- [progres.md](./progres.md)

## Catatan, keputusan, dan kendala
Lihat [`progres.md`](./progres.md) untuk daftar selisih tafsir lintas-PIC dan hal yang menunggu kesepakatan M2.

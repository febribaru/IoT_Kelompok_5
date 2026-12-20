# Chapter 11 — Ingestion, Database, dan Dashboard Cloud

**PIC:** Boy (5C)  
**Status:** Proses (komponen ingestion, skema DB + migrasi, dan dashboard D1–D6 siap dan lulus uji unit host — menunggu integrasi broker MQTT & data replay nyata)  
**Dokumentasi chapter:** `docs/chapters/CH11_Platform_Cloud/`

## Tujuan
Menerima telemetri MQTT, memvalidasi dan menyimpan data dengan deduplikasi tingkat basis data, serta menyajikan status perangkat, kesehatan penerimaan, alarm, dan progres OTA pada dashboard.

## Checklist pekerjaan
- [x] Bangun layanan ingestion dari broker MQTT ke basis data (`cloud/ingestion/ingestion_service.py`).
- [x] Implementasikan validasi deklaratif `V1–V8` memakai `mqtt/schemas/muatan_v1.0.json` dan tabel `surat_mati`.
- [x] Terapkan skema DB (`skema.sql`), migrasi, indeks, kolom `schema_version`/`mode`/`synthetic`/`di_luar_rentang`, dan `UNIQUE(device_id, msg_id)`.
- [x] Bangun dashboard pemantauan `D1–D6` (`cloud/dashboard/`).
- [x] Dokumentasikan retensi, akses, dan prosedur pencadangan database.
- [ ] Jalankan uji integrasi nyata `I2` (replay ≥30 menit) & `T-MQTT-04` (putus jaringan di broker nyata).
- [x] Verifikasi visual antarmuka dashboard `D1–D6` memakai DB demo sintetis (`tangkapan_dasbor_preview_sintetis.png` — *bukan* data nyata `I2–I4`).
- [ ] Ambil tangkapan layar dashboard operasional **final berisi data nyata** untuk lampiran bukti UI (setelah sesi `I2`–`I4`).

## Keluaran yang diharapkan
- [x] Layanan ingestion (`cloud/ingestion/`)
- [x] Skema database, migrasi, & contoh kueri agregasi (`cloud/database/`)
- [x] Dashboard D1–D6 (`cloud/dashboard/`)
- [x] Bukti preview visual UI sintetis ([`tangkapan_dasbor_preview_sintetis.png`](./tangkapan_dasbor_preview_sintetis.png) — *khusus verifikasi tampilan, bebas kredensial/IP*)
- [x] Uji unit host (`tests/cloud/test_boy_5c.py`)
- [ ] Bukti uji integrasi nyata & screenshot data nyata `I2`–`I4` (`BELUM_DIUJI`)

## Lokasi file
- [cloud/ingestion/](../../../cloud/ingestion/)
- [cloud/database/](../../../cloud/database/)
- [cloud/dashboard/](../../../cloud/dashboard/)
- [tangkapan_dasbor_preview_sintetis.png](./tangkapan_dasbor_preview_sintetis.png)
- [tests/cloud/test_boy_5c.py](../../../tests/cloud/test_boy_5c.py)
- [progres.md](./progres.md)

## Catatan, keputusan, dan kendala
Lihat [`progres.md`](./progres.md).

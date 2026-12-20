# Progres Chapter 09 — Kontrak MQTT dan Broker

**PIC:** Boy (5C)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Menyusun draf kontrak MQTT v1.0 (Lampiran A, disesuaikan D2-only tanpa sensor fisik/ADS1115) | [`mqtt/kontrak_mqtt_v1.0.md`](../../../mqtt/kontrak_mqtt_v1.0.md) | Proses | Menunggu kesepakatan & pembekuan M2 |
| 2026-12-20 | Menyusun skema validasi deklaratif & contoh payload ilustratif/sintetis | [`mqtt/schemas/muatan_v1.0.json`](../../../mqtt/schemas/muatan_v1.0.json) | Selesai (draf) | Perlu sinkronisasi jika ada revisi M2 |
| 2026-12-20 | Menyiapkan konfigurasi Mosquitto, ACL minimum privilege, dan pelanggan pencatat M1–M2 | [`mqtt/broker/`](../../../mqtt/broker/) | Selesai (konfig) | Belum diuji di server/broker nyata |
| 2026-12-20 | Melengkapi seluruh nilai teknis M2 (`tenant=k5`, `device_id=esp32s3-kel5-01`, rate limit, `V6=4096 byte`, `alarm_jenis`, `telemetry/raw` non-aktif, `mode` hanya `replay`, & pemetaan `label_idx` 0–5 dari arsip D2) | [`mqtt/kontrak_mqtt_v1.0.md`](../../../mqtt/kontrak_mqtt_v1.0.md) | Selesai (usulan v1.0) | Disampaikan ke Putra & Febri untuk konfirmasi/tanda tangan akhir |
| — | Uji publish/subscribe nyata dengan broker & ESP32-S3 (`I1`, `T-MQTT-01..06`) | — | Belum | Menunggu setup broker aktif & penyelarasan `telemetri.rs` |

## Dependensi
- Chapter yang dibutuhkan: CH04/CH05 (pemetaan `label_idx` 0–5 D2 dari Putra), CH07/CH08 (format JSON `firmware/src/telemetri.rs` dari Febri), CH10 (format manifes/status OTA).
- PIC yang perlu dihubungi: Putra (5A) dan Febri (5A).

## Kendala dan keputusan
- **Temuan perbedaan kontrak awal (untuk diselesaikan di M2):**
  1. `firmware/src/telemetri.rs` memakai nama medan berbeda (`model_ver`, `publish_uptime_ms`, `infer_us`, `pred_idx`, `pred_label`, `max_score`, `scores`) dan belum menyertakan 9 medan wajib bersama Lampiran A (`schema_version`, `msg_id`, `ts`, `ts_sync`, `fw_version`, `mode`, `synthetic`, dll.).
  2. `ota/manifests/contoh_manifes_lampiran_b.json` memakai `schema_version: 1` (integer) dan `ts: 0` (integer), sedangkan Lampiran B memakai string `"1.0"` dan string ISO 8601 UTC.
- **Keputusan D2-only (tanpa mode `live`):** Proyek hanya menjalankan mode `replay` (tidak menggunakan mode `live`). Topik `telemetry/raw` dicantumkan di kontrak sebagai *tidak aktif / opsional* agar struktur Lampiran A tetap utuh tanpa mengklaim akuisisi ADC fisik.
- **Verifikasi label D2:** Pemetaan kelas asli UCI `1..6` ke `label_idx` `0..5` (`etanol`, `etilena`, `amonia`, `asetaldehida`, `aseton`, `toluena`) dicocokkan langsung dengan jumlah sampel (13.910) pada arsip D2. *Catatan tambahan untuk Putra (CH04/K8):* rentang konsentrasi di file aktual (`asetaldehida` maks 300, `toluena` maks 230) sedikit berbeda dari ringkasan Tabel 4.3 panduan — layak dicatat di kartu data D2.
- **Persetujuan yang diperlukan:** Konfirmasi akhir & tanda tangan pembekuan M2 oleh Putra dan Febri atas nilai yang telah dilengkapi Boy.

## Riwayat perubahan
- 2026-12-20 — Membuat draf kontrak MQTT v1.0, skema deklaratif, contoh payload sintetis, konfigurasi Mosquitto + ACL, dan pelanggan pencatat M1–M2.

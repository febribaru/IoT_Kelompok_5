# Progres Chapter 09 — Kontrak MQTT dan Broker

**PIC:** Boy (5C)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Menyusun draf kontrak MQTT v1.0 (Lampiran A, disesuaikan D2-only tanpa sensor fisik/ADS1115) | [`mqtt/kontrak_mqtt_v1.0.md`](../../../mqtt/kontrak_mqtt_v1.0.md) | Proses | Menunggu kesepakatan & pembekuan M2 |
| 2026-12-20 | Menyusun skema validasi deklaratif & contoh payload ilustratif/sintetis | [`mqtt/schemas/muatan_v1.0.json`](../../../mqtt/schemas/muatan_v1.0.json) | Selesai (draf) | Perlu sinkronisasi jika ada revisi M2 |
| 2026-12-20 | Menyiapkan konfigurasi Mosquitto, ACL minimum privilege, dan pelanggan pencatat M1–M2 | [`mqtt/broker/`](../../../mqtt/broker/) | Selesai (konfig) | Belum diuji di server/broker nyata |
| — | Uji publish/subscribe nyata dengan broker & ESP32-S3 (`I1`, `T-MQTT-01..06`) | — | Belum | Menunggu setup broker aktif & penyelarasan `telemetri.rs` |

## Dependensi
- Chapter yang dibutuhkan: CH04/CH05 (pemetaan `label_idx` 0–5 D2 dari Putra), CH07/CH08 (format JSON `firmware/src/telemetri.rs` dari Febri), CH10 (format manifes/status OTA).
- PIC yang perlu dihubungi: Putra (5A) dan Febri (5A).

## Kendala dan keputusan
- **Temuan perbedaan kontrak awal (untuk diselesaikan di M2):**
  1. `firmware/src/telemetri.rs` memakai nama medan berbeda (`model_ver`, `publish_uptime_ms`, `infer_us`, `pred_idx`, `pred_label`, `max_score`, `scores`) dan belum menyertakan 9 medan wajib bersama Lampiran A (`schema_version`, `msg_id`, `ts`, `ts_sync`, `fw_version`, `mode`, `synthetic`, dll.).
  2. `ota/manifests/contoh_manifes_lampiran_b.json` memakai `schema_version: 1` (integer) dan `ts: 0` (integer), sedangkan Lampiran B memakai string `"1.0"` dan string ISO 8601 UTC.
- **Keputusan D2-only:** Topik `telemetry/raw` diusulkan tetap dicantumkan di kontrak sebagai *opsional / tidak aktif* agar struktur Lampiran A tetap utuh tanpa mengklaim akuisisi ADC fisik.
- **Persetujuan yang diperlukan:** Nilai `[ISI]` di Tabel A.2 (`tenant`, `device_id`, laju maksimum, ukuran maks V6, daftar `jenis` alarm) dan tanda tangan pembekuan M2 oleh 5A & 5C.

## Riwayat perubahan
- 2026-12-20 — Membuat draf kontrak MQTT v1.0, skema deklaratif, contoh payload sintetis, konfigurasi Mosquitto + ACL, dan pelanggan pencatat M1–M2.

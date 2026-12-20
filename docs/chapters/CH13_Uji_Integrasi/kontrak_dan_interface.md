# Kontrak & Interface Lintas Modul — Chapter 13

Dokumen ini menjadi meja pemeriksaan silang antara kontrak sisi **Kelas 5A** (yang sudah tersedia di repo) dan kontrak sisi **Kelas 5C** (yang masih ditunggu dari Boy dan Mel).

---

## 1. Status Ketersediaan Kontrak

| Antarmuka | Pihak 5A | Pihak 5C | Status Kesepakatan | Referensi File |
|---|---|---|---|---|
| **Artefak Model Python → Firmware Rust** | Putra (CH05) ↔ Febri (CH07) | — | Menunggu artefak Putra | [`tools/ekspor_bobot.py`](../../../tools/ekspor_bobot.py) |
| **Protokol Serial Replay (`mode: "replay"`)** | Febri (CH08) | — | Sisi protokol v1 siap | [`docs/chapters/CH08_Replay_Live/protokol_serial.md`](../CH08_Replay_Live/protokol_serial.md) |
| **Telemetri JSON → MQTT** | Febri (`telemetri.rs`) | Boy (CH09) | **`BEKU_V1.0` & selaras (`078e478`)** | [`firmware/src/telemetri.rs`](../../../firmware/src/telemetri.rs), [`mqtt/kontrak_mqtt_v1.0.md`](../../../mqtt/kontrak_mqtt_v1.0.md) |
| **Kontrak OTA Lampiran B (`offer`, `chunk`, `status`, `ack`)** | Febri (CH10) | Boy (OTA Server) | **`BEKU_V1.0` & selaras (`078e478`)** | [`firmware/src/ota.rs`](../../../firmware/src/ota.rs), [`ota/kontrak_ota_v1.0.md`](../../../ota/kontrak_ota_v1.0.md), [`ota/manifests/contoh_manifes_lampiran_b.json`](../../../ota/manifests/contoh_manifes_lampiran_b.json) |
| **Database → Statistik & Laporan PDF** | — | Boy (CH11) ↔ Mel (CH12) | **Belum tersedia** | [`cloud/database/README.md`](../../../cloud/database/README.md), [`tools/reporting/README.md`](../../../tools/reporting/README.md) |

---

## 2. Checklist Pemeriksaan Silang Kontrak pada Sesi I1

- [ ] Nama seluruh topic MQTT (telemetri, OTA manifest, OTA chunk, OTA status, OTA ack) cocok persis antara 5A dan 5C.
- [ ] Seluruh nama field JSON, huruf besar/kecil, dan `schema_version` sama.
- [ ] Tipe data (`int`, `float`, `string`, `bool`, `null`) terverifikasi tanpa ketidakcocokan.
- [ ] Satuan waktu jelas: `uptime_ms` (ms), `infer_us` (µs), `fw_size_byte` (byte), `timeout_unduh_s` (detik).
- [ ] Penanganan waktu belum sinkron: **`ts_sync: false`**, tidak membuat timestamp dinding palsu.
- [ ] Nilai field mode wajib **`"replay"`** (bukan `live_sensor`).
- [ ] Aturan **QoS**, **retain**, **retry**, **ACK chunk**, dan **deduplikasi** (`msg_id` / `device_id`) disepakati tertulis.
- [ ] Satu payload contoh berlabel **sintetis** ([`contoh_payload_sintetis_I1.json`](./hasil_integrasi/I1/contoh_payload_sintetis_I1.json)) berhasil diterbitkan 5A dan diurai 5C.

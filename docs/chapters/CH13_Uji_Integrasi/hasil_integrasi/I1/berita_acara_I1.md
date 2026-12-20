# Berita Acara Uji Integrasi — I1: Pemeriksaan Silang Kontrak MQTT & OTA

1. **Judul pengujian:** Pemeriksaan Silang Kontrak MQTT (CH09) dan OTA (CH10)
2. **Test ID:** `I1`
3. **Tanggal dan waktu:** `2026-12-20 19:52 WIB`
4. **Daftar peserta 5A dan 5C:**
   - Kelas 5A: Febri (operator publish `mosquitto_pub`)
   - Kelas 5C: Boy (operator broker Mosquitto LAN, `pelanggan_pencatat.py`, `ingestion_service.py`, dashboard)
5. **Nomor kontrak MQTT:** `BEKU_V1.0` (`mqtt/kontrak_mqtt_v1.0.md`)
6. **Nomor kontrak OTA:** `BEKU_V1.0` (`ota/kontrak_ota_v1.0.md` / Lampiran B)
7. **Device ID:** `esp32s3-kel5-01`
8. **Firmware version:** `0.1.0` *(payload contoh sintetis)*
9. **Firmware SHA-256:** `N/A (pemeriksaan kontrak I1)`
10. **Konfigurasi pengujian:**
    - Broker MQTT: Eclipse Mosquitto LAN (`10.152.93.246:1883`, `allow_anonymous false`, ACL aktif; password sementara tidak disimpan di Git)
    - Topik: `iot5/k5/esp32s3-kel5-01/telemetry/inference` (QoS 1, non-retained)
    - Payload contoh: [`contoh_payload_sintetis_I1.json`](./contoh_payload_sintetis_I1.json) *(berlabel `"synthetic": true`, bukan data perangkat nyata, dikecualikan dari laporan PDF I5)*
    - Checklist: [`../../kontrak_dan_interface.md`](../../kontrak_dan_interface.md)
11. **Langkah pengujian:**
    1. Menyelaraskan `firmware/src/telemetri.rs` ke 9 field wajib bersama + `mode: "replay"` (`078e478`).
    2. Menyelaraskan `ota/manifests/contoh_manifes_lampiran_b.json` dan `firmware/src/ota.rs` ke `schema_version: "1.0"` & `ts` string ISO 8601 (`078e478`).
    3. Melakukan uji koneksi tanpa kredensial ke `10.152.93.246:1883` → ditolak `CONNACK (5) not authorised` (autentikasi aktif).
    4. Mengirim payload sintetis I1 (`737 byte`, QoS 1) dengan akun perangkat `esp32s3-kel5-01` → diterima broker (`CONNACK (0)`, `PUBACK Mid: 1, RC: 0`).
    5. Boy (5C) mengonfirmasi pesan telah masuk di sisi penerima/platform.
12. **Data yang diamati:**
    ```text
    Client null sending CONNECT
    Client (null) received CONNACK (0)
    Client null sending PUBLISH (d0, q1, r0, m1, 'iot5/k5/esp32s3-kel5-01/telemetry/inference', ... (737 bytes))
    Client null received PUBACK (Mid: 1, RC:0)
    Client null sending DISCONNECT
    ```
13. **Hasil:** **`PASS`** (lintas-kelas di broker MQTT LAN berhasil; data berlabel sintetis)
14. **File bukti:** [`contoh_payload_sintetis_I1.json`](./contoh_payload_sintetis_I1.json) & log `mosquitto_pub` di poin 12
15. **Temuan:** Tidak ada perbedaan interpretasi kontrak tersisa (`R1`/`R2` sudah ditutup pada `1f0656c`). Catatan operasional: IP hotspot dapat berubah sehingga perlu dicek ulang sebelum sesi I2.
16. **Kendala:** —
17. **Tindak lanjut:** Lanjut melengkapi model Python Putra (CH05) dan eksekusi papan `ESP32-S3 N16R8` untuk memulai sesi **I2**.
18. **PIC penanggung jawab:** Febri (5A) & Boy (5C)
19. **Persetujuan/verifikasi kedua kelas:**
    - Verifikator 5A: Febri (`2026-12-20`)
    - Verifikator 5C: Boy *(konfirmasi pesan masuk `2026-12-20`)*

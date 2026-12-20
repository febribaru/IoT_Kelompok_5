# MQTT (Chapter 09 — Boy 5C)

Pusat kontrak komunikasi MQTT, skema validasi deklaratif, contoh payload ilustratif, dan konfigurasi broker Eclipse Mosquitto untuk Kelompok 5.

## Isi folder
| Path | Keterangan |
|---|---|
| [`kontrak_mqtt_v1.0.md`](./kontrak_mqtt_v1.0.md) | Draf kontrak topik, payload, QoS, LWT, aturan M1–M7, validasi V1–V8, dan catatan selisih lintas-PIC pra-M2 |
| [`schemas/muatan_v1.0.json`](./schemas/muatan_v1.0.json) | Skema validasi deklaratif yang dipakai oleh `cloud/ingestion/ingestion_service.py` |
| [`schemas/contoh_payload_*.json`](./schemas/) | Contoh payload ilustratif/sintetis untuk D2 `replay`, `state/online`, `telemetry/health`, dan `event/alarm` |
| [`broker/mosquitto.conf`](./broker/mosquitto.conf) | Konfigurasi Mosquitto aman (`allow_anonymous false`, ACL, persistence, catatan TLS) |
| [`broker/acl.conf`](./broker/acl.conf) | ACL minimum privilege (`esp32s3-kel5-01` dilarang publish ke `ota/offer` & `ota/chunk`) |
| [`broker/pelanggan_pencatat.py`](./broker/pelanggan_pencatat.py) | Subscriber wildcard `iot5/#` untuk pengujian awal M1–M2 |

## Menjalankan broker uji lokal (opsional, di luar repo)
1. Siapkan file password lokal (otomatis di-ignore oleh `.gitignore`):
   ```bash
   mosquitto_passwd -c mqtt/broker/passwd svc_ingestion_5c
   mosquitto_passwd mqtt/broker/passwd svc_ota_5c
   mosquitto_passwd mqtt/broker/passwd esp32s3-kel5-01
   ```
2. Jalankan broker:
   ```bash
   mosquitto -c mqtt/broker/mosquitto.conf -v
   ```
3. Jalankan pencatat pesan (dengan variabel lingkungan dari `.env` lokal):
   ```bash
   python mqtt/broker/pelanggan_pencatat.py --broker 127.0.0.1 --port 1883
   ```

> Perubahan kontrak setelah pembekuan M2 wajib melalui usulan tertulis dan disetujui PIC 5A & 5C. Jangan pernah meng-commit file `passwd`, `.env`, atau sertifikat `.pem`/`.key`.

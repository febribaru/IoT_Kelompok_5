# Skema dan Contoh Payload MQTT

- [`muatan_v1.0.json`](./muatan_v1.0.json) — Skema validasi deklaratif yang dibaca langsung oleh `cloud/ingestion/ingestion_service.py` (V1–V8).
- [`contoh_payload_inference_d2.json`](./contoh_payload_inference_d2.json) — Contoh `(ilustratif/sintetis)` untuk `telemetry/inference` D2 mode `replay`.
- [`contoh_payload_state_online.json`](./contoh_payload_state_online.json) — Contoh `(ilustratif/sintetis)` 3 keadaan `state/online` (`boot`, `shutdown`, `will`).
- [`contoh_payload_health.json`](./contoh_payload_health.json) — Contoh `(ilustratif/sintetis)` `telemetry/health`.
- [`contoh_payload_alarm.json`](./contoh_payload_alarm.json) — Contoh `(ilustratif/sintetis)` `event/alarm`.

Seluruh contoh payload ditandai `"synthetic": true` agar tidak pernah tercampur ke statistik laporan akhir.

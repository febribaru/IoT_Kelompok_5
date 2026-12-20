# Pengujian Unit & Utilitas Host — Komponen Boy (5C)

| Berkas | Tujuan | Butuh Broker/ESP32? |
|---|---|---|
| [`test_boy_5c.py`](./test_boy_5c.py) | Uji unit `T-ING-01..05`, `T-MQTT-04`/`T-DB-01`, `T-DB-02`, `T-DSH-01..03`, `T-OTS-01..03`, `T-SEC-01..02`, `T-SEC-04` (file Boy) | Tidak |
| [`scan_secrets.py`](./scan_secrets.py) | Pemindai kredensial penuh pada berkas kerja **dan** riwayat commit Git (`T-SEC-04`, Tabel F.2) | Tidak |
| [`benchmark_query_db.py`](./benchmark_query_db.py) | Uji kinerja kueri agregasi berjendela waktu pada DB sementara (`T-DB-03`) | Tidak |
| [`test_acl_broker.py`](./test_acl_broker.py) | Uji penolakan ACL broker Mosquitto nyata (`C11`, Bab 17.2) | **Ya** (Mosquitto + `paho-mqtt`) |
| [`e2e_sintetis_broker.py`](./e2e_sintetis_broker.py) | Uji end-to-end sintetis penuh lewat Mosquitto lokal: LWT nyata, payload `I1`, dedup QoS 1 reconnect, `V1–V6` + tolak `live`, alarm sanitize, OTA offer/chunk/SHA-256/ack/status, & dashboard `D1–D6` | **Ya** (Mosquitto lokal + `paho-mqtt`, tanpa ESP32) |

## Menjalankan
```bash
python -m unittest tests/cloud/test_boy_5c.py -v
python tests/cloud/scan_secrets.py
python tests/cloud/benchmark_query_db.py --rows 10000
python tests/cloud/e2e_sintetis_broker.py
# Setelah Mosquitto aktif & paho-mqtt terpasang:
python tests/cloud/test_acl_broker.py --broker 127.0.0.1 --port 1883
```

> Pengujian host menggunakan database sementara dan tidak menulis data sintetis ke `hasil/`. Pengujian host **tidak** menggantikan uji integrasi broker MQTT nyata, ESP32-S3 fisik, maupun sesi `I1–I6`.

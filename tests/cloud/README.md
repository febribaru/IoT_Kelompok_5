# Pengujian Unit Host — Komponen Boy (5C)

- [`test_boy_5c.py`](./test_boy_5c.py) — Uji unit otomatis untuk `cloud/ingestion/`, `cloud/database/`, `cloud/dashboard/`, `ota/server/`, serta pemindai dasar kredensial (`T-SEC-04`).

## Menjalankan
```bash
python -m unittest tests/cloud/test_boy_5c.py -v
```

> Seluruh pengujian menggunakan database sementara dan tidak menulis data sintetis ke folder `hasil/`. Pengujian ini **tidak** menggantikan uji integrasi broker MQTT nyata, perangkat fisik ESP32-S3, maupun sesi `I1–I6`.

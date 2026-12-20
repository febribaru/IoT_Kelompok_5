# Chapter 17 — Keamanan Sistem

**PIC:** Boy (5C)  
**Status:** Proses (checklist risiko, ACL broker, proteksi input/allowlist, larangan `-failtest`, `.env.example`, dan pemindai secret host siap — TLS broker lab & audit akhir M8 masih terbuka)  
**Dokumentasi chapter:** `docs/chapters/CH17_Keamanan/`

## Tujuan
Menerapkan praktik keamanan dasar pada perangkat, komunikasi MQTT, cloud ingestion/dashboard, jalur OTA, kredensial, dan pengelolaan integritas data.

## Checklist pekerjaan
- [x] Pastikan tidak ada token, password, private key, atau `.env` yang di-commit (`.gitignore` & `.env.example`).
- [x] Konfigurasikan autentikasi dan ACL hak akses minimum pada broker MQTT (`mqtt/broker/acl.conf`).
- [x] Terapkan validasi deklaratif pesan masuk, batas ukuran `V6`, dan sanitasi teks *allowlist*.
- [x] Terapkan verifikasi SHA-256 biner/chunk, anti-downgrade, dan blokir `-failtest` di registri normal.
- [x] Dokumentasikan risiko, mitigasi, dan batas klaim keamanan ([`threat_risk_checklist.md`](./threat_risk_checklist.md)).
- [ ] Verifikasi TLS broker lab (bila didukung) dan uji `T-SEC-03` (`-no-shell-escape`) bersama Mel (CH12).
- [ ] Audit akhir riwayat commit & tangkapan layar menjelang penyerahan M8.

## Keluaran yang diharapkan
- [x] Dokumen threat/risk checklist (`threat_risk_checklist.md`)
- [x] Konfigurasi keamanan (`mqtt/broker/mosquitto.conf`, `acl.conf`, `.env.example`, `.gitignore`)
- [x] Hasil uji keamanan dasar host (`tests/cloud/test_boy_5c.py`)
- [ ] Audit akhir & verifikasi TLS lab (`BELUM_DIUJI`)

## Lokasi file
- [threat_risk_checklist.md](./threat_risk_checklist.md)
- [panduan_pertahanan_boy_5c.md](./panduan_pertahanan_boy_5c.md)
- [mqtt/broker/mosquitto.conf](../../../mqtt/broker/mosquitto.conf)
- [mqtt/broker/acl.conf](../../../mqtt/broker/acl.conf)
- [.env.example](../../../.env.example)
- [tests/cloud/test_boy_5c.py](../../../tests/cloud/test_boy_5c.py)
- [tests/cloud/scan_secrets.py](../../../tests/cloud/scan_secrets.py)
- [tests/cloud/test_acl_broker.py](../../../tests/cloud/test_acl_broker.py)
- [progres.md](./progres.md)

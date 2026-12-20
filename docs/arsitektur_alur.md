# Alur Sistem Tingkat Tinggi

```text
Dataset D2
   |
   v
Python: parsing -> preprocessing -> training/evaluasi
   |
   v
Ekspor bobot + parameter preprocessing
   |
   v
ESP32-S3: replay input -> preprocessing -> inferensi
   |
   v
MQTT broker
   |
   v
Cloud ingestion -> database -> dashboard
   |
   +---- OTA server/manifest -> ESP32-S3
   |
   v
Statistik -> laporan PDF
```

## Batas antarmodul
- Putra: dataset, pipeline Python, evaluasi, dan pencegahan data leakage.
- Febri: firmware/inferensi ESP32-S3, replay, OTA perangkat, serta integrasi.
- Boy: kontrak MQTT, broker, cloud, OTA server, milestone, dan keamanan.
- Mel: standar dokumen, administrasi, statistik, generator PDF, keluaran, dan rubrik.

Detail payload, nama field, format file, dan versi model harus ditetapkan bersama sebelum integrasi.

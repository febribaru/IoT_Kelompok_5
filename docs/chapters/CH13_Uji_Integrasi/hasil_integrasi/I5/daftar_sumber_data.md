# Daftar Sumber Data Laporan PDF — I5

Pastikan setiap angka pada laporan PDF (CH12 — Mel) dapat ditelusuri langsung ke berkas sumber nyata di bawah ini.

| Sumber Data | Path File Sumber | Checksum SHA-256 | Masuk Statistik PDF? | Keterangan |
|---|---|---|---|---|
| **Telemetri I2** | `docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/I2/rekap_telemetri.csv` *(+ ekspor DB)* | `[diisi saat serah terima]` | **Ya** (setelah data nyata terisi) | `mode = replay` |
| **OTA Berhasil I3** | `docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/I3/ota_status.csv` | `[diisi saat serah terima]` | **Ya** (setelah data nyata terisi) | Transisi `IDLE → CONFIRMED` |
| **OTA Gagal/Rollback I4** | `docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/I4/rollback_log.csv` | `[diisi saat serah terima]` | **Ya** (setelah data nyata terisi) | Transisi `ROLLED_BACK` |
| **Payload Contoh I1** | `docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/I1/contoh_payload_sintetis_I1.json` | — | **TIDAK (DIKECUALIKAN)** | Data sintetis pemeriksaan kontrak |

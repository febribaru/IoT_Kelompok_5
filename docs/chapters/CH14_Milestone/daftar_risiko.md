# Daftar Risiko dan Rencana Mitigasi — Kelompok 5

**PIC:** Boy (5C)

| ID | Risiko | Dampak | Status | Mitigasi |
|---|---|---|---|---|
| **R1** | Perbedaan skema JSON antara `firmware/src/telemetri.rs` dan Lampiran A (`CH09`) | Penolakan 100% pesan pada `I1`/`I2` (masuk `surat_mati`) | **Tertutup (`078e478` / `2026-12-20`)** | Febri telah menyelaraskan `telemetri.rs` ke `BEKU_V1.0`; `contoh_payload_sintetis_I1.json` lulus uji `IngestionEngine` (`diterima`, `ts_sync=0`, `synthetic=1`, `latensi_ujung_ms=NULL`). |
| **R2** | Perbedaan tipe `schema_version` & `ts` antara draf `contoh_manifes_lampiran_b.json` dan `ota_server.py` | Manifes OTA ditolak klien ESP32-S3 | **Tertutup (`078e478` / `2026-12-20`)** | `contoh_manifes_lampiran_b.json` telah memakai `"schema_version": "1.0"` & `"ts"` ISO 8601 UTC; lulus cek silang terhadap `ota_server.py`. |
| **R3** | Proyek tidak memakai mode `live` dan tidak memakai ADC fisik untuk `SELF_TEST` OTA | Klaim pengujian fisik/ADC tidak boleh muncul; substitusi `SELF_TEST` harus selaras dengan arahan dosen | **Terbuka (tanpa mode `live`)** | Tegaskan di laporan bahwa proyek D2-only tanpa mode `live`/ADC fisik; gunakan substitusi kesehatan board + vektor acuan + konektivitas MQTT. |
| **R4** | Data sintetis/tiruan tercampur ke statistik laporan akhir | Pelanggaran integritas data (pengurangan nilai langsung) | Terkendali secara desain | Semua contoh bertanda `"synthetic": true`; kolom tersimpan di DB & indeks; kueri SQL wajib `WHERE synthetic = 0`. |
| **R5** | Kredensial/token/file `.env` atau `.db` ter-commit ke Git | Kebocoran keamanan & pengurangan nilai langsung | Terkendali secara desain | `.gitignore` diperbarui, `.env.example` kosong, pemindai secret di `tests/cloud/test_boy_5c.py`. |
| **R6** | Papan ESP32-S3 gagal boot saat uji `T-OTA-05` (`-failtest`) | Papan tidak bisa merespons OTA jarak jauh | Terkendali (prosedur) | Larangan unggah `-failtest` di `ota_server.py`; pastikan kabel USB flash siap sebelum uji. |
| **R7** | Keterlambatan pembekuan kontrak M2 | Menghambat integrasi paralel `CH08`, `CH10`, `CH11`, `CH12` | **Tertutup (`2026-12-20`)** | Kontrak MQTT v1.0 & OTA v1.0 resmi dibekukan (`BEKU_V1.0`). Fokus berikutnya: penyelarasan kode (`R1`, `R2`) dan uji broker aktif. |

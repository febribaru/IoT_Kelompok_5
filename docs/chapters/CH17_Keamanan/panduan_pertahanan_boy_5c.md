# Panduan Pertahanan Teknis — Boy (5C)

**Acuan:** Lampiran E.2 (`C1–C11`) dan E.3 (`B1–B7`) panduan penugasan.  
Setiap jawaban saat sidang **wajib menunjuk berkas dan angka nyata** dari repositori/pengujian.

## Pertanyaan Khusus 5C — Bagian Boy (`C1–C11`)

| Kode | Inti Pertanyaan | Lokasi Berkas / Bukti yang Ditunjukkan |
|---|---|---|
| **C1** | Tunjukkan 1 baris di tabel `surat_mati` & jelaskan kesalahannya | `cloud/database/skema.sql` (tabel `surat_mati`) + `hasil/surat_mati.csv` *(setelah uji broker nyata)*; logika penolakan `V1–V6` di `cloud/ingestion/ingestion_service.py` |
| **C2** | Buktikan deduplikasi bekerja (pesan unik vs baris tersimpan) | Uji host: `tests/cloud/test_boy_5c.py` (`test_ingestion_validation_and_dedup`). Uji nyata: `hasil/bukti_dedup.log` *(menyusul saat `I2`/`T-MQTT-04`)* |
| **C3** | Di mana batasan keunikan berada: kode atau DB? Apa bedanya saat 2 proses paralel? | **Di level basis data:** `UNIQUE(device_id, msg_id)` pada `cloud/database/skema.sql`. Jika hanya di kode (*check-then-insert*), 2 worker paralel bisa lolos *race condition* dan menyimpan duplikat; di DB, SQLite menolak duplikat dengan `IntegrityError` |
| **C4** | Jika `ts_sync = false`, waktu mana yang dipakai & dampaknya ke latensi? | `cloud/ingestion/ingestion_service.py`: memakai `ts_terima` (server UTC) sebagai `ts_efektif`, dan `latensi_ujung_ms` diisi **`NULL`** sehingga baris itu tidak merusak statistik kelatenan |
| **C5** | Tunjukkan indeks tabel telemetri & kueri mana yang memakainya | `cloud/database/skema.sql` (`idx_inf_device_ts`, `idx_inf_filter`, `idx_audit_ts_status`, `idx_ota_camp_dev`), justifikasi di `cloud/database/README.md`, uji kinerja di `tests/cloud/benchmark_query_db.py` |
| **C6** | Bagaimana memastikan data sintetis tidak masuk statistik laporan akhir? | Kolom `synthetic` disimpan di setiap tabel (`skema.sql`) & disaring eksplisit `WHERE synthetic = 0` di `cloud/database/contoh_kueri_agregasi.sql` (koordinasi dengan query SQL Mel CH12) |
| **C7** | Cara dasbor membedakan *shutdown* terkendali vs hilang daya & mengapa penting untuk OTA? | `cloud/dashboard/server.py` (`classify_device_state`) membaca `state/online`: `offline`+`shutdown` = luring terberitahu, `offline`+`will` (LWT) = luring hilang kontak. Penting agar gagal *boot* setelah OTA tidak terlihat sama dengan mati terencana |
| **C8** | Dari mana sumber versi firmware di dasbor? | **Dari telemetri perangkat terbaru** (`telemetri_inference` → `telemetri_health` → `kejadian_state_online`) di `cloud/dashboard/server.py`, **bukan** dari tabel unggahan `registri_firmware` |
| **C9** | Bagaimana deteksi perangkat mandek 15 menit di `DOWNLOADING`? | `STALLED_THRESHOLD_S = 900` di `cloud/dashboard/server.py` & `ota/server/ota_server.py` (`detect_stalled_campaigns`): status aktif dengan `elapsed >= 900s` ditandai `mandek = True` / badge `MANDEK` |
| **C10** | Apa yang tercatat pada kampanye OTA gagal di registri? | Tabel `kampanye_ota_header` (`status_akhir`), `kampanye_ota` (`state`, `state_sebelumnya`, `alasan`), dan ekspor `hasil/registri_firmware.csv` *(bukti nyata menyusul `I4`)* |
| **C11** | Apa yang mencegah perangkat menerbitkan ke `ota/offer` dan `ota/chunk`? | `mqtt/broker/acl.conf` (`topic deny write iot5/+/+/ota/offer` & `ota/chunk` untuk `esp32s3-kel5-01`; hanya `svc_ota_5c` yang boleh `write`). Skrip uji nyata: `tests/cloud/test_acl_broker.py` |

## Pertanyaan Bersama (`B1–B7`) — Bahan Siap Jawab Boy
- **B1 (beda tafsir kontrak yang ditemukan):** ditemukan 2 selisih nyata sebelum `I1` — format JSON `firmware/src/telemetri.rs` belum memuat 9 medan wajib Lampiran A, dan `ota/manifests/contoh_manifes_lampiran_b.json` memakai `schema_version: 1` & `ts: 0` (integer) sementara Lampiran B memakai string `"1.0"` & ISO 8601 UTC (tercatat di `mqtt/kontrak_mqtt_v1.0.md` Bagian 7 & `ota/kontrak_ota_v1.0.md` Bagian 5).
- **B2 (selisih jumlah pesan `I2`):** diisi setelah `I2` dijalankan dengan angka aktual dari Berita Acara `I2`.
- **B3 (prosedur ubah kontrak):** usulan perubahan tertulis, persetujuan perwakilan 5A & 5C, catat di Riwayat Versi, pertahankan penerimaan versi lama selama masa transisi (Bab 1.5).
- **B4 & B5 (bagian yang belum selesai / perlu diwaspadai):** sebut jujur bahwa broker Mosquitto aktif, TLS lab, serta bukti nyata `I1–I6` masih terbuka sampai perangkat/server dijalankan.
- **B6 (risiko operasional 1 bulan tanpa pengawasan):** mis. ruang disk SQLite/log membengkak, broker/jaringan putus tanpa retry/LWT benar, atau perangkat mandek OTA tanpa monitoring timeout.
- **B7 (item `[PERLU VERIFIKASI]`):** dukungan TLS broker laboratorium (port 8883) dan konfirmasi dosen atas substitusi `SELF_TEST` OTA tanpa mode `live`/ADC fisik.

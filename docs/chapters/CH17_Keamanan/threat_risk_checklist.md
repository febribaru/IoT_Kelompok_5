# Threat / Risk Checklist & Keamanan Sistem (Chapter 17 — Boy 5C)

**Acuan:** Bab 17, Bab 9.5, Bab 11.5, Lampiran C (`T-SEC-01..04`), dan Tabel F.2 panduan penugasan.  
**Batas klaim keamanan (Bab 17.2):** Praktik di bawah adalah pengendalian dasar untuk lingkungan praktikum/tugas kuliah dan **tidak** diklaim siap untuk sistem produksi.

---

## 1. Penanganan Kredensial (Bab 17.1)
- [x] File `.env`, `.env.*`, `*.pem`, `*.key`, `secrets/`, `credentials/`, `*.db`, `mqtt/broker/passwd`, `mqtt/broker/data/` sudah masuk [`.gitignore`](../../../.gitignore).
- [x] Template tanpa rahasia disediakan di [`.env.example`](../../../.env.example).
- [x] Semua skrip 5C membaca kredensial dari environment variable (`MQTT_INGESTION_USER`, `MQTT_INGESTION_PASS`, `MQTT_OTA_USER`, `MQTT_OTA_PASS`), tidak ada secret hardcode.
- [x] Pemindai pola rahasia dasar tersedia di [`tests/cloud/test_boy_5c.py`](../../../tests/cloud/test_boy_5c.py) (`T-SEC-04`).
- [ ] Pemindaian riwayat commit final & konfirmasi bebas rahasia menjelang pengemasan arsip M8 (bersama Mel).
- *Catatan insiden:* Jika suatu saat ada rahasia ter-commit, **rotasi/ganti rahasia tersebut** dan catat kejadiannya di README (bukan sekadar menghapus di commit baru).

## 2. Pengamanan Jalur MQTT & OTA (Bab 9.5 & 17.2)
- [x] `allow_anonymous false` pada [`mqtt/broker/mosquitto.conf`](../../../mqtt/broker/mosquitto.conf).
- [x] ACL minimum privilege pada [`mqtt/broker/acl.conf`](../../../mqtt/broker/acl.conf):
  - `svc_ingestion_5c`: hanya `read` telemetri/event/status/state.
  - `svc_ota_5c`: `write` khusus `ota/offer` & `ota/chunk`.
  - `esp32s3-kel5-01`: **`topic deny write iot5/+/+/ota/offer`** dan **`ota/chunk`**.
- [x] `ota_server.py` menolak mendaftarkan firmware bertanda `-failtest` ke registri kampanye biasa.
- [x] Verifikasi SHA-256 biner & chunk (`fw_sha256`, `chunk_sha256`), pengecekan versi monoton (`fw_version_code`).
- [ ] Aktifkan TLS (`listener 8883`) bila broker laboratorium mendukungnya `[PERLU VERIFIKASI — menunggu spesifikasi broker lab]`.
- [ ] Penandatanganan firmware asimetris (*opsional/nilai tambah*, belum diimplementasikan).

## 3. Perlindungan Platform terhadap Masukan Tidak Terpercaya (Bab 11.5 & 17.4)
- [x] Semua muatan divalidasi secara deklaratif terhadap [`mqtt/schemas/muatan_v1.0.json`](../../../mqtt/schemas/muatan_v1.0.json).
- [x] Batas ukuran muatan (`max_payload_bytes = 4096`) dicek **sebelum** JSON parsing (`V6`).
- [x] Nilai numerik dicek tipenya secara ketat; kegagalan ditolak ke `surat_mati`.
- [x] Nilai teks (`label`, `pesan`, `jenis`, `fw_version`, `reset_reason`, dll.) dibersihkan dengan **allowlist regex** (`[^A-Za-z0-9 _.,:;()/-]`) sebelum disimpan ke DB (`T-SEC-01`, `T-SEC-02`).
- [x] Di dashboard (`cloud/dashboard/app.js`), seluruh data di-escape HTML (`esc()`) sebelum dirender ke DOM.
- [ ] Verifikasi `pdflatex -no-shell-escape` dengan `timeout` dan direktori kerja terpisah (`T-SEC-03`) — **hasil audit branch `origin/feat/ch02-ch03-dokumentasi-mel` (`aed947e`):**
  - `laporan/jalankan.sh` sudah memakai `-no-shell-escape` (`OK`), **belum** memakai `timeout 120` maupun `-output-directory "$KERJA"` (wajib ditambah sebelum merge).
  - `laporan/tools/bangkit_nilai.py` belum meng-escape karakter khusus LaTeX (`&`, `%`, `$`, `#`, `_`, `{`, `}`, `\`) dari `stat.json` (`T-SEC-01`).
  - `laporan/query/01_kesehatan_penerimaan.sql` masih memakai sintaks PostgreSQL (`telemetry_ingest_log`, `DATE_TRUNC`, `synthetic = false`); perlu disesuaikan ke SQLite `audit_penerimaan` (`KONTRAK_DATA_CH12.md`).

## 4. Integritas Berkas SHA-256 (Tabel 17.1)
| Berkas | PIC | Status |
|---|---|---|
| Arsip dataset D2 | Putra (5A) | Selesai (`data/checksums.sha256`) |
| `manifes_uji.json` | Putra (5A) | Selesai (`data/manifes_uji.sha256`) |
| Berkas bobot hasil ekspor | Putra (5A) | Tersedia (`hasil/model/artefak_model_putra.json`, `logistic_regression_final.joblib`) |
| Biner firmware setiap versi | Febri (5A) & Boy (5C) | **Rilis terdaftar:** `v0.1.0` & `v0.1.1` cocok 100% di `hasil/registri_firmware.csv`. **Temuan:** `checksums_failtest.sha256` terpotong 3 hex (`61` vs `64` char aktual) — perlu diperbaiki Febri sebelum `I4`. |
| `stat.json` & PDF laporan otomatis | Mel (5C) | Draf di branch `origin/feat/ch02-ch03-dokumentasi-mel` |

## 5. Daftar Periksa Keamanan Sebelum Penyerahan (Tabel F.2)
- [x] `.env.example` tersedia dengan nilai kosong.
- [x] `.gitignore` melindungi file rahasia, database lokal, dan password broker.
- [x] Tidak ada file `.pem`, `.key`, atau kredensial pada file baru yang ditambahkan.
- [ ] Tangkapan layar dasbor akhir diperiksa agar bebas alamat internal/token (setelah M5–M7).
- [ ] Pemindaian menyeluruh arsip & riwayat commit sebelum M8.

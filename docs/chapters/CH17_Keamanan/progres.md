# Progres Chapter 17 — Keamanan Sistem

**PIC:** Boy (5C)

| Tanggal | Aktivitas | Hasil/bukti (tautan) | Status | Catatan/tindak lanjut |
|---|---|---|---|---|
| 2026-12-20 | Menyusun threat/risk checklist, peta integritas SHA-256, dan daftar periksa Tabel F.2 | [`threat_risk_checklist.md`](./threat_risk_checklist.md) | Selesai (draf hidup) | Diperbarui sampai audit M8 |
| 2026-12-20 | Menyiapkan `.env.example`, memperketat `.gitignore`, dan menulis ACL minimum privilege | [`mqtt/broker/acl.conf`](../../../mqtt/broker/acl.conf) | Selesai (konfig) | Uji penolakan publish perangkat pada broker nyata menyusul |
| 2026-12-20 | Menambahkan uji unit sanitasi LaTeX/shell (`T-SEC-01`, `T-SEC-02`) dan pemindai secret dasar (`T-SEC-04`) | [`tests/cloud/test_boy_5c.py`](../../../tests/cloud/test_boy_5c.py) | Selesai (host) | Tidak menggantikan uji `T-SEC-03` pada rantai LaTeX CH12 |
| 2026-12-20 | Menambahkan pemindai kredensial penuh file + riwayat commit (`scan_secrets.py`), skrip uji ACL nyata (`test_acl_broker.py`), & panduan sidang `C1–C11`/`B1–B7` | [`tests/cloud/scan_secrets.py`](../../../tests/cloud/scan_secrets.py) | Selesai (utilitas) | `paho-mqtt 2.2.0` terpasang; Mosquitto 2.1.2 ditemukan |
| 2026-12-20 | Uji ACL nyata (`C11`) pada broker Mosquitto 2.1.2 lokal (port `18883`, kredensial sementara, tanpa password tersimpan di repo) | [`mqtt/broker/acl.conf`](../../../mqtt/broker/acl.conf), [`tests/cloud/test_acl_broker.py`](../../../tests/cloud/test_acl_broker.py) | **LULUS (lokal)** | Publish `esp32s3-kel5-01` ke `ota/offer` & `ota/chunk` ditolak; publish sah `telemetry/inference` & `svc_ota_5c` ke `ota/offer` diterima |
| 2026-12-20 | Verifikasi SHA-256 biner OTA (`v0.1.0`, `v0.1.1`, `failtest`), perketat blokir nama file `-failtest`, audit `T-SEC-03`/`T-SEC-01` & SQL branch Mel (`origin/feat/ch02-ch03-dokumentasi-mel`) | [`hasil/registri_firmware.csv`](../../../hasil/registri_firmware.csv), [`threat_risk_checklist.md`](./threat_risk_checklist.md) | Selesai (audit) | Temuan: `checksums_failtest.sha256` terpotong 61 char; `jalankan.sh` belum pakai `timeout` & temp dir; `bangkit_nilai.py` belum escape LaTeX; SQL Mel masih PostgreSQL |
| 2026-12-20 | Verifikasi ulang perbaikan **R8** (`edd8f84`: checksum `failtest` 64 char `match=True`) & audit perbaikan **R9** branch Mel (`eb6b525`: SQLite, `escape_latex`, `timeout`/temp dir) | [`threat_risk_checklist.md`](./threat_risk_checklist.md), [`CH14/daftar_risiko.md`](../CH14_Milestone/daftar_risiko.md) | Selesai (audit ulang) | **R8 tertutup**; **R9** menunggu merge branch Mel ke `main` (perhatikan path komentar `iot5_platform.db`) |
| — | Verifikasi TLS broker laboratorium & audit screenshot/riwayat commit M8 | — | Belum | Menunggu ketersediaan broker lab & laporan akhir |

## Dependensi
- Chapter yang dibutuhkan: CH09 (ACL & broker), CH10 (keamanan OTA & `-failtest`), CH11 (sanitasi input), CH12 (`-no-shell-escape` PDF).
- PIC yang perlu dihubungi: Febri (5A), Mel (5C).

## Kendala dan keputusan
- Konfigurasi TLS belum diaktifkan secara default karena alamat dan sertifikat broker laboratorium belum ditetapkan `[PERLU VERIFIKASI]`.
- Sesuai Bab 17.2, keamanan sistem ini tidak diklaim siap produksi.

## Riwayat perubahan
- 2026-12-20 — Membuat dokumen threat/risk checklist, `.env.example`, pembaruan `.gitignore`, dan pengujian keamanan host dasar.

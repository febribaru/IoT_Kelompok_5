# Pemeriksaan Visual Add-on LED RGB — I4 (OTA Gagal & Rollback)

> **Catatan:** Bukti visual perangkat keras dicatat terpisah dari unit test software. Jangan mengisi status lulus sebelum diamati pada papan fisik `ESP32-S3 N16R8`.

- **Status pin LED RGB carrier board:** `PERLU_VERIFIKASI_CARRIER_BOARD`
- **Model/revisi carrier board:** `[diisi]`

| Tahap Pengamatan | Warna Diharapkan | Warna Fisik Diamati | Waktu / Bukti Foto-Video | Status |
|---|---|---|---|---|
| Sebelum kampanye gagal (versi lama) | Warna versi lama stabil | `[belum diamati]` | `[tautan bukti]` | `NOT_STARTED` |
| Saat firmware *fail-test* gagal pra-boot | Tidak mengunci warna baru; kedip error singkat lalu warna lama | `[belum diamati]` | `[tautan bukti]` | `NOT_STARTED` |
| Saat `SELF_TEST` gagal | Kedip kuning (warna baru **tidak** stabil) | `[belum diamati]` | `[tautan bukti]` | `NOT_STARTED` |
| Setelah `ROLLED_BACK` | Kedip merah 3x lalu kembali stabil warna versi lama | `[belum diamati]` | `[tautan bukti]` | `NOT_STARTED` |

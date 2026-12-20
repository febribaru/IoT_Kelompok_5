# OTA

Lokasi kontrak manifes, server/registri OTA sisi 5C (Boy), dan artefak/konfigurasi pendukung klien OTA sisi 5A (Febri).

| Path | Keterangan |
|---|---|
| [`kontrak_ota_v1.0.md`](./kontrak_ota_v1.0.md) | Draf kontrak manifes & protokol OTA v1.0 (Lampiran B) + catatan selisih lintas-PIC & konfirmasi dosen `SELF_TEST` |
| [`server/`](./server/) | Server & registri OTA sisi 5C (`ota_server.py`, `paket_ota_tiruan.py`) |
| [`manifests/`](./manifests/) | Contoh manifes Lampiran B (draf Febri CH10 — perlu diselaraskan tipe field saat M2) |
| [`konfigurasi_versi_led.json`](./konfigurasi_versi_led.json) | Pemetaan versi firmware ke warna LED RGB onboard (Febri CH10) |

Implementasi klien OTA sisi perangkat berada di `firmware/`.

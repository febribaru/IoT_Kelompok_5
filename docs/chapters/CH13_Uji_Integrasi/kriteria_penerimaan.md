# Kriteria Penerimaan (`PASS` / `FAIL`) — Chapter 13

**Lead Integrasi:** Febri (Kelas 5A)

---

## 1. Kriteria Lulus Resmi I1–I6

| Test ID | Kriteria Lulus (`PASS`) | Kondisi Otomatis `FAIL` |
|---|---|---|
| **I1** | Satu payload contoh sintetis diterbitkan oleh 5A dan berhasil diurai oleh 5C; seluruh perbedaan topic, field, tipe data, satuan, `schema_version`, ACK, QoS, dan deduplikasi sudah diselesaikan. | Masih ada perbedaan interpretasi kontrak yang belum disepakati atau payload gagal diurai. |
| **I2** | Telemetri kontinu dari papan fisik `ESP32-S3 N16R8` (`mode: "replay"`) berjalan **>= 30 menit**; data benar-benar masuk broker → ingestion → database → dashboard; selisih jumlah pesan dijelaskan secara teknis (QoS, duplikat, keterlambatan). | Menggunakan simulasi PC alih-alih papan fisik, melabeli replay sebagai `live_sensor`, durasi < 30 menit tanpa persetujuan, atau data tidak tersimpan di DB. |
| **I3** | Pembaruan OTA dari versi lama ke baru mencapai `CONFIRMED`, slot aktif berpindah (`ota_0 ↔ ota_1`), versi baru tampil di dashboard, telemetri berlanjut, dan **bukti visual fisik** LED RGB sesuai warna versi baru sesudah `CONFIRMED` *(add-on Febri)*. | Firmware baru tidak aktif, status `CONFIRMED` palsu tanpa `SELF_TEST`, atau mengklaim LED lulus hanya dari unit test software. |
| **I4** | Firmware *fail-test* terisolasi gagal sesuai skenario, perangkat kembali ke firmware lama dengan status `ROLLED_BACK`, dashboard mencatat kegagalan (bukan sukses), telemetri pulih, dan LED kembali menampilkan warna versi lama. | Perangkat *brick* tanpa pemulihan, dashboard salah menampilkan sukses, atau warna versi baru terkunci stabil setelah gagal. |
| **I5** | Laporan PDF yang dibuat Mel memakai **100% data nyata** hasil I2–I4 yang cocok dengan database; data sintetis (`I1`) dikecualikan; seluruh angka dapat ditelusuri ke file sumber. | Ada angka fiktif, data sintetis ikut masuk statistik, atau angka PDF tidak cocok dengan CSV/DB sumber. |
| **I6** | Ketiga skenario gangguan (jaringan putus, broker restart, *power cut* ESP32-S3) tercatat lengkap beserta durasi pemulihan aktual, data hilang, data terkirim ulang, dan sistem kembali beroperasi tanpa merusak firmware/DB. | Salah satu skenario dilewati, durasi diisi angka perkiraan, atau firmware/DB rusak setelah pemulihan. |

---

## 2. Aturan Tambahan Add-On LED Versi & Deviasi Live Sensor
1. **Add-On LED RGB (Febri):** Pin LED RGB onboard **dilarang ditetapkan tanpa verifikasi fisik carrier board** (`PERLU_VERIFIKASI_CARRIER_BOARD`). Bukti visual pada I3 dan I4 dicatat terpisah pada `led_version_check.md` dan `led_rollback_check.md`.
2. **Deviasi Live Sensor:** Karena tidak tersedia sensor gas fisik maupun ADS1115, seluruh hasil I2–I6 wajib mempertahankan `mode: "replay"` dan mencatat status `NEEDS_APPROVAL` hingga dosen menyetujui substitusi mode replay dan self-test.

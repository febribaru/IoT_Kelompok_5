# Add-On Chapter 10: Indikator LED RGB Bawaan Berbasis Versi Firmware & State OTA

**PIC:** Febri (Kelas 5A)  
**Konfigurasi Sumber:** [`ota/konfigurasi_versi_led.json`](../../../ota/konfigurasi_versi_led.json)  
**Kode Firmware (`#![no_std]`):** [`firmware/src/led_indicator.rs`](../../../firmware/src/led_indicator.rs) & [`firmware/src/versi_led.rs`](../../../firmware/src/versi_led.rs)  
**Validator Otomatis:** [`tools/validasi_versi_led.py`](../../../tools/validasi_versi_led.py)

---

## 1. Status Pemeriksaan Perangkat Keras LED (`PERLU VERIFIKASI`)

`ESP32-S3-WROOM-1-N16R8` adalah modul SoC + Flash 16 MB + Octal PSRAM 8 MB, sedangkan keberadaan serta jalur pin LED RGB bergantung pada **model/revisi carrier board** tempat modul tersebut disolder:
- `ESP32-S3-DevKitC-1 v1.0` & sebagian board `YD-ESP32-S3 N16R8`: WS2812/SK6812 pada **`GPIO48`** (sering memerlukan jembatan solder `RGB` tertutup).
- `ESP32-S3-DevKitC-1 v1.1`: WS2812/SK6812 dipindahkan ke **`GPIO38`**.
- Sebagian carrier board pihak ketiga hanya menyertakan LED daya/monokrom tanpa LED RGB addressable.

Sesuai aturan keamanan embedded:
- Firmware **tidak berasumsi buta** menggunakan `GPIO48` ataupun `GPIO38`.
- Secara default firmware memakai [`DriverLedBelumTerverifikasi`](../../../firmware/src/led_indicator.rs) dengan status `StatusPinLedBoard::PerluVerifikasiCarrierBoard` yang menjalankan seluruh mesin keadaan warna secara presisi tanpa membangkitkan sinyal pada pin GPIO yang belum dikonfirmasi skematik/silkscreen fisiknya.
- Setelah Febri memeriksa label silkscreen dekat LED RGB pada papan fisik (mis. `RGB IO48` atau `RGB IO38`), implementasi trait `DriverLedRgb` berbasis periferal RMT `esp-hal` dapat dihubungkan langsung ke nomor pin yang terverifikasi tersebut tanpa mengubah logika `KlienOta` maupun `PengendaliLedOta`.

---

## 2. Tabel Pemetaan Versi Firmware ke Warna LED RGB

Setiap versi memiliki kombinasi unik `(fw_version, fw_version_code, RGB)`. Warna hitam `(0, 0, 0)`, kuning self-test `(255, 180, 0)`, dan merah rollback `(255, 0, 0)` dicadangkan khusus untuk status sistem dan dilarang dipakai sebagai warna identitas versi:

| `fw_version` | `fw_version_code` | Nama Warna | Nilai `(R, G, B)` | Peruntukan Pengembangan / Pengujian |
|---|---:|---|---|---|
| `0.1.0` | `100` | **Biru** | `(0, 80, 255)` | Versi baseline awal pada Slot A (`ota_0`) |
| `0.1.1` | `101` | **Hijau** | `(0, 200, 60)` | Kandidat versi pembaruan OTA ke-1 (`T-OTA-01`) |
| `0.1.2` | `102` | **Ungu** | `(180, 0, 220)` | Kandidat versi pembaruan OTA ke-2 |
| `0.2.0` | `200` | **Sian** | `(0, 210, 210)` | Kandidat rilis integrasi minor berikutnya |

*(Catatan: Tabel di atas adalah konfigurasi rilis pengembangan/uji OTA, bukan klaim rilis produksi final. Jalankan `python tools/validasi_versi_led.py --config ota/konfigurasi_versi_led.json --export-rust firmware/src/versi_led.rs` setiap kali menambah versi baru.)*

---

## 3. Perilaku State Machine LED Non-Blocking

Seluruh pola dijalankan menggunakan perbandingan `uptime_ms` tanpa `delay()` blocking, sehingga tidak pernah menghambat komunikasi MQTT, penulisan Flash, inferensi, maupun pewaktu watchdog:

| Kondisi Operasi / State OTA | Pola Visual LED | Warna yang Ditampilkan | Jaminan Keamanan Visual |
|---|---|---|---|
| **Normal (`IDLE` / `CONFIRMED` stabil)** | Menyala stabil kontinu | Warna versi firmware aktif yang telah terkonfirmasi | Menunjukkan identitas versi yang benar-benar berjalan. |
| **OTA Berlangsung (`OFFERED`..`REBOOTING`)** | Pulse periodik (`250 ms` penuh / `250 ms` redup 25%) | Warna versi **lama** yang masih berjalan | Memberi tahu operator ada proses unduh/verifikasi aktif. |
| **`SELF_TEST` pasca-boot** | Berkedip `250 ms` ON / `250 ms` OFF | **Kuning Status `(255, 180, 0)`** | **Dilarang menampilkan warna versi baru secara stabil sebelum lulus self-test!** |
| **OTA Berhasil (`SELF_TEST -> CONFIRMED`)** | **Berkedip 3 kali** (`200 ms` ON / `200 ms` OFF), lalu **menyala stabil** | Warna **versi baru** | Transisi warna permanen hanya terjadi sesudah `OtaImageState::Valid`. |
| **OTA Gagal Pra-Boot (`FAILED -> IDLE`)** | Berkedip error singkat **2 kali** (`150 ms`), lalu **menyala stabil** | Merah `(255, 0, 0)` -> kembali ke warna **versi lama** | Menegaskan slot aktif tidak berubah dan firmware lama tetap aman. |
| **Rollback (`ROLLED_BACK -> IDLE`)** | **Berkedip Merah 3 kali** (`200 ms` ON / `200 ms` OFF), lalu **menyala stabil** | **Merah `(255, 0, 0)`** -> kembali ke warna **versi lama** | Bukti visual bahwa perangkat pulih kembali ke firmware lama. |

---

## 4. Checklist Pengujian Visual pada Perangkat Nyata

*(Wajib diisi hanya berdasarkan pengamatan fisik setelah pin LED RGB carrier board dikonfirmasi — pengujian unit software tidak boleh diklaim sebagai bukti visual hardware)*:

- [ ] **V-LED-01:** Boot awal pada firmware `v0.1.0` (`code=100`) -> LED menyala stabil **Biru**.
- [ ] **V-LED-02:** Proses OTA ke `v0.1.1` (`code=101`) berhasil -> berkedip kuning saat `SELF_TEST`, berkedip **Hijau 3x** saat `CONFIRMED`, lalu stabil **Hijau**.
- [ ] **V-LED-03:** Kampanye OTA dengan `fw_sha256` salah (`T-OTA-02`) -> kedip merah singkat, lalu tetap stabil pada warna versi lama.
- [ ] **V-LED-04:** Firmware baru gagal `SELF_TEST` (`T-OTA-04`) -> reboot rollback, berkedip **Merah 3x**, lalu kembali stabil pada warna versi lama.
- [ ] **V-LED-05:** Pengiriman versi dengan `version_code` sama/ditolak -> warna aktif tidak berubah.
- [ ] **V-LED-06:** Pembaruan berikutnya ke `v0.1.2` (`code=102`) -> sesudah `CONFIRMED` berubah ke warna unik berbeda (**Ungu**).

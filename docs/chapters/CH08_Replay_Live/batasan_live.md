# Peniadaan Mode Live & Batasan Perangkat Keras — Chapter 8

**PIC:** Febri (Kelas 5A)  
**Rujukan Utama:** [`docs/KEPUTUSAN_TEKNIS.md`](../../KEPUTUSAN_TEKNIS.md)

---

## 1. Keputusan Implementasi: Mode Live Dihapus / Tidak Diimplementasikan

Sesuai kondisi perangkat keras proyek **IoT Kelompok 5** yang sebenarnya:
1. Perangkat yang tersedia **hanya modul mikrokontroler `ESP32-S3-WROOM-1-N16R8`**.
2. **Tidak terdapat rangkaian sensor gas fisik** (mis. deret sensor MOX 16-kanal seperti pada eksperimen laboratorium UCI).
3. **Tidak terdapat ADC eksternal maupun modul ADS1115** pada setup saat ini.
4. Sumber data proyek sepenuhnya berasal dari rekaman **Dataset D2** yang diberikan oleh dosen.

Berdasarkan fakta tersebut, **kode maupun antarmuka mode *live sensor* ditiadakan secara tegas** pada firmware dan kakas Python:
- Tidak ada file `live_input.rs` atau pembacaan ADC palsu/sintetis yang disamarkan seolah-olah sensor fisik.
- Protokol serial (`firmware/src/serial_input.rs` dan `tools/protocol_replay.py`) **hanya menerima `MODE_REPLAY` (`0x01`)**. Setiap paket dengan byte mode selain `0x01` langsung ditolak dengan `KodeNack::ModeTidakDidukung` (`0x06`).
- Seluruh baris hasil pengujian pada `hasil/replay/replay_hasil.csv` wajib bertanda `mode = replay` (termasuk ketika data dialirkan secara *streaming* per sampel dari komputer).

---

## 2. Integritas Pencatatan Waktu & Data

- Firmware dan skrip `replay_d2.py` **tidak membuat atau mengarang timestamp pengukuran sensor asli** karena Dataset D2 berupa vektor fitur rekaman per batch tanpa stempel jam dinding akuisisi per sampel.
- Waktu yang diukur dan dilaporkan pada kolom `inference_time_us` murni merupakan **durasi eksekusi komputasi preprocessing + inferensi di ESP32-S3**, sedangkan durasi sesi replay dicatat terpisah sebagai waktu pemrosesan/komunikasi.

---

## 3. Catatan Administratif Persetujuan Dosen

Apabila rubrik awal mata kuliah mencantumkan butir pemeriksaan akuisisi *live sensor* / ADC, tim merujuk pada [`docs/KEPUTUSAN_TEKNIS.md`](../../KEPUTUSAN_TEKNIS.md) untuk menggunakan **streaming Replay Dataset D2 melalui USB-Serial menuju ESP32-S3** sebagai metode pengujian resmi atas persetujuan/dispensasi dosen pengampu, tanpa pernah mengklaim pengujian sensor fisik telah dilakukan.

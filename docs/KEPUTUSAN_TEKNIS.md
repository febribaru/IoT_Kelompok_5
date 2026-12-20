# Keputusan Teknis dan Batasan Implementasi

Dokumen ini mencatat batasan yang sudah disampaikan tim agar instruksi kerja tidak mengasumsikan perangkat yang tidak tersedia.

## Setup yang digunakan
- Perangkat target: **ESP32-S3**.
- Data untuk inferensi: **dataset D2 yang telah direkam/diberikan dosen**, bukan pengukuran sensor gas langsung oleh tim.
- Tidak ada sensor gas fisik pada setup saat ini.
- Tidak ada rangkaian ADC atau ADS1115 yang perlu dikonfigurasi untuk akuisisi sensor gas.
- Data replay dapat disiapkan dari flash atau dikirim dari PC melalui USB serial, sesuai implementasi yang disepakati.

## Konsekuensi untuk pengujian
1. Chapter 8 harus menjelaskan mode replay menggunakan data D2.
2. Jangan menyebut replay sebagai pembacaan sensor gas live.
3. Timestamp publikasi telemetri harus dibedakan dari waktu pengukuran asli. Jangan membuat timestamp sampel yang tidak tersedia.
4. Jika panduan dosen mensyaratkan mode live atau uji ADC, tim harus meminta persetujuan dosen atas metode substitusi. Jangan mengklaim uji sensor/ADC fisik sudah dilakukan.
5. Untuk self-test OTA, usulkan pemeriksaan kesehatan board, boot, integritas firmware, inferensi vektor acuan, dan konektivitas/publikasi MQTT sebagai alternatif hanya setelah disetujui dosen.

## Dataset dan evaluasi
Dataset D2 yang menjadi acuan tim adalah dataset Gas Sensor Array Drift. Putra perlu mendokumentasikan sumber, versi, struktur batch, parsing, jumlah sampel/fitur/kelas yang benar-benar terverifikasi dari berkas yang digunakan. Strategi evaluasi perlu memperhatikan drift antar-batch; gunakan pemisahan berbasis batch yang disepakati dan hindari random shuffle yang dapat menyebabkan evaluasi terlalu optimistis.

## Yang tidak boleh dilakukan
- Mengarang data sensor, timestamp, hasil replay, hasil OTA, atau hasil integrasi.
- Mengubah label, fitur, atau preprocessing tanpa memperbarui dokumentasi dan versi kontrak.
- Mengunggah rahasia atau dataset yang belum jelas izin distribusinya.

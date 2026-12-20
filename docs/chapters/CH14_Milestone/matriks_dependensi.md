# Matriks Dependensi Lintas-Chapter & PIC — Kelompok 5

**PIC:** Boy (5C)

| Chapter Sumber | PIC Sumber | Artefak yang Dibutuhkan | Chapter Penerima | PIC Penerima | Status |
|---|---|---|---|---|---|
| CH04–CH06 | Putra (5A) | Pemetaan kelas `label_idx` `0..5` D2, `model_sha256`, bobot, & parameter preprocessing | CH07, CH09 | Febri, Boy | `CH04` & `CH06` masuk `main` (`pemetaan_kelas.csv` **COCOK**); menunggu model `CH05` + `>= 100` vektor acuan |
| CH09 (M2) | Boy (5C) | `kontrak_mqtt_v1.0.md` v1.0 beku, broker uji, pelanggan pencatat | CH08, CH11, CH13 | Febri, Boy | **`BEKU_V1.0` & `I1 PASS` (`a9b2e4a`)** |
| CH07–CH08 | Febri (5A) | Format payload `telemetri.rs` selaras Lampiran A, penerbit tiruan `synthetic: true` | CH09, CH11 | Boy | **Selaras (`078e478`)** — lulus parse `IngestionEngine` |
| CH10 (M2) | Febri & Boy | `kontrak_ota_v1.0.md` v1.0 beku + catatan `SELF_TEST` tanpa ADC/mode `live` | CH11, CH13 | Boy, Febri | Kontrak **`BEKU_V1.0`**; konfirmasi `SELF_TEST` tetap terbuka |
| CH11 | Boy (5C) | Skema DB (`schema_version`, `mode`, `synthetic`, `ts_sync`, `di_luar_rentang`) & data uji `I2–I4` | CH12 | Mel | Skema siap, data nyata belum |
| CH17 | Boy (5C) | ACL broker, checklist keamanan, scan bebas kredensial (Tabel F.2) | CH15, CH16 | Mel | Dokumen & scanner host siap |
| CH02–CH03 | Mel (5C) | Standar LaTeX/gnuplot, daftar perangkat resmi, & tenggat dosen | Semua PIC | Semua | Terbuka |
| CH12 | Mel (5C) | Rantai query → statistik → gnuplot → `nilai.tex` → PDF | CH13 (`I5`), CH15 | Febri, Mel | Terbuka |

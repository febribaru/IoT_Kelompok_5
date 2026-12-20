# Matriks Dependensi Lintas-Chapter & PIC — Kelompok 5

**PIC:** Boy (5C)

| Chapter Sumber | PIC Sumber | Artefak yang Dibutuhkan | Chapter Penerima | PIC Penerima | Status |
|---|---|---|---|---|---|
| CH01, CH04–CH06 | Putra (5A) | Arsitektur CH01, pemetaan kelas `0..5` D2, `model_sha256`, bobot, & anti-leakage | CH07, CH09 | Febri, Boy | **`READY` (`2b2793d`)** — `CH01` PDF/LaTeX, `analisis_leakage.md`, `test_anti_leakage.py`, `lingkungan.txt`, & audit CSV lengkap |
| CH09 (M2) | Boy (5C) | `kontrak_mqtt_v1.0.md` v1.0 beku, broker uji, pelanggan pencatat | CH08, CH11, CH13 | Febri, Boy | **`BEKU_V1.0` & `I1 PASS` (`a9b2e4a`)** |
| CH07–CH08 | Febri (5A) | Format payload `telemetri.rs` selaras Lampiran A, inferensi & replay `COM6` | CH09, CH11, CH13 | Boy, Febri | **`READY` (`b02b632`)** — `100/100` vektor & `1.000/1.000` replay `batch10.dat` lulus |
| CH10 (M2) | Febri & Boy | `kontrak_ota_v1.0.md` `BEKU_V1.0`, biner `v0.1.0`/`v0.1.1`/`-failtest`, registri & manifes `I3` | CH11, CH13 | Boy, Febri | Artefak, checksum (`edd8f84`), LED biru `GPIO48`, registri, & manifes `I3` **siap**; menunggu konfirmasi dosen `SELF_TEST` & eksekusi `I3`/`I4` |
| CH11 | Boy (5C) | Skema DB, `KONTRAK_DATA_CH12.md`, & `ekspor_statistik_ch12.py` | CH12 | Mel | Skema, kontrak, & skrip ekspor `stat.json` siap; data nyata menunggu `I2–I4` |
| CH17 | Boy (5C) | ACL broker, checklist keamanan, scan bebas kredensial (Tabel F.2), audit `T-SEC-03` | CH15, CH16 | Mel | `T-SEC-04` lulus; perbaikan `T-SEC-01`/`T-SEC-03` Mel sudah **merged (`198f447`)** |
| CH02–CH03 | Mel (5C) | Standar LaTeX/gnuplot, daftar perangkat resmi, & tenggat dosen | Semua PIC | Semua | README sudah **merged (`198f447`)**; tenggat resmi `[ISI]` masih menunggu dosen |
| CH12 | Mel (5C) | Rantai query → statistik → gnuplot → `nilai.tex` → PDF | CH13 (`I5`), CH15 | Febri, Mel | Kerangka `laporan/` sudah **merged (`198f447`)**; tersisa 5 query SQL, gnuplot, & data nyata `I2–I4` |

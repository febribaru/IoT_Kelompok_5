# Matriks Dependensi Lintas-Chapter & PIC — Kelompok 5

**PIC:** Boy (5C)

| Chapter Sumber | PIC Sumber | Artefak yang Dibutuhkan | Chapter Penerima | PIC Penerima | Status |
|---|---|---|---|---|---|
| CH04–CH06 | Putra (5A) | Pemetaan kelas `label_idx` `0..5` D2, `model_sha256`, bobot, & parameter preprocessing | CH07, CH09 | Febri, Boy | **`READY` (`9e84e36`, `2ce1c07`)** — model baseline, `manifes_uji.json`, & 100 vektor acuan masuk `main` |
| CH09 (M2) | Boy (5C) | `kontrak_mqtt_v1.0.md` v1.0 beku, broker uji, pelanggan pencatat | CH08, CH11, CH13 | Febri, Boy | **`BEKU_V1.0` & `I1 PASS` (`a9b2e4a`)** |
| CH07–CH08 | Febri (5A) | Format payload `telemetri.rs` selaras Lampiran A, inferensi & replay `COM6` | CH09, CH11, CH13 | Boy, Febri | **`READY` (`b02b632`)** — `100/100` vektor & `1.000/1.000` replay `batch10.dat` lulus |
| CH10 (M2) | Febri & Boy | `kontrak_ota_v1.0.md` `BEKU_V1.0`, biner `v0.1.0`/`v0.1.1`/`-failtest`, registri & manifes `I3` | CH11, CH13 | Boy, Febri | Biner rilis terdaftar (`hasil/registri_firmware.csv`) & manifes `I3` siap; menunggu perbaikan checksum `failtest` (61→64 char), LED `GPIO48`, & konfirmasi dosen `SELF_TEST` |
| CH11 | Boy (5C) | Skema DB (`schema_version`, `mode`, `synthetic`, `ts_sync`, `di_luar_rentang`) & `KONTRAK_DATA_CH12.md` | CH12 | Mel | Skema & kontrak SQLite siap (`898a352`); data nyata menunggu `I2–I4` |
| CH17 | Boy (5C) | ACL broker, checklist keamanan, scan bebas kredensial (Tabel F.2), audit `T-SEC-03` | CH15, CH16 | Mel | `T-SEC-04` lulus; temuan audit branch Mel dicatat di `CH17/threat_risk_checklist.md` |
| CH02–CH03 | Mel (5C) | Standar LaTeX/gnuplot, daftar perangkat resmi, & tenggat dosen | Semua PIC | Semua | Draf ada di branch `origin/feat/ch02-ch03-dokumentasi-mel` (belum merge) |
| CH12 | Mel (5C) | Rantai query → statistik → gnuplot → `nilai.tex` → PDF | CH13 (`I5`), CH15 | Febri, Mel | Draf ada di branch Mel — perlu penyesuaian ke SQLite, escape LaTeX, & `timeout`/temp dir |

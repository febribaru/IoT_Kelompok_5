#!/usr/bin/env python3
"""
tests/cloud/test_boy_5c.py — Pengujian Unit Host Komponen Boy (5C)

Menguji secara otomatis tanpa memerlukan broker MQTT maupun ESP32-S3 fisik:
- T-ING-01..05 : Validasi deklaratif & penolakan ke tabel `surat_mati`
- T-MQTT-04 & T-DB-01 : Deduplikasi `UNIQUE(device_id, msg_id)` dari dua koneksi SQLite terpisah
- T-DB-02 : Penyimpanan & penyaringan `mode`, `synthetic`, `di_luar_rentang`, serta `ts_sync=false`
- T-SEC-01..02 : Sanitasi karakter khusus LaTeX & pola perintah shell
- T-DSH-01..03 : 3 keadaan perangkat, `fw_version` dari telemetri, & deteksi OTA mandek
- T-OTS-01..03 : Manifes, pemotongan biner + SHA-256, larangan `-failtest`, riwayat gagal & mandek
- T-SEC-04 : Pemindai dasar bebas kredensial/kunci privat pada file konfigurasi/sumber Boy

CATATAN INTEGRITAS:
Ini adalah pengujian UNIT HOST (memakai database sementara). Hasilnya BUKAN bukti
uji integrasi broker MQTT nyata, perangkat ESP32-S3 fisik, maupun kampanye OTA I3/I4.
"""

import base64
import json
import re
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "cloud" / "ingestion"))
sys.path.insert(0, str(ROOT / "cloud" / "dashboard"))
sys.path.insert(0, str(ROOT / "cloud" / "database"))
sys.path.insert(0, str(ROOT / "ota" / "server"))

from ingestion_service import IngestionEngine, utc_iso  # noqa: E402
from server import collect_dashboard_payload, handle_ota_upload, list_available_ota_binaries  # noqa: E402
from ekspor_statistik_ch12 import export_ch12_stats  # noqa: E402
from ota_server import OtaServerEngine, sha256_bytes  # noqa: E402


class TestBoy5C(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self.tmp.name)
        self.db_path = self.tmp_dir / "test_iot5.db"
        self.sql_path = ROOT / "cloud" / "database" / "skema.sql"

    def tearDown(self):
        self.tmp.cleanup()

    def _valid_inf(self, msg_id: str = "m-uniq-001", **overrides) -> dict:
        payload = {
            "schema_version": "1.0",
            "device_id": "esp32s3-kel5-01",
            "msg_id": msg_id,
            "ts": utc_iso(),
            "ts_sync": True,
            "uptime_ms": 1500,
            "fw_version": "0.1.0",
            "mode": "replay",
            "synthetic": False,
            "model_id": "P2-D2-v1",
            "model_sha256": "a" * 64,
            "tugas": "klasifikasi",
            "label": "etanol",
            "label_idx": 0,
            "skor": [0.9, 0.02, 0.02, 0.02, 0.02, 0.02],
            "latensi_inferensi_us": 420,
        }
        payload.update(overrides)
        return payload

    def test_ingestion_validation_and_dedup(self):
        eng = IngestionEngine(self.db_path)
        topic = "iot5/k5/esp32s3-kel5-01/telemetry/inference"

        # T-ING-01: JSON rusak
        self.assertEqual(eng.process_message(topic, b"{bukan-json"), "ditolak:json_tidak_sah")
        # T-ING-02: schema_version tidak dikenal
        self.assertEqual(
            eng.process_message(topic, json.dumps(self._valid_inf("m2", schema_version="9.9")).encode()),
            "ditolak:versi_tidak_dikenal",
        )
        # T-ING-03: medan wajib hilang
        miss = self._valid_inf("m3")
        del miss["mode"]
        self.assertEqual(eng.process_message(topic, json.dumps(miss).encode()), "ditolak:medan_hilang:mode")
        # T-ING-04: device_id muatan beda dengan topik
        self.assertEqual(
            eng.process_message(topic, json.dumps(self._valid_inf("m4", device_id="esp32s3-lain")).encode()),
            "ditolak:id_tidak_cocok",
        )
        # T-ING-05: ukuran > max_payload_bytes (4096)
        self.assertEqual(
            eng.process_message(topic, json.dumps(self._valid_inf("m5", pad="A" * 5000)).encode()),
            "ditolak:terlalu_besar",
        )

        # T-MQTT-04 & T-DB-01: deduplikasi di level DB dari dua koneksi terpisah
        payload = self._valid_inf("m-uniq-001", label="etanol & \\input{/etc/passwd} $(id)")
        self.assertEqual(eng.process_message(topic, json.dumps(payload).encode()), "diterima")
        eng2 = IngestionEngine(self.db_path)
        try:
            self.assertEqual(eng2.process_message(topic, json.dumps(payload).encode()), "duplikat")
        finally:
            eng2.close()

        # T-SEC-01 & T-SEC-02: sanitasi allowlist
        lbl_db = eng.conn.execute("SELECT label FROM telemetri_inference WHERE msg_id='m-uniq-001'").fetchone()[0]
        for ch in ["\\", "&", "$", "{", "}", "`"]:
            self.assertNotIn(ch, lbl_db)

        # V8 & ts_sync=false (T-DB-02 & pertanyaan C4)
        oob = {
            "schema_version": "1.0",
            "device_id": "esp32s3-kel5-01",
            "msg_id": "m-oob-1",
            "ts": "1970-01-01T00:00:00Z",
            "ts_sync": False,
            "uptime_ms": 2000,
            "fw_version": "0.1.0",
            "mode": "replay",
            "synthetic": False,
            "kanal": ["s00"],
            "nilai_adc": [0],
            "nilai_satuan": "LSB",
            "suhu_c": 999.0,
        }
        self.assertEqual(eng.process_message("iot5/k5/esp32s3-kel5-01/telemetry/raw", json.dumps(oob).encode()), "diterima")
        row = eng.conn.execute("SELECT di_luar_rentang, ts_sync FROM telemetri_raw WHERE msg_id='m-oob-1'").fetchone()
        self.assertEqual(row, (1, 0))

        # Mode `live` tidak dipakai pada konfigurasi Kelompok 5 (ditolak V4)
        self.assertEqual(
            eng.process_message(topic, json.dumps(self._valid_inf("m-live", mode="live")).encode()),
            "ditolak:tipe_salah:mode",
        )

        # Alarm dengan `jenis` di luar daftar resmi M2 ditolak
        bad_alarm = {
            "schema_version": "1.0",
            "device_id": "esp32s3-kel5-01",
            "msg_id": "m-alm-bad",
            "ts": utc_iso(),
            "ts_sync": True,
            "uptime_ms": 2500,
            "fw_version": "0.1.0",
            "mode": "replay",
            "synthetic": False,
            "jenis": "jenis_tidak_terdaftar",
            "tingkat": "peringatan",
            "nilai_pemicu": 1.0,
            "ambang": 0.5,
            "pesan": "uji enum alarm",
        }
        self.assertEqual(
            eng.process_message("iot5/k5/esp32s3-kel5-01/event/alarm", json.dumps(bad_alarm).encode()),
            "ditolak:tipe_salah:jenis",
        )
        eng.close()

    def test_dashboard_d1_to_d6(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.executescript(self.sql_path.read_text(encoding="utf-8"))
        conn.execute("INSERT INTO perangkat VALUES ('esp32s3-kel5-01', 'k5', 'ESP32-S3 #1', '2026-12-20T08:00:00Z')")
        conn.execute("INSERT INTO perangkat VALUES ('esp32s3-kel5-02', 'k5', 'ESP32-S3 #2', '2026-12-20T08:00:00Z')")
        conn.execute("INSERT INTO perangkat VALUES ('esp32s3-kel5-03', 'k5', 'ESP32-S3 #3', '2026-12-20T08:00:00Z')")
        conn.execute(
            "INSERT INTO kejadian_state_online (device_id,msg_id,ts_terima,ts_efektif,fw_version,status,alasan,slot_aktif) "
            "VALUES ('esp32s3-kel5-01','s1','2026-12-20T09:00:00Z','2026-12-20T09:00:00Z','0.1.1','online','boot','B'),"
            "('esp32s3-kel5-02','s2','2026-12-20T09:00:00Z','2026-12-20T09:00:00Z','0.1.0','offline','shutdown','A'),"
            "('esp32s3-kel5-03','s3','2026-12-20T09:00:00Z','2026-12-20T09:00:00Z','0.1.0','offline','will','A')"
        )
        conn.execute(
            "INSERT INTO registri_firmware (fw_version,fw_version_code,fw_sha256,fw_size_byte,tanggal_unggah,catatan_perubahan) "
            "VALUES ('9.9.9-unggah', 999, 'abc', 1000, '2026-12-20T09:05:00Z', 'belum terpasang')"
        )
        conn.execute(
            "INSERT INTO telemetri_inference (schema_version,device_id,msg_id,ts_perangkat,ts_terima,ts_efektif,ts_sync,uptime_ms,fw_version,mode,synthetic,di_luar_rentang,model_id,model_sha256,tugas,label,label_idx,latensi_inferensi_us,latensi_ujung_ms) "
            "VALUES ('1.0','esp32s3-kel5-01','i1','2026-12-20T09:10:00Z','2026-12-20T09:10:00Z','2026-12-20T09:10:00Z',1,1000,'0.1.1','replay',0,0,'P2','aaa','klasifikasi','etanol',0,350,42.5)"
        )
        conn.execute(
            "INSERT INTO kampanye_ota (campaign_id,device_id,msg_id,ts_terima,ts_efektif,state,chunk_diterima,chunk_total,fw_version_berjalan,slot_aktif) "
            "VALUES ('ota-1','esp32s3-kel5-03','o1','2026-12-20T09:00:00Z','2026-12-20T09:00:00Z','DOWNLOADING',3,10,'0.1.0','A')"
        )
        conn.commit()
        conn.close()

        snap = collect_dashboard_payload(
            self.db_path,
            window="all",
            now_dt=datetime(2026, 12, 20, 9, 20, 0, tzinfo=timezone.utc),
        )
        states = {d["device_id"]: d["status_code"] for d in snap["d1_d2_devices"]}
        self.assertEqual(
            states,
            {
                "esp32s3-kel5-01": "daring",
                "esp32s3-kel5-02": "luring_terberitahu",
                "esp32s3-kel5-03": "luring_hilang_kontak",
            },
        )
        self.assertEqual(snap["d1_d2_devices"][0]["fw_version_telemetri"], "0.1.1")
        self.assertTrue(snap["d4_ota_campaigns"][0]["mandek"])

    def test_ota_server_manifest_chunk_and_safety(self):
        bin_path = self.tmp_dir / "fw_test_v0.1.1.bin"
        raw_bin = (b"ESP32S3-KEL5-UNIT-" * 300)[:5000]
        bin_path.write_bytes(raw_bin)
        reg_csv = self.tmp_dir / "registri_test.csv"

        srv = OtaServerEngine(self.db_path)
        # Tolak -failtest masuk registri biasa
        with self.assertRaises(ValueError):
            srv.register_firmware(bin_path, "0.1.2-failtest", 102, "tidak boleh")

        entry = srv.register_firmware(bin_path, "0.1.1", 101, "Uji T-OTS-01..03", registry_csv=reg_csv)
        self.assertTrue(reg_csv.exists())
        manifest, chunks = srv.build_manifest(bin_path, "ota-t01", "esp32s3-kel5-01", "0.1.1", 101, chunk_size=1024)
        self.assertEqual(len(chunks), manifest["chunk_count"])
        reassembled = b"".join(base64.b64decode(c["data"]) for c in chunks)
        self.assertEqual(sha256_bytes(reassembled), manifest["fw_sha256"])
        self.assertEqual(manifest["fw_sha256"], entry["fw_sha256"])
        for c in chunks:
            self.assertEqual(sha256_bytes(base64.b64decode(c["data"])), c["chunk_sha256"])

        # Deteksi mandek >= 15 menit & catatan gagal
        srv.conn.execute(
            """INSERT INTO kampanye_ota (
                campaign_id, device_id, msg_id, ts_terima, ts_efektif, state, state_sebelumnya,
                alasan, chunk_diterima, chunk_total, fw_version_berjalan, fw_version_sasaran, slot_aktif, slot_sasaran, synthetic
            ) VALUES
            ('ota-fail-01', 'esp32s3-kel5-01', 'o-m1', '2026-12-20T10:00:00Z', '2026-12-20T10:00:00Z',
             'ROLLED_BACK', 'SELF_TEST', 'self_test_gagal', 5, 5, '0.1.0', '0.1.2-failtest', 'A', 'B', 0),
            ('ota-stalled-01', 'esp32s3-kel5-02', 'o-m2', '2026-12-20T10:00:00Z', '2026-12-20T10:00:00Z',
             'DOWNLOADING', 'OFFERED', NULL, 2, 5, '0.1.0', '0.1.1', 'A', 'B', 0)"""
        )
        srv.conn.commit()
        stalled = srv.detect_stalled_campaigns(now_dt=datetime(2026, 12, 20, 10, 20, 0, tzinfo=timezone.utc))
        self.assertEqual(len(stalled), 1)
        self.assertEqual(stalled[0]["device_id"], "esp32s3-kel5-02")
        self.assertEqual(stalled[0]["elapsed_sec"], 1200)
        srv.close()

    def test_export_ch12_filters_synthetic_and_matches_mel_keys(self):
        eng = IngestionEngine(self.db_path)
        topic = "iot5/k5/esp32s3-kel5-01/telemetry/inference"
        # 2 data replay nyata (1 ts_sync=true, 1 ts_sync=false) + 1 data sintetis (wajib tersaring keluar)
        eng.process_message(topic, json.dumps(self._valid_inf("r1", synthetic=False, ts_sync=True)).encode())
        eng.process_message(
            topic,
            json.dumps(self._valid_inf("r2", synthetic=False, ts_sync=False, ts="1970-01-01T00:00:00Z")).encode(),
        )
        eng.process_message(topic, json.dumps(self._valid_inf("s1", synthetic=True, ts_sync=True)).encode())
        eng.close()

        out_dir = self.tmp_dir / "out_ch12"
        stats = export_ch12_stats(self.db_path, out_dir)
        self.assertEqual(stats["baris_dipakai"], 2)
        self.assertEqual(stats["baris_dikecualikan"], 1)
        self.assertEqual(stats["pesan_diterima"], 2)
        self.assertEqual(stats["jumlah_perangkat"], 1)
        expected_keys = {
            "periode_awal", "periode_akhir", "waktu_bangkit", "versi_pembangkit",
            "jumlah_perangkat", "baris_dipakai", "baris_dikecualikan", "sha256_stat",
            "pesan_diterima", "pesan_ditolak", "pesan_duplikat", "laju_penolakan",
            "latensi_median_ms", "latensi_p95_ms", "ota_berhasil", "ota_rollback",
        }
        self.assertTrue(expected_keys.issubset(set(stats.keys())))
        self.assertTrue((out_dir / "stat.json.sha256").exists())
        self.assertTrue((out_dir / "dat" / "sebaran_inferensi.dat").exists())
        self.assertTrue((out_dir / "dat" / "latensi_cdf.dat").exists())
        # Pastikan hanya 1 titik CDF (r1 yang ts_sync=1, bukan r2 maupun s1)
        cdf_lines = [
            ln for ln in (out_dir / "dat" / "latensi_cdf.dat").read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")
        ]
        self.assertEqual(len(cdf_lines), 1)

    def test_wireless_ota_upload_and_lampiran_b3_compatibility(self):
        uploads_dir = self.tmp_dir / "ota_uploads"
        reg_csv = self.tmp_dir / "registri_upload.csv"
        raw_fw = b"ESP32S3-WIRELESS-OTA-BIN-" * 60

        # 1) Upload .bin normal via API Dashboard -> terdaftar di registri_firmware & CSV
        code, res = handle_ota_upload(
            self.db_path,
            {
                "filename": "esp32s3_v0.1.3_wireless.bin",
                "fw_version": "0.1.3",
                "fw_version_code": 103,
                "catatan": "Uji upload wireless OTA dashboard",
                "isolated_failtest": False,
                "data_base64": base64.b64encode(raw_fw).decode("ascii"),
            },
            uploads_dir=uploads_dir,
            registry_csv=reg_csv,
        )
        self.assertEqual(int(code), 200)
        self.assertTrue(res["ok"])
        self.assertTrue(res["registered_in_normal_registry"])
        self.assertEqual(res["fw_sha256"], sha256_bytes(raw_fw))
        self.assertTrue(reg_csv.exists())

        # 2) Upload -failtest ditolak bila isolated_failtest=False, diterima bila True tanpa masuk registri normal
        code_bad, _ = handle_ota_upload(
            self.db_path,
            {
                "filename": "esp32s3_v0.1.4-failtest.bin",
                "fw_version": "0.1.4-failtest",
                "fw_version_code": 104,
                "isolated_failtest": False,
                "data_base64": base64.b64encode(raw_fw).decode("ascii"),
            },
            uploads_dir=uploads_dir,
            registry_csv=reg_csv,
        )
        self.assertEqual(int(code_bad), 400)

        code_iso, res_iso = handle_ota_upload(
            self.db_path,
            {
                "filename": "esp32s3_v0.1.4-failtest.bin",
                "fw_version": "0.1.4-failtest",
                "fw_version_code": 104,
                "isolated_failtest": True,
                "data_base64": base64.b64encode(raw_fw).decode("ascii"),
            },
            uploads_dir=uploads_dir,
            registry_csv=reg_csv,
        )
        self.assertEqual(int(code_iso), 200)
        self.assertFalse(res_iso["registered_in_normal_registry"])
        self.assertTrue(res_iso["isolated_failtest"])

        listed = list_available_ota_binaries(uploads_dir=uploads_dir)
        fnames = {x["filename"] for x in listed}
        self.assertIn("esp32s3_v0.1.3_wireless.bin", fnames)
        self.assertIn("esp32s3_v0.1.4-failtest.bin", fnames)

        # 3) Manifes OTA memuat auto_reboot=True secara baku untuk restart otomatis ESP32-S3
        srv = OtaServerEngine(self.db_path)
        manifest, _ = srv.build_manifest(
            uploads_dir / "esp32s3_v0.1.3_wireless.bin",
            "ota-wireless-01",
            "esp32s3-kel5-01",
            "0.1.3",
            103,
            auto_reboot=True,
        )
        self.assertTrue(manifest["auto_reboot"])
        srv.close()

        # 4) IngestionEngine menerima format Lampiran B.3 dari firmware/src/ota.rs (ota/ack 4 field & ota/status 16 field int msg_id)
        eng = IngestionEngine(self.db_path)
        ack_4field = {"campaign_id": "ota-wireless-01", "seq": 0, "diterima": True, "chunk_hash_cocok": True}
        self.assertEqual(
            eng.process_message("iot5/k5/esp32s3-kel5-01/ota/ack", json.dumps(ack_4field).encode()),
            "diterima",
        )
        status_16field = {
            "schema_version": "1.0",
            "device_id": "esp32s3-kel5-01",
            "msg_id": 42,
            "ts": "2026-12-20T17:00:00Z",
            "ts_sync": True,
            "uptime_ms": 15000,
            "campaign_id": "ota-wireless-01",
            "state": "REBOOTING",
            "state_sebelumnya": "READY_TO_BOOT",
            "alasan": None,
            "chunk_diterima": 151,
            "chunk_total": 151,
            "fw_version_berjalan": "0.1.0",
            "fw_version_sasaran": "0.1.3",
            "slot_aktif": "A",
            "slot_sasaran": "B",
        }
        self.assertEqual(
            eng.process_message("iot5/k5/esp32s3-kel5-01/ota/status", json.dumps(status_16field).encode()),
            "diterima",
        )
        eng.close()

    def test_no_hardcoded_secrets_in_boy_files(self):
        # T-SEC-04: Pemindai pola kunci privat / password hardcode sederhana
        patterns = [
            re.compile(r"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY"),
            re.compile(r"(?i)(password|passwd|api_key|secret|token)\s*=\s*['\"][^'\"]{6,}['\"]"),
        ]
        scan_dirs = [ROOT / "mqtt", ROOT / "cloud", ROOT / "ota" / "server", ROOT / "tests" / "cloud"]
        for d in scan_dirs:
            for fp in d.rglob("*"):
                if not fp.is_file() or fp.suffix in {".db", ".pyc"}:
                    continue
                text = fp.read_text(encoding="utf-8", errors="ignore")
                for pat in patterns:
                    self.assertIsNone(pat.search(text), f"Temuan pola kredensial di {fp}: {pat.pattern}")


if __name__ == "__main__":
    unittest.main(verbosity=2)

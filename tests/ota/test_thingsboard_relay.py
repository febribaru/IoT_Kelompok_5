"""Unit test offline relay & sinkronisasi ThingsBoard <-> SQLite Platform 5C (tanpa kredensial nyata)."""

from __future__ import annotations

import base64
import hashlib
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import thingsboard_ota_relay as tb_relay  # noqa: E402


class TestThingsBoardOtaRelay(unittest.TestCase):
    def test_publish_campaign_slices_4kb_chunks_and_blocks_unflagged_failtest(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="iot5_tb_ut_"))
        try:
            db_path = tmp / "ut.db"
            normal_bin = tmp / "esp32s3_ut_v0.1.1.bin"
            payload_bytes = bytes((i * 17 + 3) & 0xFF for i in range(9000))
            normal_bin.write_bytes(payload_bytes)

            posted: list[dict] = []

            def fake_post(host: str, token: str, obj: dict, timeout_s: float = 15.0) -> None:
                self.assertEqual(host, "thingsboard.cloud")
                self.assertEqual(token, "dummy_unit_test_token")
                posted.append(dict(obj))

            with mock.patch.object(tb_relay, "tb_post_attributes", side_effect=fake_post):
                manifest = tb_relay.publish_ota_campaign_thingsboard(
                    tb_host="thingsboard.cloud",
                    tb_token="dummy_unit_test_token",
                    tenant="k5",
                    device_id="esp32s3-kel5-01",
                    bin_path=normal_bin,
                    campaign_id="camp-ut-01",
                    fw_version="0.1.1",
                    fw_version_code=101,
                    chunk_size=4096,
                    db_path=db_path,
                )

            self.assertEqual(manifest["chunk_count"], 3)
            self.assertEqual(manifest["fw_size_byte"], 9000)
            self.assertEqual(manifest["fw_sha256"], hashlib.sha256(payload_bytes).hexdigest())

            merged: dict = {}
            for p in posted:
                merged.update(p)
            rebuilt = b"".join(
                base64.b64decode(merged[f"iot5_c{i}"]["data"]) for i in range(3)
            )
            self.assertEqual(rebuilt, payload_bytes)
            self.assertEqual(merged["iot5_ota_offer"]["campaign_id"], "camp-ut-01")

            fail_bin = tmp / "esp32s3_v0.1.2-failtest.bin"
            fail_bin.write_bytes(b"fail")
            with self.assertRaises(ValueError):
                tb_relay.publish_ota_campaign_thingsboard(
                    tb_host="thingsboard.cloud",
                    tb_token="dummy_unit_test_token",
                    tenant="k5",
                    device_id="esp32s3-kel5-01",
                    bin_path=fail_bin,
                    campaign_id="camp-ut-fail",
                    fw_version="0.1.2-failtest",
                    fw_version_code=102,
                    isolated_failtest=False,
                )
        finally:
            for f in tmp.glob("*"):
                f.unlink(missing_ok=True)
            tmp.rmdir()

    def test_sync_worker_ingests_ota_status_and_telemetry_without_poll_duplicates(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="iot5_tb_sync_"))
        try:
            db_path = tmp / "sync.db"
            sample_attrs = {
                "iot5_state_online": {
                    "schema_version": "1.0",
                    "device_id": "esp32s3-kel5-01",
                    "msg_id": "online-0.1.0-100",
                    "ts": "1970-01-01T00:00:00Z",
                    "ts_sync": False,
                    "uptime_ms": 1200,
                    "fw_version": "0.1.0",
                    "mode": "replay",
                    "synthetic": False,
                    "status": "online",
                    "alasan": "boot",
                    "slot_aktif": "ota_0",
                },
                "iot5_ota_status": {
                    "schema_version": "1.0",
                    "device_id": "esp32s3-kel5-01",
                    "msg_id": "ota-esp32s3-kel5-01-8002",
                    "ts": "1970-01-01T00:00:00Z",
                    "ts_sync": False,
                    "uptime_ms": 3500,
                    "fw_version": "0.1.1",
                    "mode": "replay",
                    "synthetic": False,
                    "campaign_id": "camp-tb-i3",
                    "state": "CONFIRMED",
                    "state_sebelumnya": "SELF_TEST",
                    "alasan": "self_test_lulus",
                    "chunk_diterima": 38,
                    "chunk_total": 38,
                    "fw_version_berjalan": "0.1.1",
                    "fw_version_sasaran": "0.1.1",
                    "slot_aktif": "ota_1",
                    "slot_sasaran": "ota_1",
                },
            }

            worker = tb_relay.ThingsBoardSyncWorker(
                db_path=db_path,
                tb_host="thingsboard.cloud",
                tb_token="dummy_unit_test_token",
            )
            with mock.patch.object(tb_relay, "tb_get_client_attributes", return_value=sample_attrs):
                n1 = worker.sync_once()
                n2 = worker.sync_once()

            self.assertEqual(n1, 2)
            self.assertEqual(n2, 0)

            conn = sqlite3.connect(str(db_path))
            try:
                ota_row = conn.execute(
                    "SELECT campaign_id, state, fw_version_berjalan, slot_aktif FROM kampanye_ota"
                ).fetchone()
                dead = conn.execute("SELECT COUNT(*) FROM surat_mati").fetchone()[0]
                dups = conn.execute(
                    "SELECT COUNT(*) FROM audit_penerimaan WHERE status = 'duplikat'"
                ).fetchone()[0]
            finally:
                conn.close()

            self.assertEqual(ota_row, ("camp-tb-i3", "CONFIRMED", "0.1.1", "ota_1"))
            self.assertEqual(dead, 0)
            self.assertEqual(dups, 0)
        finally:
            for f in tmp.glob("*"):
                f.unlink(missing_ok=True)
            tmp.rmdir()


if __name__ == "__main__":
    unittest.main()

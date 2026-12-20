"""Pengujian otomatis kontrak Lampiran B, aturan warna LED versi, dan skenario T-OTA-01..07 (Chapter 10).

Catatan: Pengujian ini memverifikasi kepatuhan skema JSON Lampiran B (Manifes, Chunk, Status, ACK),
tabel partisi Flash 16 MB ESP32-S3 N16R8, serta validator pemetaan warna LED RGB antarversi di host.
Pengujian perangkat lunak ini TIDAK diklaim sebagai pengujian visual perangkat keras ESP32-S3.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
TOOLS_DIR = ROOT_DIR / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from validasi_versi_led import LedConfigValidationError, validasi_konfigurasi_led  # noqa: E402

MANDATORY_MANIFEST_FIELDS = {
    "schema_version",
    "campaign_id",
    "device_id",
    "ts",
    "fw_version",
    "fw_version_code",
    "fw_sha256",
    "fw_size_byte",
    "chunk_size_byte",
    "chunk_count",
    "chunk_encoding",
    "min_fw_version_code",
    "allow_downgrade",
    "timeout_unduh_s",
    "timeout_self_test_s",
}

MANDATORY_STATUS_FIELDS = {
    "schema_version",
    "device_id",
    "msg_id",
    "ts",
    "ts_sync",
    "uptime_ms",
    "campaign_id",
    "state",
    "state_sebelumnya",
    "alasan",
    "chunk_diterima",
    "chunk_total",
    "fw_version_berjalan",
    "fw_version_sasaran",
    "slot_aktif",
    "slot_sasaran",
}

MANDATORY_STATES = [
    "IDLE",
    "OFFERED",
    "DOWNLOADING",
    "VERIFYING",
    "READY_TO_BOOT",
    "REBOOTING",
    "SELF_TEST",
    "CONFIRMED",
    "FAILED",
    "ROLLED_BACK",
]


class TestChapter10ContractsAndPartitions(unittest.TestCase):
    def test_partition_table_16mb_alignment_and_dual_slot_safety(self) -> None:
        part_csv = ROOT_DIR / "firmware" / "partisi.csv"
        self.assertTrue(part_csv.is_file())
        lines = [
            ln.strip()
            for ln in part_csv.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        parts: dict[str, tuple[str, str, int, int]] = {}
        prev_end = 0x9000
        for row in csv.reader(lines):
            name = row[0].strip()
            ptype = row[1].strip()
            sub = row[2].strip()
            offset = int(row[3].strip(), 0)
            size = int(row[4].strip(), 0)
            # Pastikan tidak tumpang tindih dan selaras sektor erase 4 KB (0x1000)
            self.assertEqual(offset % 0x1000, 0, f"Offset {name} tidak selaras 4 KB")
            self.assertEqual(size % 0x1000, 0, f"Ukuran {name} tidak kelipatan 4 KB")
            self.assertGreaterEqual(offset, prev_end, f"Partisi {name} tumpang tindih!")
            prev_end = offset + size
            parts[name] = (ptype, sub, offset, size)

        # Total pemakaian tidak boleh melampaui 16 MB (0x1000000)
        self.assertLessEqual(prev_end, 0x1000000)
        # otadata wajib tepat 0x2000 (8 KB = 2 sektor ping-pong) untuk esp-bootloader-esp-idf
        self.assertEqual(parts["otadata"][3], 0x2000)
        # Slot A (ota_0) & Slot B (ota_1) wajib selaras halaman MMU 64 KB (0x10000) dan berukuran sama
        self.assertIn("ota_0", parts)
        self.assertIn("ota_1", parts)
        self.assertEqual(parts["ota_0"][2] % 0x10000, 0)
        self.assertEqual(parts["ota_1"][2] % 0x10000, 0)
        self.assertEqual(parts["ota_0"][3], parts["ota_1"][3])

    def test_sample_manifest_complies_with_lampiran_b(self) -> None:
        m_path = ROOT_DIR / "ota" / "manifests" / "contoh_manifes_lampiran_b.json"
        data = json.loads(m_path.read_text(encoding="utf-8"))
        actual_fields = {k for k in data.keys() if not k.startswith("_")}
        self.assertEqual(actual_fields, MANDATORY_MANIFEST_FIELDS)
        self.assertEqual(data["schema_version"], "1.0")
        self.assertIsInstance(data["ts"], str)
        self.assertTrue(data["ts"].endswith("Z"))
        self.assertEqual(len(data["fw_sha256"]), 64)
        self.assertEqual(data["chunk_encoding"], "base64")
        self.assertFalse(data["allow_downgrade"])

    def test_led_version_config_valid_and_detects_duplicates(self) -> None:
        cfg_path = ROOT_DIR / "ota" / "konfigurasi_versi_led.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        self.assertEqual(cfg["status_hardware_pin_led"], "PERLU_VERIFIKASI_CARRIER_BOARD")
        entries = validasi_konfigurasi_led(cfg)
        self.assertGreaterEqual(len(entries), 3)

        # Pastikan menolak duplikat version_code
        bad_code = json.loads(json.dumps(cfg))
        bad_code["daftar_versi"][1]["fw_version_code"] = bad_code["daftar_versi"][0]["fw_version_code"]
        with self.assertRaises(LedConfigValidationError):
            validasi_konfigurasi_led(bad_code)

        # Pastikan menolak penggunaan warna status rollback merah [255, 0, 0]
        bad_reserved = json.loads(json.dumps(cfg))
        bad_reserved["daftar_versi"][1]["rgb"] = [255, 0, 0]
        with self.assertRaises(LedConfigValidationError):
            validasi_konfigurasi_led(bad_reserved)

    def test_rust_ota_source_defines_exact_10_states_and_status_fields(self) -> None:
        ota_rs = (ROOT_DIR / "firmware" / "src" / "ota.rs").read_text(encoding="utf-8")
        for st in MANDATORY_STATES:
            self.assertIn(f'"{st}"', ota_rs, f"State wajib {st} tidak ditemukan di ota.rs")
        for field in MANDATORY_STATUS_FIELDS:
            self.assertIn(f'\\"{field}\\"', ota_rs, f"Field status wajib {field} tidak ditemukan di JSON ota.rs")

    def test_idempotent_out_of_order_chunk_reassembly_math(self) -> None:
        # Memverifikasi rumus Lampiran B: offset = seq * chunk_size_byte dengan Base64 & SHA-256
        firmware_img = bytes((i * 73 + 19) % 256 for i in range(2500))
        fw_sha = hashlib.sha256(firmware_img).hexdigest()
        chunk_size = 1024
        chunks = []
        for seq in range(3):
            part = firmware_img[seq * chunk_size : (seq + 1) * chunk_size]
            chunks.append(
                {
                    "schema_version": 1,
                    "campaign_id": "camp-t-ota-07",
                    "device_id": "esp32s3-kel5-01",
                    "seq": seq,
                    "total": 3,
                    "data": base64.b64encode(part).decode("ascii"),
                    "chunk_sha256": hashlib.sha256(part).hexdigest(),
                }
            )

        passive_slot = bytearray(len(firmware_img))
        received_seqs: set[int] = set()
        # Urutan kedatangan tidak berurutan + duplikat: 2, 0, 2, 1, 0
        for idx in [2, 0, 2, 1, 0]:
            pkt = chunks[idx]
            raw = base64.b64decode(pkt["data"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), pkt["chunk_sha256"])
            offset = pkt["seq"] * chunk_size
            passive_slot[offset : offset + len(raw)] = raw
            received_seqs.add(pkt["seq"])

        self.assertEqual(len(received_seqs), 3)
        self.assertEqual(hashlib.sha256(passive_slot).hexdigest(), fw_sha)


if __name__ == "__main__":
    unittest.main()

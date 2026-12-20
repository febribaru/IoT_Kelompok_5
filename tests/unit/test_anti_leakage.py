"""Unit test otomatis pencegahan data leakage (CH06 — Putra 5A)."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "data" / "manifes_uji.json"
MANIFEST_SHA_PATH = ROOT / "data" / "manifes_uji.sha256"
CONFIG_PATH = ROOT / "python" / "configs" / "konfigurasi_d2.yaml"
TRAIN_SCRIPT_PATH = ROOT / "python" / "src" / "latih_baseline.py"


class TestAntiDataLeakage(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_random_split_disabled(self) -> None:
        self.assertFalse(
            self.manifest.get("random_split", True),
            "random_split harus false untuk mencegah temporal/batch drift leakage.",
        )

    def test_forward_lobo_nine_folds_disjoint_and_causal(self) -> None:
        folds = self.manifest.get("folds", [])
        self.assertEqual(len(folds), 9, "Forward LOBO pada 10 batch wajib memiliki 9 fold.")

        seen_test_batches = set()
        for fold in folds:
            train_batches = fold["train_batches"]
            test_batch = fold["test_batch"]
            if isinstance(test_batch, list):
                self.assertEqual(len(test_batch), 1)
                test_batch = test_batch[0]

            train_nums = [int(str(b).replace("batch", "")) for b in train_batches]
            test_num = int(str(test_batch).replace("batch", ""))

            self.assertNotIn(test_num, train_nums, f"Batch uji {test_num} bocor ke train_batches!")
            self.assertLess(
                max(train_nums),
                test_num,
                f"Melanggar urutan kausal: max(train)={max(train_nums)} >= test={test_num}",
            )
            self.assertNotIn(test_num, seen_test_batches, f"Batch uji {test_num} terduplikasi!")
            seen_test_batches.add(test_num)

        self.assertEqual(seen_test_batches, set(range(2, 11)))

    def test_manifest_sha256_matches_recorded_checksum(self) -> None:
        if not MANIFEST_SHA_PATH.exists():
            self.skipTest("data/manifes_uji.sha256 tidak ditemukan")
        actual = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
        recorded = MANIFEST_SHA_PATH.read_text(encoding="utf-8").split()[0].strip().lower()
        self.assertEqual(actual, recorded, "Checksum SHA-256 data/manifes_uji.json tidak cocok!")

    def test_config_enforces_fit_only_on_training_fold(self) -> None:
        cfg_text = CONFIG_PATH.read_text(encoding="utf-8")
        self.assertIn("fit_only_on_training_fold: true", cfg_text)

    def test_baseline_training_uses_pipeline_per_fold(self) -> None:
        src = TRAIN_SCRIPT_PATH.read_text(encoding="utf-8")
        self.assertIn("Pipeline(", src)
        self.assertIn("StandardScaler", src)


if __name__ == "__main__":
    unittest.main()

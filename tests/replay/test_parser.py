"""Unit test pengurai berkas Dataset D2 (`.dat` UCI & `.csv` set uji Putra) (Chapter 8)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
TOOLS_DIR = ROOT_DIR / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from replay_d2 import load_d2_dataset, parse_putra_csv_file, parse_uci_dat_file  # noqa: E402


class TestDatasetD2Parser(unittest.TestCase):
    def test_parse_uci_dat_both_label_and_concentration_variants(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            dat_path = Path(tmpdir) / "batch10.dat"
            dat_path.write_text(
                "1 1:15596.16 2:1.8682 3:-0.5000 4:12.25\n"
                "6;50.000000 1:9800.00 2:2.5000 3:0.1250 4:-3.75\n",
                encoding="utf-8",
            )
            samples = parse_uci_dat_file(dat_path)
            self.assertEqual(len(samples), 2)
            self.assertEqual(samples[0].batch_id, 10)
            self.assertEqual(samples[0].sample_id, 1)
            self.assertEqual(samples[0].actual_label, 1)
            self.assertAlmostEqual(samples[0].features[0], 15596.16, places=2)

            self.assertEqual(samples[1].sample_id, 2)
            self.assertEqual(samples[1].actual_label, 6)
            self.assertAlmostEqual(samples[1].features[3], -3.75, places=2)

    def test_reject_non_sequential_feature_index_and_nan(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_idx = Path(tmpdir) / "batch1.dat"
            bad_idx.write_text("2 1:1.0 3:2.0\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                parse_uci_dat_file(bad_idx)

            bad_nan = Path(tmpdir) / "batch2.dat"
            bad_nan.write_text("2 1:1.0 2:nan\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                parse_uci_dat_file(bad_nan)

    def test_parse_putra_csv_and_preserve_exact_order_and_batch_filter(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "test_split_putra.csv"
            csv_path.write_text(
                "sample_id,batch_id,actual_label,f0,f1,f2\n"
                "501,9,4,0.1,0.2,0.3\n"
                "502,10,2,1.1,1.2,1.3\n"
                "503,10,5,2.1,2.2,2.3\n",
                encoding="utf-8",
            )
            all_s = parse_putra_csv_file(csv_path, expected_features=3)
            self.assertEqual([s.sample_id for s in all_s], [501, 502, 503])

            b10_one = load_d2_dataset(csv_path, batches_filter={10}, limit=1)
            self.assertEqual(len(b10_one), 1)
            self.assertEqual(b10_one[0].sample_id, 502)
            self.assertEqual(b10_one[0].batch_id, 10)


if __name__ == "__main__":
    unittest.main()

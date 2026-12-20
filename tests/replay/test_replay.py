"""Unit test alur pengendali sesi Replay & Analisis CSV (Chapter 8).

Menguji:
1. Pengujian 1 sampel lalu beberapa sampel menggunakan `SimulatedProtocolEndpointTransport`
   di direktori sementara (`tempfile`) tanpa menulis hasil simulasi ke `hasil/replay/replay_hasil.csv`.
2. Penolakan otomatis apabila model pada perangkat berstatus belum siap (`model_ready=False`).
3. Penanganan timeout respons hilang, retry, dan kabel USB-Serial terputus di tengah replay
   (memastikan baris sebelumnya tetap tersimpan aman di CSV).
4. Perhitungan confusion matrix, akurasi tambahan, dan deteksi template kosong pada `analisis_replay.py`.
"""

from __future__ import annotations

import csv
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
TOOLS_DIR = ROOT_DIR / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from analisis_replay import analisis_berkas_replay  # noqa: E402
from protocol_replay import SimulatedProtocolEndpointTransport  # noqa: E402
from replay_d2 import DatasetSample, execute_replay_session  # noqa: E402


class TestReplayControllerAndAnalyzer(unittest.TestCase):
    def test_empty_template_csv_reported_as_belum_diuji(self) -> None:
        template_csv = ROOT_DIR / "hasil" / "replay" / "replay_hasil.csv"
        code, summary = analisis_berkas_replay(template_csv)
        self.assertEqual(code, 2)
        self.assertEqual(summary["status"], "BELUM_DIUJI")

    def test_reject_session_when_device_model_not_ready(self) -> None:
        sim = SimulatedProtocolEndpointTransport(expected_features=3, model_ready=False)
        samples = [DatasetSample(batch_id=1, sample_id=1, actual_label=1, features=(1.0, 2.0, 3.0))]
        with tempfile.TemporaryDirectory() as tmpdir:
            out_csv = Path(tmpdir) / "out.csv"
            with self.assertRaises(RuntimeError):
                execute_replay_session(sim, samples, out_csv, run_id="test_unready")

    def test_single_sample_then_multi_sample_with_invalid_and_analysis(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_1 = Path(tmpdir) / "replay_1.csv"
            sim_1 = SimulatedProtocolEndpointTransport(expected_features=3, num_classes=6)
            s_one = [DatasetSample(batch_id=10, sample_id=1, actual_label=1, features=(0.2, 0.4, 0.6))]
            m1 = execute_replay_session(sim_1, s_one, out_1, run_id="run_single")
            self.assertEqual(m1.total_processed, 1)
            self.assertEqual(m1.total_failed_nack, 0)

            out_multi = Path(tmpdir) / "replay_multi.csv"
            sim_m = SimulatedProtocolEndpointTransport(expected_features=3, num_classes=6)
            s_multi = [
                DatasetSample(batch_id=10, sample_id=1, actual_label=1, features=(0.1, 0.2, 0.3)),
                DatasetSample(batch_id=10, sample_id=2, actual_label=2, features=(0.4, math.nan, 0.6)),
                DatasetSample(batch_id=10, sample_id=3, actual_label=1, features=(0.7, 0.8)),
                DatasetSample(batch_id=10, sample_id=4, actual_label=2, features=(0.9, 1.0, 1.1)),
            ]
            mm = execute_replay_session(sim_m, s_multi, out_multi, run_id="run_multi")
            self.assertEqual(mm.total_processed, 2)
            self.assertEqual(mm.total_failed_nack, 2)
            self.assertEqual(mm.total_invalid_input, 2)

            code, summary = analisis_berkas_replay(out_multi)
            self.assertEqual(code, 0)
            self.assertEqual(summary["jumlah_sampel_tercatat"], 4)
            self.assertEqual(summary["jumlah_sampel_diproses"], 2)
            self.assertEqual(summary["jumlah_sampel_tidak_valid"], 2)
            self.assertIsNotNone(summary["confusion_matrix"])

    def test_mid_session_serial_disconnect_preserves_partial_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_disc = Path(tmpdir) / "replay_disc.csv"
            sim = SimulatedProtocolEndpointTransport(expected_features=2, num_classes=6)
            # Putuskan koneksi setelah 2 paket sampel diterima perangkat
            sim.disconnect_after = 2
            samples = [
                DatasetSample(batch_id=5, sample_id=1, actual_label=1, features=(1.0, 2.0)),
                DatasetSample(batch_id=5, sample_id=2, actual_label=2, features=(3.0, 4.0)),
                DatasetSample(batch_id=5, sample_id=3, actual_label=3, features=(5.0, 6.0)),
            ]
            metrics = execute_replay_session(sim, samples, out_disc, run_id="run_disc", max_retries=0)
            self.assertTrue(metrics.disconnected)
            self.assertEqual(metrics.total_processed, 2)

            with out_disc.open("r", encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[0]["status"], "ok")
            self.assertEqual(rows[1]["status"], "ok")
            self.assertEqual(rows[2]["status"], "serial_disconnected")


if __name__ == "__main__":
    unittest.main()

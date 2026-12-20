#!/usr/bin/env python3
"""Konversi artefak `hasil/model/logistic_regression_final.joblib` (PIC Putra, CH05)
ke format JSON yang dikonsumsi `tools/ekspor_bobot.py` (`firmware/src/model.rs`)
sekaligus membangkitkan `hasil/vektor_acuan.csv` (>= 100 vektor nyata dari `batch10.dat`).
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from replay_d2 import parse_uci_dat_file  # noqa: E402

LABEL_NAMES_ID = ["etanol", "etilena", "amonia", "asetaldehida", "aseton", "toluena"]


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits)
    exps = np.exp(shifted)
    return exps / np.sum(exps)


def hitung_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    joblib_path = root / "hasil" / "model" / "logistic_regression_final.joblib"
    out_json = root / "hasil" / "model" / "artefak_model_putra.json"
    batch10_path = root / "data" / "raw" / "batch10.dat"
    out_ref_csv = root / "hasil" / "vektor_acuan.csv"

    if not joblib_path.is_file():
        print(f"[GALAT] Model tidak ditemukan: {joblib_path}", file=sys.stderr)
        return 1

    pipe = joblib.load(joblib_path)
    scaler = pipe.named_steps["scaler"]
    clf = pipe.named_steps["classifier"]

    mean = np.asarray(scaler.mean_, dtype=np.float64)
    scale = np.asarray(scaler.scale_, dtype=np.float64)
    coef = np.asarray(clf.coef_, dtype=np.float64)
    intercept = np.asarray(clf.intercept_, dtype=np.float64)
    classes = [int(c) for c in clf.classes_.tolist()]

    n_kelas, n_fitur = coef.shape
    artefak = {
        "metadata": {
            "nama_model": "P2-D2-LogReg-Baseline-v1",
            "versi_model": "1.0.0-fp32",
            "arsitektur": "linear_f32",
            "sumber_joblib": joblib_path.name,
            "sha256_joblib": hitung_sha256(joblib_path),
            "jumlah_fitur": n_fitur,
            "jumlah_kelas": n_kelas,
            "label_kelas": classes,
            "nama_kelas": LABEL_NAMES_ID[:n_kelas],
            "catatan_training": "Di-fit pada 10 batch untuk deployment; metrik evaluasi merujuk LOBO 9 fold.",
        },
        "preprocessing": {
            "jenis": "standard_scaler",
            "mean": [float(x) for x in mean.tolist()],
            "scale": [float(x) for x in scale.tolist()],
        },
        "model": {
            "gunakan_softmax": True,
            "weights": [float(x) for x in coef.reshape(-1).tolist()],
            "biases": [float(x) for x in intercept.tolist()],
        },
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(artefak, indent=2), encoding="utf-8", newline="\n")
    artefak_sha = hitung_sha256(out_json)
    print(f"[SUKSES] Artefak JSON ditulis ke {out_json} (sha256={artefak_sha})")

    if batch10_path.is_file():
        samples = parse_uci_dat_file(batch10_path, batch_id_override=10, expected_features=n_fitur)
        mat = np.array([s.features for s in samples], dtype=np.float32)

        idx_min = int(np.unravel_index(np.argmin(mat), mat.shape)[0])
        idx_max = int(np.unravel_index(np.argmax(mat), mat.shape)[0])

        # Hitung kelas paling jarang pada batch10
        counts: dict[int, int] = {}
        for s in samples:
            counts[s.actual_label] = counts.get(s.actual_label, 0) + 1
        rarest_cls = min(counts, key=lambda k: counts[k])
        rarest_indices = [i for i, s in enumerate(samples) if s.actual_label == rarest_cls]

        chosen: list[tuple[int, str]] = []
        seen: set[int] = set()

        def tambah(i: int, kat: str) -> None:
            if i not in seen:
                seen.add(i)
                chosen.append((i, kat))

        tambah(idx_min, "min_fitur")
        tambah(idx_max, "maks_fitur")
        for ri in rarest_indices[:10]:
            tambah(ri, "kelas_jarang")

        # Lengkapi hingga tepat 100 vektor secara deterministik merata di batch10
        step = max(1, len(samples) // 100)
        for i in range(0, len(samples), step):
            if len(chosen) >= 100:
                break
            tambah(i, "uji_reguler")
        for i in range(len(samples)):
            if len(chosen) >= 100:
                break
            tambah(i, "uji_reguler")

        mean32 = mean.astype(np.float32)
        scale32 = scale.astype(np.float32)
        coef32 = coef.astype(np.float32)
        bias32 = intercept.astype(np.float32)

        out_ref_csv.parent.mkdir(parents=True, exist_ok=True)
        with out_ref_csv.open("w", encoding="utf-8", newline="") as f:
            f.write(
                "# Keluaran referensi Python (float32) untuk 100 vektor acuan dari batch10.dat (Chapter 7).\n"
                "# Mencakup nilai fitur terkecil (min_fitur), terbesar (maks_fitur), dan kelas paling jarang (kelas_jarang).\n"
            )
            writer = csv.writer(f)
            writer.writerow(
                [
                    "sample_id",
                    "batch_id",
                    "true_label",
                    "kategori_vektor",
                    "pred_index",
                    "pred_label",
                    "max_score",
                    "s0",
                    "s1",
                    "s2",
                    "s3",
                    "s4",
                    "s5",
                    "model_sha256",
                ]
            )
            for idx, kat in chosen:
                s = samples[idx]
                x = np.asarray(s.features, dtype=np.float32)
                x_norm = (x - mean32) / scale32
                logits = coef32 @ x_norm + bias32
                probs = softmax(logits)
                pred_idx = int(np.argmax(probs))
                pred_lbl = classes[pred_idx]
                writer.writerow(
                    [
                        s.sample_id,
                        s.batch_id,
                        s.actual_label,
                        kat,
                        pred_idx,
                        pred_lbl,
                        f"{float(probs[pred_idx]):.6f}",
                        *[f"{float(probs[c]):.6f}" for c in range(n_kelas)],
                        artefak_sha,
                    ]
                )
        print(
            f"[SUKSES] 100 vektor acuan ditulis ke {out_ref_csv} "
            f"(min_idx={idx_min}, max_idx={idx_max}, kelas_jarang={rarest_cls} count={counts[rarest_cls]})"
        )
    else:
        print(f"[INFO] {batch10_path} tidak ditemukan; melewati pembuatan vektor_acuan.csv.")

    return 0


if __name__ == "__main__":
    sys.exit(main())

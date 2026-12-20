#!/usr/bin/env python3
"""Skrip analisis hasil Replay Dataset D2 pada ESP32-S3 (Chapter 8).

Membaca `hasil/replay/replay_hasil.csv`, memvalidasi bahwa seluruh baris berasal dari
`mode == 'replay'`, serta menghitung:
- Jumlah sampel dikirim / dicatat
- Jumlah sampel berhasil diproses
- Jumlah sampel gagal (NACK) & tidak valid
- Jumlah respons hilang (timeout / serial terputus)
- Statistik waktu inferensi per sampel dari ESP32-S3 (min, median, p95, maksimum dalam us)
- Confusion matrix multi-kelas (jika data hasil mencukupi)
- Akurasi hasil replay sebagai metrik verifikasi tambahan (bukan pengganti evaluasi Putra di CH05).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from pathlib import Path


def _persentil(terurut: list[float], p: float) -> float:
    n = len(terurut)
    if n == 1:
        return terurut[0]
    pos = (p / 100.0) * (n - 1)
    bawah = int(math.floor(pos))
    atas = min(bawah + 1, n - 1)
    return terurut[bawah] + (pos - bawah) * (terurut[atas] - terurut[bawah])


def analisis_berkas_replay(path_csv: Path) -> tuple[int, dict[str, object]]:
    if not path_csv.is_file():
        raise FileNotFoundError(f"Berkas CSV hasil replay tidak ditemukan: {path_csv}")

    with path_csv.open("r", encoding="utf-8", newline="") as f:
        clean_lines = [ln for ln in f if ln.strip() and not ln.lstrip().startswith("#")]

    if not clean_lines:
        return 2, {"status": "BELUM_DIUJI", "pesan": "Berkas CSV kosong."}

    rows = list(csv.DictReader(clean_lines))
    if not rows:
        return (
            2,
            {
                "status": "BELUM_DIUJI",
                "pesan": (
                    f"{path_csv} masih berupa template header kosong (0 baris data). "
                    "Belum ada eksekusi replay pada perangkat fisik ESP32-S3."
                ),
            },
        )

    total_baris = len(rows)
    diproses = 0
    gagal = 0
    tidak_valid = 0
    respons_hilang = 0
    terputus = 0
    out_of_order = 0
    restart_terdeteksi = 0

    waktu_us: list[float] = []
    pasangan_label: list[tuple[int, int]] = []
    kelas_set: set[int] = set()

    status_invalid_set = {
        "nack_feature_count_mismatch",
        "nack_input_nan",
        "nack_input_infinite",
        "nack_invalid_length",
        "nack_unsupported_mode",
    }

    for idx, row in enumerate(rows, start=1):
        mode = (row.get("mode") or "").strip()
        if mode != "replay":
            raise ValueError(
                f"Baris ke-{idx}: kolom mode harus bernilai 'replay', ditemukan '{mode}'."
            )

        st = (row.get("status") or "").strip()
        if st.startswith("ok"):
            diproses += 1
            if "out_of_order" in st:
                out_of_order += 1
            if "restart" in st:
                restart_terdeteksi += 1

            inf_str = (row.get("inference_time_us") or "").strip()
            if inf_str != "":
                waktu_us.append(float(inf_str))

            act_str = (row.get("actual_label") or "").strip()
            pred_str = (row.get("predicted_label") or "").strip()
            if act_str not in ("", "-1") and pred_str != "":
                act = int(act_str)
                pred = int(pred_str)
                pasangan_label.append((act, pred))
                kelas_set.update([act, pred])
        elif st == "timeout_no_response":
            respons_hilang += 1
            gagal += 1
        elif st == "serial_disconnected":
            terputus += 1
            gagal += 1
        else:
            gagal += 1
            if st in status_invalid_set:
                tidak_valid += 1

    daftar_kelas = sorted(kelas_set)
    confusion_matrix: dict[int, dict[int, int]] = {
        a: {p: 0 for p in daftar_kelas} for a in daftar_kelas
    }
    benar = 0
    for act, pred in pasangan_label:
        confusion_matrix[act][pred] += 1
        if act == pred:
            benar += 1

    akurasi = (benar / len(pasangan_label)) if pasangan_label else None

    stat_waktu: dict[str, float] | None = None
    if waktu_us:
        s = sorted(waktu_us)
        stat_waktu = {
            "min_us": s[0],
            "median_us": _persentil(s, 50.0),
            "p95_us": _persentil(s, 95.0),
            "maks_us": s[-1],
            "rata_rata_us": statistics.fmean(s),
        }

    ringkasan: dict[str, object] = {
        "status": "SELESAI_DIANALISIS",
        "jumlah_sampel_tercatat": total_baris,
        "jumlah_sampel_diproses": diproses,
        "jumlah_sampel_gagal": gagal,
        "jumlah_sampel_tidak_valid": tidak_valid,
        "jumlah_respons_hilang": respons_hilang,
        "jumlah_putus_koneksi": terputus,
        "jumlah_out_of_order": out_of_order,
        "jumlah_restart_perangkat": restart_terdeteksi,
        "akurasi_replay_tambahan": akurasi,
        "jumlah_berlabel_valid": len(pasangan_label),
        "daftar_kelas": daftar_kelas,
        "confusion_matrix": confusion_matrix if daftar_kelas else None,
        "statistik_waktu_inferensi_us": stat_waktu,
    }
    return 0, ringkasan


def render_markdown_ringkasan(hasil: dict[str, object]) -> str:
    if hasil.get("status") == "BELUM_DIUJI":
        return (
            "# Ringkasan Pengujian Replay Dataset D2 (Chapter 8)\n\n"
            "**Status Pengujian Perangkat Keras:** `BELUM_DIUJI`\n\n"
            f"{hasil.get('pesan')}\n"
        )

    lines = [
        "# Ringkasan Pengujian Replay Dataset D2 (Chapter 8)",
        "",
        f"- **Jumlah sampel tercatat:** `{hasil['jumlah_sampel_tercatat']}`",
        f"- **Jumlah sampel berhasil diproses ESP32-S3:** `{hasil['jumlah_sampel_diproses']}`",
        f"- **Jumlah sampel gagal total:** `{hasil['jumlah_sampel_gagal']}`",
        f"- **Jumlah sampel input tidak valid (NACK):** `{hasil['jumlah_sampel_tidak_valid']}`",
        f"- **Jumlah respons hilang (timeout):** `{hasil['jumlah_respons_hilang']}`",
        f"- **Kejadian putus koneksi serial:** `{hasil['jumlah_putus_koneksi']}`",
        f"- **Sampel urutan melompat (out-of-order):** `{hasil['jumlah_out_of_order']}`",
        f"- **Deteksi restart ESP32-S3:** `{hasil['jumlah_restart_perangkat']}`",
    ]

    ak = hasil.get("akurasi_replay_tambahan")
    if isinstance(ak, float):
        lines.append(
            f"- **Akurasi hasil replay (metrik verifikasi tambahan):** `{ak * 100:.2f}%` "
            f"(`{hasil['jumlah_berlabel_valid']}` sampel berlabel)"
        )

    sw = hasil.get("statistik_waktu_inferensi_us")
    if isinstance(sw, dict):
        lines.extend(
            [
                "",
                "## Statistik Waktu Inferensi pada ESP32-S3",
                f"- Minimum: `{sw['min_us']:.2f} us`",
                f"- Median: `{sw['median_us']:.2f} us`",
                f"- p95: `{sw['p95_us']:.2f} us`",
                f"- Maksimum: `{sw['maks_us']:.2f} us`",
                f"- Rata-rata: `{sw['rata_rata_us']:.2f} us`",
            ]
        )

    cm = hasil.get("confusion_matrix")
    kelas = hasil.get("daftar_kelas")
    if isinstance(cm, dict) and isinstance(kelas, list) and kelas:
        lines.extend(["", "## Confusion Matrix (Baris = Label Aktual, Kolom = Prediksi ESP32-S3)", ""])
        hdr = "| Aktual \\ Prediksi | " + " | ".join(str(k) for k in kelas) + " |"
        sep = "|---|" + "|".join("---" for _ in kelas) + "|"
        lines.extend([hdr, sep])
        for a in kelas:
            row_vals = " | ".join(str(cm[a][p]) for p in kelas)
            lines.append(f"| **{a}** | {row_vals} |")

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Analisis statistik, ketahanan, dan confusion matrix dari hasil/replay/replay_hasil.csv."
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=Path("hasil/replay/replay_hasil.csv"),
        help="Path berkas CSV hasil replay (default: hasil/replay/replay_hasil.csv).",
    )
    parser.add_argument(
        "--md-out",
        type=Path,
        help="Opsional: tulis laporan ringkasan berformat Markdown.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Opsional: tulis ringkasan berformat JSON.",
    )
    args = parser.parse_args()

    try:
        kode, hasil = analisis_berkas_replay(args.csv)
    except (OSError, ValueError) as exc:
        print(f"[GALAT ANALISIS] {exc}", file=sys.stderr)
        return 1

    teks_md = render_markdown_ringkasan(hasil)
    print(teks_md)

    if args.md_out is not None:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(teks_md, encoding="utf-8", newline="\n")

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(hasil, indent=2), encoding="utf-8", newline="\n")

    return 0 if kode in (0, 2) else 1


if __name__ == "__main__":
    sys.exit(main())

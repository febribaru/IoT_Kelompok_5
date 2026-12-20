#!/usr/bin/env python3
"""Skrip analisis statistik waktu inferensi >= 1.000 pengulangan ESP32-S3 (Chapter 7).

Membaca `hasil/waktu_inferensi.csv` hasil tangkapan serial perangkat keras ESP32-S3,
memvalidasi minimal 1.000 pengulangan, memisahkan kondisi cache dingin vs panas,
menghitung median, persentil ke-95 (p95), maksimum, minimum, rata-rata, dan simpangan baku,
serta dapat mengekspor ringkasan JSON siap-grafik untuk laporan statistik Chapter 12.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
import tempfile
from pathlib import Path

MIN_PENGULANGAN_WAJIB = 1000
BATAS_MAKS_WAKTU_US = 10_000.0  # 10 ms = 10.000 mikrodetik


def persentil_linier(terurut: list[float], p: float) -> float:
    """Menghitung persentil p (0..100) dengan interpolasi linier (konsisten dengan firmware Rust)."""
    if not terurut:
        raise ValueError("Data kosong.")
    n = len(terurut)
    if n == 1:
        return terurut[0]
    pos = (p / 100.0) * (n - 1)
    bawah = int(math.floor(pos))
    atas = min(bawah + 1, n - 1)
    fraksi = pos - bawah
    return terurut[bawah] + fraksi * (terurut[atas] - terurut[bawah])


def _ringkas_kelompok(durasi_us: list[float]) -> dict[str, float | int]:
    s = sorted(durasi_us)
    return {
        "jumlah": len(s),
        "min_us": s[0],
        "median_us": persentil_linier(s, 50.0),
        "p95_us": persentil_linier(s, 95.0),
        "maksimum_us": s[-1],
        "rata_rata_us": statistics.fmean(s),
        "std_us": statistics.stdev(s) if len(s) > 1 else 0.0,
    }


def analisis_csv_waktu(
    path_csv: Path, batas_us: float = BATAS_MAKS_WAKTU_US
) -> tuple[int, dict[str, object]]:
    with path_csv.open("r", encoding="utf-8", newline="") as f:
        baris_bersih = [line for line in f if line.strip() and not line.lstrip().startswith("#")]

    if not baris_bersih:
        return (
            2,
            {
                "status": "BELUM_DIUJI",
                "pesan": "Berkas CSV kosong.",
            },
        )

    rows = list(csv.DictReader(baris_bersih))
    if len(rows) == 0:
        return (
            2,
            {
                "status": "BELUM_DIUJI",
                "pesan": (
                    "hasil/waktu_inferensi.csv masih berupa template kosong (0 baris pengukuran). "
                    "Jangan mengisi dengan angka simulasi; jalankan pengukuran >= 1.000x pada ESP32-S3."
                ),
            },
        )

    if len(rows) < MIN_PENGULANGAN_WAJIB:
        raise ValueError(
            f"Jumlah pengukuran ({len(rows)}) kurang dari syarat minimum Chapter 7 ({MIN_PENGULANGAN_WAJIB} kali)."
        )

    semua_us: list[float] = []
    dingin_us: list[float] = []
    panas_us: list[float] = []
    frekuensi_set: set[int] = set()

    for idx, row in enumerate(rows):
        dur = float(row["durasi_us"])
        clk = int(row["frekuensi_clock_mhz"])
        cache = row["kondisi_cache"].strip().lower()
        if not math.isfinite(dur) or dur < 0.0:
            raise ValueError(f"Baris ke-{idx + 1}: durasi_us tidak valid ({dur}).")
        if clk <= 0:
            raise ValueError(f"Baris ke-{idx + 1}: frekuensi_clock_mhz tidak valid ({clk}).")
        semua_us.append(dur)
        frekuensi_set.add(clk)
        if cache in ("dingin", "cold"):
            dingin_us.append(dur)
        elif cache in ("panas", "warm"):
            panas_us.append(dur)
        else:
            raise ValueError(
                f"Baris ke-{idx + 1}: kondisi_cache '{cache}' tidak dikenali (gunakan 'dingin' atau 'panas')."
            )

    utama = _ringkas_kelompok(semua_us)
    lulus_batas = float(utama["maksimum_us"]) <= batas_us

    hasil: dict[str, object] = {
        "status": "LULUS" if lulus_batas else "MELEBIHI_ANGGARAN_WAKTU",
        "batas_waktu_us": batas_us,
        "frekuensi_clock_mhz": sorted(frekuensi_set),
        "keseluruhan": utama,
        "cache_dingin": _ringkas_kelompok(dingin_us) if dingin_us else None,
        "cache_panas": _ringkas_kelompok(panas_us) if panas_us else None,
    }
    return (0 if lulus_batas else 1, hasil)


def jalankan_self_test() -> int:
    with tempfile.TemporaryDirectory() as tmpdir:
        p = Path(tmpdir) / "waktu.csv"
        lines = ["nomor_pengulangan,durasi_us,frekuensi_clock_mhz,kondisi_cache\n"]
        lines.append("1,420,240,dingin\n")
        for i in range(2, 1001):
            lines.append(f"{i},{180 + (i % 20)},240,panas\n")
        p.write_text("".join(lines), encoding="utf-8")

        kode, hasil = analisis_csv_waktu(p)
        if kode != 0 or hasil["status"] != "LULUS":
            print(f"[GAGAL] Self-test analisis_waktu_inferensi.py gagal: {hasil}", file=sys.stderr)
            return 1

    print("[LULUS] Self-test analisis_waktu_inferensi.py berhasil (1.000 baris sementara terverifikasi).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Hitung statistik median, p95, dan maksimum dari hasil/waktu_inferensi.csv (>= 1.000 ulang)."
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=Path("hasil/waktu_inferensi.csv"),
        help="Path CSV hasil pengukuran waktu inferensi (default: hasil/waktu_inferensi.csv).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Opsional: simpan ringkasan statistik ke berkas JSON untuk pembuatan grafik Chapter 12.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Jalankan self-test internal pada direktori sementara.",
    )
    args = parser.parse_args()

    if args.self_test:
        return jalankan_self_test()

    if not args.csv.is_file():
        print(f"[GALAT] File CSV tidak ditemukan: {args.csv}", file=sys.stderr)
        return 1

    try:
        kode, hasil = analisis_csv_waktu(args.csv)
    except (KeyError, ValueError) as exc:
        print(f"[GALAT VALIDASI] {exc}", file=sys.stderr)
        return 1

    if kode == 2:
        print(f"[STATUS: {hasil['status']}] {hasil['pesan']}")
        return 0

    utama = hasil["keseluruhan"]
    assert isinstance(utama, dict)
    print("=== STATISTIK WAKTU INFERENSI ESP32-S3 ===")
    print(f"Status Anggaran Waktu : {hasil['status']} (batas <= {hasil['batas_waktu_us']:.1f} us)")
    print(f"Frekuensi Clock CPU   : {hasil['frekuensi_clock_mhz']} MHz")
    print(f"Jumlah Pengulangan    : {utama['jumlah']}")
    print(f"Minimum               : {utama['min_us']:.2f} us ({utama['min_us'] / 1000.0:.4f} ms)")
    print(f"Median (p50)          : {utama['median_us']:.2f} us ({utama['median_us'] / 1000.0:.4f} ms)")
    print(f"Persentil ke-95 (p95) : {utama['p95_us']:.2f} us ({utama['p95_us'] / 1000.0:.4f} ms)")
    print(f"Maksimum              : {utama['maksimum_us']:.2f} us ({utama['maksimum_us'] / 1000.0:.4f} ms)")
    print(f"Rata-rata +/- Std     : {utama['rata_rata_us']:.2f} +/- {utama['std_us']:.2f} us")

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(hasil, indent=2), encoding="utf-8")
        print(f"[INFO] Ringkasan JSON ditulis ke {args.json_out}")

    return kode


if __name__ == "__main__":
    sys.exit(main())

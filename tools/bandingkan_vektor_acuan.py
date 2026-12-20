#!/usr/bin/env python3
"""Skrip pembanding otomatis >= 100 vektor acuan Python vs ESP32-S3 (Chapter 7).

Membandingkan:
- `hasil/vektor_acuan.csv` (keluaran referensi Python pada set uji Putra)
- `hasil/uji_acuan_papan.csv` (keluaran aktual papan ESP32-S3 tanpa Wi-Fi)

Ambang toleransi ditetapkan SEBELUM pengujian (pre-registered tolerance):
1. `int8_sim` (Python simulasi kuantisasi INT8 vs ESP32-S3 INT8):
   - Selisih skor maksimum <= 1e-4
   - Selisih skor rata-rata <= 2e-5
   - Ketidaksepakatan label = 0 (0,0%)
2. `int8_vs_fp32` (Python FP32 presisi penuh vs ESP32-S3 INT8):
   - Selisih skor/probabilitas maksimum <= 0.05
   - Selisih skor/probabilitas rata-rata <= 0.015
   - Ketidaksepakatan label <= 2% (maks. 2 dari 100 vektor di dekat batas keputusan)
3. `fp32` (Python FP32 vs ESP32-S3 FP32):
   - Selisih skor maksimum <= 1e-5
   - Selisih skor rata-rata <= 1e-6
   - Ketidaksepakatan label = 0 (0,0%)
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

MIN_VEKTOR_WAJIB = 100


@dataclass(frozen=True)
class AmbangToleransi:
    nama_mode: str
    maks_selisih_skor: float
    maks_rata_selisih_skor: float
    maks_rasio_beda_label: float


AMBANG_BAKU: dict[str, AmbangToleransi] = {
    "int8_sim": AmbangToleransi("int8_sim", 1e-4, 2e-5, 0.0),
    "int8_vs_fp32": AmbangToleransi("int8_vs_fp32", 0.05, 0.015, 0.02),
    "fp32": AmbangToleransi("fp32", 1e-5, 1e-6, 0.0),
}


def _baca_csv_acuan(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        baris_bersih = [line for line in f if line.strip() and not line.lstrip().startswith("#")]
    if not baris_bersih:
        return []
    reader = csv.DictReader(baris_bersih)
    return list(reader)


def _ambil_vektor_skor(row: dict[str, str], jumlah_kelas: int) -> list[float]:
    skor: list[float] = []
    for c in range(jumlah_kelas):
        kunci = f"s{c}"
        if kunci not in row or row[kunci] == "":
            raise ValueError(f"Kolom skor '{kunci}' tidak ditemukan pada sample_id={row.get('sample_id')}.")
        val = float(row[kunci])
        if not math.isfinite(val):
            raise ValueError(f"Nilai skor '{kunci}' non-finite pada sample_id={row.get('sample_id')}.")
        skor.append(val)
    return skor


def evaluasi_perbandingan(
    path_python: Path,
    path_papan: Path,
    jumlah_kelas: int,
    ambang: AmbangToleransi,
    izinkan_kurang_100: bool = False,
) -> tuple[int, dict[str, object]]:
    rows_py = _baca_csv_acuan(path_python)
    rows_hw = _baca_csv_acuan(path_papan)

    if len(rows_py) == 0 or len(rows_hw) == 0:
        return (
            2,
            {
                "status": "BELUM_DIUJI",
                "pesan": (
                    "Berkas CSV masih berupa template kosong (0 baris data). "
                    "Menunggu artefak model dari PIC Putra dan eksekusi pada papan ESP32-S3."
                ),
                "baris_python": len(rows_py),
                "baris_papan": len(rows_hw),
            },
        )

    if len(rows_py) != len(rows_hw):
        raise ValueError(
            f"Jumlah baris tidak sama: Python={len(rows_py)} vs ESP32-S3={len(rows_hw)}."
        )

    n = len(rows_py)
    if not izinkan_kurang_100 and n < MIN_VEKTOR_WAJIB:
        raise ValueError(
            f"Jumlah vektor ({n}) kurang dari syarat minimum Chapter 7 ({MIN_VEKTOR_WAJIB} vektor)."
        )

    selisih_semua: list[float] = []
    maks_per_kelas = [0.0 for _ in range(jumlah_kelas)]
    jumlah_beda_label = 0
    kategori_tercakup: set[str] = set()

    for idx, (rpy, rhw) in enumerate(zip(rows_py, rows_hw)):
        sid_py = rpy.get("sample_id", "").strip()
        sid_hw = rhw.get("sample_id", "").strip()
        if sid_py != sid_hw:
            raise ValueError(f"Baris ke-{idx + 1}: sample_id berbeda (Python={sid_py}, Papan={sid_hw}).")

        kat = rpy.get("kategori_vektor", "").strip()
        if kat:
            kategori_tercakup.add(kat)

        lbl_py = int(rpy["pred_label"])
        lbl_hw = int(rhw["pred_label"])
        if lbl_py != lbl_hw:
            jumlah_beda_label += 1

        skor_py = _ambil_vektor_skor(rpy, jumlah_kelas)
        skor_hw = _ambil_vektor_skor(rhw, jumlah_kelas)
        for c in range(jumlah_kelas):
            diff = abs(skor_py[c] - skor_hw[c])
            selisih_semua.append(diff)
            if diff > maks_per_kelas[c]:
                maks_per_kelas[c] = diff

    maks_diff = max(selisih_semua) if selisih_semua else 0.0
    rata_diff = sum(selisih_semua) / len(selisih_semua) if selisih_semua else 0.0
    rasio_beda_label = jumlah_beda_label / n

    lulus = (
        maks_diff <= ambang.maks_selisih_skor
        and rata_diff <= ambang.maks_rata_selisih_skor
        and rasio_beda_label <= ambang.maks_rasio_beda_label
    )

    ringkasan: dict[str, object] = {
        "status": "LULUS" if lulus else "TIDAK_LULUS",
        "mode_toleransi": ambang.nama_mode,
        "jumlah_vektor": n,
        "jumlah_kelas": jumlah_kelas,
        "maks_selisih_skor": maks_diff,
        "batas_maks_selisih_skor": ambang.maks_selisih_skor,
        "rata_rata_selisih_skor": rata_diff,
        "batas_rata_selisih_skor": ambang.maks_rata_selisih_skor,
        "jumlah_ketidaksepakatan_label": jumlah_beda_label,
        "rasio_ketidaksepakatan_label": rasio_beda_label,
        "batas_rasio_beda_label": ambang.maks_rasio_beda_label,
        "maks_selisih_per_kelas": maks_per_kelas,
        "kategori_vektor_terdeteksi": sorted(kategori_tercakup),
    }
    return (0 if lulus else 1, ringkasan)


def jalankan_self_test() -> int:
    """Menguji logika pembanding menggunakan 100 vektor sintetis sementara di direktori temp."""
    with tempfile.TemporaryDirectory() as tmpdir:
        p_py = Path(tmpdir) / "py.csv"
        p_hw = Path(tmpdir) / "hw.csv"
        header = "sample_id,batch_id,true_label,kategori_vektor,pred_index,pred_label,max_score,s0,s1,s2,s3,s4,s5\n"
        baris_py = [header]
        baris_hw = [header]
        for i in range(100):
            kat = "min_fitur" if i == 0 else ("maks_fitur" if i == 1 else ("kelas_jarang" if i == 2 else "uji_reguler"))
            baris_py.append(f"{i+1},1,2,{kat},1,2,0.800000,0.050000,0.800000,0.050000,0.040000,0.030000,0.030000\n")
            baris_hw.append(f"{i+1},1,2,{kat},1,2,0.800010,0.050000,0.800010,0.049990,0.040000,0.030000,0.030000\n")
        p_py.write_text("".join(baris_py), encoding="utf-8")
        p_hw.write_text("".join(baris_hw), encoding="utf-8")

        kode, hasil = evaluasi_perbandingan(p_py, p_hw, 6, AMBANG_BAKU["int8_sim"])
        if kode != 0 or hasil["status"] != "LULUS":
            print(f"[GAGAL] Self-test bandingkan_vektor_acuan.py gagal: {hasil}", file=sys.stderr)
            return 1

    print("[LULUS] Self-test bandingkan_vektor_acuan.py berhasil (100 vektor sementara terverifikasi).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Bandingkan keluaran >= 100 vektor acuan Python vs papan ESP32-S3."
    )
    parser.add_argument(
        "--python-csv",
        type=Path,
        default=Path("hasil/vektor_acuan.csv"),
        help="Path CSV referensi Python (default: hasil/vektor_acuan.csv).",
    )
    parser.add_argument(
        "--board-csv",
        type=Path,
        default=Path("hasil/uji_acuan_papan.csv"),
        help="Path CSV hasil uji papan ESP32-S3 (default: hasil/uji_acuan_papan.csv).",
    )
    parser.add_argument(
        "--jumlah-kelas",
        type=int,
        default=6,
        help="Jumlah kelas skor s0..s{K-1} yang dibandingkan (default: 6 untuk Dataset D2).",
    )
    parser.add_argument(
        "--mode",
        choices=sorted(AMBANG_BAKU.keys()),
        default="int8_sim",
        help="Profil ambang toleransi pra-pengujian (default: int8_sim).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Jalankan self-test internal pada direktori sementara.",
    )
    args = parser.parse_args()

    if args.self_test:
        return jalankan_self_test()

    if not args.python_csv.is_file() or not args.board_csv.is_file():
        print(
            f"[GALAT] File CSV tidak ditemukan ({args.python_csv} atau {args.board_csv}).",
            file=sys.stderr,
        )
        return 1

    try:
        kode, hasil = evaluasi_perbandingan(
            args.python_csv, args.board_csv, args.jumlah_kelas, AMBANG_BAKU[args.mode]
        )
    except ValueError as exc:
        print(f"[GALAT VALIDASI] {exc}", file=sys.stderr)
        return 1

    if kode == 2:
        print(f"[STATUS: {hasil['status']}] {hasil['pesan']}")
        return 0

    print("=== HASIL PERBANDINGAN VEKTOR ACUAN PYTHON VS ESP32-S3 ===")
    print(f"Status                    : {hasil['status']} (mode: {hasil['mode_toleransi']})")
    print(f"Jumlah vektor diuji       : {hasil['jumlah_vektor']}")
    print(
        f"Selisih skor maksimum     : {hasil['maks_selisih_skor']:.8f} "
        f"(ambang <= {hasil['batas_maks_selisih_skor']:.8f})"
    )
    print(
        f"Selisih skor rata-rata    : {hasil['rata_rata_selisih_skor']:.8f} "
        f"(ambang <= {hasil['batas_rata_selisih_skor']:.8f})"
    )
    print(
        f"Ketidaksepakatan label    : {hasil['jumlah_ketidaksepakatan_label']} "
        f"({hasil['rasio_ketidaksepakatan_label'] * 100:.2f}%, ambang <= {hasil['batas_rasio_beda_label'] * 100:.2f}%)"
    )
    if hasil["kategori_vektor_terdeteksi"]:
        print(f"Kategori vektor tercakup  : {', '.join(hasil['kategori_vektor_terdeteksi'])}")
    return kode


if __name__ == "__main__":
    sys.exit(main())

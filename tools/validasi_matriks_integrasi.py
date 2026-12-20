#!/usr/bin/env python3
"""Validator kelengkapan matriks pengujian integrasi I1–I6 (Chapter 13).

Memeriksa:
1. Kelengkapan seluruh 17 kolom wajib pada `matriks_pengujian_integrasi.csv`.
2. Keberadaan keenam Test ID wajib (`I1`, `I2`, `I3`, `I4`, `I5`, `I6`).
3. Validitas nilai kolom `status` terhadap daftar status resmi Chapter 13.
4. Keberadaan berkas yang dirujuk oleh kolom `file_bukti` di dalam repository.
5. Menolak baris berstatus `PASS` atau `FAIL` yang tidak memiliki `tanggal_pengujian`,
   `hasil`, atau `file_bukti` nyata.

Penting: Validator ini bersifat read-only dan TIDAK PERNAH otomatis mengubah status menjadi `PASS`.
"""

from __future__ import annotations

import argparse
import csv
import sys
import tempfile
from pathlib import Path

REQUIRED_COLUMNS = [
    "test_id",
    "nama_pengujian",
    "tujuan",
    "PIC_5A",
    "PIC_5C",
    "prerequisite",
    "status",
    "tanggal_pengujian",
    "device_id",
    "firmware_version",
    "firmware_sha256",
    "contract_version",
    "file_bukti",
    "hasil",
    "temuan",
    "tindak_lanjut",
    "verifier",
]

REQUIRED_TEST_IDS = ["I1", "I2", "I3", "I4", "I5", "I6"]

ALLOWED_STATUSES = {
    "NOT_STARTED",
    "IN_PROGRESS",
    "BLOCKED",
    "READY",
    "RUNNING",
    "PASS",
    "FAIL",
    "NEEDS_APPROVAL",
}


def validasi_matriks(csv_path: Path, repo_root: Path) -> list[str]:
    """Mengembalikan daftar pesan kesalahan (kosong jika valid)."""
    errors: list[str] = []
    if not csv_path.is_file():
        return [f"Berkas matriks tidak ditemukan: {csv_path}"]

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            return ["Header CSV tidak ditemukan."]

        missing_cols = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
        if missing_cols:
            errors.append(f"Kolom wajib hilang: {', '.join(missing_cols)}")

        rows = list(reader)

    if not rows:
        errors.append("Matriks tidak memiliki baris pengujian.")
        return errors

    seen_ids: set[str] = set()
    for idx, row in enumerate(rows, start=2):
        tid = (row.get("test_id") or "").strip()
        status = (row.get("status") or "").strip()
        bukti_raw = (row.get("file_bukti") or "").strip()
        tanggal = (row.get("tanggal_pengujian") or "").strip()
        hasil = (row.get("hasil") or "").strip()

        if not tid:
            errors.append(f"Baris {idx}: test_id kosong.")
            continue
        seen_ids.add(tid)

        if status not in ALLOWED_STATUSES:
            errors.append(f"Baris {idx} ({tid}): status '{status}' tidak valid.")

        if bukti_raw:
            for item in [p.strip() for p in bukti_raw.split(";") if p.strip()]:
                if not (repo_root / item).exists():
                    errors.append(f"Baris {idx} ({tid}): file_bukti tidak ditemukan -> {item}")
        else:
            errors.append(f"Baris {idx} ({tid}): kolom file_bukti kosong.")

        if status in ("PASS", "FAIL"):
            if not tanggal:
                errors.append(f"Baris {idx} ({tid}): status {status} wajib mencantumkan tanggal_pengujian.")
            if not hasil:
                errors.append(f"Baris {idx} ({tid}): status {status} wajib mencantumkan hasil.")
            if not bukti_raw:
                errors.append(f"Baris {idx} ({tid}): status {status} wajib mencantumkan file_bukti.")

    for req_id in REQUIRED_TEST_IDS:
        if req_id not in seen_ids:
            errors.append(f"Test ID wajib tidak ditemukan: {req_id}")

    return errors


def jalankan_self_test() -> int:
    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        evidence = root / "berita_acara_I1.md"
        evidence.write_text("# template\n", encoding="utf-8")

        csv_ok = root / "ok.csv"
        with csv_ok.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=REQUIRED_COLUMNS)
            w.writeheader()
            for tid in REQUIRED_TEST_IDS:
                w.writerow(
                    {
                        "test_id": tid,
                        "nama_pengujian": f"Uji {tid}",
                        "tujuan": "Tujuan",
                        "PIC_5A": "Febri",
                        "PIC_5C": "Boy",
                        "prerequisite": "Prasyarat",
                        "status": "BLOCKED",
                        "file_bukti": "berita_acara_I1.md",
                    }
                )
        errs_ok = validasi_matriks(csv_ok, root)
        if errs_ok:
            print(f"[GAGAL] Self-test seharusnya lulus: {errs_ok}", file=sys.stderr)
            return 1

        # Pastikan PASS tanpa tanggal_pengujian & hasil DITOLAK validator
        csv_bad_pass = root / "bad_pass.csv"
        with csv_bad_pass.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=REQUIRED_COLUMNS)
            w.writeheader()
            for tid in REQUIRED_TEST_IDS:
                w.writerow(
                    {
                        "test_id": tid,
                        "nama_pengujian": f"Uji {tid}",
                        "tujuan": "Tujuan",
                        "PIC_5A": "Febri",
                        "PIC_5C": "Boy",
                        "prerequisite": "Prasyarat",
                        "status": "PASS" if tid == "I1" else "BLOCKED",
                        "file_bukti": "berita_acara_I1.md",
                    }
                )
        errs_bad = validasi_matriks(csv_bad_pass, root)
        if not errs_bad:
            print("[GAGAL] Self-test gagal menolak status PASS tanpa tanggal/hasil!", file=sys.stderr)
            return 1

    print("[LULUS] Self-test validasi_matriks_integrasi.py berhasil.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validasi kelengkapan kolom, status, dan referensi file_bukti matriks Chapter 13."
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=Path("docs/chapters/CH13_Uji_Integrasi/hasil_integrasi/matriks_pengujian_integrasi.csv"),
        help="Path file matriks_pengujian_integrasi.csv.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Path root repository untuk memverifikasi file_bukti.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Jalankan uji internal validator pada direktori sementara.",
    )
    args = parser.parse_args()

    if args.self_test:
        return jalankan_self_test()

    errors = validasi_matriks(args.csv, args.repo_root.resolve())
    if errors:
        print(f"[VALIDASI GAGAL] Ditemukan {len(errors)} masalah pada {args.csv}:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    with args.csv.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    print(f"[VALIDASI LULUS] {args.csv} valid ({len(rows)} baris pengujian I1–I6):")
    for r in rows:
        print(f"  - {r['test_id']}: {r['status']} | bukti={r['file_bukti']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

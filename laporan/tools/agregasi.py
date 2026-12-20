#!/usr/bin/env python3
"""Skrip agregasi data SQLite/CSV menjadi berkas .dat untuk gnuplot (CH12)."""

import argparse
import csv
import sqlite3
from pathlib import Path


AKAR_PROYEK = Path(__file__).resolve().parents[2]
DEFAULT_DB = AKAR_PROYEK / "cloud" / "database" / "iot5_platform.db"
DIR_QUERY = AKAR_PROYEK / "laporan" / "query"
DIR_DAT = AKAR_PROYEK / "hasil" / "dat"


def jalankan_query_ke_dat(conn: sqlite3.Connection, sql_path: Path, dat_path: Path) -> int:
    """Jalankan satu berkas SQL dan simpan hasilnya sebagai berkas .dat (tab-separated)."""
    sql = sql_path.read_text(encoding="utf-8")
    cur = conn.execute(sql)
    kolom = [desc[0] for desc in cur.description] if cur.description else []
    baris = cur.fetchall()

    dat_path.parent.mkdir(parents=True, exist_ok=True)
    with dat_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        if kolom:
            writer.writerow([f"# {kolom[0]}"] + kolom[1:])
        writer.writerows(baris)
    return len(baris)


def main() -> None:
    parser = argparse.ArgumentParser(description="Agregasi SQLite ke berkas .dat untuk gnuplot.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path ke iot5_platform.db")
    parser.add_argument("--out", type=Path, default=DIR_DAT, help="Direktori keluaran .dat")
    args = parser.parse_args()

    if not args.db.exists():
        raise FileNotFoundError(f"Basis data tidak ditemukan: {args.db}")

    pemetaan = {
        "01_kesehatan_penerimaan.sql": "penerimaan.dat",
        "02_ketersediaan_perangkat.sql": "ketersediaan.dat",
        "03_sebaran_inferensi.sql": "sebaran_inferensi.dat",
        "04_latensi_ujung_ke_ujung.sql": "latensi_cdf.dat",
        "05_kampanye_ota.sql": "ota_timeline.dat",
        "06_pembandingan_perangkat.sql": "pembandingan_perangkat.dat",
    }

    with sqlite3.connect(args.db) as conn:
        for sql_nama, dat_nama in pemetaan.items():
            sql_path = DIR_QUERY / sql_nama
            if sql_path.exists():
                n = jalankan_query_ke_dat(conn, sql_path, args.out / dat_nama)
                print(f"[OK] {dat_nama}: {n} baris")
            else:
                print(f"[SKIP] {sql_nama} tidak ditemukan")


if __name__ == "__main__":
    main()

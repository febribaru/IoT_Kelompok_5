#!/usr/bin/env python3
"""Penghasil hasil/stat.json lengkap dengan hash SHA-256 (CH12)."""

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


AKAR_PROYEK = Path(__file__).resolve().parents[2]
DEFAULT_DB = AKAR_PROYEK / "cloud" / "database" / "iot5_platform.db"
DEFAULT_OUT = AKAR_PROYEK / "hasil" / "stat.json"


def hitung_sha256(path: Path) -> str:
    """Hitung hash SHA-256 dari sebuah berkas."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for blok in iter(lambda: f.read(65536), b""):
            h.update(blok)
    return h.hexdigest()


def kumpulkan_statistik(conn: sqlite3.Connection) -> dict:
    """Kumpulkan ringkasan statistik wajib (synthetic = 0)."""
    cur = conn.cursor()

    penerimaan = cur.execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'diterima' THEN 1 ELSE 0 END) AS diterima,
            SUM(CASE WHEN status = 'ditolak' THEN 1 ELSE 0 END) AS ditolak,
            SUM(CASE WHEN status = 'duplikat' THEN 1 ELSE 0 END) AS duplikat
        FROM audit_penerimaan
        WHERE synthetic = 0
        """
    ).fetchone()

    inferensi = cur.execute(
        """
        SELECT
            COUNT(*) AS total,
            ROUND(AVG(latensi_inferensi_us) / 1000.0, 3) AS rata_latensi_inferensi_ms,
            ROUND(AVG(latensi_ujung_ms), 3) AS rata_latensi_ujung_ms,
            ROUND(MIN(latensi_ujung_ms), 3) AS min_latensi_ujung_ms,
            ROUND(MAX(latensi_ujung_ms), 3) AS max_latensi_ujung_ms
        FROM telemetri_inference
        WHERE synthetic = 0 AND di_luar_rentang = 0
        """
    ).fetchone()

    ota = cur.execute(
        """
        SELECT
            COUNT(DISTINCT campaign_id) AS total_kampanye,
            SUM(CASE WHEN state = 'ACTIVATED' THEN 1 ELSE 0 END) AS berhasil_aktivasi,
            SUM(CASE WHEN state = 'ROLLED_BACK' THEN 1 ELSE 0 END) AS rollback
        FROM kampanye_ota
        WHERE synthetic = 0
        """
    ).fetchone()

    return {
        "penerimaan": {
            "total": penerimaan[0] or 0,
            "diterima": penerimaan[1] or 0,
            "ditolak": penerimaan[2] or 0,
            "duplikat": penerimaan[3] or 0,
        },
        "inferensi": {
            "total": inferensi[0] or 0,
            "rata_latensi_inferensi_ms": inferensi[1] or 0.0,
            "rata_latensi_ujung_ms": inferensi[2] or 0.0,
            "min_latensi_ujung_ms": inferensi[3] or 0.0,
            "max_latensi_ujung_ms": inferensi[4] or 0.0,
        },
        "ota": {
            "total_kampanye": ota[0] or 0,
            "berhasil_aktivasi": ota[1] or 0,
            "rollback": ota[2] or 0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Bangkitkan hasil/stat.json dengan SHA-256.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path ke iot5_platform.db")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Path keluaran stat.json")
    args = parser.parse_args()

    if not args.db.exists():
        raise FileNotFoundError(f"Basis data tidak ditemukan: {args.db}")

    with sqlite3.connect(args.db) as conn:
        data = kumpulkan_statistik(conn)

    muatan = {
        "dibuat_pada_utc": datetime.now(timezone.utc).isoformat(),
        "sumber_db": str(args.db.name),
        "sumber_db_sha256": hitung_sha256(args.db),
        "filter_wajib": "synthetic = 0 AND di_luar_rentang = 0",
        "statistik": data,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    teks_json = json.dumps(muatan, indent=2, ensure_ascii=False)
    args.out.write_text(teks_json + "\n", encoding="utf-8")

    sha_out = args.out.with_suffix(".json.sha256")
    sha_nilai = hitung_sha256(args.out)
    sha_out.write_text(f"{sha_nilai}  {args.out.name}\n", encoding="utf-8")
    print(f"[OK] {args.out} (SHA-256: {sha_nilai})")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
tests/cloud/benchmark_query_db.py — Uji Kinerja Kueri Agregasi Berjendela Waktu (T-DB-03)

Membuat basis data SQLite sementara berisi N baris sintetis (`synthetic=0` hanya di DB sementara
agar indeks penyaring laporan ikut teruji), lalu mengukur waktu eksekusi kueri agregasi pada
`cloud/database/contoh_kueri_agregasi.sql`.

CATATAN INTEGRITAS:
Data dibangkitkan secara sintetis di direktori sementara dan langsung dihapus setelah selesai.
Hasil ini hanya menguji kinerja indeks/kueri lokal (host), bukan hasil sesi replay I2–I4 nyata.
"""

import argparse
import sqlite3
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SQL_SCHEMA = ROOT / "cloud" / "database" / "skema.sql"
SQL_QUERIES = ROOT / "cloud" / "database" / "contoh_kueri_agregasi.sql"


def seed_temp_db(db_path: Path, n_rows: int):
    conn = sqlite3.connect(str(db_path))
    conn.executescript(SQL_SCHEMA.read_text(encoding="utf-8"))
    base = datetime(2026, 12, 20, 8, 0, 0, tzinfo=timezone.utc)
    labels = ["etanol", "etilena", "amonia", "asetaldehida", "aseton", "toluena"]

    conn.execute(
        "INSERT OR IGNORE INTO perangkat VALUES ('esp32s3-kel5-01', 'k5', 'ESP32-S3 #1', ?)",
        (base.strftime("%Y-%m-%dT%H:%M:%SZ"),),
    )

    inf_batch = []
    aud_batch = []
    for i in range(n_rows):
        ts = (base + timedelta(seconds=i)).strftime("%Y-%m-%dT%H:%M:%SZ")
        lbl_idx = i % 6
        inf_batch.append(
            (
                "1.0",
                "esp32s3-kel5-01",
                f"bench-{i:06d}",
                ts,
                ts,
                ts,
                1,
                i * 1000,
                "0.1.0",
                "replay",
                0,
                0,
                "P2-D2-v1",
                "0" * 64,
                "klasifikasi",
                labels[lbl_idx],
                lbl_idx,
                "[0.1,0.1,0.1,0.1,0.1,0.5]",
                None,
                None,
                350 + (i % 50),
                12.5 + (i % 20),
                f"D2:batch08:baris{i:05d}",
            )
        )
        aud_batch.append((ts, "esp32s3-kel5-01", "iot5/k5/esp32s3-kel5-01/telemetry/inference", "diterima", 0))

    conn.executemany(
        """INSERT INTO telemetri_inference (
            schema_version, device_id, msg_id, ts_perangkat, ts_terima, ts_efektif,
            ts_sync, uptime_ms, fw_version, mode, synthetic, di_luar_rentang,
            model_id, model_sha256, tugas, label, label_idx, skor_json,
            nilai_json, nilai_satuan, latensi_inferensi_us, latensi_ujung_ms, sumber_cuplikan
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        inf_batch,
    )
    conn.executemany(
        "INSERT INTO audit_penerimaan (ts_terima, device_id, topik, status, synthetic) VALUES (?, ?, ?, ?, ?)",
        aud_batch,
    )
    conn.commit()
    return conn


def split_queries(sql_text: str) -> list[str]:
    stmts = []
    for chunk in sql_text.split(";"):
        lines = [ln for ln in chunk.splitlines() if not ln.strip().startswith("--")]
        q = "\n".join(lines).strip()
        if q:
            stmts.append(q)
    return stmts


def main():
    p = argparse.ArgumentParser(description="Benchmark kueri agregasi SQLite (T-DB-03)")
    p.add_argument("--rows", type=int, default=10000, help="Jumlah baris sintetis di DB sementara")
    args = p.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "bench.db"
        t0 = time.perf_counter()
        conn = seed_temp_db(db_path, args.rows)
        seed_ms = (time.perf_counter() - t0) * 1000.0
        print(f"[T-DB-03] Seed {args.rows} baris sintetis (DB sementara): {seed_ms:.2f} ms")

        queries = split_queries(SQL_QUERIES.read_text(encoding="utf-8"))
        for idx, q in enumerate(queries, 1):
            t1 = time.perf_counter()
            rows = conn.execute(q).fetchall()
            dt_ms = (time.perf_counter() - t1) * 1000.0
            print(f"  Kueri #{idx}: {dt_ms:.2f} ms ({len(rows)} baris keluaran)")
        conn.close()
    print("[LULUS] T-DB-03 benchmark lokal selesai (DB sementara telah dihapus).")


if __name__ == "__main__":
    main()

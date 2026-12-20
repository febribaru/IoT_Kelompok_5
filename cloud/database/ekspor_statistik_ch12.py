#!/usr/bin/env python3
"""
cloud/database/ekspor_statistik_ch12.py — Jembatan Ekspor SQLite → `stat.json` & `.dat` (Boy CH11 → Mel CH12)

Memanfaatkan modul bawaan `sqlite3` Python (tidak memerlukan `sqlite3.exe` terpisah)
untuk mengekspor seluruh 6 kelompok statistik wajib (Tabel 12.1) dari basis data platform
dengan penyaringan integritas wajib:
- `synthetic = 0` (mengecualikan data tiruan/uji sintetis I1)
- `di_luar_rentang = 0` pada statistik inferensi/latensi
- `mode = 'replay'` (konfigurasi Kelompok 5 tanpa mode `live`)
- `ts_sync = 1 AND latensi_ujung_ms IS NOT NULL` pada kelatenan ujung ke ujung (C4)

Keluaran `stat.json` memakai nama kunci yang kompatibel langsung dengan `laporan/tools/bangkit_nilai.py`.
"""

import argparse
import csv
import hashlib
import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DB = ROOT / "cloud" / "database" / "iot5_platform.db"
DEFAULT_OUT_DIR = ROOT / "hasil"
VERSI_PEMBANGKIT = "1.0.0"


def percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    k = (len(sorted_vals) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(sorted_vals[int(k)])
    return float(sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f))


def export_ch12_stats(
    db_path: Path,
    out_dir: Path,
    awal: str | None = None,
    akhir: str | None = None,
) -> dict:
    if not db_path.exists():
        raise FileNotFoundError(f"Basis data tidak ditemukan: {db_path}")

    dat_dir = out_dir / "dat"
    dat_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        # Filter rentang opsional (ISO 8601 string YYYY-MM-DD...)
        def time_clause(col: str) -> tuple[str, list]:
            clauses = []
            params = []
            if awal:
                clauses.append(f"{col} >= ?")
                params.append(awal)
            if akhir:
                # Sertakan seluruh hari akhir jika format hanya tanggal YYYY-MM-DD
                bound = f"{akhir}T23:59:59Z" if len(akhir) == 10 else akhir
                clauses.append(f"{col} <= ?")
                params.append(bound)
            return (" AND " + " AND ".join(clauses)) if clauses else "", params

        # 1. Kesehatan penerimaan (audit_penerimaan, synthetic = 0)
        tc_aud, tp_aud = time_clause("ts_terima")
        aud_rows = conn.execute(
            f"""SELECT strftime('%Y-%m-%dT%H:00:00Z', ts_terima) AS jam_utc,
                       device_id,
                       SUM(CASE WHEN status = 'diterima' THEN 1 ELSE 0 END) AS diterima,
                       SUM(CASE WHEN status = 'ditolak' THEN 1 ELSE 0 END) AS ditolak,
                       SUM(CASE WHEN status = 'duplikat' THEN 1 ELSE 0 END) AS duplikat
                FROM audit_penerimaan
                WHERE synthetic = 0 {tc_aud}
                GROUP BY jam_utc, device_id
                ORDER BY jam_utc, device_id""",
            tp_aud,
        ).fetchall()

        pesan_diterima = sum(int(r["diterima"]) for r in aud_rows)
        pesan_ditolak = sum(int(r["ditolak"]) for r in aud_rows)
        pesan_duplikat = sum(int(r["duplikat"]) for r in aud_rows)
        denom = pesan_diterima + pesan_ditolak
        laju_penolakan = round((pesan_ditolak / denom) * 100.0, 4) if denom > 0 else 0.0

        with open(dat_dir / "penerimaan_waktu.dat", "w", encoding="utf-8") as f:
            f.write("# jam_utc device_id diterima ditolak duplikat\n")
            for r in aud_rows:
                f.write(f"{r['jam_utc']} {r['device_id']} {r['diterima']} {r['ditolak']} {r['duplikat']}\n")

        # 2. Ketersediaan perangkat (kejadian_state_online, synthetic = 0)
        tc_st, tp_st = time_clause("ts_efektif")
        st_rows = conn.execute(
            f"""SELECT device_id,
                       SUM(CASE WHEN status = 'online' THEN 1 ELSE 0 END) AS cnt_online,
                       SUM(CASE WHEN status = 'offline' AND alasan = 'shutdown' THEN 1 ELSE 0 END) AS cnt_shutdown,
                       SUM(CASE WHEN status = 'offline' AND alasan != 'shutdown' THEN 1 ELSE 0 END) AS cnt_will
                FROM kejadian_state_online
                WHERE synthetic = 0 {tc_st}
                GROUP BY device_id
                ORDER BY device_id""",
            tp_st,
        ).fetchall()
        with open(dat_dir / "ketersediaan_perangkat.dat", "w", encoding="utf-8") as f:
            f.write("# device_id online offline_shutdown offline_will\n")
            for r in st_rows:
                f.write(f"{r['device_id']} {r['cnt_online']} {r['cnt_shutdown']} {r['cnt_will']}\n")

        # 3. Sebaran hasil inferensi (telemetri_inference, synthetic = 0, di_luar_rentang = 0, mode = 'replay')
        tc_inf, tp_inf = time_clause("ts_efektif")
        inf_rows = conn.execute(
            f"""SELECT device_id, label, label_idx, COUNT(*) AS frekuensi,
                       AVG(latensi_inferensi_us) AS rata_latensi_inf_us
                FROM telemetri_inference
                WHERE synthetic = 0 AND di_luar_rentang = 0 AND mode = 'replay' {tc_inf}
                GROUP BY device_id, label_idx, label
                ORDER BY device_id, label_idx""",
            tp_inf,
        ).fetchall()
        baris_dipakai = sum(int(r["frekuensi"]) for r in inf_rows)
        baris_dikecualikan = conn.execute(
            f"""SELECT COUNT(*) FROM telemetri_inference
                WHERE (synthetic = 1 OR di_luar_rentang = 1 OR mode != 'replay') {tc_inf}""",
            tp_inf,
        ).fetchone()[0]
        jumlah_perangkat = conn.execute(
            f"""SELECT COUNT(DISTINCT device_id) FROM telemetri_inference
                WHERE synthetic = 0 AND mode = 'replay' {tc_inf}""",
            tp_inf,
        ).fetchone()[0]

        ts_bounds = conn.execute(
            f"""SELECT MIN(ts_efektif) AS mn, MAX(ts_efektif) AS mx FROM telemetri_inference
                WHERE synthetic = 0 AND di_luar_rentang = 0 AND mode = 'replay' {tc_inf}""",
            tp_inf,
        ).fetchone()
        periode_awal = awal or (ts_bounds["mn"][:10] if ts_bounds and ts_bounds["mn"] else "TBA")
        periode_akhir = akhir or (ts_bounds["mx"][:10] if ts_bounds and ts_bounds["mx"] else "TBA")

        with open(dat_dir / "sebaran_inferensi.dat", "w", encoding="utf-8") as f:
            f.write("# device_id label_idx label frekuensi rata_latensi_inf_us\n")
            for r in inf_rows:
                f.write(
                    f"{r['device_id']} {r['label_idx']} {r['label']} {r['frekuensi']} {r['rata_latensi_inf_us']:.2f}\n"
                )

        # 4. Kelatenan ujung ke ujung (hanya ts_sync = 1 & NOT NULL)
        lat_rows = conn.execute(
            f"""SELECT latensi_ujung_ms FROM telemetri_inference
                WHERE synthetic = 0 AND di_luar_rentang = 0 AND mode = 'replay'
                  AND ts_sync = 1 AND latensi_ujung_ms IS NOT NULL {tc_inf}
                ORDER BY latensi_ujung_ms ASC""",
            tp_inf,
        ).fetchall()
        lat_vals = [float(r["latensi_ujung_ms"]) for r in lat_rows]
        lat_median = round(percentile(lat_vals, 0.50), 3)
        lat_p95 = round(percentile(lat_vals, 0.95), 3)
        lat_max = round(max(lat_vals), 3) if lat_vals else 0.0

        with open(dat_dir / "latensi_cdf.dat", "w", encoding="utf-8") as f:
            f.write("# latensi_ujung_ms proporsi_kumulatif\n")
            n_lat = len(lat_vals)
            for idx, v in enumerate(lat_vals, 1):
                f.write(f"{v:.3f} {idx / n_lat:.6f}\n")

        # 5. Kampanye OTA (header + log status, synthetic = 0)
        ota_rows = conn.execute(
            """SELECT campaign_id, device_id, fw_version_sasaran, status_akhir, dibuat_pada
               FROM kampanye_ota_header
               ORDER BY dibuat_pada ASC"""
        ).fetchall()
        ota_berhasil = sum(1 for r in ota_rows if r["status_akhir"] == "CONFIRMED")
        ota_rollback = sum(1 for r in ota_rows if r["status_akhir"] == "ROLLED_BACK")
        ota_gagal = sum(1 for r in ota_rows if r["status_akhir"] == "FAILED")

        ota_events = conn.execute(
            """SELECT campaign_id, device_id, state, ts_efektif
               FROM kampanye_ota
               WHERE synthetic = 0
               ORDER BY campaign_id, id ASC"""
        ).fetchall()
        with open(dat_dir / "ota_timeline.dat", "w", encoding="utf-8") as f:
            f.write("# campaign_id device_id state ts_efektif\n")
            for r in ota_events:
                f.write(f"{r['campaign_id']} {r['device_id']} {r['state']} {r['ts_efektif']}\n")

        # 6. Ringkasan pembandingan antarperangkat (catatan jujur jika < 2 perangkat)
        dev_cmp = conn.execute(
            f"""SELECT device_id, fw_version, COUNT(*) AS jumlah_sampel,
                       AVG(latensi_inferensi_us) AS rata_latensi_inf_us
                FROM telemetri_inference
                WHERE synthetic = 0 AND di_luar_rentang = 0 AND mode = 'replay' {tc_inf}
                GROUP BY device_id, fw_version
                ORDER BY device_id, fw_version""",
            tp_inf,
        ).fetchall()
        catatan_cmp = (
            "Hanya 1 perangkat aktif; uji statistik antarperangkat tidak berlaku tanpa >= 2 papan."
            if len({r["device_id"] for r in dev_cmp}) < 2
            else "Tersedia >= 2 perangkat untuk uji pembandingan di CH12."
        )

        # Susun payload kanonik kompatibel dengan laporan/tools/bangkit_nilai.py & laporan/tools/statistik.py
        db_sha256 = hashlib.sha256(db_path.read_bytes()).hexdigest()
        avg_inf_ms = round(
            sum(float(r["rata_latensi_inf_us"]) * int(r["frekuensi"]) for r in inf_rows) / (baris_dipakai * 1000.0),
            3,
        ) if baris_dipakai > 0 else 0.0
        avg_e2e_ms = round(sum(lat_vals) / len(lat_vals), 3) if lat_vals else 0.0
        min_e2e_ms = round(min(lat_vals), 3) if lat_vals else 0.0

        core_stats = {
            "periode_awal": periode_awal,
            "periode_akhir": periode_akhir,
            "waktu_bangkit": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "dibuat_pada_utc": datetime.now(timezone.utc).isoformat(),
            "versi_pembangkit": VERSI_PEMBANGKIT,
            "sumber_db": db_path.name,
            "sumber_db_sha256": db_sha256,
            "filter_wajib": "synthetic = 0 AND di_luar_rentang = 0",
            "jumlah_perangkat": int(jumlah_perangkat),
            "baris_dipakai": int(baris_dipakai),
            "baris_dikecualikan": int(baris_dikecualikan),
            "pesan_diterima": int(pesan_diterima),
            "pesan_ditolak": int(pesan_ditolak),
            "pesan_duplikat": int(pesan_duplikat),
            "laju_penolakan": laju_penolakan,
            "latensi_median_ms": lat_median,
            "latensi_p95_ms": lat_p95,
            "latensi_maks_ms": lat_max,
            "ota_berhasil": int(ota_berhasil),
            "ota_rollback": int(ota_rollback),
            "ota_gagal": int(ota_gagal),
            "catatan_pembandingan_perangkat": catatan_cmp,
            "pembandingan_perangkat": [dict(r) for r in dev_cmp],
            "statistik": {
                "penerimaan": {
                    "total": int(pesan_diterima + pesan_ditolak + pesan_duplikat),
                    "diterima": int(pesan_diterima),
                    "ditolak": int(pesan_ditolak),
                    "duplikat": int(pesan_duplikat),
                },
                "inferensi": {
                    "total": int(baris_dipakai),
                    "rata_latensi_inferensi_ms": avg_inf_ms,
                    "rata_latensi_ujung_ms": avg_e2e_ms,
                    "min_latensi_ujung_ms": min_e2e_ms,
                    "max_latensi_ujung_ms": lat_max,
                },
                "ota": {
                    "total_kampanye": len(ota_rows),
                    "berhasil_aktivasi": int(ota_berhasil),
                    "rollback": int(ota_rollback),
                },
            },
        }
        canonical_hash = hashlib.sha256(
            json.dumps(core_stats, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        core_stats["sha256_stat"] = canonical_hash

        # Sinkronkan format 6 berkas .dat dengan laporan/query/01..06_*.sql milik Mel (kompatibel kolom gnuplot/*.gp)
        dir_query_mel = ROOT / "laporan" / "query"
        pemetaan_mel = {
            "01_kesehatan_penerimaan.sql": "penerimaan.dat",
            "02_ketersediaan_perangkat.sql": "ketersediaan.dat",
            "03_sebaran_inferensi.sql": "sebaran_inferensi.dat",
            "04_latensi_ujung_ke_ujung.sql": "latensi_cdf.dat",
            "05_kampanye_ota.sql": "ota_timeline.dat",
            "06_pembandingan_perangkat.sql": "pembandingan_perangkat.dat",
        }
        if dir_query_mel.exists() and not awal and not akhir:
            for sql_nama, dat_nama in pemetaan_mel.items():
                sql_path = dir_query_mel / sql_nama
                if sql_path.exists():
                    cur_m = conn.execute(sql_path.read_text(encoding="utf-8"))
                    kolom_m = [d[0] for d in cur_m.description] if cur_m.description else []
                    baris_m = cur_m.fetchall()
                    with open(dat_dir / dat_nama, "w", encoding="utf-8", newline="") as fm:
                        wm = csv.writer(fm, delimiter="\t")
                        if kolom_m:
                            wm.writerow([f"# {kolom_m[0]}"] + kolom_m[1:])
                        wm.writerows([[r[i] for i in range(len(kolom_m))] for r in baris_m])

        stat_path = out_dir / "stat.json"
        stat_bytes = (json.dumps(core_stats, indent=2) + "\n").encode("utf-8")
        stat_path.write_bytes(stat_bytes)
        file_sha = hashlib.sha256(stat_bytes).hexdigest()
        (out_dir / "stat.json.sha256").write_text(f"{file_sha}  stat.json\n", encoding="utf-8")

        # 7. Ekspor CSV jejak audit baris-demi-baris untuk verifikasi I5 (karena *.db di-.gitignore)
        rekap_cols = [
            "id", "device_id", "msg_id", "ts_perangkat", "ts_terima", "ts_efektif",
            "ts_sync", "uptime_ms", "fw_version", "mode", "synthetic", "di_luar_rentang",
            "model_id", "tugas", "label", "label_idx", "latensi_inferensi_us",
            "latensi_ujung_ms", "sumber_cuplikan",
        ]
        rekap_rows = conn.execute(
            f"""SELECT {', '.join(rekap_cols)}
                FROM telemetri_inference
                WHERE synthetic = 0 {tc_inf}
                ORDER BY id ASC""",
            tp_inf,
        ).fetchall()
        rekap_csv = out_dir / "rekap_telemetri_db_5c.csv"
        with open(rekap_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(rekap_cols)
            for r in rekap_rows:
                w.writerow([r[c] for c in rekap_cols])
        rekap_sha = hashlib.sha256(rekap_csv.read_bytes()).hexdigest()
        (out_dir / "rekap_telemetri_db_5c.csv.sha256").write_text(
            f"{rekap_sha}  rekap_telemetri_db_5c.csv\n", encoding="utf-8"
        )

        # 8. Ekspor bukti kesehatan ingestion (penghitung_penerimaan.csv & surat_mati.csv)
        with open(out_dir / "penghitung_penerimaan.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ts_utc", "diterima", "ditolak", "duplikat"])
            w.writerow([core_stats["waktu_bangkit"], int(pesan_diterima), int(pesan_ditolak), int(pesan_duplikat)])

        sm_rows = conn.execute(
            "SELECT ts_terima, topik_asal, versi_diharapkan, alasan_tolak, ukuran_byte, muatan_utuh "
            "FROM surat_mati ORDER BY id ASC"
        ).fetchall()
        with open(out_dir / "surat_mati.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ts_terima", "topik_asal", "versi_diharapkan", "alasan_tolak", "ukuran_byte", "muatan_utuh"])
            for r in sm_rows:
                w.writerow([r[0], r[1], r[2], r[3], r[4], r[5]])

        return core_stats
    finally:
        conn.close()


def main():
    p = argparse.ArgumentParser(description="Ekspor statistik 6 kelompok SQLite -> stat.json & dat/ (CH11 -> CH12)")
    p.add_argument("--db", default=str(DEFAULT_DB), help="Path file SQLite platform")
    p.add_argument("--out", default=str(DEFAULT_OUT_DIR), help="Direktori keluaran (default: hasil/)")
    p.add_argument("--awal", default=None, help="Batas awal periode (YYYY-MM-DD atau ISO UTC)")
    p.add_argument("--akhir", default=None, help="Batas akhir periode (YYYY-MM-DD atau ISO UTC)")
    args = p.parse_args()

    stats = export_ch12_stats(Path(args.db), Path(args.out), awal=args.awal, akhir=args.akhir)
    print(
        f"[OK] Ekspor CH12 selesai: dipakai={stats['baris_dipakai']}, "
        f"dikecualikan={stats['baris_dikecualikan']}, sha256_stat={stats['sha256_stat'][:16]}..."
    )


if __name__ == "__main__":
    main()

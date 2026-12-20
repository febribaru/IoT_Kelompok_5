#!/usr/bin/env python3
"""
cloud/dashboard/server.py — Server Dasbor Pemantauan Kelas 5C (Bab 11.4, D1–D6)

Menyajikan antarmuka web dan API JSON `/api/dashboard` dari basis data SQLite platform.
Catatan Bab 11.4: Dasbor adalah alat operasional; angka laporan resmi dibangkitkan dari
kueri SQL tercatat melalui pipeline statistik/LaTeX (Mel — Chapter 12).
"""

import argparse
import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent.parent
DASBOR_DIR = Path(__file__).resolve().parent
DEFAULT_DB = ROOT / "cloud" / "database" / "iot5_platform.db"
DEFAULT_SQL = ROOT / "cloud" / "database" / "skema.sql"
STALLED_THRESHOLD_S = 900  # 15 menit tanpa kemajuan (Pertanyaan C9 Lampiran E)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_utc(ts_str: str | None) -> datetime | None:
    if not ts_str:
        return None
    try:
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except Exception:
        return None


def classify_device_state(status: str | None, alasan: str | None) -> tuple[str, str]:
    """Bab 9.4 & 11.4 (D1): Membedakan 3 keadaan perangkat."""
    if status == "online":
        return "daring", "Daring"
    if status == "offline":
        if alasan == "shutdown":
            return "luring_terberitahu", "Luring (Pemberitahuan)"
        return "luring_hilang_kontak", "Luring (Hilang Kontak)"
    return "luring_hilang_kontak", "Belum Ada Sinyal"


def window_cutoff_iso(window: str, now: datetime) -> str | None:
    mapping = {"15m": 15, "1j": 60, "1h": 60, "24j": 1440, "24h": 1440}
    mins = mapping.get(window)
    if mins is None:
        return None
    return (now - timedelta(minutes=mins)).strftime("%Y-%m-%dT%H:%M:%SZ")


def collect_dashboard_payload(
    db_path: Path,
    window: str = "24j",
    device_filter: str = "",
    now_dt: datetime | None = None,
) -> dict:
    now = now_dt or utc_now()
    if not db_path.exists():
        return {
            "generated_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "d1_d2_devices": [],
            "d3_timeseries": [],
            "d4_ota_campaigns": [],
            "d4_registri": [],
            "d5_ingestion": {
                "diterima": 0,
                "ditolak": 0,
                "duplikat": 0,
                "laju_penolakan_persen": 0.0,
                "surat_mati_terbaru": [],
            },
            "d6_alarms": [],
        }

    conn = sqlite3.connect(str(db_path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        # D1 & D2: Daftar perangkat terdaftar + 3 keadaan + fw_version DARI TELEMETRI (bukan unggahan)
        dev_rows = conn.execute(
            "SELECT device_id, tenant, nama_tampil, terdaftar_pada FROM perangkat ORDER BY device_id"
        ).fetchall()
        devices = []
        for d in dev_rows:
            did = d["device_id"]
            st = conn.execute(
                "SELECT status, alasan, slot_aktif, fw_version, ts_efektif FROM kejadian_state_online "
                "WHERE device_id = ? ORDER BY id DESC LIMIT 1",
                (did,),
            ).fetchone()
            tel = conn.execute(
                "SELECT fw_version, mode, synthetic, ts_efektif FROM telemetri_inference "
                "WHERE device_id = ? ORDER BY id DESC LIMIT 1",
                (did,),
            ).fetchone()
            hlth = conn.execute(
                "SELECT fw_version, rssi_dbm, heap_bebas_byte, slot_aktif, ts_efektif FROM telemetri_health "
                "WHERE device_id = ? ORDER BY id DESC LIMIT 1",
                (did,),
            ).fetchone()

            state_code, state_label = classify_device_state(
                st["status"] if st else None,
                st["alasan"] if st else None,
            )
            fw_from_telemetry = (
                (tel["fw_version"] if tel else None)
                or (hlth["fw_version"] if hlth else None)
                or (st["fw_version"] if st else "-")
            )
            last_ts = (tel["ts_efektif"] if tel else None) or (st["ts_efektif"] if st else None)
            last_dt = parse_utc(last_ts)
            sec_ago = max(0, int((now - last_dt).total_seconds())) if last_dt else None

            devices.append(
                {
                    "device_id": did,
                    "tenant": d["tenant"],
                    "nama": d["nama_tampil"],
                    "status_code": state_code,
                    "status_label": state_label,
                    "alasan_status": st["alasan"] if st else "-",
                    "fw_version_telemetri": fw_from_telemetry,
                    "slot_aktif": (hlth["slot_aktif"] if hlth else None) or (st["slot_aktif"] if st else "-"),
                    "mode": tel["mode"] if tel else "-",
                    "rssi_dbm": hlth["rssi_dbm"] if hlth else None,
                    "last_seen": last_ts,
                    "sec_ago": sec_ago,
                }
            )

        # D3: Deret waktu hasil inferensi terakhir dengan penyaring rentang waktu & perangkat
        cutoff = window_cutoff_iso(window, now)
        q = (
            "SELECT device_id, ts_efektif, mode, synthetic, di_luar_rentang, fw_version, "
            "tugas, label, nilai_json, latensi_inferensi_us, latensi_ujung_ms "
            "FROM telemetri_inference WHERE 1=1"
        )
        params: list = []
        if cutoff:
            q += " AND ts_efektif >= ?"
            params.append(cutoff)
        if device_filter:
            q += " AND device_id = ?"
            params.append(device_filter)
        q += " ORDER BY ts_efektif DESC LIMIT 100"
        ts_rows = [dict(r) for r in conn.execute(q, params).fetchall()]

        # D4: Kemajuan kampanye OTA per perangkat + lama di keadaan + deteksi mandek
        ota_rows = conn.execute(
            """SELECT k.campaign_id, k.device_id, k.state, k.state_sebelumnya, k.alasan,
                      k.chunk_diterima, k.chunk_total, k.fw_version_berjalan, k.fw_version_sasaran,
                      k.slot_aktif, k.slot_sasaran, k.ts_efektif
               FROM kampanye_ota k
               INNER JOIN (
                   SELECT campaign_id, device_id, MAX(id) AS max_id
                   FROM kampanye_ota
                   GROUP BY campaign_id, device_id
               ) latest ON k.id = latest.max_id
               ORDER BY k.id DESC LIMIT 30"""
        ).fetchall()
        ota_list = []
        active_states = {"OFFERED", "DOWNLOADING", "VERIFYING", "READY_TO_BOOT", "REBOOTING", "SELF_TEST"}
        for r in ota_rows:
            d_ts = parse_utc(r["ts_efektif"])
            elapsed_s = max(0, int((now - d_ts).total_seconds())) if d_ts else 0
            stalled = (r["state"] in active_states) and (elapsed_s >= STALLED_THRESHOLD_S)
            item = dict(r)
            item["lama_di_keadaan_s"] = elapsed_s
            item["mandek"] = stalled
            ota_list.append(item)

        registri = [
            dict(r)
            for r in conn.execute(
                "SELECT fw_version, fw_version_code, fw_sha256, fw_size_byte, tanggal_unggah, catatan_perubahan "
                "FROM registri_firmware ORDER BY fw_version_code DESC LIMIT 20"
            ).fetchall()
        ]

        # D5: Penghitung kesehatan penerimaan & surat mati terbaru
        counts = dict(conn.execute("SELECT status, COUNT(*) FROM audit_penerimaan GROUP BY status").fetchall())
        diterima = int(counts.get("diterima", 0))
        ditolak = int(counts.get("ditolak", 0))
        duplikat = int(counts.get("duplikat", 0))
        total = diterima + ditolak
        laju_tolak = round((ditolak / total * 100.0), 2) if total > 0 else 0.0
        surat_mati = [
            dict(r)
            for r in conn.execute(
                "SELECT id, ts_terima, topik_asal, versi_diharapkan, alasan_tolak, ukuran_byte "
                "FROM surat_mati ORDER BY id DESC LIMIT 20"
            ).fetchall()
        ]

        # D6: Daftar alarm aktif & riwayat
        alarms = [
            dict(r)
            for r in conn.execute(
                "SELECT device_id, ts_efektif, jenis, tingkat, nilai_pemicu, ambang, pesan_bersih, aktif "
                "FROM kejadian_alarm ORDER BY id DESC LIMIT 50"
            ).fetchall()
        ]

        return {
            "generated_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "d1_d2_devices": devices,
            "d3_timeseries": ts_rows,
            "d4_ota_campaigns": ota_list,
            "d4_registri": registri,
            "d5_ingestion": {
                "diterima": diterima,
                "ditolak": ditolak,
                "duplikat": duplikat,
                "laju_penolakan_persen": laju_tolak,
                "surat_mati_terbaru": surat_mati,
            },
            "d6_alarms": alarms,
        }
    finally:
        conn.close()


def make_handler(db_path: Path):
    class DashboardHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(DASBOR_DIR), **kwargs)

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/api/dashboard":
                qs = parse_qs(parsed.query)
                win = qs.get("window", ["24j"])[0]
                dev = qs.get("device_id", [""])[0]
                payload = collect_dashboard_payload(db_path, window=win, device_filter=dev)
                body = json.dumps(payload).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if parsed.path == "/health":
                body = b'{"status":"ok","service":"iot5-5c-dashboard"}'
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().do_GET()

        def log_message(self, format, *args):
            pass

    return DashboardHandler


def main():
    p = argparse.ArgumentParser(description="Server Dasbor Pemantauan Kelas 5C (D1-D6)")
    p.add_argument("--host", default=os.getenv("DASHBOARD_HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.getenv("DASHBOARD_PORT", "8050")))
    p.add_argument("--db", default=os.getenv("DATABASE_PATH", str(DEFAULT_DB)))
    args = p.parse_args()

    db_path = Path(args.db)
    if not db_path.exists():
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
        conn.executescript(DEFAULT_SQL.read_text(encoding="utf-8"))
        conn.commit()
        conn.close()

    server = ThreadingHTTPServer((args.host, args.port), make_handler(db_path))
    print(f"Dasbor 5C berjalan pada http://{args.host}:{args.port} (DB: {db_path})")
    server.serve_forever()


if __name__ == "__main__":
    main()

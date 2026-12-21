#!/usr/bin/env python3
"""
cloud/dashboard/server.py — Server Dasbor Pemantauan & Kontrol Wireless OTA Kelas 5C (Bab 11.4, D1–D6 + Bab 10.3)

Menyajikan:
- Antarmuka web operasional D1–D6 & panel Upload Firmware `.bin` + Deploy Wireless OTA (Auto-Reboot ESP32-S3)
- `GET  /api/dashboard`           : snapshot metrik operasional D1–D6 dari SQLite
- `GET  /api/ota/files`           : daftar file `.bin` siap kirim (hasil upload & `ota/artefak_uji/`)
- `GET  /api/ota/dispatch_status` : progres pengiriman chunk kampanye OTA wireless terakhir
- `POST /api/ota/upload`          : unggah `.bin` dari browser, hitung SHA-256, simpan, & daftarkan ke registri
- `POST /api/ota/deploy`          : luncurkan kampanye OTA wireless via MQTT (`ota/offer` + `ota/chunk`, `auto_reboot=true`)

Catatan Bab 11.4: Dasbor adalah alat operasional; angka laporan resmi dibangkitkan dari
kueri SQL tercatat melalui pipeline statistik/LaTeX (Chapter 12).
"""

import argparse
import base64
import hashlib
import json
import os
import re
import sqlite3
import sys
import threading
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent.parent
DASBOR_DIR = Path(__file__).resolve().parent
DEFAULT_DB = ROOT / "cloud" / "database" / "iot5_platform.db"
DEFAULT_SQL = ROOT / "cloud" / "database" / "skema.sql"
DEFAULT_REG_CSV = ROOT / "hasil" / "registri_firmware.csv"
UPLOADS_DIR = ROOT / "ota" / "uploads"
ISOLATED_UPLOADS_DIR = UPLOADS_DIR / "isolated_failtest"
MAX_FIRMWARE_BYTES = 3 * 1024 * 1024  # 3 MB batas slot partisi ota_0 / ota_1
MAX_HTTP_BODY_BYTES = 5 * 1024 * 1024  # cukup untuk Base64 3 MB + JSON envelope
STALLED_THRESHOLD_S = 900  # 15 menit tanpa kemajuan (Pertanyaan C9 Lampiran E)

sys.path.insert(0, str(ROOT / "ota" / "server"))
sys.path.insert(0, str(ROOT / "tools"))
from ota_server import OtaServerEngine, publish_ota_campaign  # noqa: E402
from thingsboard_ota_relay import (  # noqa: E402
    ThingsBoardSyncWorker,
    load_dotenv_if_present,
    publish_ota_campaign_thingsboard,
)

_DISPATCH_LOCK = threading.Lock()
_DISPATCH_STATE = {
    "running": False,
    "campaign_id": None,
    "device_id": None,
    "fw_version": None,
    "auto_reboot": True,
    "phase": "IDLE",
    "chunks_sent": 0,
    "chunks_total": 0,
    "error": None,
    "updated_at_utc": None,
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_iso(dt: datetime | None = None) -> str:
    return (dt or utc_now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(ts_str: str | None) -> datetime | None:
    if not ts_str:
        return None
    try:
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except Exception:
        return None


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", Path(name).name)
    if not cleaned.lower().endswith(".bin"):
        cleaned += ".bin"
    return cleaned[:96]


def sanitize_token(val: str, max_len: int = 64) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "", str(val or ""))[:max_len]


def list_available_ota_binaries(uploads_dir: Path = UPLOADS_DIR) -> list[dict]:
    items = []
    iso_dir = uploads_dir / "isolated_failtest"
    search_roots = [
        ("upload_normal", uploads_dir, False),
        ("upload_failtest", iso_dir, True),
        ("repo_rilis", ROOT / "ota" / "artefak_uji", False),
        ("repo_failtest", ROOT / "ota" / "failtest_terisolasi", True),
    ]
    seen = set()
    for source_tag, folder, is_iso in search_roots:
        if not folder.exists():
            continue
        for fp in sorted(folder.glob("*.bin")):
            if not fp.is_file():
                continue
            resolved = fp.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            raw = fp.read_bytes()
            try:
                rel = fp.relative_to(ROOT).as_posix()
            except ValueError:
                rel = fp.as_posix()
            fail_flag = is_iso or ("failtest" in fp.name.lower())
            items.append(
                {
                    "rel_path": rel,
                    "filename": fp.name,
                    "source": source_tag,
                    "size_byte": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "isolated_failtest": fail_flag,
                }
            )
    return items


def handle_ota_upload(
    db_path: Path,
    body_obj: dict,
    uploads_dir: Path = UPLOADS_DIR,
    registry_csv: Path | None = DEFAULT_REG_CSV,
) -> tuple[int, dict]:
    filename_raw = str(body_obj.get("filename") or "").strip()
    b64_data = str(body_obj.get("data_base64") or "").strip()
    fw_version = sanitize_token(body_obj.get("fw_version") or "", 32)
    catatan = re.sub(r"[^A-Za-z0-9 _.,:;()/-]", "", str(body_obj.get("catatan") or "Upload via Dashboard 5C"))[:160]
    isolated_failtest = bool(body_obj.get("isolated_failtest", False))

    try:
        fw_version_code = int(body_obj.get("fw_version_code"))
    except Exception:
        return HTTPStatus.BAD_REQUEST, {"ok": False, "error": "fw_version_code harus berupa bilangan bulat."}

    if not filename_raw or not b64_data or not fw_version:
        return HTTPStatus.BAD_REQUEST, {"ok": False, "error": "filename, data_base64, dan fw_version wajib diisi."}

    try:
        raw_bytes = base64.b64decode(b64_data, validate=True)
    except Exception:
        return HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Isi file bukan Base64 yang sah."}

    if len(raw_bytes) == 0:
        return HTTPStatus.BAD_REQUEST, {"ok": False, "error": "File .bin kosong (0 byte)."}
    if len(raw_bytes) > MAX_FIRMWARE_BYTES:
        return HTTPStatus.BAD_REQUEST, {
            "ok": False,
            "error": f"Ukuran firmware ({len(raw_bytes)} byte) melebihi kapasitas slot 3 MB ({MAX_FIRMWARE_BYTES} byte).",
        }

    safe_name = sanitize_filename(filename_raw)
    is_fail_name = ("failtest" in safe_name.lower()) or ("failtest" in fw_version.lower())
    if is_fail_name and not isolated_failtest:
        return HTTPStatus.BAD_REQUEST, {
            "ok": False,
            "error": "Firmware bertanda '-failtest' DILARANG masuk registri normal. Centang mode Fail-Test Terisolasi (I4).",
        }

    iso_uploads_dir = uploads_dir / "isolated_failtest"
    target_dir = iso_uploads_dir if isolated_failtest else uploads_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    dest_path = target_dir / safe_name
    dest_path.write_bytes(raw_bytes)
    digest = hashlib.sha256(raw_bytes).hexdigest()

    registered = False
    if not isolated_failtest:
        srv = OtaServerEngine(db_path)
        try:
            srv.register_firmware(dest_path, fw_version, fw_version_code, catatan, registry_csv=registry_csv)
            registered = True
        finally:
            srv.close()

    try:
        rel_out = dest_path.relative_to(ROOT).as_posix()
    except ValueError:
        rel_out = dest_path.as_posix()

    return HTTPStatus.OK, {
        "ok": True,
        "rel_path": rel_out,
        "filename": safe_name,
        "fw_version": fw_version,
        "fw_version_code": fw_version_code,
        "fw_size_byte": len(raw_bytes),
        "fw_sha256": digest,
        "registered_in_normal_registry": registered,
        "isolated_failtest": isolated_failtest,
    }


def handle_ota_deploy(db_path: Path, broker_host: str, broker_port: int, body_obj: dict) -> tuple[int, dict]:
    with _DISPATCH_LOCK:
        if _DISPATCH_STATE["running"]:
            return HTTPStatus.CONFLICT, {"ok": False, "error": "Masih ada kampanye OTA wireless yang sedang dikirim."}

    rel_path = str(body_obj.get("rel_path") or "").strip()
    allowed_map = {item["rel_path"]: item for item in list_available_ota_binaries()}
    if rel_path not in allowed_map:
        return HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"File firmware tidak terdaftar/tidak sah: {rel_path}"}

    bin_info = allowed_map[rel_path]
    bin_path = (ROOT / rel_path).resolve()
    tenant = sanitize_token(body_obj.get("tenant") or os.getenv("IOT5_TENANT", "k5"), 32) or "k5"
    device_id = sanitize_token(body_obj.get("device_id") or os.getenv("IOT5_DEVICE_ID", "esp32s3-kel5-01"), 48)
    fw_version = sanitize_token(body_obj.get("fw_version") or "", 32)
    if not device_id or not fw_version:
        return HTTPStatus.BAD_REQUEST, {"ok": False, "error": "device_id dan fw_version wajib diisi."}

    try:
        fw_version_code = int(body_obj.get("fw_version_code"))
        chunk_size = max(256, min(2048, int(body_obj.get("chunk_size") or 1024)))
        rate = max(1.0, min(20.0, float(body_obj.get("rate") or 15.0)))
    except Exception:
        return HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Parameter numerik OTA tidak sah."}

    campaign_id = sanitize_token(body_obj.get("campaign_id") or "", 64)
    if not campaign_id:
        campaign_id = f"ota-{fw_version.replace('.', '')}-{utc_now().strftime('%H%M%S')}"

    auto_reboot = bool(body_obj.get("auto_reboot", True))
    corrupt_hash = bool(body_obj.get("corrupt_hash", False))
    duplicate_chunk = bool(body_obj.get("duplicate_chunk", False))
    isolated_failtest = bool(body_obj.get("isolated_failtest", bin_info["isolated_failtest"]))
    tb_token = os.getenv("TB_ACCESS_TOKEN", "").strip()
    tb_host = os.getenv("TB_HOST", "thingsboard.cloud").strip() or "thingsboard.cloud"
    transport = str(body_obj.get("transport") or os.getenv("OTA_TRANSPORT", "auto")).strip().lower()
    use_tb = bool(tb_token) and (transport in ("auto", "thingsboard", "tb"))

    with _DISPATCH_LOCK:
        _DISPATCH_STATE.update(
            {
                "running": True,
                "campaign_id": campaign_id,
                "device_id": device_id,
                "fw_version": fw_version,
                "auto_reboot": auto_reboot,
                "phase": "STARTING",
                "chunks_sent": 0,
                "chunks_total": 0,
                "error": None,
                "updated_at_utc": utc_iso(),
            }
        )

    def _progress(sent: int, total: int, phase: str):
        with _DISPATCH_LOCK:
            _DISPATCH_STATE["chunks_sent"] = sent
            _DISPATCH_STATE["chunks_total"] = total
            _DISPATCH_STATE["phase"] = phase
            _DISPATCH_STATE["updated_at_utc"] = utc_iso()

    def _worker():
        try:
            reg_csv = None if isolated_failtest else DEFAULT_REG_CSV
            if use_tb:
                publish_ota_campaign_thingsboard(
                    tb_host=tb_host,
                    tb_token=tb_token,
                    tenant=tenant,
                    device_id=device_id,
                    bin_path=bin_path,
                    campaign_id=campaign_id,
                    fw_version=fw_version,
                    fw_version_code=fw_version_code,
                    chunk_size=4096,
                    corrupt_hash_test=corrupt_hash,
                    auto_reboot=auto_reboot,
                    isolated_failtest=isolated_failtest,
                    progress_cb=_progress,
                    db_path=db_path,
                    registry_csv=reg_csv,
                )
            else:
                publish_ota_campaign(
                    broker=broker_host,
                    port=broker_port,
                    tenant=tenant,
                    device_id=device_id,
                    bin_path=bin_path,
                    campaign_id=campaign_id,
                    fw_version=fw_version,
                    fw_version_code=fw_version_code,
                    chunk_size=chunk_size,
                    rate_chunks_per_sec=rate,
                    corrupt_hash_test=corrupt_hash,
                    duplicate_chunk_test=duplicate_chunk,
                    auto_reboot=auto_reboot,
                    isolated_failtest=isolated_failtest,
                    progress_cb=_progress,
                    db_path=db_path,
                    registry_csv=reg_csv,
                )
            with _DISPATCH_LOCK:
                _DISPATCH_STATE["running"] = False
                _DISPATCH_STATE["phase"] = (
                    "TERKIRIM_THINGSBOARD_MENUNGGU_AUTO_REBOOT_ESP32"
                    if (use_tb and auto_reboot)
                    else ("TERKIRIM_MENUNGGU_AUTO_REBOOT_ESP32" if auto_reboot else "TERKIRIM_TANPA_REBOOT")
                )
                _DISPATCH_STATE["updated_at_utc"] = utc_iso()
        except Exception as exc:
            with _DISPATCH_LOCK:
                _DISPATCH_STATE["running"] = False
                _DISPATCH_STATE["phase"] = "DISPATCH_ERROR"
                _DISPATCH_STATE["error"] = str(exc)
                _DISPATCH_STATE["updated_at_utc"] = utc_iso()

    threading.Thread(target=_worker, daemon=True).start()
    return HTTPStatus.ACCEPTED, {
        "ok": True,
        "campaign_id": campaign_id,
        "device_id": device_id,
        "tenant": tenant,
        "rel_path": rel_path,
        "fw_version": fw_version,
        "fw_version_code": fw_version_code,
        "auto_reboot": auto_reboot,
        "transport": "thingsboard" if use_tb else "mqtt",
        "broker": f"https://{tb_host}" if use_tb else f"{broker_host}:{broker_port}",
    }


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
    with _DISPATCH_LOCK:
        dispatch_copy = dict(_DISPATCH_STATE)

    if not db_path.exists():
        return {
            "generated_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "d1_d2_devices": [],
            "d3_timeseries": [],
            "d4_ota_campaigns": [],
            "d4_registri": [],
            "ota_dispatch": dispatch_copy,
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

        cutoff = window_cutoff_iso(window, now)
        q = (
            "SELECT device_id, ts_efektif, mode, synthetic, di_luar_rentang, fw_version, "
            "tugas, label, nilai_json, latensi_inferensi_us, latensi_ujung_ms "
            "FROM telemetri_inference WHERE 1=1"
        )
        params: list = []
        if cutoff:
            q += " AND ts_terima >= ?"
            params.append(cutoff)
        if device_filter:
            q += " AND device_id = ?"
            params.append(device_filter)
        q += " ORDER BY id DESC LIMIT 100"
        ts_rows = [dict(r) for r in conn.execute(q, params).fetchall()]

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
            "ota_dispatch": dispatch_copy,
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


def make_handler(db_path: Path, broker_host: str = "127.0.0.1", broker_port: int = 1883):
    class DashboardHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(DASBOR_DIR), **kwargs)

        def _send_json(self, status_code: int, obj: dict):
            body = json.dumps(obj).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict | None:
            try:
                length = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                return None
            if length <= 0 or length > MAX_HTTP_BODY_BYTES:
                return None
            raw = self.rfile.read(length)
            try:
                obj = json.loads(raw.decode("utf-8"))
                return obj if isinstance(obj, dict) else None
            except Exception:
                return None

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/api/dashboard":
                qs = parse_qs(parsed.query)
                win = qs.get("window", ["24j"])[0]
                dev = qs.get("device_id", [""])[0]
                payload = collect_dashboard_payload(db_path, window=win, device_filter=dev)
                self._send_json(HTTPStatus.OK, payload)
                return
            if parsed.path == "/api/ota/files":
                self._send_json(HTTPStatus.OK, {"files": list_available_ota_binaries()})
                return
            if parsed.path == "/api/ota/dispatch_status":
                with _DISPATCH_LOCK:
                    self._send_json(HTTPStatus.OK, dict(_DISPATCH_STATE))
                return
            if parsed.path == "/health":
                self._send_json(HTTPStatus.OK, {"status": "ok", "service": "iot5-5c-dashboard"})
                return
            super().do_GET()

        def do_POST(self):
            parsed = urlparse(self.path)
            if parsed.path in ("/api/ota/upload", "/api/ota/deploy"):
                body = self._read_json_body()
                if body is None:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Body JSON tidak sah atau terlalu besar."})
                    return
                if parsed.path == "/api/ota/upload":
                    code, resp = handle_ota_upload(db_path, body)
                else:
                    code, resp = handle_ota_deploy(db_path, broker_host, broker_port, body)
                self._send_json(code, resp)
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Endpoint tidak ditemukan."})

        def log_message(self, format, *args):
            pass

    return DashboardHandler


def main():
    load_dotenv_if_present()
    p = argparse.ArgumentParser(description="Server Dasbor Pemantauan & Wireless OTA Kelas 5C (D1-D6)")
    p.add_argument("--host", default=os.getenv("DASHBOARD_HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.getenv("DASHBOARD_PORT", "8050")))
    p.add_argument("--db", default=os.getenv("DATABASE_PATH", str(DEFAULT_DB)))
    p.add_argument("--broker", default=os.getenv("MQTT_BROKER_HOST", "127.0.0.1"))
    p.add_argument("--broker-port", type=int, default=int(os.getenv("MQTT_BROKER_PORT", "1883")))
    args = p.parse_args()

    db_path = Path(args.db)
    if not db_path.exists():
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
        conn.executescript(DEFAULT_SQL.read_text(encoding="utf-8"))
        conn.commit()
        conn.close()

    tb_token = os.getenv("TB_ACCESS_TOKEN", "").strip()
    tb_host = os.getenv("TB_HOST", "thingsboard.cloud").strip() or "thingsboard.cloud"
    if tb_token:
        sync_worker = ThingsBoardSyncWorker(
            db_path=db_path,
            tb_host=tb_host,
            tb_token=tb_token,
            tenant=os.getenv("IOT5_TENANT", "k5"),
            device_id=os.getenv("IOT5_DEVICE_ID", "esp32s3-kel5-01"),
        )
        sync_worker.start_background(interval_s=2.5)
        print(f"[THINGSBOARD] Relay OTA & Sinkronisasi SQLite aktif -> https://{tb_host}")

    server = ThreadingHTTPServer((args.host, args.port), make_handler(db_path, args.broker, args.broker_port))
    print(f"Dasbor 5C berjalan pada http://{args.host}:{args.port} (DB: {db_path}, Broker OTA: {args.broker}:{args.broker_port})")
    server.serve_forever()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
cloud/ingestion/ingestion_service.py — Layanan Penerimaan Data Platform Kelas 5C (Kelompok 5)

Memenuhi Bab 11.2, 11.3, 11.5, Lampiran A.4 (V1-V8), dan Matriks C.2:
- Langganan wildcard iot5/+/+/telemetry/#, event/#, state/online, ota/status, ota/ack
- Validasi deklaratif terhadap mqtt/schemas/muatan_v1.0.json (bukan pemeriksaan ad hoc)
- Penyimpanan surat mati (`surat_mati`) utuh beserta alasan, ts_terima, topik, versi diharapkan
- Deduplikasi di tingkat basis data (`UNIQUE(device_id, msg_id)`) -> T-MQTT-04 & T-DB-01
- Penyaringan teks berbasis allowlist (Bab 11.5) -> T-SEC-01 & T-SEC-02
- Penanganan `ts_sync=false` (memakai `ts_terima` sebagai `ts_efektif`, `latensi_ujung_ms=NULL`)
- Penandaan `di_luar_rentang=1` (V8) agar nilai ekstrem tercatat tanpa mencemari statistik
"""

import argparse
import csv
import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_SCHEMA = ROOT / "mqtt" / "schemas" / "muatan_v1.0.json"
DEFAULT_SQL = ROOT / "cloud" / "database" / "skema.sql"
DEFAULT_DB = ROOT / "cloud" / "database" / "iot5_platform.db"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_iso(dt: datetime | None = None) -> str:
    return (dt or utc_now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def sanitize_text_whitelist(text: str, max_len: int = 160) -> str:
    """Bab 11.5: bersihkan teks terhadap daftar karakter yang diizinkan (allowlist)."""
    cleaned = re.sub(r"[^A-Za-z0-9 _.,:;()/-]", "", str(text))
    return cleaned[:max_len].strip()


def parse_iso_utc(ts_str: str) -> datetime | None:
    if not isinstance(ts_str, str):
        return None
    if not (ts_str.endswith("Z") or re.search(r"[+-]\d{2}:\d{2}$", ts_str)):
        return None
    try:
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except Exception:
        return None


def check_type(val, expected: str) -> bool:
    if expected == "string":
        return isinstance(val, str)
    if expected == "boolean":
        return isinstance(val, bool)
    if expected == "integer":
        return isinstance(val, int) and not isinstance(val, bool)
    if expected == "number":
        return isinstance(val, (int, float)) and not isinstance(val, bool)
    if expected == "array":
        return isinstance(val, list)
    return True


class IngestionEngine:
    def __init__(self, db_path: Path, schema_path: Path = DEFAULT_SCHEMA, sql_path: Path = DEFAULT_SQL):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.device_id_re = re.compile(self.schema["allowed_device_id_regex"])
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False, timeout=15.0)
        self.conn.executescript(sql_path.read_text(encoding="utf-8"))
        self.conn.commit()
        self.counters = {"diterima": 0, "ditolak": 0, "duplikat": 0}

    def close(self):
        self.conn.close()

    def _catat_audit(self, ts_terima: str, device_id: str, topik: str, status: str, synthetic: int = 0):
        self.conn.execute(
            "INSERT INTO audit_penerimaan (ts_terima, device_id, topik, status, synthetic) VALUES (?, ?, ?, ?, ?)",
            (ts_terima, device_id, topik, status, synthetic),
        )

    def _catat_surat_mati(self, topik: str, alasan: str, raw_bytes: bytes, device_id: str = "unknown"):
        ts_terima = utc_iso()
        self.counters["ditolak"] += 1
        self.conn.execute(
            "INSERT INTO surat_mati (ts_terima, topik_asal, versi_diharapkan, alasan_tolak, ukuran_byte, muatan_utuh) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                ts_terima,
                topik,
                self.schema["schema_version_allowed"][0],
                alasan,
                len(raw_bytes),
                raw_bytes[:8192].decode("utf-8", errors="replace"),
            ),
        )
        self._catat_audit(ts_terima, device_id, topik, "ditolak", 0)
        self.conn.commit()

    def _pastikan_perangkat(self, device_id: str, tenant: str, ts_terima: str):
        self.conn.execute(
            "INSERT OR IGNORE INTO perangkat (device_id, tenant, nama_tampil, terdaftar_pada) VALUES (?, ?, ?, ?)",
            (device_id, tenant, device_id, ts_terima),
        )

    def _cek_rentang(self, data: dict) -> int:
        ranges = self.schema.get("numeric_ranges", {})
        for key, bounds in ranges.items():
            if key in data and data[key] is not None:
                val = data[key]
                if not check_type(val, "number"):
                    return 1
                if float(val) < float(bounds[0]) or float(val) > float(bounds[1]):
                    return 1
        return 0

    def _validasi_topik(self, subtopik: str, data: dict, topik: str, raw_bytes: bytes, dev_id: str) -> str | None:
        topic_spec = self.schema.get("topics", {}).get(subtopik)
        if not topic_spec:
            return None
        for field, ftype in topic_spec.get("required", {}).items():
            if field not in data or data[field] is None:
                self._catat_surat_mati(topik, f"medan_hilang:{field}", raw_bytes, dev_id)
                return f"ditolak:medan_hilang:{field}"
            if not check_type(data[field], ftype):
                self._catat_surat_mati(topik, f"tipe_salah:{field}", raw_bytes, dev_id)
                return f"ditolak:tipe_salah:{field}"
        return None

    def process_message(self, topik: str, raw_bytes: bytes) -> str:
        # V6: Batas ukuran muatan maksimum sebelum penguraian JSON sebagian
        max_bytes = int(self.schema["max_payload_bytes"])
        if len(raw_bytes) > max_bytes:
            self._catat_surat_mati(topik, "terlalu_besar", raw_bytes)
            return "ditolak:terlalu_besar"

        # V1: Validasi JSON sah
        try:
            data = json.loads(raw_bytes.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("bukan objek JSON")
        except Exception:
            self._catat_surat_mati(topik, "json_tidak_sah", raw_bytes)
            return "ditolak:json_tidak_sah"

        # Normalisasi kompatibilitas Lampiran B.3 untuk ota/status (16 field) & ota/ack (4 field) dari firmware/src/ota.rs
        parts_pre = topik.split("/")
        if len(parts_pre) >= 5 and parts_pre[0] == "iot5" and parts_pre[3] == "ota":
            topik_dev_pre = parts_pre[2]
            if parts_pre[4] == "ack" and "campaign_id" in data and "seq" in data:
                data.setdefault("schema_version", "1.0")
                data.setdefault("device_id", topik_dev_pre)
                data.setdefault("msg_id", f"{topik_dev_pre}-{data['campaign_id']}-ack-{data['seq']}")
                data.setdefault("ts", "1970-01-01T00:00:00Z")
                data.setdefault("ts_sync", False)
                data.setdefault("uptime_ms", 0)
                data.setdefault("fw_version", "0.0.0")
                data.setdefault("mode", "replay")
                data.setdefault("synthetic", False)
            elif parts_pre[4] == "status" and "campaign_id" in data and "state" in data:
                if isinstance(data.get("msg_id"), int) and not isinstance(data.get("msg_id"), bool):
                    data["msg_id"] = f"{data.get('device_id', topik_dev_pre)}-ota-{data['msg_id']}"
                if "fw_version" not in data and isinstance(data.get("fw_version_berjalan"), str):
                    data["fw_version"] = data["fw_version_berjalan"]
                data.setdefault("mode", "replay")
                data.setdefault("synthetic", False)

        # V2: Validasi schema_version
        sv = data.get("schema_version")
        if sv not in self.schema["schema_version_allowed"]:
            self._catat_surat_mati(topik, "versi_tidak_dikenal", raw_bytes)
            return "ditolak:versi_tidak_dikenal"

        # V3 & V4: Medan wajib bersama & tipe data
        for field, ftype in self.schema["required_common"].items():
            if field not in data or data[field] is None:
                self._catat_surat_mati(topik, f"medan_hilang:{field}", raw_bytes)
                return f"ditolak:medan_hilang:{field}"
            if not check_type(data[field], ftype):
                self._catat_surat_mati(topik, f"tipe_salah:{field}", raw_bytes)
                return f"ditolak:tipe_salah:{field}"

        # V4 lanjutan: mode & format penanda waktu UTC ISO 8601
        enums = self.schema["enums"]
        if data["mode"] not in enums["mode"]:
            self._catat_surat_mati(topik, "tipe_salah:mode", raw_bytes)
            return "ditolak:tipe_salah:mode"

        dt_dev = parse_iso_utc(data["ts"])
        if dt_dev is None:
            self._catat_surat_mati(topik, "tipe_salah:ts", raw_bytes)
            return "ditolak:tipe_salah:ts"

        # V5: device_id muatan wajib sama dengan komponen topik & memenuhi allowlist
        parts = topik.split("/")
        if len(parts) < 5 or parts[0] != "iot5":
            self._catat_surat_mati(topik, "topik_tidak_sah", raw_bytes)
            return "ditolak:topik_tidak_sah"
        tenant, topik_dev, kat = parts[1], parts[2], parts[3]
        subtopik = "/".join(parts[3:5])
        dev_id = data["device_id"]

        if dev_id != topik_dev:
            self._catat_surat_mati(topik, "id_tidak_cocok", raw_bytes, topik_dev)
            return "ditolak:id_tidak_cocok"

        if not self.device_id_re.match(dev_id):
            self._catat_surat_mati(topik, "tipe_salah:device_id", raw_bytes, topik_dev)
            return "ditolak:tipe_salah:device_id"

        err_sub = self._validasi_topik(subtopik, data, topik, raw_bytes, dev_id)
        if err_sub is not None:
            return err_sub

        dt_now = utc_now()
        ts_terima = utc_iso(dt_now)
        ts_sync = 1 if data["ts_sync"] else 0
        ts_efektif = data["ts"] if ts_sync else ts_terima
        latensi_ujung_ms = max(0.0, (dt_now - dt_dev).total_seconds() * 1000.0) if ts_sync else None

        syn = 1 if data["synthetic"] else 0
        fw_ver = sanitize_text_whitelist(data["fw_version"], 32)
        di_luar = self._cek_rentang(data)

        try:
            self._pastikan_perangkat(dev_id, sanitize_text_whitelist(tenant, 32), ts_terima)

            if kat == "telemetry" and parts[4] == "inference":
                if data["tugas"] not in enums["tugas"]:
                    self._catat_surat_mati(topik, "tipe_salah:tugas", raw_bytes, dev_id)
                    return "ditolak:tipe_salah:tugas"
                label_clean = (
                    sanitize_text_whitelist(data.get("label") or "", 64)
                    if data.get("label") is not None
                    else None
                )
                self.conn.execute(
                    """INSERT INTO telemetri_inference (
                        schema_version, device_id, msg_id, ts_perangkat, ts_terima, ts_efektif,
                        ts_sync, uptime_ms, fw_version, mode, synthetic, di_luar_rentang,
                        model_id, model_sha256, tugas, label, label_idx, skor_json,
                        nilai_json, nilai_satuan, latensi_inferensi_us, latensi_ujung_ms, sumber_cuplikan
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sv, dev_id, data["msg_id"], data["ts"], ts_terima, ts_efektif,
                        ts_sync, int(data["uptime_ms"]), fw_ver, data["mode"], syn, di_luar,
                        sanitize_text_whitelist(data["model_id"], 64),
                        sanitize_text_whitelist(data["model_sha256"], 64),
                        data["tugas"], label_clean, data.get("label_idx"),
                        json.dumps(data.get("skor")),
                        json.dumps(data.get("nilai")),
                        sanitize_text_whitelist(data.get("nilai_satuan") or "", 16) if data.get("nilai_satuan") else None,
                        int(data["latensi_inferensi_us"]),
                        latensi_ujung_ms,
                        sanitize_text_whitelist(data.get("sumber_cuplikan") or "", 64) if data.get("sumber_cuplikan") else None,
                    ),
                )

            elif kat == "telemetry" and parts[4] == "raw":
                self.conn.execute(
                    """INSERT INTO telemetri_raw (
                        schema_version, device_id, msg_id, ts_terima, ts_efektif, ts_sync,
                        uptime_ms, fw_version, mode, synthetic, di_luar_rentang,
                        kanal_json, nilai_adc_json, resistansi_json, suhu_c, kelembapan_rh
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sv, dev_id, data["msg_id"], ts_terima, ts_efektif, ts_sync,
                        int(data["uptime_ms"]), fw_ver, data["mode"], syn, di_luar,
                        json.dumps(data["kanal"]),
                        json.dumps(data["nilai_adc"]),
                        json.dumps(data.get("resistansi_kohm")),
                        float(data["suhu_c"]) if data.get("suhu_c") is not None else None,
                        float(data["kelembapan_rh"]) if data.get("kelembapan_rh") is not None else None,
                    ),
                )

            elif kat == "telemetry" and parts[4] == "health":
                self.conn.execute(
                    """INSERT INTO telemetri_health (
                        schema_version, device_id, msg_id, ts_terima, ts_efektif, ts_sync,
                        uptime_ms, fw_version, mode, synthetic, di_luar_rentang,
                        heap_bebas_byte, rssi_dbm, reconnect_count, publish_gagal_count, reset_reason, slot_aktif
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sv, dev_id, data["msg_id"], ts_terima, ts_efektif, ts_sync,
                        int(data["uptime_ms"]), fw_ver, data["mode"], syn, di_luar,
                        int(data["heap_bebas_byte"]), int(data["rssi_dbm"]),
                        int(data["reconnect_count"]), int(data["publish_gagal_count"]),
                        sanitize_text_whitelist(data["reset_reason"], 32),
                        sanitize_text_whitelist(data["slot_aktif"], 8),
                    ),
                )

            elif kat == "state" and parts[4] == "online":
                if data["status"] not in enums["status"]:
                    self._catat_surat_mati(topik, "tipe_salah:status", raw_bytes, dev_id)
                    return "ditolak:tipe_salah:status"
                self.conn.execute(
                    """INSERT INTO kejadian_state_online (
                        schema_version, device_id, msg_id, ts_terima, ts_efektif, fw_version,
                        mode, status, alasan, slot_aktif, synthetic
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sv, dev_id, data["msg_id"], ts_terima, ts_efektif, fw_ver, data["mode"],
                        data["status"], sanitize_text_whitelist(data["alasan"], 32),
                        sanitize_text_whitelist(data["slot_aktif"], 8), syn,
                    ),
                )

            elif kat == "event" and parts[4] == "alarm":
                if data["tingkat"] not in enums["tingkat"]:
                    self._catat_surat_mati(topik, "tipe_salah:tingkat", raw_bytes, dev_id)
                    return "ditolak:tipe_salah:tingkat"
                allowed_jenis = enums.get("alarm_jenis")
                if allowed_jenis and data["jenis"] not in allowed_jenis:
                    self._catat_surat_mati(topik, "tipe_salah:jenis", raw_bytes, dev_id)
                    return "ditolak:tipe_salah:jenis"
                self.conn.execute(
                    """INSERT INTO kejadian_alarm (
                        schema_version, device_id, msg_id, ts_terima, ts_efektif, fw_version,
                        mode, jenis, tingkat, nilai_pemicu, ambang, pesan_bersih, synthetic
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sv, dev_id, data["msg_id"], ts_terima, ts_efektif, fw_ver, data["mode"],
                        sanitize_text_whitelist(data["jenis"], 32),
                        data["tingkat"], float(data["nilai_pemicu"]), float(data["ambang"]),
                        sanitize_text_whitelist(data["pesan"], 160), syn,
                    ),
                )

            elif kat == "ota" and parts[4] == "status":
                if data["state"] not in enums["ota_state"]:
                    self._catat_surat_mati(topik, "tipe_salah:state", raw_bytes, dev_id)
                    return "ditolak:tipe_salah:state"
                self.conn.execute(
                    """INSERT INTO kampanye_ota (
                        campaign_id, device_id, msg_id, ts_terima, ts_efektif, state,
                        state_sebelumnya, alasan, chunk_diterima, chunk_total,
                        fw_version_berjalan, fw_version_sasaran, slot_aktif, slot_sasaran, synthetic
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sanitize_text_whitelist(data["campaign_id"], 64), dev_id, data["msg_id"],
                        ts_terima, ts_efektif, data["state"],
                        sanitize_text_whitelist(data.get("state_sebelumnya") or "", 32) or None,
                        sanitize_text_whitelist(data.get("alasan") or "", 64) or None,
                        int(data.get("chunk_diterima") or 0), int(data.get("chunk_total") or 0),
                        sanitize_text_whitelist(data["fw_version_berjalan"], 32),
                        sanitize_text_whitelist(data.get("fw_version_sasaran") or "", 32) or None,
                        sanitize_text_whitelist(data["slot_aktif"], 8),
                        sanitize_text_whitelist(data.get("slot_sasaran") or "", 8) or None,
                        syn,
                    ),
                )
                self.conn.execute(
                    "UPDATE kampanye_ota_header SET status_akhir = ? WHERE campaign_id = ?",
                    (data["state"], sanitize_text_whitelist(data["campaign_id"], 64)),
                )

            elif kat == "ota" and parts[4] == "ack":
                self.conn.execute(
                    """INSERT INTO ota_ack_log (
                        campaign_id, device_id, msg_id, ts_terima, seq, diterima, chunk_hash_cocok
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sanitize_text_whitelist(data["campaign_id"], 64), dev_id, data["msg_id"],
                        ts_terima, int(data["seq"]),
                        1 if data["diterima"] else 0,
                        1 if data["chunk_hash_cocok"] else 0,
                    ),
                )

            else:
                self._catat_surat_mati(topik, "topik_tidak_dikenal", raw_bytes, dev_id)
                return "ditolak:topik_tidak_dikenal"

            self.counters["diterima"] += 1
            self._catat_audit(ts_terima, dev_id, topik, "diterima", syn)
            self.conn.commit()
            return "diterima"

        except sqlite3.IntegrityError:
            # V7: Deduplikasi di tingkat basis data atas UNIQUE(device_id, msg_id)
            self.conn.rollback()
            self.counters["duplikat"] += 1
            self._catat_audit(ts_terima, dev_id, topik, "duplikat", syn)
            self.conn.commit()
            return "duplikat"


def ekspor_bukti_ingestion(conn: sqlite3.Connection, out_dir: Path, counters: dict):
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = conn.execute(
        "SELECT ts_terima, topik_asal, versi_diharapkan, alasan_tolak, ukuran_byte, muatan_utuh "
        "FROM surat_mati ORDER BY id ASC"
    ).fetchall()
    with open(out_dir / "surat_mati.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts_terima", "topik_asal", "versi_diharapkan", "alasan_tolak", "ukuran_byte", "muatan_utuh"])
        w.writerows(rows)

    db_counts = dict(
        conn.execute("SELECT status, COUNT(*) FROM audit_penerimaan GROUP BY status").fetchall()
    )
    diterima = int(db_counts.get("diterima", counters.get("diterima", 0)))
    ditolak = int(db_counts.get("ditolak", counters.get("ditolak", 0)))
    duplikat = int(db_counts.get("duplikat", counters.get("duplikat", 0)))
    with open(out_dir / "penghitung_penerimaan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts_utc", "diterima", "ditolak", "duplikat"])
        w.writerow([utc_iso(), diterima, ditolak, duplikat])


def run_mqtt_service(broker: str, port: int, db_path: Path, export_dir: Path | None = None):
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        raise SystemExit("Pustaka 'paho-mqtt' belum terpasang. Jalankan: pip install -r requirements-5c.txt")

    eng = IngestionEngine(db_path)

    def on_connect(client, userdata, flags, reason_code, properties=None):
        print(f"[INGESTION] Terhubung ke {broker}:{port} (rc={reason_code})")
        for t in [
            "iot5/+/+/telemetry/#",
            "iot5/+/+/event/#",
            "iot5/+/+/state/online",
            "iot5/+/+/ota/status",
            "iot5/+/+/ota/ack",
        ]:
            client.subscribe(t, qos=1)

    def on_message(client, userdata, msg):
        res = eng.process_message(msg.topic, msg.payload)
        if res.startswith("ditolak"):
            print(f"[SURAT MATI] {msg.topic} -> {res}")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="platform-ingestion-5c")
    user = os.getenv("MQTT_INGESTION_USER", "")
    if user:
        client.username_pw_set(user, os.getenv("MQTT_INGESTION_PASS", ""))
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(broker, port, keepalive=60)
    try:
        client.loop_forever()
    finally:
        if export_dir is not None:
            ekspor_bukti_ingestion(eng.conn, export_dir, eng.counters)
        eng.close()


def main():
    p = argparse.ArgumentParser(description="Layanan Ingestion Data Platform Kelas 5C")
    p.add_argument("--broker", default=os.getenv("MQTT_BROKER_HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.getenv("MQTT_BROKER_PORT", "1883")))
    p.add_argument("--db", default=os.getenv("DATABASE_PATH", str(DEFAULT_DB)))
    p.add_argument("--export-dir", default="", help="Opsional: ekspor surat_mati.csv & penghitung_penerimaan.csv saat berhenti")
    args = p.parse_args()

    out = Path(args.export_dir) if args.export_dir else None
    run_mqtt_service(args.broker, args.port, Path(args.db), export_dir=out)


if __name__ == "__main__":
    main()

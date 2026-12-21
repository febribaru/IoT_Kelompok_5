#!/usr/bin/env python3
"""
tools/bridge_replay_mqtt.py — Jembatan Replay ESP32-S3 -> Broker MQTT (BEKU_V1.0)

Mengonversi baris hasil inferensi NYATA ESP32-S3 (`hasil/replay/replay_hasil.csv`)
menjadi muatan JSON MQTT `BEKU_V1.0` (`mode: "replay"`, `synthetic: false`) lalu:
  - `--dry-run-ingestion`: uji silang langsung terhadap `IngestionEngine` (Boy 5C)
    dan kueri `01_kesehatan_penerimaan.sql` (Mel 5C) memakai DB SQLite sementara.
  - `--publish-mqtt`: publikasi QoS 1 ke broker Mosquitto menggunakan env var:
    `MQTT_HOST`, `MQTT_PORT`, `MQTT_USER`, `MQTT_PASS` (tanpa secret hardcode).

Catatan jujur:
- Tidak pernah menulis kredensial ke file maupun Git (`T-SEC-04`).
- Tidak mengubah status matriks `I2–I6` menjadi `PASS`.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPLAY_CSV = ROOT / "hasil" / "replay" / "replay_hasil.csv"
DEFAULT_MODEL_JSON = ROOT / "hasil" / "model" / "artefak_model_putra.json"
DEFAULT_TOPIC = "iot5/k5/esp32s3-kel5-01/telemetry/inference"

# Sesuai data/pemetaan_kelas.csv & mqtt/kontrak_mqtt_v1.0.md (BEKU_V1.0)
LABEL_BY_IDX = {
    0: "etanol",
    1: "etilena",
    2: "amonia",
    3: "asetaldehida",
    4: "aseton",
    5: "toluena",
}


WIB = timezone(timedelta(hours=7))


def wib_iso() -> str:
    return datetime.now(WIB).strftime("%Y-%m-%dT%H:%M:%S+07:00")


def utc_iso() -> str:
    return wib_iso()


def read_model_sha256(model_json: Path) -> str:
    if not model_json.exists():
        return "0" * 64
    return hashlib.sha256(model_json.read_bytes()).hexdigest()


def row_to_payload(
    row: dict[str, str],
    device_id: str,
    fw_version: str,
    model_sha256: str,
    seq: int,
    uptime_ms: int,
) -> dict:
    pred_code = int(row["predicted_label"])
    label_idx = pred_code - 1
    if label_idx not in LABEL_BY_IDX:
        raise ValueError(f"predicted_label di luar 1..6: {pred_code}")

    skor = [round(float(row[f"s{i}"]), 6) for i in range(6)]
    batch_id = int(row["batch_id"])
    sample_id = int(row["sample_id"])
    run_id = row.get("run_id", "replay").strip() or "replay"

    return {
        "schema_version": "1.0",
        "device_id": device_id,
        "msg_id": f"{device_id}-{run_id}-{seq:06d}",
        "ts": utc_iso(),
        "ts_sync": True,
        "uptime_ms": uptime_ms,
        "fw_version": fw_version,
        "mode": "replay",
        "synthetic": False,
        "model_id": "P2-D2-logreg-fp32",
        "model_sha256": model_sha256,
        "tugas": "klasifikasi",
        "label": LABEL_BY_IDX[label_idx],
        "label_idx": label_idx,
        "skor": skor,
        "nilai": None,
        "nilai_satuan": None,
        "latensi_inferensi_us": int(row["inference_time_us"]),
        "sumber_cuplikan": f"D2:batch{batch_id:02d}:baris{sample_id:05d}",
    }


def load_replay_rows(csv_path: Path, limit: int) -> list[dict[str, str]]:
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r.get("status") == "ok"]
    return rows[:limit] if limit > 0 else rows


def run_dry_run_ingestion(payloads: list[dict], topic: str) -> int:
    sys.path.insert(0, str(ROOT / "cloud" / "ingestion"))
    import ingestion_service  # noqa: E402

    tmp_dir = Path(tempfile.mkdtemp(prefix="iot5_i2_dryrun_"))
    db_path = tmp_dir / "iot5_i2_dryrun.db"
    engine = ingestion_service.IngestionEngine(db_path=db_path)

    try:
        for p in payloads:
            # Perbarui timestamp tepat saat pesan dikirim agar latensi ujung-ke-ujung akurat
            p["ts"] = wib_iso()
            raw = json.dumps(p, ensure_ascii=False).encode("utf-8")
            engine.process_message(topic, raw)

        # Uji deduplikasi memakai pesan pertama (T-MQTT-04 / T-DB-01)
        if payloads:
            dup_raw = json.dumps(payloads[0], ensure_ascii=False).encode("utf-8")
            engine.process_message(topic, dup_raw)

        mel_sql = (ROOT / "laporan" / "query" / "01_kesehatan_penerimaan.sql").read_text(
            encoding="utf-8"
        )
        mel_rows = engine.conn.execute(mel_sql).fetchall()
        dead_letters = engine.conn.execute("SELECT COUNT(*) FROM surat_mati").fetchone()[0]

        print("=== DRY-RUN INTEGRASI I2 (LOKAL, DB SEMENTARA) ===")
        print(f"Total payload dikirim : {len(payloads)} (+1 duplikat uji dedup)")
        print(f"Counters ingestion    : {engine.counters}")
        print(f"Surat mati (ditolak)  : {dead_letters}")
        print(f"Hasil SQL Mel (CH12)  : {mel_rows}")

        ok = (
            engine.counters["diterima"] == len(payloads)
            and engine.counters["duplikat"] == 1
            and engine.counters["ditolak"] == 0
            and dead_letters == 0
        )
        return 0 if ok else 1
    finally:
        engine.close()
        db_path.unlink(missing_ok=True)
        tmp_dir.rmdir()


def run_publish_mqtt(payloads: list[dict], topic: str, interval_s: float) -> int:
    import paho.mqtt.client as mqtt

    host = os.environ.get("MQTT_HOST", "").strip()
    port = int(os.environ.get("MQTT_PORT", "1883"))
    user = os.environ.get("MQTT_USER", "").strip()
    password = os.environ.get("MQTT_PASS", "")

    if not host or not user or not password:
        print("ERROR: Set env var MQTT_HOST, MQTT_USER, dan MQTT_PASS terlebih dahulu.")
        return 2

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="iot5-bridge-replay")
    client.username_pw_set(user, password)
    client.connect(host, port, keepalive=60)
    client.loop_start()

    sent = 0
    try:
        for p in payloads:
            # Perbarui timestamp tepat saat pesan dikirim agar latensi ujung-ke-ujung akurat
            p["ts"] = wib_iso()
            raw = json.dumps(p, ensure_ascii=False)
            info = client.publish(topic, raw, qos=1)
            info.wait_for_publish(timeout=10)
            if info.rc != mqtt.MQTT_ERR_SUCCESS:
                print(f"GAGAL publish msg_id={p['msg_id']} rc={info.rc}")
                break
            sent += 1
            if sent == 1 or sent % 50 == 0 or sent == len(payloads):
                print(f"[{utc_iso()}] terkirim {sent}/{len(payloads)} -> {p['label']} ({p['sumber_cuplikan']})")
            if interval_s > 0 and sent < len(payloads):
                time.sleep(interval_s)
    finally:
        client.loop_stop()
        client.disconnect()

    print(f"Selesai publish: {sent}/{len(payloads)} pesan ke {host}:{port} topik {topic}")
    return 0 if sent == len(payloads) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Jembatan Replay ESP32-S3 -> MQTT BEKU_V1.0")
    parser.add_argument("--csv", type=Path, default=DEFAULT_REPLAY_CSV)
    parser.add_argument("--model-json", type=Path, default=DEFAULT_MODEL_JSON)
    parser.add_argument("--device-id", default="esp32s3-kel5-01")
    parser.add_argument("--fw-version", default="0.1.0")
    parser.add_argument("--topic", default=DEFAULT_TOPIC)
    parser.add_argument("--limit", type=int, default=0, help="0 = semua baris")
    parser.add_argument("--interval-s", type=float, default=0.0)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run-ingestion", action="store_true")
    mode.add_argument("--publish-mqtt", action="store_true")
    args = parser.parse_args()

    rows = load_replay_rows(args.csv, args.limit)
    if not rows:
        print(f"ERROR: Tidak ada baris status='ok' di {args.csv}")
        return 2

    model_sha256 = read_model_sha256(args.model_json)
    payloads = [
        row_to_payload(
            row=r,
            device_id=args.device_id,
            fw_version=args.fw_version,
            model_sha256=model_sha256,
            seq=i,
            uptime_ms=1000 + i * 110,
        )
        for i, r in enumerate(rows, start=1)
    ]

    if args.dry_run_ingestion:
        return run_dry_run_ingestion(payloads, args.topic)
    return run_publish_mqtt(payloads, args.topic, args.interval_s)


if __name__ == "__main__":
    raise SystemExit(main())

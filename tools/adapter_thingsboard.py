#!/usr/bin/env python3
"""
tools/adapter_thingsboard.py — Adapter & Uji Format Telemetri/OTA ThingsBoard (Opsional)

Mengonversi baris `BEKU_V1.0` (`hasil/replay/replay_hasil.csv`) ke format MQTT ThingsBoard:
  - Telemetri : topik `v1/devices/me/telemetry`
  - Atribut   : topik `v1/devices/me/attributes` (pemetaan 10 state resmi <-> fw_state TB)

Keamanan (`T-SEC-04`):
- TIDAK ADA token, device ID, host, maupun password Wi-Fi yang di-hardcode.
- Mode `--publish` membaca `TB_HOST`, `TB_PORT` (default 1883), dan `TB_ACCESS_TOKEN` dari env var.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import bridge_replay_mqtt  # noqa: E402

# Pemetaan 10 state resmi Lampiran B -> fw_state ThingsBoard
TB_FW_STATE_MAP = {
    "IDLE": "UPDATED",
    "OFFERED": "DOWNLOADING",
    "DOWNLOADING": "DOWNLOADING",
    "VERIFYING": "VERIFIED",
    "READY_TO_BOOT": "UPDATING",
    "REBOOTING": "UPDATING",
    "SELF_TEST": "UPDATING",
    "CONFIRMED": "UPDATED",
    "FAILED": "FAILED",
    "ROLLED_BACK": "FAILED",
}


def to_tb_telemetry(beku_payload: dict) -> dict:
    """Meratakan array `skor` menjadi key-value datar agar kompatibel widget ThingsBoard."""
    skor = beku_payload.get("skor", [0.0] * 6)
    flat = {
        "schema_version": beku_payload["schema_version"],
        "device_id": beku_payload["device_id"],
        "msg_id": beku_payload["msg_id"],
        "fw_version": beku_payload["fw_version"],
        "mode": beku_payload["mode"],
        "synthetic": beku_payload["synthetic"],
        "label": beku_payload["label"],
        "label_idx": beku_payload["label_idx"],
        "latensi_inferensi_us": beku_payload["latensi_inferensi_us"],
        "sumber_cuplikan": beku_payload["sumber_cuplikan"],
    }
    for i, val in enumerate(skor):
        flat[f"s{i}"] = val
    return flat


def to_tb_ota_attributes(fw_title: str, fw_version: str, state_resmi: str) -> dict:
    if state_resmi not in TB_FW_STATE_MAP:
        raise ValueError(f"State OTA tidak dikenal: {state_resmi}")
    return {
        "current_fw_title": fw_title,
        "current_fw_version": fw_version,
        "fw_state": TB_FW_STATE_MAP[state_resmi],
        "ota_state_resmi": state_resmi,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Adapter format ThingsBoard <-> BEKU_V1.0")
    parser.add_argument("--dry-run", action="store_true", help="Uji konversi skema secara lokal tanpa koneksi")
    parser.add_argument("--publish-sample", action="store_true", help="Kirim 1 sampel ke broker ThingsBoard via env var")
    args = parser.parse_args()

    rows = bridge_replay_mqtt.load_replay_rows(bridge_replay_mqtt.DEFAULT_REPLAY_CSV, limit=1)
    if not rows:
        print("ERROR: Tidak ada baris status='ok' di replay_hasil.csv")
        return 2

    model_sha = bridge_replay_mqtt.read_model_sha256(bridge_replay_mqtt.DEFAULT_MODEL_JSON)
    beku = bridge_replay_mqtt.row_to_payload(rows[0], "esp32s3-kel5-01", "0.1.0", model_sha, 1, 1110)
    tb_tel = to_tb_telemetry(beku)
    tb_attr_ok = to_tb_ota_attributes("esp32s3_firmware", "0.1.1", "CONFIRMED")
    tb_attr_rb = to_tb_ota_attributes("esp32s3_firmware", "0.1.0", "ROLLED_BACK")

    if args.dry_run or not args.publish_sample:
        print("=== DRY-RUN ADAPTER THINGSBOARD ===")
        print("Topik telemetri  : v1/devices/me/telemetry")
        print("Payload datar    :", json.dumps(tb_tel, ensure_ascii=False))
        print("Topik atribut    : v1/devices/me/attributes")
        print("State CONFIRMED  :", json.dumps(tb_attr_ok))
        print("State ROLLED_BACK:", json.dumps(tb_attr_rb))
        print(f"Total mapping    : {len(TB_FW_STATE_MAP)}/10 state resmi BEKU_V1.0 terpetakan.")
        return 0

    host = os.environ.get("TB_HOST", "").strip()
    port = int(os.environ.get("TB_PORT", "1883"))
    token = os.environ.get("TB_ACCESS_TOKEN", "").strip()
    if not host or not token:
        print("ERROR: Set env var TB_HOST dan TB_ACCESS_TOKEN terlebih dahulu.")
        return 2

    import paho.mqtt.client as mqtt

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="iot5-tb-adapter")
    client.username_pw_set(token)
    client.connect(host, port, keepalive=60)
    client.loop_start()
    try:
        info = client.publish("v1/devices/me/telemetry", json.dumps(tb_tel), qos=1)
        info.wait_for_publish(timeout=10)
        print(f"Published 1 sample to {host}:{port} v1/devices/me/telemetry rc={info.rc}")
        return 0 if info.rc == mqtt.MQTT_ERR_SUCCESS else 1
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""
mqtt/broker/pelanggan_pencatat.py — Pelanggan Pencatat Milestone M1 & M2 (Bab 1.5 & 14.2)

Berlangganan wildcard `iot5/#` pada broker uji dan mencatat seluruh pesan masuk
ke stdout serta berkas log untuk verifikasi kontrak awal (sesi I1 / M1–M2).
Kredensial dibaca dari variabel lingkungan (tidak pernah di-hardcode).
"""

import argparse
import os
from datetime import datetime, timezone
from pathlib import Path


def main():
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        raise SystemExit("Pustaka 'paho-mqtt' belum terpasang. Jalankan: pip install -r requirements-5c.txt")

    p = argparse.ArgumentParser(description="Pelanggan pencatat MQTT M1/M2 — Kelompok 5 (5C)")
    p.add_argument("--broker", default=os.getenv("MQTT_BROKER_HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.getenv("MQTT_BROKER_PORT", "1883")))
    p.add_argument("--topic", default="iot5/#")
    p.add_argument("--log", default="pelanggan_pencatat_m1.log")
    args = p.parse_args()

    log_path = Path(args.log)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    def on_connect(client, userdata, flags, reason_code, properties=None):
        print(f"[PENCATAT] Terhubung ke {args.broker}:{args.port} (rc={reason_code}), subscribe {args.topic}")
        client.subscribe(args.topic, qos=1)

    def on_message(client, userdata, msg):
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        body = msg.payload.decode("utf-8", errors="replace")
        line = f"{ts} | {msg.topic} | qos={msg.qos} | retain={int(msg.retain)} | {body}"
        print(line)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pencatat-5c-m1")
    user = os.getenv("MQTT_INGESTION_USER", "")
    if user:
        client.username_pw_set(user, os.getenv("MQTT_INGESTION_PASS", ""))
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(args.broker, args.port, keepalive=60)
    client.loop_forever()


if __name__ == "__main__":
    main()

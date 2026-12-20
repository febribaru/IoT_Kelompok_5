#!/usr/bin/env python3
"""
tests/cloud/test_acl_broker.py — Uji Penolakan ACL Mosquitto Nyata (Pertanyaan C11 & Bab 17.2)

Membuktikan bahwa akun perangkat `esp32s3-kel5-01` TIDAK diizinkan menerbitkan pesan
ke `iot5/k5/esp32s3-kel5-01/ota/offer` dan `ota/chunk` pada broker Mosquitto aktif.

Prasyarat:
- Mosquitto berjalan dengan `mqtt/broker/mosquitto.conf` & `mqtt/broker/acl.conf`.
- Pustaka `paho-mqtt` terpasang (`pip install -r requirements-5c.txt`).
- Kredensial disetel lewat variabel lingkungan (bukan argumen/hardcode):
    MQTT_DEVICE_USER=esp32s3-kel5-01
    MQTT_DEVICE_PASS=<password_lokal>
    MQTT_INGESTION_USER=svc_ingestion_5c
    MQTT_INGESTION_PASS=<password_lokal>
"""

import argparse
import os
import sys
import time


def main():
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        raise SystemExit("Pustaka 'paho-mqtt' belum terpasang. Jalankan: pip install -r requirements-5c.txt")

    p = argparse.ArgumentParser(description="Uji ACL broker Mosquitto nyata (C11)")
    p.add_argument("--broker", default=os.getenv("MQTT_BROKER_HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.getenv("MQTT_BROKER_PORT", "1883")))
    p.add_argument("--tenant", default=os.getenv("IOT5_TENANT", "k5"))
    p.add_argument("--device-id", default=os.getenv("IOT5_DEVICE_ID", "esp32s3-kel5-01"))
    args = p.parse_args()

    dev_user = os.getenv("MQTT_DEVICE_USER", args.device_id)
    dev_pass = os.getenv("MQTT_DEVICE_PASS", "")
    ing_user = os.getenv("MQTT_INGESTION_USER", "svc_ingestion_5c")
    ing_pass = os.getenv("MQTT_INGESTION_PASS", "")

    if not dev_pass or not ing_pass:
        raise SystemExit("Setel MQTT_DEVICE_PASS dan MQTT_INGESTION_PASS melalui environment variable.")

    received_forbidden = []
    forbidden_topics = [
        f"iot5/{args.tenant}/{args.device_id}/ota/offer",
        f"iot5/{args.tenant}/{args.device_id}/ota/chunk",
    ]

    # Subscriber pemantau (memakai akun perangkat/OTA tidak boleh terima pesan palsu)
    ota_user = os.getenv("MQTT_OTA_USER", "svc_ota_5c")
    ota_pass = os.getenv("MQTT_OTA_PASS", "")
    sub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="acl-audit-sub")
    sub.username_pw_set(ota_user if ota_pass else ing_user, ota_pass if ota_pass else ing_pass)

    def on_message(client, userdata, msg):
        if msg.topic in forbidden_topics and b"ACL-TEST-FORBIDDEN" in msg.payload:
            received_forbidden.append(msg.topic)

    sub.on_message = on_message
    sub.connect(args.broker, args.port, keepalive=30)
    for t in forbidden_topics:
        sub.subscribe(t, qos=1)
    sub.loop_start()
    time.sleep(0.3)

    # Coba publish dari akun perangkat ke topik terlarang
    dev = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="acl-audit-dev")
    dev.username_pw_set(dev_user, dev_pass)
    dev.connect(args.broker, args.port, keepalive=30)
    dev.loop_start()
    for t in forbidden_topics:
        dev.publish(t, b'{"test":"ACL-TEST-FORBIDDEN"}', qos=1)
    time.sleep(0.8)
    dev.loop_stop()
    dev.disconnect()
    sub.loop_stop()
    sub.disconnect()

    if received_forbidden:
        print(f"[GAGAL] ACL bocor! Akun perangkat berhasil publish ke: {received_forbidden}")
        sys.exit(1)

    print("[LULUS] Uji ACL C11: pesan dari akun perangkat ke ota/offer & ota/chunk tidak diteruskan broker.")


if __name__ == "__main__":
    main()

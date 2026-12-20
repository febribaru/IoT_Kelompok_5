#!/usr/bin/env python3
"""
tests/cloud/e2e_sintetis_broker.py — Uji End-to-End Sintetis Melalui Broker Mosquitto Nyata

Menguji rantai penuh 5C secara otomatis di loopback lokal (tanpa menyentuh `hasil/`):
  Broker Mosquitto 2.1.2 (ACL aktif, password acak sementara)
    -> IngestionEngine (validasi deklaratif V1-V8, surat_mati, dedup DB, sanitasi)
    -> OtaServerEngine (publish ota/offer + chunk Base64 dari svc_ota_5c, status & ack)
    -> Real MQTT LWT (`will` saat soket perangkat putus paksa tanpa DISCONNECT)
    -> Dashboard D1-D6 (`collect_dashboard_payload`)

CATATAN INTEGRITAS:
Seluruh payload adalah DATA SINTETIS (sebagian besar `synthetic: true`, di DB sementara).
Pengujian ini BUKAN bukti sesi I1 formal, I2 replay >=30 menit, I3/I4 perangkat fisik ESP32-S3,
maupun data untuk laporan PDF I5.
"""

import argparse
import base64
import hashlib
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "cloud" / "ingestion"))
sys.path.insert(0, str(ROOT / "cloud" / "dashboard"))
sys.path.insert(0, str(ROOT / "ota" / "server"))

from ingestion_service import IngestionEngine, ekspor_bukti_ingestion, utc_iso  # noqa: E402
from server import collect_dashboard_payload  # noqa: E402
from ota_server import OtaServerEngine, sha256_bytes  # noqa: E402


def find_mosquitto_binaries() -> tuple[str, str]:
    mosq = shutil.which("mosquitto") or r"C:\Program Files\mosquitto\mosquitto.exe"
    pw = shutil.which("mosquitto_passwd") or r"C:\Program Files\mosquitto\mosquitto_passwd.exe"
    if not Path(mosq).exists() or not Path(pw).exists():
        raise SystemExit(
            f"Mosquitto tidak ditemukan (mosq={mosq}, passwd={pw}). "
            "Install Eclipse Mosquitto atau tambahkan ke PATH."
        )
    return mosq, pw


def pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def wait_for_port(host: str, port: int, timeout_s: float = 5.0):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.3):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"Broker Mosquitto tidak terbuka di {host}:{port} dalam {timeout_s}s")


def wait_until(predicate, timeout_s: float = 5.0, desc: str = "kondisi"):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError(f"Timeout menunggu {desc} ({timeout_s}s)")


def run_e2e_synthetic():
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        raise SystemExit("Pustaka 'paho-mqtt' belum terpasang. Jalankan: pip install -r requirements-5c.txt")

    mosq_bin, pw_bin = find_mosquitto_binaries()
    acl_file = (ROOT / "mqtt" / "broker" / "acl.conf").resolve()
    port = pick_free_port()

    # Gunakan folder scratch sementara yang aman
    tmp_dir = Path(tempfile.mkdtemp(prefix="iot5_e2e_"))
    pw_file = tmp_dir / "passwd"
    conf_file = tmp_dir / "mosquitto.conf"
    db_path = tmp_dir / "e2e_platform.db"
    export_dir = tmp_dir / "ekspor"
    fw_bin = tmp_dir / "fw_sintetis_v0.1.1.bin"

    # Kredensial acak sementara (tidak pernah ditulis ke repo/log)
    p_ing = secrets.token_urlsafe(16)
    p_ota = secrets.token_urlsafe(16)
    p_dev = secrets.token_urlsafe(16)

    pw_file.write_bytes(b"")
    for user, secret in [("svc_ingestion_5c", p_ing), ("svc_ota_5c", p_ota), ("esp32s3-kel5-01", p_dev)]:
        subprocess.run([pw_bin, "-b", str(pw_file), user, secret], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    conf_text = "\n".join(
        [
            f"listener {port} 127.0.0.1",
            "protocol mqtt",
            "allow_anonymous false",
            f"password_file {pw_file.as_posix()}",
            f"acl_file {acl_file.as_posix()}",
            "persistence false",
            "log_dest stdout",
            "log_type error",
        ]
    ) + "\n"
    conf_file.write_text(conf_text, encoding="ascii")

    proc = subprocess.Popen([mosq_bin, "-c", str(conf_file)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ing_client = None
    ing_engine = None
    try:
        wait_for_port("127.0.0.1", port, timeout_s=5.0)
        print(f"[E2E] Mosquitto lokal aktif pada 127.0.0.1:{port} (ACL aktif)")

        # 1. Jalankan IngestionEngine tersambung ke broker nyata
        ing_engine = IngestionEngine(db_path)
        ing_connected = threading.Event()

        def on_ing_connect(client, userdata, flags, rc, properties=None):
            for t in [
                "iot5/+/+/telemetry/#",
                "iot5/+/+/event/#",
                "iot5/+/+/state/online",
                "iot5/+/+/ota/status",
                "iot5/+/+/ota/ack",
            ]:
                client.subscribe(t, qos=1)
            ing_connected.set()

        def on_ing_message(client, userdata, msg):
            ing_engine.process_message(msg.topic, msg.payload)

        ing_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="e2e-ingestion-5c")
        ing_client.username_pw_set("svc_ingestion_5c", p_ing)
        ing_client.on_connect = on_ing_connect
        ing_client.on_message = on_ing_message
        ing_client.connect("127.0.0.1", port, keepalive=30)
        ing_client.loop_start()
        assert ing_connected.wait(timeout=3.0), "Ingestion gagal terhubung ke Mosquitto"
        time.sleep(0.2)

        topic_prefix = "iot5/k5/esp32s3-kel5-01"
        topic_inf = f"{topic_prefix}/telemetry/inference"
        topic_state = f"{topic_prefix}/state/online"
        topic_alarm = f"{topic_prefix}/event/alarm"
        topic_health = f"{topic_prefix}/telemetry/health"
        topic_ota_status = f"{topic_prefix}/ota/status"
        topic_ota_ack = f"{topic_prefix}/ota/ack"

        # 2. Uji LWT nyata: perangkat konek dengan will message, kirim online/boot, lalu putus paksa (TCP RST/close)
        will_payload = {
            "schema_version": "1.0",
            "device_id": "esp32s3-kel5-01",
            "msg_id": "e2e-state-will-001",
            "ts": "1970-01-01T00:00:00Z",
            "ts_sync": False,
            "uptime_ms": 0,
            "fw_version": "0.1.0",
            "mode": "replay",
            "synthetic": True,
            "status": "offline",
            "alasan": "will",
            "slot_aktif": "A",
        }
        boot_payload = {
            **will_payload,
            "msg_id": "e2e-state-boot-001",
            "ts": utc_iso(),
            "ts_sync": True,
            "uptime_ms": 1000,
            "status": "online",
            "alasan": "boot",
        }

        dev_lwt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="e2e-dev-lwt")
        dev_lwt.username_pw_set("esp32s3-kel5-01", p_dev)
        dev_lwt.will_set(topic_state, json.dumps(will_payload), qos=1, retain=True)
        dev_lwt.connect("127.0.0.1", port, keepalive=3)
        dev_lwt.loop_start()
        dev_lwt.publish(topic_state, json.dumps(boot_payload), qos=1, retain=True).wait_for_publish()
        wait_until(
            lambda: ing_engine.conn.execute(
                "SELECT COUNT(*) FROM kejadian_state_online WHERE msg_id='e2e-state-boot-001'"
            ).fetchone()[0] == 1,
            desc="pesan state/online boot",
        )
        # Tutup soket secara paksa TANPA mengirim MQTT DISCONNECT agar broker memicu LWT
        dev_lwt.loop_stop()
        sock = dev_lwt.socket()
        if sock is not None:
            sock.close()
        wait_until(
            lambda: ing_engine.conn.execute(
                "SELECT COUNT(*) FROM kejadian_state_online WHERE msg_id='e2e-state-will-001'"
            ).fetchone()[0] == 1,
            timeout_s=6.0,
            desc="LWT will message dari Mosquitto",
        )
        print("[LULUS] 1. Real MQTT LWT (boot -> force socket close -> broker terbitkan will)")

        # 3. Kirim payload I1 sintetis resmi + duplikat QoS 1 (simulasi reconnect kirim ulang)
        i1_bytes = (ROOT / "docs" / "chapters" / "CH13_Uji_Integrasi" / "hasil_integrasi" / "I1" / "contoh_payload_sintetis_I1.json").read_bytes()
        dev = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="e2e-dev-main")
        dev.username_pw_set("esp32s3-kel5-01", p_dev)
        dev.connect("127.0.0.1", port, keepalive=30)
        dev.loop_start()
        dev.publish(topic_inf, i1_bytes, qos=1).wait_for_publish()
        wait_until(
            lambda: ing_engine.conn.execute("SELECT COUNT(*) FROM telemetri_inference").fetchone()[0] == 1,
            desc="payload I1 pertama",
        )
        # Putus & sambung ulang lalu kirim msg_id identik (T-MQTT-04)
        dev.loop_stop()
        dev.disconnect()
        dev.connect("127.0.0.1", port, keepalive=30)
        dev.loop_start()
        dev.publish(topic_inf, i1_bytes, qos=1).wait_for_publish()
        wait_until(
            lambda: ing_engine.conn.execute(
                "SELECT COUNT(*) FROM audit_penerimaan WHERE status='duplikat'"
            ).fetchone()[0] == 1,
            desc="deteksi duplikat msg_id pasca reconnect",
        )
        assert ing_engine.conn.execute("SELECT COUNT(*) FROM telemetri_inference").fetchone()[0] == 1
        print("[LULUS] 2. Payload I1 + deduplikasi QoS 1 pasca reconnect (1 tersimpan, 1 duplikat)")

        # 4. Uji T-ING-01..05 lewat broker nyata (harus mendarat di surat_mati)
        i1_obj = json.loads(i1_bytes.decode("utf-8"))
        invalid_msgs = [
            b"{rusak-json",  # T-ING-01
            json.dumps({**i1_obj, "msg_id": "bad-ver", "schema_version": "9.9"}).encode(),  # T-ING-02
            json.dumps({k: v for k, v in {**i1_obj, "msg_id": "bad-miss"}.items() if k != "mode"}).encode(),  # T-ING-03
            json.dumps({**i1_obj, "msg_id": "bad-id", "device_id": "esp32s3-salah"}).encode(),  # T-ING-04
            json.dumps({**i1_obj, "msg_id": "bad-big", "pad": "X" * 5000}).encode(),  # T-ING-05
            json.dumps({**i1_obj, "msg_id": "bad-live", "mode": "live"}).encode(),  # mode live ditolak
        ]
        for raw_bad in invalid_msgs:
            dev.publish(topic_inf, raw_bad, qos=1).wait_for_publish()
        wait_until(
            lambda: ing_engine.conn.execute("SELECT COUNT(*) FROM surat_mati").fetchone()[0] == len(invalid_msgs),
            desc="6 penolakan surat_mati",
        )
        reasons = [r[0] for r in ing_engine.conn.execute("SELECT alasan_tolak FROM surat_mati ORDER BY id").fetchall()]
        assert "json_tidak_sah" in reasons
        assert "versi_tidak_dikenal" in reasons
        assert "medan_hilang:mode" in reasons
        assert "id_tidak_cocok" in reasons
        assert "terlalu_besar" in reasons
        assert "tipe_salah:mode" in reasons
        print(f"[LULUS] 3. Validasi V1-V6 + tolak mode=live via Mosquitto -> surat_mati ({reasons})")

        # 5. Kirim telemetry/health & event/alarm (dengan karakter berbahaya untuk cek sanitasi allowlist)
        health_msg = {
            "schema_version": "1.0", "device_id": "esp32s3-kel5-01", "msg_id": "e2e-hlth-001",
            "ts": utc_iso(), "ts_sync": True, "uptime_ms": 15000, "fw_version": "0.1.0",
            "mode": "replay", "synthetic": True,
            "heap_bebas_byte": 180000, "rssi_dbm": -58, "reconnect_count": 1,
            "publish_gagal_count": 0, "reset_reason": "power_on", "slot_aktif": "A",
        }
        alarm_msg = {
            "schema_version": "1.0", "device_id": "esp32s3-kel5-01", "msg_id": "e2e-alm-001",
            "ts": utc_iso(), "ts_sync": True, "uptime_ms": 16000, "fw_version": "0.1.0",
            "mode": "replay", "synthetic": True,
            "jenis": "memori_rendah", "tingkat": "peringatan", "nilai_pemicu": 90000,
            "ambang": 100000, "pesan": "Heap rendah & \\input{x} $(whoami)",
        }
        dev.publish(topic_health, json.dumps(health_msg), qos=1).wait_for_publish()
        dev.publish(topic_alarm, json.dumps(alarm_msg), qos=1).wait_for_publish()
        wait_until(
            lambda: ing_engine.conn.execute("SELECT COUNT(*) FROM kejadian_alarm").fetchone()[0] == 1
            and ing_engine.conn.execute("SELECT COUNT(*) FROM telemetri_health").fetchone()[0] == 1,
            desc="health dan alarm",
        )
        pesan_db = ing_engine.conn.execute("SELECT pesan_bersih FROM kejadian_alarm WHERE msg_id='e2e-alm-001'").fetchone()[0]
        for bad_ch in ["\\", "&", "$", "{", "}"]:
            assert bad_ch not in pesan_db
        print(f"[LULUS] 4. Health & Alarm tersimpan, pesan disanitasi -> '{pesan_db}'")

        # 6. Uji alur OTA end-to-end sintetis melalui Mosquitto (svc_ota_5c -> dev -> status/ack -> ingestion)
        raw_fw = (b"IOT5-E2E-SYNTH-FW-" * 200)[:3500]
        fw_bin.write_bytes(raw_fw)
        ota_srv = OtaServerEngine(db_path)
        manifest, chunks = ota_srv.build_manifest(fw_bin, "ota-e2e-synth-01", "esp32s3-kel5-01", "0.1.1", 101, chunk_size=1024)
        ota_srv.close()

        recv_manifest = {}
        recv_chunks = {}
        ota_done = threading.Event()

        def on_dev_ota_msg(client, userdata, msg):
            data = json.loads(msg.payload.decode("utf-8"))
            if msg.topic.endswith("/ota/offer"):
                recv_manifest.update(data)
            elif msg.topic.endswith("/ota/chunk"):
                recv_chunks[data["seq"]] = base64.b64decode(data["data"])
                assert hashlib.sha256(recv_chunks[data["seq"]]).hexdigest() == data["chunk_sha256"]
                ack = {
                    "schema_version": "1.0", "device_id": "esp32s3-kel5-01",
                    "msg_id": f"e2e-ack-{data['seq']}", "ts": utc_iso(), "ts_sync": True,
                    "uptime_ms": 20000 + data["seq"], "fw_version": "0.1.0", "mode": "replay", "synthetic": True,
                    "campaign_id": data["campaign_id"], "seq": data["seq"],
                    "diterima": True, "chunk_hash_cocok": True,
                }
                client.publish(topic_ota_ack, json.dumps(ack), qos=1)
                if len(recv_chunks) == data["total"]:
                    ota_done.set()

        dev.on_message = on_dev_ota_msg
        dev.subscribe(f"{topic_prefix}/ota/offer", qos=1)
        dev.subscribe(f"{topic_prefix}/ota/chunk", qos=1)
        time.sleep(0.2)

        ota_pub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="e2e-ota-srv-5c")
        ota_pub.username_pw_set("svc_ota_5c", p_ota)
        ota_pub.connect("127.0.0.1", port, keepalive=30)
        ota_pub.loop_start()
        ota_pub.publish(f"{topic_prefix}/ota/offer", json.dumps(manifest), qos=1).wait_for_publish()
        # Uji urutan terbalik / duplikat seq=0 (idempotensi sisi penerima T-OTA-07)
        for ch in chunks:
            ota_pub.publish(f"{topic_prefix}/ota/chunk", json.dumps(ch), qos=1).wait_for_publish()
        ota_pub.publish(f"{topic_prefix}/ota/chunk", json.dumps(chunks[0]), qos=1).wait_for_publish()
        assert ota_done.wait(timeout=4.0), "Tidak semua chunk OTA diterima"
        reassembled = b"".join(recv_chunks[i] for i in range(manifest["chunk_count"]))
        assert sha256_bytes(reassembled) == manifest["fw_sha256"]

        # Terbitkan status CONFIRMED agar dasbor D4 ikut teruji
        ota_st = {
            "schema_version": "1.0", "device_id": "esp32s3-kel5-01", "msg_id": "e2e-ota-st-1",
            "ts": utc_iso(), "ts_sync": True, "uptime_ms": 25000, "fw_version": "0.1.1",
            "mode": "replay", "synthetic": True, "campaign_id": "ota-e2e-synth-01",
            "state": "CONFIRMED", "state_sebelumnya": "SELF_TEST", "alasan": None,
            "chunk_diterima": manifest["chunk_count"], "chunk_total": manifest["chunk_count"],
            "fw_version_berjalan": "0.1.1", "fw_version_sasaran": "0.1.1",
            "slot_aktif": "B", "slot_sasaran": "B",
        }
        dev.publish(topic_ota_status, json.dumps(ota_st), qos=1).wait_for_publish()
        wait_until(
            lambda: ing_engine.conn.execute("SELECT COUNT(*) FROM ota_ack_log").fetchone()[0] == manifest["chunk_count"]
            and ing_engine.conn.execute("SELECT COUNT(*) FROM kampanye_ota WHERE state='CONFIRMED'").fetchone()[0] == 1,
            desc="ota_ack_log dan kampanye_ota CONFIRMED",
        )
        ota_pub.loop_stop()
        ota_pub.disconnect()
        dev.loop_stop()
        dev.disconnect()
        print(f"[LULUS] 5. OTA offer + {manifest['chunk_count']} chunk Base64 (+duplikat seq=0) + SHA-256 + status/ack")

        # 7. Verifikasi API Dashboard D1-D6 dan ekspor CSV sementara
        snap = collect_dashboard_payload(db_path, window="all")
        assert snap["d1_d2_devices"][0]["status_code"] == "luring_hilang_kontak"
        assert snap["d5_ingestion"]["ditolak"] == len(invalid_msgs)
        # 2 duplikat: 1 dari telemetry/inference pasca reconnect + 1 dari ota/ack duplikat chunk seq=0
        assert snap["d5_ingestion"]["duplikat"] == 2, f"duplikat aktual={snap['d5_ingestion']['duplikat']}"
        assert snap["d4_ota_campaigns"][0]["state"] == "CONFIRMED"
        assert len(snap["d6_alarms"]) == 1
        ekspor_bukti_ingestion(ing_engine.conn, export_dir, ing_engine.counters)
        assert (export_dir / "surat_mati.csv").exists()
        assert (export_dir / "penghitung_penerimaan.csv").exists()
        print(f"[LULUS] 6. Dashboard D1-D6 & ekspor CSV terverifikasi (counters={ing_engine.counters})")
        print("[LULUS] Semua pengujian E2E broker sintetis selesai (data sementara, BUKAN bukti I2-I4 hardware).")
    finally:
        if ing_client is not None:
            ing_client.loop_stop()
            ing_client.disconnect()
        if ing_engine is not None:
            ing_engine.close()
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    run_e2e_synthetic()

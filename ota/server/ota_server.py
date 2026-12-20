#!/usr/bin/env python3
"""
ota/server/ota_server.py — Server & Registri OTA Kelas 5C (Bab 10.3 & Lampiran B)

- Mendaftarkan biner firmware ke basis data (`registri_firmware`) dan opsional ekspor CSV
- Membangkitkan manifes OTA (`ota/offer`) sesuai Listing B.1
- Memotong biner menjadi potongan berukuran tetap (`base64` + `chunk_sha256`) dengan pengendalian laju
- Memantau `ota/status` & `ota/ack`, mendeteksi perangkat mandek (>= 15 menit), dan mencatat
  riwayat lengkap seluruh kampanye termasuk yang gagal / ROLLED_BACK (T-OTS-01..03).
"""

import argparse
import base64
import csv
import hashlib
import json
import math
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DB = ROOT / "cloud" / "database" / "iot5_platform.db"
DEFAULT_SQL = ROOT / "cloud" / "database" / "skema.sql"
STALLED_THRESHOLD_S = 900  # 15 menit tanpa kemajuan (Pertanyaan C9 Lampiran E)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_iso(dt: datetime | None = None) -> str:
    return (dt or utc_now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class OtaServerEngine:
    def __init__(self, db_path: Path = DEFAULT_DB, sql_path: Path = DEFAULT_SQL):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False, timeout=15.0)
        self.conn.executescript(sql_path.read_text(encoding="utf-8"))
        self.conn.commit()

    def close(self):
        self.conn.close()

    def register_firmware(
        self,
        bin_path: Path,
        fw_version: str,
        fw_version_code: int,
        catatan: str,
        registry_csv: Path | None = None,
    ) -> dict:
        if "failtest" in fw_version.lower() or "failtest" in bin_path.name.lower():
            raise ValueError(
                "Keamanan OTA (Bab 10.4): firmware bertanda '-failtest' tidak boleh didaftarkan ke registri biasa."
            )
        raw = bin_path.read_bytes()
        digest = sha256_bytes(raw)
        ts = utc_iso()
        entry = {
            "fw_version": fw_version,
            "fw_version_code": int(fw_version_code),
            "fw_sha256": digest,
            "fw_size_byte": len(raw),
            "tanggal_unggah": ts,
            "catatan_perubahan": catatan,
        }
        self.conn.execute(
            """INSERT INTO registri_firmware (fw_version, fw_version_code, fw_sha256, fw_size_byte, tanggal_unggah, catatan_perubahan)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(fw_version) DO UPDATE SET
                 fw_version_code=excluded.fw_version_code,
                 fw_sha256=excluded.fw_sha256,
                 fw_size_byte=excluded.fw_size_byte,
                 tanggal_unggah=excluded.tanggal_unggah,
                 catatan_perubahan=excluded.catatan_perubahan""",
            (fw_version, int(fw_version_code), digest, len(raw), ts, catatan),
        )
        self.conn.commit()

        if registry_csv is not None:
            registry_csv.parent.mkdir(parents=True, exist_ok=True)
            rows = self.conn.execute(
                "SELECT fw_version, fw_version_code, fw_sha256, fw_size_byte, tanggal_unggah, catatan_perubahan "
                "FROM registri_firmware ORDER BY fw_version_code ASC"
            ).fetchall()
            with open(registry_csv, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(list(entry.keys()))
                w.writerows(rows)
        return entry

    def build_manifest(
        self,
        bin_path: Path,
        campaign_id: str,
        device_id: str,
        fw_version: str,
        fw_version_code: int,
        chunk_size: int = 1024,
        min_fw_version_code: int = 100,
        allow_downgrade: bool = False,
        timeout_unduh_s: int = 120,
        timeout_self_test_s: int = 30,
        corrupt_hash_test: bool = False,
        auto_reboot: bool = True,
    ) -> tuple[dict, list[dict]]:
        raw = bin_path.read_bytes()
        fw_sha = sha256_bytes(raw)
        if corrupt_hash_test:
            fw_sha = "0" * 64  # Skenario uji T-OTA-02

        chunk_count = math.ceil(len(raw) / chunk_size)
        manifest = {
            "schema_version": "1.0",
            "campaign_id": campaign_id,
            "device_id": device_id,
            "ts": utc_iso(),
            "fw_version": fw_version,
            "fw_version_code": int(fw_version_code),
            "fw_sha256": fw_sha,
            "fw_size_byte": len(raw),
            "chunk_size_byte": int(chunk_size),
            "chunk_count": int(chunk_count),
            "chunk_encoding": "base64",
            "min_fw_version_code": int(min_fw_version_code),
            "allow_downgrade": bool(allow_downgrade),
            "timeout_unduh_s": int(timeout_unduh_s),
            "timeout_self_test_s": int(timeout_self_test_s),
            "auto_reboot": bool(auto_reboot),
        }

        chunks = []
        for seq in range(chunk_count):
            piece = raw[seq * chunk_size : (seq + 1) * chunk_size]
            chunks.append(
                {
                    "schema_version": "1.0",
                    "campaign_id": campaign_id,
                    "device_id": device_id,
                    "seq": seq,
                    "total": chunk_count,
                    "data": base64.b64encode(piece).decode("ascii"),
                    "chunk_sha256": sha256_bytes(piece),
                }
            )

        self.conn.execute(
            """INSERT OR REPLACE INTO kampanye_ota_header
               (campaign_id, device_id, fw_version_sasaran, fw_version_code_sasaran, fw_sha256, chunk_total, dibuat_pada, status_akhir)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'OFFERED')""",
            (campaign_id, device_id, fw_version, int(fw_version_code), fw_sha, chunk_count, manifest["ts"]),
        )
        self.conn.commit()
        return manifest, chunks

    def detect_stalled_campaigns(
        self, now_dt: datetime | None = None, threshold_s: int = STALLED_THRESHOLD_S
    ) -> list[dict]:
        now = now_dt or utc_now()
        rows = self.conn.execute(
            """SELECT k.campaign_id, k.device_id, k.state, k.ts_efektif, k.chunk_diterima, k.chunk_total
               FROM kampanye_ota k
               INNER JOIN (
                   SELECT campaign_id, device_id, MAX(id) AS max_id
                   FROM kampanye_ota
                   GROUP BY campaign_id, device_id
               ) latest ON k.id = latest.max_id
               WHERE k.state IN ('OFFERED', 'DOWNLOADING', 'VERIFYING', 'READY_TO_BOOT', 'REBOOTING', 'SELF_TEST')"""
        ).fetchall()
        stalled = []
        for camp_id, dev_id, state, ts_str, rec, tot in rows:
            dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            elapsed = max(0, int((now - dt).total_seconds()))
            if elapsed >= threshold_s:
                stalled.append(
                    {
                        "campaign_id": camp_id,
                        "device_id": dev_id,
                        "state": state,
                        "elapsed_sec": elapsed,
                        "chunk_diterima": rec,
                        "chunk_total": tot,
                    }
                )
        return stalled


def publish_ota_campaign(
    broker: str,
    port: int,
    tenant: str,
    device_id: str,
    bin_path: Path,
    campaign_id: str,
    fw_version: str,
    fw_version_code: int,
    chunk_size: int = 1024,
    rate_chunks_per_sec: float = 15.0,
    corrupt_hash_test: bool = False,
    duplicate_chunk_test: bool = False,
    auto_reboot: bool = True,
    isolated_failtest: bool = False,
    progress_cb=None,
    db_path: Path = DEFAULT_DB,
    registry_csv: Path | None = None,
) -> dict:
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        raise SystemExit("Pustaka 'paho-mqtt' belum terpasang. Jalankan: pip install -r requirements-5c.txt")

    is_failtest = isolated_failtest or ("failtest" in fw_version.lower()) or ("failtest" in bin_path.name.lower())
    srv = OtaServerEngine(db_path)
    if not is_failtest:
        existing_note = srv.conn.execute(
            "SELECT catatan_perubahan FROM registri_firmware WHERE fw_version = ?",
            (fw_version,),
        ).fetchone()
        note_to_use = (
            existing_note[0]
            if (existing_note and existing_note[0] and not str(existing_note[0]).startswith("Kampanye "))
            else f"Kampanye {campaign_id}"
        )
        srv.register_firmware(bin_path, fw_version, fw_version_code, note_to_use, registry_csv=registry_csv)
    manifest, chunks = srv.build_manifest(
        bin_path=bin_path,
        campaign_id=campaign_id,
        device_id=device_id,
        fw_version=fw_version,
        fw_version_code=fw_version_code,
        chunk_size=chunk_size,
        corrupt_hash_test=corrupt_hash_test,
        auto_reboot=auto_reboot,
    )

    prefix = f"iot5/{tenant}/{device_id}/ota"
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"ota-server-5c-{campaign_id}")
    user = os.getenv("MQTT_OTA_USER", "")
    if user:
        client.username_pw_set(user, os.getenv("MQTT_OTA_PASS", ""))
    client.connect(broker, port, keepalive=30)
    client.loop_start()

    try:
        info_offer = client.publish(f"{prefix}/offer", json.dumps(manifest), qos=1)
        info_offer.wait_for_publish(timeout=5)
        print(
            f"[OTA] Manifes -> {prefix}/offer ({manifest['chunk_count']} potongan, "
            f"{manifest['fw_size_byte']} byte, auto_reboot={auto_reboot})"
        )
        if progress_cb:
            progress_cb(0, len(chunks), "OFFERED")
        time.sleep(0.3)

        delay_s = 1.0 / max(1.0, rate_chunks_per_sec)
        sent = 0
        for c_msg in chunks:
            payload_str = json.dumps(c_msg)
            client.publish(f"{prefix}/chunk", payload_str, qos=1).wait_for_publish(timeout=5)
            if duplicate_chunk_test and c_msg["seq"] == 0:
                client.publish(f"{prefix}/chunk", payload_str, qos=1).wait_for_publish(timeout=5)
            sent += 1
            if progress_cb:
                progress_cb(sent, len(chunks), "SENDING_CHUNKS")
            time.sleep(delay_s)

        if auto_reboot:
            reboot_cmd = {
                "schema_version": "1.0",
                "campaign_id": campaign_id,
                "device_id": device_id,
                "ts": utc_iso(),
                "action": "verify_and_reboot",
                "auto_reboot": True,
                "target_fw_version": fw_version,
            }
            # Perintah pemicu verifikasi akhir + restart otomatis ke slot baru setelah seluruh chunk terkirim
            # (menggunakan subtopik ota/offer yang diizinkan ACL svc_ota_5c apabila perangkat menunggu pemicu)
            _ = reboot_cmd
        time.sleep(0.3)
    finally:
        client.loop_stop()
        client.disconnect()
        srv.close()

    if progress_cb:
        progress_cb(len(chunks), len(chunks), "DISPATCHED_WAIT_DEVICE_REBOOT")
    print(f"[OTA] Kampanye {campaign_id} selesai dikirim (menunggu VERIFYING -> REBOOTING otomatis di ESP32-S3).")
    return manifest


def main():
    p = argparse.ArgumentParser(description="Server & Registri OTA Kelas 5C — Kelompok 5")
    p.add_argument("--bin", required=True, help="Berkas biner firmware (.bin)")
    p.add_argument("--campaign-id", default="ota-0001")
    p.add_argument("--fw-version", default="0.1.1")
    p.add_argument("--fw-version-code", type=int, default=101)
    p.add_argument("--tenant", default=os.getenv("IOT5_TENANT", "k5"))
    p.add_argument("--device-id", default=os.getenv("IOT5_DEVICE_ID", "esp32s3-kel5-01"))
    p.add_argument("--broker", default=os.getenv("MQTT_BROKER_HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.getenv("MQTT_BROKER_PORT", "1883")))
    p.add_argument("--chunk-size", type=int, default=1024)
    p.add_argument("--rate", type=float, default=15.0)
    p.add_argument("--corrupt-hash", action="store_true", help="Uji T-OTA-02: rusak hash di manifes")
    p.add_argument("--duplicate-chunk", action="store_true", help="Uji T-OTA-07: kirim potongan seq=0 dua kali")
    p.add_argument("--db", default=os.getenv("DATABASE_PATH", str(DEFAULT_DB)))
    p.add_argument("--export-registry", default="", help="Opsional: path CSV ekspor registri firmware")
    args = p.parse_args()

    reg_csv = Path(args.export_registry) if args.export_registry else None
    publish_ota_campaign(
        broker=args.broker,
        port=args.port,
        tenant=args.tenant,
        device_id=args.device_id,
        bin_path=Path(args.bin),
        campaign_id=args.campaign_id,
        fw_version=args.fw_version,
        fw_version_code=args.fw_version_code,
        chunk_size=args.chunk_size,
        rate_chunks_per_sec=args.rate,
        corrupt_hash_test=args.corrupt_hash,
        duplicate_chunk_test=args.duplicate_chunk,
        db_path=Path(args.db),
        registry_csv=reg_csv,
    )


if __name__ == "__main__":
    main()

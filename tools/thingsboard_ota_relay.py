#!/usr/bin/env python3
"""
tools/thingsboard_ota_relay.py — Relay Wireless OTA & Sinkronisasi ThingsBoard <-> SQLite Platform 5C

Menghubungkan Panel Upload `.bin` Dashboard 5C (`cloud/dashboard/server.py`) dengan
Firmware Wireless `#![no_std]` ESP32-S3 (`esp32s3_wifi_tb`) melalui ThingsBoard Cloud:
1. Mengunggah potongan `BEKU_V1.0` (`iot5_c0..iot5_c{N-1}`, Base64 + `chunk_sha256`) dan
   manifes `iot5_ota_offer` (15 field Lampiran B) ke ThingsBoard Cloud.
2. Menyinkronkan `iot5_state_online`, `iot5_telemetry`, `iot5_ota_status`, dan `iot5_ota_ack`
   dari ESP32-S3 di ThingsBoard Cloud langsung ke `IngestionEngine` (`iot5_platform.db`) tanpa
   menggelembungkan penghitung duplikat saat polling.

Keamanan (`T-SEC-04`):
- Tidak ada token, device ID, atau password yang di-hardcode di kode ini.
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ota" / "server"))
sys.path.insert(0, str(ROOT / "cloud" / "ingestion"))

from ingestion_service import IngestionEngine  # noqa: E402
from ota_server import OtaServerEngine  # noqa: E402


def utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_dotenv_if_present(dotenv_path: Path | None = None) -> None:
    p = dotenv_path or (ROOT / ".env")
    if not p.exists():
        return
    for raw_line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def tb_post_attributes(tb_host: str, tb_token: str, payload: dict, timeout_s: float = 15.0) -> None:
    url = f"https://{tb_host}/api/v1/{tb_token}/attributes"
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        resp.read()


def tb_get_client_attributes(
    tb_host: str, tb_token: str, keys: list[str], timeout_s: float = 10.0
) -> dict:
    joined = ",".join(keys)
    url = f"https://{tb_host}/api/v1/{tb_token}/attributes?clientKeys={joined}"
    with urllib.request.urlopen(url, timeout=timeout_s) as resp:
        obj = json.loads(resp.read().decode("utf-8", errors="replace"))
    return obj.get("client", {}) if isinstance(obj, dict) else {}


def publish_ota_campaign_thingsboard(
    *,
    tb_host: str,
    tb_token: str,
    tenant: str,
    device_id: str,
    bin_path: Path,
    campaign_id: str,
    fw_version: str,
    fw_version_code: int,
    chunk_size: int = 4096,
    allow_downgrade: bool = False,
    corrupt_hash_test: bool = False,
    auto_reboot: bool = True,
    isolated_failtest: bool = False,
    progress_cb=None,
    db_path: Path | None = None,
    registry_csv: Path | None = None,
) -> dict:
    if not tb_token:
        raise ValueError("TB_ACCESS_TOKEN belum diset untuk pengiriman OTA via ThingsBoard.")

    raw = bin_path.read_bytes()
    if len(raw) == 0:
        raise ValueError("File firmware .bin kosong.")

    is_fail = ("failtest" in bin_path.name.lower()) or ("failtest" in fw_version.lower())
    if is_fail and not isolated_failtest:
        raise ValueError("Firmware '-failtest' dilarang dikirim tanpa mode isolated_failtest=True.")

    if db_path is not None and not isolated_failtest:
        srv = OtaServerEngine(db_path)
        try:
            srv.register_firmware(
                bin_path,
                fw_version,
                fw_version_code,
                f"Deploy ThingsBoard campaign {campaign_id}",
                registry_csv=registry_csv,
            )
        finally:
            srv.close()

    # Ukuran chunk untuk relay ThingsBoard diselaraskan ke maksimal 4096 byte (1 sektor NOR Flash).
    eff_chunk_size = max(1024, min(4096, int(chunk_size)))
    total_chunks = math.ceil(len(raw) / eff_chunk_size)
    fw_digest = sha256_hex(raw)
    if corrupt_hash_test:
        fw_digest = ("0" if fw_digest[0] != "0" else "f") + fw_digest[1:]

    if progress_cb:
        progress_cb(0, total_chunks, "TB_RESET_OFFER")

    # Kosongkan offer lama terlebih dahulu agar ESP32-S3 tidak membaca chunk setengah terunggah.
    tb_post_attributes(tb_host, tb_token, {"iot5_ota_offer": {}})

    # Unggah potongan dalam batch @ 6 chunk (~34 KB Base64 JSON per request HTTPS) agar cepat & andal.
    batch_payload: dict[str, dict] = {}
    batch_size = 6
    sent = 0
    for seq in range(total_chunks):
        part = raw[seq * eff_chunk_size : (seq + 1) * eff_chunk_size]
        chunk_obj = {
            "schema_version": "1.0",
            "campaign_id": campaign_id,
            "device_id": device_id,
            "seq": seq,
            "total": total_chunks,
            "data": base64.b64encode(part).decode("ascii"),
            "chunk_sha256": sha256_hex(part),
        }
        batch_payload[f"iot5_c{seq}"] = chunk_obj
        if len(batch_payload) >= batch_size or seq == total_chunks - 1:
            tb_post_attributes(tb_host, tb_token, batch_payload, timeout_s=20.0)
            sent = seq + 1
            batch_payload.clear()
            if progress_cb:
                progress_cb(sent, total_chunks, "TB_UPLOADING_CHUNKS")

    manifest = {
        "schema_version": "1.0",
        "campaign_id": campaign_id,
        "device_id": device_id,
        "ts": utc_iso(),
        "fw_version": fw_version,
        "fw_version_code": int(fw_version_code),
        "fw_sha256": fw_digest,
        "fw_size_byte": len(raw),
        "chunk_size_byte": eff_chunk_size,
        "chunk_count": total_chunks,
        "chunk_encoding": "base64",
        "min_fw_version_code": 100,
        "allow_downgrade": bool(allow_downgrade),
        "timeout_unduh_s": 180,
        "timeout_self_test_s": 30,
        "auto_reboot": bool(auto_reboot),
    }
    tb_post_attributes(tb_host, tb_token, {"iot5_ota_offer": manifest})
    if progress_cb:
        progress_cb(total_chunks, total_chunks, "TB_OFFER_PUBLISHED")
    return manifest


class ThingsBoardSyncWorker:
    """Menyinkronkan status OTA & telemetri ESP32-S3 dari ThingsBoard Cloud ke SQLite Platform 5C."""

    def __init__(
        self,
        db_path: Path,
        tb_host: str,
        tb_token: str,
        tenant: str = "k5",
        device_id: str = "esp32s3-kel5-01",
    ) -> None:
        self.db_path = db_path
        self.tb_host = tb_host
        self.tb_token = tb_token
        self.tenant = tenant
        self.device_id = device_id
        self._seen_keys: set[str] = set()
        self._stop = threading.Event()

    def sync_once(self) -> int:
        if not self.tb_token:
            return 0
        attrs = tb_get_client_attributes(
            self.tb_host,
            self.tb_token,
            ["iot5_state_online", "iot5_telemetry", "iot5_ota_status", "iot5_ota_ack"],
        )
        if not attrs:
            return 0

        ingested = 0
        mapping = [
            ("iot5_state_online", f"iot5/{self.tenant}/{self.device_id}/state/online"),
            ("iot5_telemetry", f"iot5/{self.tenant}/{self.device_id}/telemetry/inference"),
            ("iot5_ota_status", f"iot5/{self.tenant}/{self.device_id}/ota/status"),
        ]

        eng = IngestionEngine(db_path=self.db_path)
        try:
            for attr_key, topic in mapping:
                obj = attrs.get(attr_key)
                if not isinstance(obj, dict):
                    continue
                obj = dict(obj)
                if attr_key == "iot5_ota_status" and obj.get("campaign_id") and obj.get("state"):
                    # Pastikan msg_id unik lintas-reboot (mis. DOWNLOADING vs CONFIRMED pasca-reset)
                    obj["msg_id"] = f"ota-{obj['campaign_id']}-{obj['state']}-{obj.get('uptime_ms', 0)}"
                dedup_token = f"{attr_key}:{obj.get('msg_id')}:{obj.get('state', '')}"
                if not obj.get("msg_id") or dedup_token in self._seen_keys:
                    continue
                self._seen_keys.add(dedup_token)
                raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                eng.process_message(topic, raw)
                ingested += 1
        finally:
            eng.close()
        return ingested

    def start_background(self, interval_s: float = 2.5) -> threading.Thread:
        def _loop() -> None:
            while not self._stop.is_set():
                try:
                    self.sync_once()
                except Exception:
                    pass
                self._stop.wait(interval_s)

        t = threading.Thread(target=_loop, daemon=True, name="iot5-tb-sqlite-sync")
        t.start()
        return t

    def stop(self) -> None:
        self._stop.set()

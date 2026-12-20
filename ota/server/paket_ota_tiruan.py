#!/usr/bin/env python3
"""
ota/server/paket_ota_tiruan.py — Generator Paket OTA Tiruan M2 (Bab 1.5)

Membuat berkas biner tiruan + manifes JSON (BERLABEL SINTETIS/TIRUAN) untuk pengujian
awal klien OTA Febri (5A) sebelum kampanye firmware ESP32-S3 nyata dijalankan.
Hasil disimpan ke direktori keluaran sementara yang ditentukan pengguna (tidak diklaim
sebagai firmware produksi ESP32-S3).
"""

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description="Buat paket OTA tiruan M2 (sintetis)")
    p.add_argument("--out-dir", default="tmp_ota_tiruan")
    p.add_argument("--device-id", default="esp32s3-kel5-01")
    p.add_argument("--fw-version", default="0.1.1-tiruan")
    p.add_argument("--fw-version-code", type=int, default=101)
    p.add_argument("--chunk-size", type=int, default=1024)
    p.add_argument("--size", type=int, default=4096)
    args = p.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = (b"IOT5-KEL5-STUB-M2-" * math.ceil(args.size / 18))[: args.size]
    bin_path = out_dir / f"firmware_tiruan_m2_v{args.fw_version}.bin"
    bin_path.write_bytes(raw)

    digest = hashlib.sha256(raw).hexdigest()
    manifest = {
        "_catatan": "(sintetis) Paket OTA tiruan untuk uji integrasi awal M2, bukan firmware ESP32-S3 nyata.",
        "schema_version": "1.0",
        "campaign_id": "ota-tiruan-m2-01",
        "device_id": args.device_id,
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fw_version": args.fw_version,
        "fw_version_code": args.fw_version_code,
        "fw_sha256": digest,
        "fw_size_byte": len(raw),
        "chunk_size_byte": args.chunk_size,
        "chunk_count": math.ceil(len(raw) / args.chunk_size),
        "chunk_encoding": "base64",
        "min_fw_version_code": 100,
        "allow_downgrade": False,
        "timeout_unduh_s": 120,
        "timeout_self_test_s": 30,
    }
    man_path = out_dir / f"firmware_tiruan_m2_v{args.fw_version}.manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[STUB M2] Dibuat: {bin_path} ({len(raw)} byte, sha256={digest[:16]}...)")
    print(f"[STUB M2] Manifes: {man_path}")


if __name__ == "__main__":
    main()

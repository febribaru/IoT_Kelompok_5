#!/usr/bin/env python3
"""Validator konfigurasi pemetaan versi firmware ke warna LED RGB (Chapter 10 Add-on Febri).

Memvalidasi `ota/konfigurasi_versi_led.json` terhadap aturan wajib:
1. Tidak ada `fw_version` duplikat.
2. Tidak ada `fw_version_code` duplikat.
3. Urutan `fw_version` (SemVer `MAJOR.MINOR.PATCH`) konsisten monotonik dengan `fw_version_code`.
4. Format RGB valid (`[R, G, B]` bilangan bulat `0..=255`), tidak bernilai hitam `[0, 0, 0]`,
   dan tidak memakai warna status khusus (`self_test_kuning` maupun `rollback_atau_error_merah`).
5. Tidak ada dua versi berbeda yang menggunakan warna RGB yang sama.
6. Opsional `--export-rust`: menghasilkan `firmware/src/versi_led.rs` secara otomatis dan deterministik.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


class LedConfigValidationError(ValueError):
    """Galat validasi aturan versi firmware dan warna LED RGB."""


def parse_semver_tuple(ver_str: str) -> tuple[int, int, int]:
    m = SEMVER_RE.fullmatch(ver_str.strip())
    if not m:
        raise LedConfigValidationError(
            f"Format fw_version '{ver_str}' tidak valid (gunakan MAJOR.MINOR.PATCH, mis. '0.1.0')."
        )
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def parse_rgb_triplet(nama: str, raw: Any) -> tuple[int, int, int]:
    if not isinstance(raw, list) or len(raw) != 3:
        raise LedConfigValidationError(f"Field '{nama}' harus berupa list 3 bilangan bulat [R, G, B].")
    vals: list[int] = []
    for idx, ch in enumerate(raw):
        if not isinstance(ch, int) or isinstance(ch, bool) or not (0 <= ch <= 255):
            raise LedConfigValidationError(
                f"Kanal warna '{nama}[{idx}]' = {ch} tidak valid (wajib int 0..255)."
            )
        vals.append(ch)
    return vals[0], vals[1], vals[2]


def validasi_konfigurasi_led(data: dict[str, Any]) -> list[dict[str, Any]]:
    reserved_raw = data.get("warna_status_dicadangkan", {})
    if not isinstance(reserved_raw, dict):
        raise LedConfigValidationError("Objek 'warna_status_dicadangkan' wajib tersedia.")

    kuning_st = parse_rgb_triplet("self_test_kuning", reserved_raw.get("self_test_kuning", [255, 180, 0]))
    merah_rb = parse_rgb_triplet(
        "rollback_atau_error_merah", reserved_raw.get("rollback_atau_error_merah", [255, 0, 0])
    )
    mati = (0, 0, 0)
    terlarang = {kuning_st, merah_rb, mati}

    daftar = data.get("daftar_versi")
    if not isinstance(daftar, list) or len(daftar) == 0:
        raise LedConfigValidationError("Field 'daftar_versi' harus berisi minimal 1 entri versi.")

    seen_versions: dict[str, int] = {}
    seen_codes: dict[int, str] = {}
    seen_colors: dict[tuple[int, int, int], str] = {}
    parsed_entries: list[dict[str, Any]] = []

    prev_semver: tuple[int, int, int] | None = None
    prev_code: int | None = None

    for idx, item in enumerate(daftar):
        if not isinstance(item, dict):
            raise LedConfigValidationError(f"daftar_versi[{idx}] harus berupa objek.")

        fw_ver = str(item.get("fw_version", "")).strip()
        semver = parse_semver_tuple(fw_ver)

        fw_code = item.get("fw_version_code")
        if not isinstance(fw_code, int) or isinstance(fw_code, bool) or fw_code <= 0:
            raise LedConfigValidationError(
                f"daftar_versi[{idx}].fw_version_code harus bilangan bulat positif."
            )

        nama_warna = str(item.get("nama_warna", "")).strip()
        if not nama_warna:
            raise LedConfigValidationError(f"daftar_versi[{idx}].nama_warna tidak boleh kosong.")

        rgb = parse_rgb_triplet(f"daftar_versi[{idx}].rgb", item.get("rgb"))

        if fw_ver in seen_versions:
            raise LedConfigValidationError(f"Terdeteksi fw_version duplikat: '{fw_ver}'.")
        if fw_code in seen_codes:
            raise LedConfigValidationError(
                f"Terdeteksi fw_version_code duplikat: {fw_code} (dipakai oleh '{seen_codes[fw_code]}' dan '{fw_ver}')."
            )
        if rgb in terlarang:
            raise LedConfigValidationError(
                f"Versi '{fw_ver}' memakai warna RGB {list(rgb)} yang dicadangkan untuk status sistem/mati."
            )
        if rgb in seen_colors:
            raise LedConfigValidationError(
                f"Terdeteksi warna RGB duplikat {list(rgb)} antara versi '{seen_colors[rgb]}' dan '{fw_ver}'."
            )

        if prev_semver is not None and prev_code is not None:
            if not (semver > prev_semver and fw_code > prev_code):
                raise LedConfigValidationError(
                    f"Urutan versi dan version_code tidak konsisten monotonik pada '{fw_ver}' (code={fw_code}) "
                    f"setelah versi sebelumnya {prev_semver} (code={prev_code})."
                )

        seen_versions[fw_ver] = fw_code
        seen_codes[fw_code] = fw_ver
        seen_colors[rgb] = fw_ver
        prev_semver = semver
        prev_code = fw_code

        parsed_entries.append(
            {
                "fw_version": fw_ver,
                "fw_version_code": fw_code,
                "nama_warna": nama_warna,
                "rgb": rgb,
            }
        )

    return parsed_entries


def render_versi_led_rs(entries: list[dict[str, Any]], active_idx: int = 0) -> str:
    aktif = entries[active_idx]
    items_rust: list[str] = []
    for e in entries:
        r, g, b = e["rgb"]
        items_rust.append(
            "    EntriWarnaVersi {\n"
            f'        fw_version: "{e["fw_version"]}",\n'
            f'        fw_version_code: {e["fw_version_code"]},\n'
            f'        nama_warna: "{e["nama_warna"]}",\n'
            f"        warna: RgbColor::baru({r}, {g}, {b}),\n"
            "    },"
        )
    blok = "\n".join(items_rust)
    return (
        "//! Tabel pemetaan versi firmware ke identitas warna LED RGB (`#![no_std]`).\n"
        "//!\n"
        "//! Selaras dengan `ota/konfigurasi_versi_led.json` dan divalidasi oleh `tools/validasi_versi_led.py`.\n"
        "//! Dapat diperbarui otomatis melalui:\n"
        "//! `python tools/validasi_versi_led.py --config ota/konfigurasi_versi_led.json --export-rust firmware/src/versi_led.rs`\n\n"
        "use crate::led_indicator::{EntriWarnaVersi, RgbColor};\n\n"
        "/// Versi semantik firmware yang sedang dikompilasi saat ini.\n"
        f'pub const FW_VERSION_AKTIF_DEFAULT: &str = "{aktif["fw_version"]}";\n\n'
        "/// Kode numerik monotonik firmware yang sedang dikompilasi saat ini.\n"
        f'pub const FW_VERSION_CODE_AKTIF_DEFAULT: u32 = {aktif["fw_version_code"]};\n\n'
        "/// Daftar resmi pemetaan versi firmware ke warna LED RGB unik.\n"
        "/// Catatan: Merupakan konfigurasi rilis pengembangan/pengujian OTA, bukan klaim rilis produksi final.\n"
        f"pub const TABEL_VERSI_LED: [EntriWarnaVersi<'static>; {len(entries)}] = [\n"
        f"{blok}\n"
        "];\n"
    )


def jalankan_self_test() -> int:
    # 1. Konfigurasi valid harus lulus
    valid_cfg = {
        "warna_status_dicadangkan": {
            "self_test_kuning": [255, 180, 0],
            "rollback_atau_error_merah": [255, 0, 0],
        },
        "daftar_versi": [
            {"fw_version": "0.1.0", "fw_version_code": 100, "nama_warna": "Biru", "rgb": [0, 80, 255]},
            {"fw_version": "0.1.1", "fw_version_code": 101, "nama_warna": "Hijau", "rgb": [0, 200, 60]},
        ],
    }
    entri = validasi_konfigurasi_led(valid_cfg)
    assert len(entri) == 2

    # 2. Duplikat warna harus ditolak
    dup_color = json.loads(json.dumps(valid_cfg))
    dup_color["daftar_versi"][1]["rgb"] = [0, 80, 255]
    try:
        validasi_konfigurasi_led(dup_color)
        return 1
    except LedConfigValidationError:
        pass

    # 3. Ketidakkonsistenan SemVer vs version_code harus ditolak
    bad_order = json.loads(json.dumps(valid_cfg))
    bad_order["daftar_versi"][1]["fw_version_code"] = 99
    try:
        validasi_konfigurasi_led(bad_order)
        return 1
    except LedConfigValidationError:
        pass

    with tempfile.TemporaryDirectory() as tmpdir:
        out_rs = Path(tmpdir) / "versi_led.rs"
        out_rs.write_text(render_versi_led_rs(entri), encoding="utf-8")
        assert "TABEL_VERSI_LED" in out_rs.read_text(encoding="utf-8")

    print("[LULUS] Self-test validasi_versi_led.py berhasil.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validasi aturan unik versi firmware & warna LED RGB untuk OTA Chapter 10."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("ota/konfigurasi_versi_led.json"),
        help="Path file JSON konfigurasi versi-LED (default: ota/konfigurasi_versi_led.json).",
    )
    parser.add_argument(
        "--export-rust",
        type=Path,
        help="Opsional: ekspor tabel tervalidasi ke firmware/src/versi_led.rs.",
    )
    parser.add_argument(
        "--active-version",
        type=str,
        help="Opsional: tetapkan fw_version aktif saat mengekspor versi_led.rs (default: entri pertama).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Jalankan uji internal validator.",
    )
    args = parser.parse_args()

    if args.self_test:
        return jalankan_self_test()

    if not args.config.is_file():
        print(f"[GALAT] Berkas konfigurasi tidak ditemukan: {args.config}", file=sys.stderr)
        return 1

    try:
        data = json.loads(args.config.read_text(encoding="utf-8"))
        entries = validasi_konfigurasi_led(data)
    except (OSError, json.JSONDecodeError, LedConfigValidationError) as exc:
        print(f"[GALAT VALIDASI LED] {exc}", file=sys.stderr)
        return 1

    active_idx = 0
    if args.active_version:
        matches = [i for i, e in enumerate(entries) if e["fw_version"] == args.active_version]
        if not matches:
            print(
                f"[GALAT] --active-version '{args.active_version}' tidak terdaftar di {args.config}.",
                file=sys.stderr,
            )
            return 1
        active_idx = matches[0]

    print(f"[VALIDASI LULUS] {len(entries)} entri versi-LED unik dan konsisten di {args.config}:")
    for e in entries:
        print(
            f"  - v{e['fw_version']} (code={e['fw_version_code']}): "
            f"{e['nama_warna']} RGB={list(e['rgb'])}"
        )

    if args.export_rust is not None:
        kode_rs = render_versi_led_rs(entries, active_idx=active_idx)
        args.export_rust.parent.mkdir(parents=True, exist_ok=True)
        args.export_rust.write_text(kode_rs, encoding="utf-8", newline="\n")
        print(f"[SUKSES] Tabel Rust diperbarui di {args.export_rust}")

    return 0


if __name__ == "__main__":
    sys.exit(main())

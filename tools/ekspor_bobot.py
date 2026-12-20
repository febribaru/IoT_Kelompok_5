#!/usr/bin/env python3
"""Generator otomatis `firmware/src/model.rs` dari artefak model Python (Chapter 7).

Aturan Integritas:
- Dilarang menyalin angka bobot secara manual ke kode Rust.
- Skrip ini membaca artefak JSON terlatih dari PIC Putra (Chapter 5), memvalidasi
  dimensi, parameter preprocessing, parameter kuantisasi, serta batas anggaran memori
  ESP32-S3-WROOM-1-N16R8, menghitung SHA-256 berkas sumber, lalu menghasilkan file
  `firmware/src/model.rs` yang deterministik (reproducible) dan kompatibel `#![no_std]`.
- Jangan menjalankan generator dengan bobot palsu untuk ditimpa ke `firmware/src/model.rs`.
  Gunakan `--self-test` untuk memverifikasi generator di direktori sementara.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path
from typing import Any

MAX_FEATURES = 256
MAX_HIDDEN_NEURONS = 128
MAX_CLASSES = 16
BATAS_MAKS_BOBOT_BYTES = 256 * 1024  # 256 KB di .rodata Flash ESP32-S3 N16R8


class ValidationError(ValueError):
    """Galat validasi skema atau nilai numerik artefak model."""


def _pastikan_finite_list(nama: str, nilai_list: list[Any], panjang: int | None = None) -> list[float]:
    if not isinstance(nilai_list, list):
        raise ValidationError(f"Field '{nama}' harus berupa list angka.")
    if panjang is not None and len(nilai_list) != panjang:
        raise ValidationError(
            f"Panjang '{nama}' tidak sesuai: diharapkan {panjang}, diterima {len(nilai_list)}."
        )
    hasil: list[float] = []
    for idx, val in enumerate(nilai_list):
        if not isinstance(val, (int, float)) or isinstance(val, bool):
            raise ValidationError(f"Elemen '{nama}[{idx}]' bukan angka numerik.")
        fval = float(val)
        if not math.isfinite(fval):
            raise ValidationError(f"Elemen '{nama}[{idx}]' bernilai NaN atau Infinite.")
        hasil.append(fval)
    return hasil


def _pastikan_int_list(
    nama: str, nilai_list: list[Any], panjang: int, min_val: int, max_val: int
) -> list[int]:
    if not isinstance(nilai_list, list) or len(nilai_list) != panjang:
        raise ValidationError(
            f"Panjang '{nama}' tidak sesuai: diharapkan {panjang}, diterima "
            f"{len(nilai_list) if isinstance(nilai_list, list) else 'bukan-list'}."
        )
    hasil: list[int] = []
    for idx, val in enumerate(nilai_list):
        if not isinstance(val, int) or isinstance(val, bool):
            raise ValidationError(f"Elemen '{nama}[{idx}]' harus berupa bilangan bulat (int).")
        if val < min_val or val > max_val:
            raise ValidationError(
                f"Elemen '{nama}[{idx}]' = {val} berada di luar rentang [{min_val}, {max_val}]."
            )
        hasil.append(val)
    return hasil


def _format_f32(val: float) -> str:
    if val == 0.0:
        return "0.0_f32"
    return f"{val:.8e}_f32"


def _format_array_rust(nama_konst: str, tipe_elemen: str, elemen_str: list[str], kolom: int = 8) -> str:
    n = len(elemen_str)
    if n == 0:
        return f"pub const {nama_konst}: [{tipe_elemen}; 0] = [];\n"
    baris_isi: list[str] = []
    for i in range(0, n, kolom):
        potongan = ", ".join(elemen_str[i : i + kolom])
        baris_isi.append(f"    {potongan},")
    isi = "\n".join(baris_isi)
    return f"pub const {nama_konst}: [{tipe_elemen}; {n}] = [\n{isi}\n];\n"


def hitung_sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for blok in iter(lambda: f.read(65536), b""):
            h.update(blok)
    return h.hexdigest()


def validasi_dan_render_model_rs(data: dict[str, Any], sha256_hex: str, nama_sumber: str) -> tuple[str, int]:
    """Memvalidasi struktur artefak JSON dan menghasilkan kode `model.rs` beserta ukuran bobot (byte)."""
    meta = data.get("metadata")
    if not isinstance(meta, dict):
        raise ValidationError("Objek 'metadata' wajib tersedia di artefak JSON.")

    nama_model = str(meta.get("nama_model", "")).strip()
    versi_model = str(meta.get("versi_model", "")).strip()
    arsitektur = str(meta.get("arsitektur", "")).strip().lower()
    if not nama_model or not versi_model or not arsitektur:
        raise ValidationError("metadata.nama_model, metadata.versi_model, dan metadata.arsitektur wajib diisi.")

    jumlah_fitur = meta.get("jumlah_fitur")
    jumlah_kelas = meta.get("jumlah_kelas")
    if not isinstance(jumlah_fitur, int) or not (1 <= jumlah_fitur <= MAX_FEATURES):
        raise ValidationError(f"metadata.jumlah_fitur harus bilangan bulat 1..={MAX_FEATURES}.")
    if not isinstance(jumlah_kelas, int) or not (1 <= jumlah_kelas <= MAX_CLASSES):
        raise ValidationError(f"metadata.jumlah_kelas harus bilangan bulat 1..={MAX_CLASSES}.")

    label_kelas = _pastikan_int_list("metadata.label_kelas", meta.get("label_kelas", []), jumlah_kelas, 0, 255)
    nama_kelas_raw = meta.get("nama_kelas", [])
    if not isinstance(nama_kelas_raw, list) or len(nama_kelas_raw) != jumlah_kelas:
        raise ValidationError(f"metadata.nama_kelas harus berisi {jumlah_kelas} nama kelas.")
    nama_kelas = [str(x).strip() for x in nama_kelas_raw]

    total_bobot_bytes = 0
    blok_konstanta: list[str] = []

    # 1. Preprocessing
    prep = data.get("preprocessing", {"jenis": "identity"})
    if not isinstance(prep, dict):
        raise ValidationError("Objek 'preprocessing' harus berupa dictionary.")
    jenis_prep = str(prep.get("jenis", "identity")).strip().lower()

    if jenis_prep == "identity":
        prep_expr = "PreprocessingSpec::Identity"
    elif jenis_prep == "standard_scaler":
        mean_vals = _pastikan_finite_list("preprocessing.mean", prep.get("mean", []), jumlah_fitur)
        scale_vals = _pastikan_finite_list("preprocessing.scale", prep.get("scale", []), jumlah_fitur)
        for idx, s in enumerate(scale_vals):
            if s <= 0.0:
                raise ValidationError(f"preprocessing.scale[{idx}] harus > 0 (diterima {s}).")
        blok_konstanta.append(
            _format_array_rust("PREP_MEAN", "f32", [_format_f32(v) for v in mean_vals], kolom=4)
        )
        blok_konstanta.append(
            _format_array_rust("PREP_SCALE", "f32", [_format_f32(v) for v in scale_vals], kolom=4)
        )
        total_bobot_bytes += jumlah_fitur * 4 * 2
        prep_expr = "PreprocessingSpec::StandardScaler {\n        mean: &PREP_MEAN,\n        scale: &PREP_SCALE,\n    }"
    elif jenis_prep == "minmax_scaler":
        dmin_vals = _pastikan_finite_list("preprocessing.data_min", prep.get("data_min", []), jumlah_fitur)
        scale_vals = _pastikan_finite_list("preprocessing.scale", prep.get("scale", []), jumlah_fitur)
        min_offset = float(prep.get("min_offset", 0.0))
        if not math.isfinite(min_offset):
            raise ValidationError("preprocessing.min_offset harus berhingga.")
        for idx, s in enumerate(scale_vals):
            if s < 0.0:
                raise ValidationError(f"preprocessing.scale[{idx}] tidak boleh negatif.")
        blok_konstanta.append(
            _format_array_rust("PREP_DATA_MIN", "f32", [_format_f32(v) for v in dmin_vals], kolom=4)
        )
        blok_konstanta.append(
            _format_array_rust("PREP_SCALE", "f32", [_format_f32(v) for v in scale_vals], kolom=4)
        )
        total_bobot_bytes += jumlah_fitur * 4 * 2
        prep_expr = (
            "PreprocessingSpec::MinMaxScaler {\n"
            "        data_min: &PREP_DATA_MIN,\n"
            "        scale: &PREP_SCALE,\n"
            f"        min_offset: {_format_f32(min_offset)},\n"
            "    }"
        )
    else:
        raise ValidationError(
            f"preprocessing.jenis '{jenis_prep}' tidak didukung (gunakan identity, standard_scaler, atau minmax_scaler)."
        )

    # 2. Payload Model
    model_obj = data.get("model")
    if not isinstance(model_obj, dict):
        raise ValidationError("Objek 'model' wajib tersedia di artefak JSON.")

    impor_tambahan: set[str] = set()

    if arsitektur == "linear_f32":
        w_vals = _pastikan_finite_list(
            "model.weights", model_obj.get("weights", []), jumlah_kelas * jumlah_fitur
        )
        b_vals = _pastikan_finite_list("model.biases", model_obj.get("biases", []), jumlah_kelas)
        gunakan_softmax = bool(model_obj.get("gunakan_softmax", True))
        blok_konstanta.append(
            _format_array_rust("LINEAR_WEIGHTS", "f32", [_format_f32(v) for v in w_vals], kolom=4)
        )
        blok_konstanta.append(
            _format_array_rust("LINEAR_BIASES", "f32", [_format_f32(v) for v in b_vals], kolom=4)
        )
        total_bobot_bytes += (len(w_vals) + len(b_vals)) * 4
        payload_expr = (
            "PayloadModel::LinearF32 {\n"
            "        weights: &LINEAR_WEIGHTS,\n"
            "        biases: &LINEAR_BIASES,\n"
            f"        gunakan_softmax: {'true' if gunakan_softmax else 'false'},\n"
            "    }"
        )

    elif arsitektur == "mlp_int8":
        impor_tambahan.update(["JenisAktivasi", "LayerDenseInt8"])
        layers_raw = model_obj.get("layers", [])
        if not isinstance(layers_raw, list) or len(layers_raw) == 0:
            raise ValidationError("model.layers untuk mlp_int8 harus berisi minimal 1 layer.")
        gunakan_softmax = bool(model_obj.get("gunakan_softmax", True))
        layer_items_rust: list[str] = []
        prev_dim = jumlah_fitur

        for idx_l, lyr in enumerate(layers_raw):
            if not isinstance(lyr, dict):
                raise ValidationError(f"model.layers[{idx_l}] harus berupa objek.")
            in_dim = lyr.get("in_dim")
            out_dim = lyr.get("out_dim")
            is_last = idx_l + 1 == len(layers_raw)
            if in_dim != prev_dim:
                raise ValidationError(
                    f"Layer {idx_l}: in_dim ({in_dim}) tidak cocok dengan dimensi sebelumnya ({prev_dim})."
                )
            if not isinstance(out_dim, int) or out_dim <= 0:
                raise ValidationError(f"Layer {idx_l}: out_dim tidak valid.")
            if not is_last and out_dim > MAX_HIDDEN_NEURONS:
                raise ValidationError(
                    f"Layer {idx_l}: out_dim ({out_dim}) melebihi MAX_HIDDEN_NEURONS ({MAX_HIDDEN_NEURONS})."
                )
            if is_last and out_dim != jumlah_kelas:
                raise ValidationError(
                    f"Layer terakhir harus memiliki out_dim == jumlah_kelas ({jumlah_kelas}), diterima {out_dim}."
                )

            w_q = _pastikan_int_list(
                f"layers[{idx_l}].weights", lyr.get("weights", []), out_dim * in_dim, -128, 127
            )
            b_q = _pastikan_int_list(
                f"layers[{idx_l}].biases", lyr.get("biases", []), out_dim, -(2**31), 2**31 - 1
            )
            eff_raw = lyr.get("effective_scales", [])
            if not isinstance(eff_raw, list) or len(eff_raw) not in (1, out_dim):
                raise ValidationError(
                    f"layers[{idx_l}].effective_scales harus memiliki panjang 1 atau {out_dim}."
                )
            eff_scales = _pastikan_finite_list(
                f"layers[{idx_l}].effective_scales", eff_raw, len(eff_raw)
            )
            for s in eff_scales:
                if s <= 0.0:
                    raise ValidationError(f"layers[{idx_l}].effective_scales harus > 0.")

            in_q = lyr.get("input_quant", {})
            out_q = lyr.get("output_quant", {"scale": 1.0, "zero_point": 0})
            in_scale = float(in_q.get("scale", 0.0))
            in_zp = int(in_q.get("zero_point", 0))
            out_scale = float(out_q.get("scale", 1.0))
            out_zp = int(out_q.get("zero_point", 0))
            if not (math.isfinite(in_scale) and in_scale > 0.0 and -128 <= in_zp <= 127):
                raise ValidationError(f"layers[{idx_l}].input_quant tidak valid.")
            if not (math.isfinite(out_scale) and out_scale > 0.0 and -128 <= out_zp <= 127):
                raise ValidationError(f"layers[{idx_l}].output_quant tidak valid.")

            akt_str = str(lyr.get("aktivasi", "linear")).strip().lower()
            if akt_str == "relu":
                akt_rust = "JenisAktivasi::Relu"
            elif akt_str == "linear":
                akt_rust = "JenisAktivasi::Linear"
            else:
                raise ValidationError(f"layers[{idx_l}].aktivasi '{akt_str}' tidak didukung.")

            w_name = f"L{idx_l}_WEIGHTS"
            b_name = f"L{idx_l}_BIASES"
            s_name = f"L{idx_l}_EFF_SCALES"
            blok_konstanta.append(_format_array_rust(w_name, "i8", [str(v) for v in w_q], kolom=12))
            blok_konstanta.append(_format_array_rust(b_name, "i32", [str(v) for v in b_q], kolom=8))
            blok_konstanta.append(
                _format_array_rust(s_name, "f32", [_format_f32(v) for v in eff_scales], kolom=4)
            )
            total_bobot_bytes += len(w_q) * 1 + len(b_q) * 4 + len(eff_scales) * 4

            layer_items_rust.append(
                "    LayerDenseInt8 {\n"
                f"        in_dim: {in_dim},\n"
                f"        out_dim: {out_dim},\n"
                f"        weights: &{w_name},\n"
                f"        biases: &{b_name},\n"
                f"        input_quant: QuantParams {{ scale: {_format_f32(in_scale)}, zero_point: {in_zp} }},\n"
                f"        output_quant: QuantParams {{ scale: {_format_f32(out_scale)}, zero_point: {out_zp} }},\n"
                f"        effective_scales: &{s_name},\n"
                f"        aktivasi: {akt_rust},\n"
                "    },"
            )
            prev_dim = out_dim

        layers_block = "\n".join(layer_items_rust)
        blok_konstanta.append(
            f"pub const MLP_LAYERS: [LayerDenseInt8<'static>; {len(layers_raw)}] = [\n{layers_block}\n];\n"
        )
        payload_expr = (
            "PayloadModel::MlpInt8 {\n"
            "        layers: &MLP_LAYERS,\n"
            f"        gunakan_softmax: {'true' if gunakan_softmax else 'false'},\n"
            "    }"
        )

    elif arsitektur == "tree_ensemble":
        impor_tambahan.add("TreeNode")
        nodes_raw = model_obj.get("nodes", [])
        roots_raw = model_obj.get("tree_roots", [])
        if not isinstance(nodes_raw, list) or len(nodes_raw) == 0:
            raise ValidationError("model.nodes untuk tree_ensemble tidak boleh kosong.")
        if not isinstance(roots_raw, list) or len(roots_raw) == 0:
            raise ValidationError("model.tree_roots untuk tree_ensemble tidak boleh kosong.")

        roots = _pastikan_int_list("model.tree_roots", roots_raw, len(roots_raw), 0, len(nodes_raw) - 1)
        normalisasi_suara = bool(model_obj.get("normalisasi_suara", True))

        node_items: list[str] = []
        for idx_n, nd in enumerate(nodes_raw):
            if not isinstance(nd, dict):
                raise ValidationError(f"nodes[{idx_n}] harus berupa objek.")
            f_idx = int(nd.get("feature_index", -1))
            if f_idx >= jumlah_fitur or f_idx < -1:
                raise ValidationError(f"nodes[{idx_n}].feature_index ({f_idx}) di luar batas.")
            thresh = float(nd.get("threshold", 0.0))
            left = int(nd.get("left_child", 0))
            right = int(nd.get("right_child", 0))
            leaf_cls = int(nd.get("leaf_class", 0))
            leaf_w = float(nd.get("leaf_weight", 1.0))
            if not (math.isfinite(thresh) and math.isfinite(leaf_w)):
                raise ValidationError(f"nodes[{idx_n}] memiliki threshold/leaf_weight non-finite.")
            if f_idx >= 0 and (not (0 <= left < len(nodes_raw)) or not (0 <= right < len(nodes_raw))):
                raise ValidationError(f"nodes[{idx_n}] memiliki indeks anak di luar batas.")
            if f_idx < 0 and not (0 <= leaf_cls < jumlah_kelas):
                raise ValidationError(f"nodes[{idx_n}].leaf_class ({leaf_cls}) di luar batas kelas.")

            node_items.append(
                "    TreeNode {\n"
                f"        feature_index: {f_idx},\n"
                f"        threshold: {_format_f32(thresh)},\n"
                f"        left_child: {left},\n"
                f"        right_child: {right},\n"
                f"        leaf_class: {leaf_cls},\n"
                f"        leaf_weight: {_format_f32(leaf_w)},\n"
                "    },"
            )

        total_bobot_bytes += len(nodes_raw) * 16 + len(roots) * 2
        nodes_str = "\n".join(node_items)
        blok_konstanta.append(
            f"pub const TREE_NODES: [TreeNode; {len(nodes_raw)}] = [\n{nodes_str}\n];\n"
        )
        blok_konstanta.append(
            _format_array_rust("TREE_ROOTS", "u16", [str(r) for r in roots], kolom=12)
        )
        payload_expr = (
            "PayloadModel::TreeEnsemble {\n"
            "        nodes: &TREE_NODES,\n"
            "        tree_roots: &TREE_ROOTS,\n"
            f"        normalisasi_suara: {'true' if normalisasi_suara else 'false'},\n"
            "    }"
        )
    else:
        raise ValidationError(
            f"metadata.arsitektur '{arsitektur}' tidak didukung (gunakan mlp_int8, linear_f32, atau tree_ensemble)."
        )

    if total_bobot_bytes > BATAS_MAKS_BOBOT_BYTES:
        raise ValidationError(
            f"Ukuran bobot ({total_bobot_bytes} byte) melebihi anggaran Flash Chapter 7 "
            f"({BATAS_MAKS_BOBOT_BYTES} byte)."
        )

    impor_inferensi = ["ArtefakModel", "MetadataModel", "PayloadModel"] + sorted(impor_tambahan)
    impor_prep = ["PreprocessingSpec"]
    if arsitektur == "mlp_int8":
        impor_prep.append("QuantParams")

    label_str = ", ".join(str(x) for x in label_kelas)
    nama_kelas_escaped = ", ".join(json.dumps(s) for s in nama_kelas)
    konstanta_gabung = "\n".join(blok_konstanta)

    kode_rust = f"""//! Konstanta model TinyML untuk ESP32-S3 (`#![no_std]`).
//!
//! **DIHASILKAN OTOMATIS OLEH `tools/ekspor_bobot.py` — JANGAN DIEDIT MANUAL!**
//! - Berkas sumber : `{nama_sumber}`
//! - SHA-256 sumber: `{sha256_hex}`
//! - Estimasi bobot: `{total_bobot_bytes}` byte (batas anggaran: `{BATAS_MAKS_BOBOT_BYTES}` byte)

use crate::inferensi::{{{", ".join(impor_inferensi)}}};
use crate::preprocessing::{{{", ".join(sorted(impor_prep))}}};

pub const MODEL_TERLATIH_TERSEDIA: bool = true;
pub const MODEL_SOURCE_SHA256: &str = "{sha256_hex}";

pub const LABEL_KELAS: [u8; {jumlah_kelas}] = [{label_str}];
pub const NAMA_KELAS: [&str; {jumlah_kelas}] = [{nama_kelas_escaped}];

{konstanta_gabung}pub static ACTIVE_MODEL: ArtefakModel<'static> = ArtefakModel {{
    metadata: MetadataModel {{
        nama_model: {json.dumps(nama_model)},
        versi_model: {json.dumps(versi_model)},
        arsitektur: {json.dumps(arsitektur)},
        sumber_artefak: {json.dumps(nama_sumber)},
        sha256_artefak: MODEL_SOURCE_SHA256,
        jumlah_fitur: {jumlah_fitur},
        jumlah_kelas: {jumlah_kelas},
        label_kelas: &LABEL_KELAS,
        nama_kelas: &NAMA_KELAS,
        siap_inferensi: MODEL_TERLATIH_TERSEDIA,
    }},
    preprocessing: {prep_expr},
    payload: {payload_expr},
}};
"""
    return kode_rust, total_bobot_bytes


def jalankan_self_test() -> int:
    """Menguji generator secara deterministik di direktori sementara tanpa menyentuh firmware/src/model.rs."""
    contoh_artefak = {
        "metadata": {
            "nama_model": "self_test_mlp_int8_bukan_produksi",
            "versi_model": "0.0.0-selftest",
            "arsitektur": "mlp_int8",
            "jumlah_fitur": 4,
            "jumlah_kelas": 3,
            "label_kelas": [1, 2, 3],
            "nama_kelas": ["KelasA", "KelasB", "KelasC"],
        },
        "preprocessing": {
            "jenis": "standard_scaler",
            "mean": [0.0, 1.0, -1.0, 0.5],
            "scale": [1.0, 2.0, 0.5, 1.5],
        },
        "model": {
            "gunakan_softmax": True,
            "layers": [
                {
                    "in_dim": 4,
                    "out_dim": 3,
                    "weights": [10, -5, 2, 0, -3, 12, 1, -4, 6, 6, -6, 2],
                    "biases": [0, 10, -10],
                    "input_quant": {"scale": 0.05, "zero_point": 0},
                    "output_quant": {"scale": 1.0, "zero_point": 0},
                    "effective_scales": [0.01],
                    "aktivasi": "linear",
                }
            ],
        },
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        in_json = tmp_path / "fixture_selftest.json"
        in_json.write_text(json.dumps(contoh_artefak, indent=2, sort_keys=True), encoding="utf-8")

        sha = hitung_sha256_file(in_json)
        kode_1, ukuran_1 = validasi_dan_render_model_rs(contoh_artefak, sha, in_json.name)
        kode_2, ukuran_2 = validasi_dan_render_model_rs(contoh_artefak, sha, in_json.name)

        if kode_1 != kode_2 or ukuran_1 != ukuran_2:
            print("[GAGAL] Output generator tidak deterministik!", file=sys.stderr)
            return 1
        if f'MODEL_SOURCE_SHA256: &str = "{sha}";' not in kode_1:
            print("[GAGAL] SHA-256 sumber tidak tercatat dengan benar!", file=sys.stderr)
            return 1

    print(
        f"[LULUS] Self-test ekspor_bobot.py berhasil (reproducible, estimasi bobot={ukuran_1} byte, "
        "firmware/src/model.rs TIDAK diubah)."
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Ekspor otomatis artefak model Python (PIC Putra) ke firmware/src/model.rs (Rust no_std)."
    )
    parser.add_argument(
        "--artefak",
        type=Path,
        help="Path file JSON artefak model terlatih dari PIC Putra (Chapter 5).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("firmware/src/model.rs"),
        help="Path file keluaran Rust (default: firmware/src/model.rs).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Hanya memvalidasi artefak dan menghitung ukuran memori tanpa menulis file.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Jalankan uji internal generator di direktori sementara tanpa mengubah firmware/src/model.rs.",
    )

    args = parser.parse_args()

    if args.self_test:
        return jalankan_self_test()

    if args.artefak is None:
        parser.error("Argumen --artefak wajib diberikan (atau gunakan --self-test untuk menguji skrip).")

    if not args.artefak.is_file():
        print(f"[GALAT] Berkas artefak tidak ditemukan: {args.artefak}", file=sys.stderr)
        return 1

    try:
        sha256_hex = hitung_sha256_file(args.artefak)
        data = json.loads(args.artefak.read_text(encoding="utf-8"))
        kode_rust, ukuran_bytes = validasi_dan_render_model_rs(data, sha256_hex, args.artefak.name)
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        print(f"[GALAT VALIDASI] {exc}", file=sys.stderr)
        return 1

    print(f"[INFO] Berkas sumber  : {args.artefak}")
    print(f"[INFO] SHA-256 sumber : {sha256_hex}")
    print(
        f"[INFO] Ukuran bobot   : {ukuran_bytes} byte "
        f"({ukuran_bytes / 1024:.2f} KB dari batas {BATAS_MAKS_BOBOT_BYTES // 1024} KB)"
    )

    if args.dry_run:
        print("[DRY-RUN] Validasi lulus. Tidak ada file yang ditulis.")
        return 0

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(kode_rust, encoding="utf-8", newline="\n")
    print(f"[SUKSES] Berhasil menulis {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

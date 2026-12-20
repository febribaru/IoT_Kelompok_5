#!/usr/bin/env python3
"""Pengirim dan pencatat Replay Dataset D2 menuju ESP32-S3 N16R8 melalui USB-Serial (Chapter 8).

Tugas skrip ini:
1. Membaca dan memvalidasi berkas Dataset D2 asli:
   - Format `.dat` UCI Gas Sensor Array Drift (`<label> 1:<v1> ... 128:<v128>` maupun
     `<label>;<konsentrasi> 1:<v1> ... 128:<v128>`), atau
   - Format `.csv` set uji yang diserahkan oleh PIC Putra (`batch_id,sample_id,actual_label,f0,...`),
     sehingga pembagian batch (mis. Leave-One-Batch-Out) dan urutan sampel tetap identik.
2. Melakukan jabat tangan `PKT_HELLO` dengan ESP32-S3 untuk memeriksa kesiapan model Chapter 7.
3. Mengirim sampel satu per satu dalam mode `replay` (TANPA mode live, TANPA menjalankan
   inferensi model di Python).
4. Menangkap hasil prediksi, skor tiap kelas, dan `inference_time_us` yang dihitung langsung
   oleh firmware Rust `#![no_std]` pada ESP32-S3.
5. Menangani timeout, koneksi serial terputus (menyimpan hasil parsial secara aman), NACK,
   urutan melompat, serta mendeteksi apabila ESP32-S3 mengalami restart di tengah sesi replay.
6. Menyimpan hasil ke `hasil/replay/replay_hasil.csv`.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

# Pastikan direktori tools/ dapat diimpor baik saat dipanggil dari root repo maupun dari tools/.
TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from protocol_replay import (  # noqa: E402
    MODE_REPLAY,
    MODE_REPLAY_NAME,
    PKT_END_ACK,
    PKT_HELLO_ACK,
    PKT_NACK,
    PKT_RESULT_ACK,
    STATUS_FLAG_OUT_OF_ORDER,
    ProtocolError,
    PySerialReplayTransport,
    ReplayTransport,
    TransportDisconnectedError,
    TransportTimeoutError,
    decode_end_ack,
    decode_hello_ack,
    decode_nack,
    decode_result_ack,
    encode_end_run,
    encode_hello,
    encode_sample,
)

BATCH_NUM_RE = re.compile(r"batch\s*[_-]?\s*(\d+)", re.IGNORECASE)


@dataclass(frozen=True)
class DatasetSample:
    batch_id: int
    sample_id: int
    actual_label: int
    features: tuple[float, ...]


@dataclass
class ReplayRunMetrics:
    run_id: str
    total_sent: int = 0
    total_processed: int = 0
    total_failed_nack: int = 0
    total_invalid_input: int = 0
    total_missing_response: int = 0
    total_duplicates: int = 0
    total_out_of_order: int = 0
    device_restarts_detected: int = 0
    disconnected: bool = False
    duration_seconds: float = 0.0


def _tebak_batch_id_dari_nama(path: Path) -> int:
    m = BATCH_NUM_RE.search(path.stem)
    return int(m.group(1)) if m else 0


def parse_uci_dat_file(
    path: Path,
    batch_id_override: int | None = None,
    expected_features: int | None = None,
    start_sample_id: int = 1,
) -> list[DatasetSample]:
    """Mengurai satu berkas `.dat` UCI Gas Sensor Array Drift secara ketat tanpa mengubah urutan baris.

    Mendukung dua variasi resmi UCI:
    - `<kelas> 1:<val1> 2:<val2> ... N:<valN>`
    - `<kelas>;<konsentrasi_ppm> 1:<val1> 2:<val2> ... N:<valN>`
    """
    if not path.is_file():
        raise FileNotFoundError(f"Berkas dataset tidak ditemukan: {path}")

    batch_id = batch_id_override if batch_id_override is not None else _tebak_batch_id_dari_nama(path)
    samples: list[DatasetSample] = []
    inferred_dim: int | None = expected_features
    next_sid = start_sample_id

    with path.open("r", encoding="utf-8") as f:
        for line_no, raw_line in enumerate(f, start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            tokens = line.split()
            if len(tokens) < 2:
                raise ValueError(f"{path.name}:{line_no}: baris tidak memiliki pasangan indeks:fitur.")

            head = tokens[0]
            label_part = head.split(";")[0]
            try:
                actual_label = int(float(label_part))
            except ValueError as exc:
                raise ValueError(f"{path.name}:{line_no}: label kelas tidak valid '{head}'.") from exc

            feat_tokens = tokens[1:]
            if inferred_dim is None:
                inferred_dim = len(feat_tokens)
            elif len(feat_tokens) != inferred_dim:
                raise ValueError(
                    f"{path.name}:{line_no}: jumlah fitur tidak konsisten "
                    f"(diharapkan {inferred_dim}, ditemukan {len(feat_tokens)})."
                )

            feats: list[float] = []
            for expected_idx, tok in enumerate(feat_tokens, start=1):
                if ":" not in tok:
                    raise ValueError(f"{path.name}:{line_no}: format token '{tok}' bukan '<idx>:<nilai>'.")
                idx_str, val_str = tok.split(":", 1)
                try:
                    f_idx = int(idx_str)
                    f_val = float(val_str)
                except ValueError as exc:
                    raise ValueError(f"{path.name}:{line_no}: gagal mengurai token '{tok}'.") from exc

                if f_idx != expected_idx:
                    raise ValueError(
                        f"{path.name}:{line_no}: indeks fitur tidak berurutan "
                        f"(diharapkan {expected_idx}, ditemukan {f_idx})."
                    )
                if not math.isfinite(f_val):
                    raise ValueError(f"{path.name}:{line_no}: fitur ke-{f_idx} bernilai NaN/Infinite.")
                feats.append(f_val)

            samples.append(
                DatasetSample(
                    batch_id=batch_id,
                    sample_id=next_sid,
                    actual_label=actual_label,
                    features=tuple(feats),
                )
            )
            next_sid += 1

    if not samples:
        raise ValueError(f"Berkas dataset '{path}' tidak berisi sampel valid.")
    return samples


def parse_putra_csv_file(path: Path, expected_features: int | None = None) -> list[DatasetSample]:
    """Mengurai berkas CSV set uji dari PIC Putra tanpa mengacak urutan sampel.

    Kolom yang didukung:
    - `sample_id` (opsional; jika tidak ada dipakai nomor urut 1..N)
    - `batch_id` (opsional; default 0)
    - `actual_label` atau `true_label` atau `label`
    - Kolom fitur `f0, f1, ..., f{K-1}` (atau `feat_0..` / `x0..`).
    """
    if not path.is_file():
        raise FileNotFoundError(f"Berkas CSV dataset tidak ditemukan: {path}")

    with path.open("r", encoding="utf-8", newline="") as f:
        clean_lines = [ln for ln in f if ln.strip() and not ln.lstrip().startswith("#")]

    if not clean_lines:
        raise ValueError(f"Berkas CSV '{path}' kosong.")

    reader = csv.DictReader(clean_lines)
    if reader.fieldnames is None:
        raise ValueError(f"Header CSV tidak ditemukan pada '{path}'.")

    feat_cols = [
        c
        for c in reader.fieldnames
        if re.fullmatch(r"(?:f|feat_|feature_|x)\d+", c.strip(), re.IGNORECASE)
    ]
    if not feat_cols:
        raise ValueError(
            f"Tidak ditemukan kolom fitur (mis. f0, f1, ...) pada header CSV '{path.name}'."
        )
    if expected_features is not None and len(feat_cols) != expected_features:
        raise ValueError(
            f"Jumlah kolom fitur CSV ({len(feat_cols)}) != diharapkan ({expected_features})."
        )

    samples: list[DatasetSample] = []
    for idx, row in enumerate(reader, start=1):
        sid = int(row["sample_id"]) if row.get("sample_id") not in (None, "") else idx
        bid = int(row["batch_id"]) if row.get("batch_id") not in (None, "", "-1") else 0
        lbl_raw = (
            row.get("actual_label")
            if row.get("actual_label") not in (None, "")
            else (row.get("true_label") if row.get("true_label") not in (None, "") else row.get("label"))
        )
        lbl = int(lbl_raw) if lbl_raw not in (None, "") else -1
        feats = tuple(float(row[c]) for c in feat_cols)
        samples.append(DatasetSample(batch_id=bid, sample_id=sid, actual_label=lbl, features=feats))

    if not samples:
        raise ValueError(f"Berkas CSV '{path}' hanya memiliki header tanpa baris data sampel.")
    return samples


def load_d2_dataset(
    input_path: Path,
    batches_filter: set[int] | None = None,
    expected_features: int | None = None,
    limit: int | None = None,
) -> list[DatasetSample]:
    """Memuat sampel D2 dari satu berkas (`.dat`/`.csv`) atau folder berisi `batch1.dat..batch10.dat`."""
    all_samples: list[DatasetSample] = []

    if input_path.is_dir():
        dat_files = sorted(
            input_path.glob("*.dat"),
            key=lambda p: (_tebak_batch_id_dari_nama(p), p.name.lower()),
        )
        if not dat_files:
            raise ValueError(f"Tidak ditemukan berkas '*.dat' di dalam direktori '{input_path}'.")

        running_sid = 1
        dim_locked = expected_features
        for df in dat_files:
            b_id = _tebak_batch_id_dari_nama(df)
            if batches_filter is not None and b_id not in batches_filter:
                continue
            part = parse_uci_dat_file(
                df, batch_id_override=b_id, expected_features=dim_locked, start_sample_id=running_sid
            )
            if dim_locked is None:
                dim_locked = len(part[0].features)
            all_samples.extend(part)
            running_sid += len(part)
    elif input_path.suffix.lower() == ".dat":
        part = parse_uci_dat_file(input_path, expected_features=expected_features)
        if batches_filter is not None:
            part = [s for s in part if s.batch_id in batches_filter]
        all_samples.extend(part)
    elif input_path.suffix.lower() == ".csv":
        part = parse_putra_csv_file(input_path, expected_features=expected_features)
        if batches_filter is not None:
            part = [s for s in part if s.batch_id in batches_filter]
        all_samples.extend(part)
    else:
        raise ValueError(
            f"Ekstensi berkas tidak dikenali '{input_path.suffix}' (gunakan folder .dat, file .dat, atau .csv)."
        )

    if limit is not None:
        if limit <= 0:
            raise ValueError("Argumen --limit harus > 0.")
        all_samples = all_samples[:limit]

    if not all_samples:
        raise ValueError("Tidak ada sampel yang terpilih setelah penyaringan batch/limit.")
    return all_samples


def execute_replay_session(
    transport: ReplayTransport,
    samples: list[DatasetSample],
    csv_out_path: Path,
    run_id: str,
    max_retries: int = 1,
    num_classes_hint: int = 6,
) -> ReplayRunMetrics:
    """Menjalankan pengiriman sampel satu per satu ke ESP32-S3 dan menulis hasil ke CSV secara bertahap."""
    metrics = ReplayRunMetrics(run_id=run_id)
    t_start = time.monotonic()

    # 1. Jabat tangan HELLO dengan ESP32-S3
    hello_resp = transport.send_and_receive(encode_hello())
    if hello_resp.pkt_type != PKT_HELLO_ACK:
        raise ProtocolError(f"Balasan HELLO tidak terduga: pkt_type=0x{hello_resp.pkt_type:02X}")

    hello_ack = decode_hello_ack(hello_resp.payload)
    if not hello_ack.model_ready:
        raise RuntimeError(
            "Model terlatih pada ESP32-S3 belum siap (MODEL_TERLATIH_TERSEDIA=false). "
            "Ekspor terlebih dahulu artefak model dari PIC Putra menggunakan tools/ekspor_bobot.py."
        )

    num_classes = hello_ack.num_classes if hello_ack.num_classes > 0 else num_classes_hint
    active_boot_nonce = hello_ack.boot_nonce

    score_headers = [f"s{i}" for i in range(num_classes)]
    fieldnames = [
        "run_id",
        "mode",
        "batch_id",
        "sample_id",
        "actual_label",
        "predicted_label",
        "prediction_score",
        "inference_time_us",
        "status",
        *score_headers,
    ]

    csv_out_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_out_path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()

        for seq_id, sample in enumerate(samples):
            frame_bytes = encode_sample(
                seq_id=seq_id,
                batch_id=sample.batch_id,
                sample_id=sample.sample_id,
                actual_label=sample.actual_label,
                features=sample.features,
                mode=MODE_REPLAY,
            )

            resp = None
            attempt = 0
            while attempt <= max_retries:
                attempt += 1
                metrics.total_sent += 1
                try:
                    resp = transport.send_and_receive(frame_bytes)
                    break
                except TransportTimeoutError:
                    if attempt > max_retries:
                        metrics.total_missing_response += 1
                        row_timeout = {
                            "run_id": run_id,
                            "mode": MODE_REPLAY_NAME,
                            "batch_id": sample.batch_id,
                            "sample_id": sample.sample_id,
                            "actual_label": sample.actual_label,
                            "predicted_label": "",
                            "prediction_score": "",
                            "inference_time_us": "",
                            "status": "timeout_no_response",
                            **{k: "" for k in score_headers},
                        }
                        writer.writerow(row_timeout)
                        csv_file.flush()
                except TransportDisconnectedError:
                    metrics.disconnected = True
                    row_disc = {
                        "run_id": run_id,
                        "mode": MODE_REPLAY_NAME,
                        "batch_id": sample.batch_id,
                        "sample_id": sample.sample_id,
                        "actual_label": sample.actual_label,
                        "predicted_label": "",
                        "prediction_score": "",
                        "inference_time_us": "",
                        "status": "serial_disconnected",
                        **{k: "" for k in score_headers},
                    }
                    writer.writerow(row_disc)
                    csv_file.flush()
                    metrics.duration_seconds = time.monotonic() - t_start
                    return metrics

            if resp is None:
                continue

            if resp.pkt_type == PKT_RESULT_ACK:
                res = decode_result_ack(resp.payload)
                if res.boot_nonce != active_boot_nonce:
                    metrics.device_restarts_detected += 1
                    active_boot_nonce = res.boot_nonce
                    status_labels_str = "ok_after_device_restart"
                elif res.status_flags & STATUS_FLAG_OUT_OF_ORDER:
                    metrics.total_out_of_order += 1
                    status_labels_str = "ok_out_of_order"
                else:
                    status_labels_str = "ok"

                metrics.total_processed += 1
                score_map = {
                    f"s{i}": f"{res.class_scores[i]:.6f}" if i < len(res.class_scores) else ""
                    for i in range(num_classes)
                }
                writer.writerow(
                    {
                        "run_id": run_id,
                        "mode": MODE_REPLAY_NAME,
                        "batch_id": res.batch_id,
                        "sample_id": res.sample_id,
                        "actual_label": res.actual_label,
                        "predicted_label": res.pred_label,
                        "prediction_score": f"{res.prediction_score:.6f}",
                        "inference_time_us": res.inference_time_us,
                        "status": status_labels_str,
                        **score_map,
                    }
                )
                csv_file.flush()

            elif resp.pkt_type == PKT_NACK:
                nack = decode_nack(resp.payload)
                metrics.total_failed_nack += 1
                if nack.status_name in (
                    "nack_feature_count_mismatch",
                    "nack_input_nan",
                    "nack_input_infinite",
                    "nack_invalid_length",
                ):
                    metrics.total_invalid_input += 1
                if nack.status_name == "nack_duplicate_sample":
                    metrics.total_duplicates += 1

                writer.writerow(
                    {
                        "run_id": run_id,
                        "mode": MODE_REPLAY_NAME,
                        "batch_id": sample.batch_id,
                        "sample_id": sample.sample_id,
                        "actual_label": sample.actual_label,
                        "predicted_label": "",
                        "prediction_score": "",
                        "inference_time_us": "",
                        "status": nack.status_name,
                        **{k: "" for k in score_headers},
                    }
                )
                csv_file.flush()
            else:
                raise ProtocolError(f"Tipe paket balasan tidak dikenali: 0x{resp.pkt_type:02X}")

        # 3. Akhiri sesi replay
        try:
            end_resp = transport.send_and_receive(encode_end_run())
            if end_resp.pkt_type == PKT_END_ACK:
                end_ack = decode_end_ack(end_resp.payload)
                if end_ack.boot_nonce != active_boot_nonce:
                    metrics.device_restarts_detected += 1
        except (TransportTimeoutError, TransportDisconnectedError):
            pass

    metrics.duration_seconds = time.monotonic() - t_start
    return metrics


def _parse_batches_arg(batches_str: str | None) -> set[int] | None:
    if not batches_str:
        return None
    out: set[int] = set()
    for part in batches_str.split(","):
        part = part.strip()
        if part:
            out.add(int(part))
    return out if out else None


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Streaming Replay Dataset D2 dari PC ke ESP32-S3 N16R8 melalui USB-Serial "
            "(murni mode replay; mode live ditiadakan)."
        )
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        required=True,
        help="Path ke file batchX.dat, folder dataset D2 (*.dat), atau file CSV set uji dari Putra.",
    )
    parser.add_argument(
        "--batches",
        type=str,
        help="Opsional: daftar nomor batch dipisahkan koma sesuai split Putra (mis. '10' atau '8,9,10').",
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Opsional: batasi jumlah sampel pertama yang dikirim (mis. 1 untuk uji awal, 10 untuk uji bertahap).",
    )
    parser.add_argument(
        "--validate-dataset-only",
        action="store_true",
        help="Hanya memvalidasi struktur berkas dataset D2 tanpa membuka koneksi serial.",
    )
    parser.add_argument(
        "--port",
        type=str,
        help="Port serial ESP32-S3 (mis. COM3 di Windows atau /dev/ttyUSB0 di Linux).",
    )
    parser.add_argument(
        "--baud",
        type=int,
        default=115_200,
        help="Baudrate UART0 ESP32-S3 (default: 115200).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=2.0,
        help="Batas waktu tunggu balasan per paket dalam detik (default: 2.0).",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=1,
        help="Jumlah percobaan kirim ulang saat timeout (default: 1).",
    )
    parser.add_argument(
        "--run-id",
        type=str,
        default="replay_ch08_run01",
        help="Identitas sesi pengujian replay pada kolom run_id CSV.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("hasil/replay/replay_hasil.csv"),
        help="Path file keluaran CSV hasil replay (default: hasil/replay/replay_hasil.csv).",
    )
    args = parser.parse_args()

    try:
        batches_filter = _parse_batches_arg(args.batches)
        samples = load_d2_dataset(args.dataset, batches_filter=batches_filter, limit=args.limit)
    except (OSError, ValueError) as exc:
        print(f"[GALAT DATASET] {exc}", file=sys.stderr)
        return 1

    n_feat = len(samples[0].features)
    batches_found = sorted({s.batch_id for s in samples})
    labels_found = sorted({s.actual_label for s in samples})
    print(f"[DATASET] Jumlah sampel siap kirim : {len(samples)}")
    print(f"[DATASET] Jumlah fitur per sampel  : {n_feat}")
    print(f"[DATASET] Batch tercakup           : {batches_found}")
    print(f"[DATASET] Label kelas tercakup     : {labels_found}")

    if args.validate_dataset_only:
        print("[VALIDASI LULUS] Struktur dataset D2 valid dan urutan sampel dipertahankan.")
        return 0

    if not args.port:
        print(
            "[GALAT] Argumen --port (mis. --port COM3) wajib diberikan untuk mengirim data ke ESP32-S3.",
            file=sys.stderr,
        )
        return 1

    transport: ReplayTransport | None = None
    try:
        transport = PySerialReplayTransport(port=args.port, baudrate=args.baud, timeout_s=args.timeout)
        metrics = execute_replay_session(
            transport=transport,
            samples=samples,
            csv_out_path=args.out,
            run_id=args.run_id,
            max_retries=args.retries,
        )
    except (ProtocolError, RuntimeError) as exc:
        print(f"[GALAT REPLAY] {exc}", file=sys.stderr)
        return 1
    finally:
        if transport is not None:
            transport.close()

    print("=== RINGKASAN SESI REPLAY ESP32-S3 ===")
    print(f"Run ID                  : {metrics.run_id}")
    print(f"Mode                    : {MODE_REPLAY_NAME}")
    print(f"Sampel terkirim (paket) : {metrics.total_sent}")
    print(f"Sampel berhasil diproses: {metrics.total_processed}")
    print(f"Sampel ditolak (NACK)   : {metrics.total_failed_nack} (input tidak valid: {metrics.total_invalid_input})")
    print(f"Respons hilang (timeout): {metrics.total_missing_response}")
    print(f"Restart perangkat       : {metrics.device_restarts_detected}")
    print(f"Koneksi terputus        : {metrics.disconnected}")
    print(f"Durasi total            : {metrics.duration_seconds:.3f} detik")
    print(f"Berkas CSV hasil        : {args.out}")

    return 1 if metrics.disconnected else 0


if __name__ == "__main__":
    sys.exit(main())

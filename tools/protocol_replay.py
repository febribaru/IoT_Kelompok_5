#!/usr/bin/env python3
"""Protokol komunikasi biner serial v1 untuk Replay Dataset D2 (Chapter 8).

Selaras byte-demi-byte (Little-Endian) dengan `firmware/src/serial_input.rs` & `replay.rs`:
- Sync Header : 2 byte `[0xA5, 0x5A]`
- Version     : 1 byte `0x01`
- Packet Type : 1 byte
- Length      : 2 byte `uint16` LE (`0..=1040`)
- Payload     : `Length` byte
- CRC-16      : 2 byte `uint16` LE (`CRC-16/CCITT-FALSE`, poly `0x1021`, init `0xFFFF`)
                dihitung atas `[Version, PacketType, LenLo, LenHi, ...Payload]`.

Catatan:
- Hanya mendukung `MODE_REPLAY = 0x01` (`"replay"`). Mode live tidak diimplementasikan
  karena sistem tidak memiliki sensor gas fisik, ADC eksternal, maupun ADS1115.
"""

from __future__ import annotations

import math
import struct
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import IntEnum

SYNC_BYTE_1 = 0xA5
SYNC_BYTE_2 = 0x5A
SYNC_BYTES = bytes([SYNC_BYTE_1, SYNC_BYTE_2])
PROTO_VERSION = 0x01

MODE_REPLAY = 0x01
MODE_REPLAY_NAME = "replay"

SAMPLE_HEADER_LEN = 16
MAX_FEATURES = 256
MAX_CLASSES = 16
MAX_PAYLOAD_LEN = SAMPLE_HEADER_LEN + (MAX_FEATURES * 4)

PKT_HELLO = 0x10
PKT_SAMPLE = 0x11
PKT_END_RUN = 0x12

PKT_HELLO_ACK = 0x80
PKT_RESULT_ACK = 0x81
PKT_END_ACK = 0x82
PKT_NACK = 0x8F

STATUS_FLAG_OK = 0x00
STATUS_FLAG_OUT_OF_ORDER = 0x02


class KodeNack(IntEnum):
    VERSI_TIDAK_DIDUKUNG = 0x01
    CRC_TIDAK_COCOK = 0x02
    PANJANG_PAKET_TIDAK_VALID = 0x03
    TIPE_PAKET_TIDAK_DIKENAL = 0x04
    TIMEOUT_FRAME_PARSIAL = 0x05
    MODE_TIDAK_DIDUKUNG = 0x06
    MODEL_BELUM_SIAP = 0x07
    JUMLAH_FITUR_TIDAK_SESUAI = 0x08
    INPUT_MENGANDUNG_NAN = 0x09
    INPUT_MENGANDUNG_INFINITE = 0x0A
    SAMPEL_DUPLIKAT_DITOLAK = 0x0B
    GALAT_INFERENSI_INTERNAL = 0x0C

    @classmethod
    def nama_status(cls, nilai: int) -> str:
        peta = {
            cls.VERSI_TIDAK_DIDUKUNG: "nack_unsupported_version",
            cls.CRC_TIDAK_COCOK: "nack_crc_mismatch",
            cls.PANJANG_PAKET_TIDAK_VALID: "nack_invalid_length",
            cls.TIPE_PAKET_TIDAK_DIKENAL: "nack_unknown_packet",
            cls.TIMEOUT_FRAME_PARSIAL: "nack_partial_frame_timeout",
            cls.MODE_TIDAK_DIDUKUNG: "nack_unsupported_mode",
            cls.MODEL_BELUM_SIAP: "nack_model_not_ready",
            cls.JUMLAH_FITUR_TIDAK_SESUAI: "nack_feature_count_mismatch",
            cls.INPUT_MENGANDUNG_NAN: "nack_input_nan",
            cls.INPUT_MENGANDUNG_INFINITE: "nack_input_infinite",
            cls.SAMPEL_DUPLIKAT_DITOLAK: "nack_duplicate_sample",
            cls.GALAT_INFERENSI_INTERNAL: "nack_internal_inference_error",
        }
        try:
            return peta[cls(nilai)]
        except ValueError:
            return f"nack_unknown_0x{nilai:02x}"


class ProtocolError(Exception):
    """Galat penguraian atau pembentukan bingkai protokol replay."""


class CrcMismatchError(ProtocolError):
    """CRC-16 bingkai yang diterima tidak cocok dengan isi header + payload."""


class TransportTimeoutError(ProtocolError):
    """Waktu tunggu habis saat menanti respons bingkai dari ESP32-S3."""


class TransportDisconnectedError(ProtocolError):
    """Saluran USB-Serial terputus saat pengiriman atau pembacaan berlangsung."""


@dataclass(frozen=True)
class RawFrame:
    version: int
    pkt_type: int
    payload: bytes


@dataclass(frozen=True)
class HelloAck:
    version: int
    mode: int
    model_ready: bool
    num_classes: int
    expected_features: int
    max_features: int
    boot_nonce: int


@dataclass(frozen=True)
class ResultAck:
    seq_id: int
    boot_nonce: int
    batch_id: int
    sample_id: int
    actual_label: int
    status_flags: int
    pred_index: int
    pred_label: int
    num_classes: int
    inference_time_us: int
    prediction_score: float
    class_scores: tuple[float, ...]


@dataclass(frozen=True)
class EndAck:
    boot_nonce: int
    received_count: int
    processed_count: int
    nack_count: int
    duplicate_count: int
    out_of_order_count: int


@dataclass(frozen=True)
class NackPacket:
    seq_id: int
    sample_id: int
    nack_code: int
    detail: int

    @property
    def status_name(self) -> str:
        return KodeNack.nama_status(self.nack_code)


def crc16_ccitt_false(data: bytes) -> int:
    """Menghitung CRC-16/CCITT-FALSE (polinomial 0x1021, nilai awal 0xFFFF)."""
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def encode_frame(pkt_type: int, payload: bytes = b"", version: int = PROTO_VERSION) -> bytes:
    """Membungkus paket menjadi bingkai biner lengkap `[0xA5, 0x5A, ver, type, len_le, payload, crc_le]`."""
    if len(payload) > MAX_PAYLOAD_LEN:
        raise ProtocolError(f"Ukuran payload ({len(payload)}) melampaui batas {MAX_PAYLOAD_LEN} byte.")
    header = struct.pack("<BBH", version, pkt_type, len(payload))
    crc = crc16_ccitt_false(header + payload)
    return SYNC_BYTES + header + payload + struct.pack("<H", crc)


def encode_hello() -> bytes:
    return encode_frame(PKT_HELLO, b"")


def encode_end_run() -> bytes:
    return encode_frame(PKT_END_RUN, b"")


def encode_sample(
    seq_id: int,
    batch_id: int,
    sample_id: int,
    actual_label: int,
    features: list[float] | tuple[float, ...],
    mode: int = MODE_REPLAY,
) -> bytes:
    """Mengenkode satu sampel rekaman Dataset D2 ke paket biner `PKT_SAMPLE` Little-Endian."""
    n_feat = len(features)
    if n_feat == 0 or n_feat > MAX_FEATURES:
        raise ProtocolError(f"Jumlah fitur ({n_feat}) harus berada pada rentang 1..={MAX_FEATURES}.")
    hdr = struct.pack(
        "<IBHIhHB",
        seq_id & 0xFFFFFFFF,
        mode & 0xFF,
        batch_id & 0xFFFF,
        sample_id & 0xFFFFFFFF,
        int(actual_label),
        n_feat,
        0,
    )
    feat_bytes = struct.pack(f"<{n_feat}f", *features)
    return encode_frame(PKT_SAMPLE, hdr + feat_bytes)


def decode_hello_ack(payload: bytes) -> HelloAck:
    if len(payload) != 12:
        raise ProtocolError(f"Panjang HELLO_ACK tidak valid: {len(payload)} (diharapkan 12).")
    ver, mode, ready, n_cls, exp_feat, max_feat, nonce = struct.unpack("<BBBBHHI", payload)
    return HelloAck(
        version=ver,
        mode=mode,
        model_ready=bool(ready),
        num_classes=n_cls,
        expected_features=exp_feat,
        max_features=max_feat,
        boot_nonce=nonce,
    )


def decode_result_ack(payload: bytes) -> ResultAck:
    if len(payload) < 28:
        raise ProtocolError(f"Panjang RESULT_ACK terlalu pendek: {len(payload)} byte.")
    (
        seq_id,
        boot_nonce,
        batch_id,
        sample_id,
        actual_label,
        status_flags,
        pred_index,
        pred_label,
        num_classes,
        infer_us,
        pred_score,
    ) = struct.unpack("<IIHIhBBBBIf", payload[:28])
    expected_len = 28 + (num_classes * 4)
    if len(payload) != expected_len:
        raise ProtocolError(
            f"Panjang RESULT_ACK ({len(payload)}) tidak cocok dengan num_classes={num_classes} ({expected_len})."
        )
    scores = struct.unpack(f"<{num_classes}f", payload[28:]) if num_classes > 0 else ()
    return ResultAck(
        seq_id=seq_id,
        boot_nonce=boot_nonce,
        batch_id=batch_id,
        sample_id=sample_id,
        actual_label=actual_label,
        status_flags=status_flags,
        pred_index=pred_index,
        pred_label=pred_label,
        num_classes=num_classes,
        inference_time_us=infer_us,
        prediction_score=pred_score,
        class_scores=tuple(scores),
    )


def decode_end_ack(payload: bytes) -> EndAck:
    if len(payload) != 24:
        raise ProtocolError(f"Panjang END_ACK tidak valid: {len(payload)} (diharapkan 24).")
    nonce, rcv, ok, nack, dup, ooo = struct.unpack("<IIIIII", payload)
    return EndAck(
        boot_nonce=nonce,
        received_count=rcv,
        processed_count=ok,
        nack_count=nack,
        duplicate_count=dup,
        out_of_order_count=ooo,
    )


def decode_nack(payload: bytes) -> NackPacket:
    if len(payload) != 11:
        raise ProtocolError(f"Panjang NACK tidak valid: {len(payload)} (diharapkan 11).")
    seq_id, sample_id, code, detail = struct.unpack("<IIBH", payload)
    return NackPacket(seq_id=seq_id, sample_id=sample_id, nack_code=code, detail=detail)


class SerialFrameStreamDecoder:
    """Dekoder aliran byte menuju `RawFrame`, mengabaikan teks boot sebelum `[0xA5, 0x5A]`."""

    def __init__(self) -> None:
        self._buf = bytearray()

    def reset(self) -> None:
        self._buf.clear()

    def feed_and_pop(self, data: bytes) -> list[RawFrame]:
        if data:
            self._buf.extend(data)
        frames: list[RawFrame] = []

        while True:
            idx = self._buf.find(SYNC_BYTES)
            if idx < 0:
                # Pertahankan byte terakhir jika kebetulan 0xA5 di ujung potongan bacaan.
                if self._buf and self._buf[-1] == SYNC_BYTE_1:
                    del self._buf[:-1]
                else:
                    self._buf.clear()
                break
            if idx > 0:
                del self._buf[:idx]

            if len(self._buf) < 6:
                break

            ver, pkt_type, plen = struct.unpack("<BBH", self._buf[2:6])
            if plen > MAX_PAYLOAD_LEN:
                # Geser melewati sync palsu/rusak dan lempar error panjang tidak valid.
                del self._buf[:2]
                raise ProtocolError(f"Panjang payload tidak valid pada frame masuk: {plen}")

            total_needed = 2 + 4 + plen + 2
            if len(self._buf) < total_needed:
                break

            raw_header_payload = bytes(self._buf[2 : 6 + plen])
            (crc_recv,) = struct.unpack("<H", self._buf[6 + plen : total_needed])
            del self._buf[:total_needed]

            crc_calc = crc16_ccitt_false(raw_header_payload)
            if crc_recv != crc_calc:
                raise CrcMismatchError(
                    f"CRC16 tidak cocok: diterima 0x{crc_recv:04X}, dihitung 0x{crc_calc:04X}."
                )
            if ver != PROTO_VERSION:
                raise ProtocolError(f"Versi protokol tidak didukung: {ver}")

            frames.append(RawFrame(version=ver, pkt_type=pkt_type, payload=raw_header_payload[4:]))

        return frames


class ReplayTransport(ABC):
    """Antarmuka abstrak saluran komunikasi serial antara host Python dan ESP32-S3."""

    @abstractmethod
    def send_and_receive(self, frame_bytes: bytes) -> RawFrame:
        """Mengirim satu bingkai dan menunggu satu bingkai balasan."""

    @abstractmethod
    def close(self) -> None:
        """Menutup koneksi saluran komunikasi."""


class PySerialReplayTransport(ReplayTransport):
    """Transpor USB-Serial/UART nyata menggunakan `pyserial` menuju papan ESP32-S3 N16R8."""

    def __init__(self, port: str, baudrate: int = 115_200, timeout_s: float = 2.0) -> None:
        import time
        import serial  # type: ignore

        self._serial_mod = serial
        self._time_mod = time
        self._timeout_s = timeout_s
        self._decoder = SerialFrameStreamDecoder()
        try:
            self._ser = serial.Serial(port=port, baudrate=baudrate, timeout=0.05, write_timeout=timeout_s)
            # Bersihkan sisa banner boot di buffer masuk sebelum memulai sesi biner.
            self._ser.reset_input_buffer()
        except serial.SerialException as exc:
            raise TransportDisconnectedError(f"Gagal membuka port serial '{port}': {exc}") from exc

    def send_and_receive(self, frame_bytes: bytes) -> RawFrame:
        try:
            self._ser.write(frame_bytes)
            self._ser.flush()
        except self._serial_mod.SerialException as exc:
            raise TransportDisconnectedError(f"Koneksi USB-Serial terputus saat menulis: {exc}") from exc

        deadline = self._time_mod.monotonic() + self._timeout_s
        while self._time_mod.monotonic() < deadline:
            try:
                chunk = self._ser.read(256)
            except self._serial_mod.SerialException as exc:
                raise TransportDisconnectedError(f"Koneksi USB-Serial terputus saat membaca: {exc}") from exc
            if chunk:
                frames = self._decoder.feed_and_pop(chunk)
                if frames:
                    return frames[0]

        raise TransportTimeoutError(
            f"Timeout ({self._timeout_s:.2f}s): tidak ada balasan dari ESP32-S3."
        )

    def close(self) -> None:
        if getattr(self, "_ser", None) is not None and self._ser.is_open:
            self._ser.close()


class SimulatedProtocolEndpointTransport(ReplayTransport):
    """SIMULASI_HOST_KHUSUS_UNIT_TEST_PROTOKOL — BUKAN INFERENSI ESP32-S3!

    Digunakan semata-mata oleh suite `tests/replay/` untuk menguji ketahanan protokol
    (paket rusak, NaN/Inf, salah dimensi, duplikat, out-of-order, restart, putus koneksi)
    ketika papan fisik ESP32-S3 tidak terpasang.
    """

    def __init__(
        self,
        expected_features: int = 4,
        num_classes: int = 6,
        model_ready: bool = True,
        boot_nonce: int = 0x1234ABCD,
    ) -> None:
        self.expected_features = expected_features
        self.num_classes = num_classes
        self.model_ready = model_ready
        self.boot_nonce = boot_nonce
        self._decoder = SerialFrameStreamDecoder()
        self._expected_seq = 0
        self._last_sample: tuple[int, int] | None = None
        self.received = 0
        self.processed = 0
        self.nacks = 0
        self.duplicates = 0
        self.out_of_order = 0
        self.drop_next_response = False
        self.disconnect_after: int | None = None

    def trigger_simulated_restart(self, new_boot_nonce: int) -> None:
        """Mensimulasikan kejadian ESP32-S3 restart mendadak di tengah sesi replay."""
        self.boot_nonce = new_boot_nonce
        self._expected_seq = 0
        self._last_sample = None

    def send_and_receive(self, frame_bytes: bytes) -> RawFrame:
        if self.disconnect_after is not None:
            if self.received >= self.disconnect_after:
                raise TransportDisconnectedError("Simulasi kabel USB-Serial terputus.")

        try:
            in_frames = self._decoder.feed_and_pop(frame_bytes)
        except CrcMismatchError:
            self.received += 1
            self.nacks += 1
            resp = encode_frame(PKT_NACK, struct.pack("<IIBH", 0, 0, int(KodeNack.CRC_TIDAK_COCOK), 0))
            return SerialFrameStreamDecoder().feed_and_pop(resp)[0]
        except ProtocolError:
            self.received += 1
            self.nacks += 1
            resp = encode_frame(
                PKT_NACK, struct.pack("<IIBH", 0, 0, int(KodeNack.PANJANG_PAKET_TIDAK_VALID), 0)
            )
            return SerialFrameStreamDecoder().feed_and_pop(resp)[0]

        if not in_frames:
            self.nacks += 1
            resp = encode_frame(
                PKT_NACK, struct.pack("<IIBH", 0, 0, int(KodeNack.TIMEOUT_FRAME_PARSIAL), 0)
            )
            return SerialFrameStreamDecoder().feed_and_pop(resp)[0]

        if self.drop_next_response:
            self.drop_next_response = False
            raise TransportTimeoutError("Simulasi respons perangkat hilang / timeout.")

        pkt = in_frames[0]
        if pkt.pkt_type == PKT_HELLO:
            self._expected_seq = 0
            self._last_sample = None
            self.received = 0
            self.processed = 0
            self.nacks = 0
            self.duplicates = 0
            self.out_of_order = 0
            p = struct.pack(
                "<BBBBHHI",
                PROTO_VERSION,
                MODE_REPLAY,
                int(self.model_ready),
                self.num_classes,
                self.expected_features,
                MAX_FEATURES,
                self.boot_nonce,
            )
            return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_HELLO_ACK, p))[0]

        if pkt.pkt_type == PKT_END_RUN:
            p = struct.pack(
                "<IIIIII",
                self.boot_nonce,
                self.received,
                self.processed,
                self.nacks,
                self.duplicates,
                self.out_of_order,
            )
            return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_END_ACK, p))[0]

        if pkt.pkt_type != PKT_SAMPLE:
            self.received += 1
            self.nacks += 1
            p = struct.pack("<IIBH", 0, 0, int(KodeNack.TIPE_PAKET_TIDAK_DIKENAL), pkt.pkt_type)
            return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_NACK, p))[0]

        self.received += 1
        if len(pkt.payload) < SAMPLE_HEADER_LEN:
            self.nacks += 1
            p = struct.pack("<IIBH", 0, 0, int(KodeNack.PANJANG_PAKET_TIDAK_VALID), len(pkt.payload))
            return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_NACK, p))[0]

        seq_id, mode, batch_id, sample_id, actual_label, feat_cnt, _ = struct.unpack(
            "<IBHIhHB", pkt.payload[:SAMPLE_HEADER_LEN]
        )

        if mode != MODE_REPLAY:
            self.nacks += 1
            p = struct.pack("<IIBH", seq_id, sample_id, int(KodeNack.MODE_TIDAK_DIDUKUNG), mode)
            return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_NACK, p))[0]

        if len(pkt.payload) != SAMPLE_HEADER_LEN + feat_cnt * 4:
            self.nacks += 1
            p = struct.pack(
                "<IIBH", seq_id, sample_id, int(KodeNack.PANJANG_PAKET_TIDAK_VALID), len(pkt.payload)
            )
            return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_NACK, p))[0]

        if not self.model_ready:
            self.nacks += 1
            p = struct.pack("<IIBH", seq_id, sample_id, int(KodeNack.MODEL_BELUM_SIAP), 0)
            return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_NACK, p))[0]

        if feat_cnt != self.expected_features:
            self.nacks += 1
            p = struct.pack(
                "<IIBH", seq_id, sample_id, int(KodeNack.JUMLAH_FITUR_TIDAK_SESUAI), self.expected_features
            )
            return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_NACK, p))[0]

        if self._last_sample == (seq_id, sample_id):
            self.duplicates += 1
            self.nacks += 1
            p = struct.pack("<IIBH", seq_id, sample_id, int(KodeNack.SAMPEL_DUPLIKAT_DITOLAK), 0)
            return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_NACK, p))[0]

        feats = struct.unpack(f"<{feat_cnt}f", pkt.payload[SAMPLE_HEADER_LEN:])
        for idx, val in enumerate(feats):
            if math.isnan(val):
                self.nacks += 1
                p = struct.pack("<IIBH", seq_id, sample_id, int(KodeNack.INPUT_MENGANDUNG_NAN), idx)
                return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_NACK, p))[0]
            if math.isinf(val):
                self.nacks += 1
                p = struct.pack("<IIBH", seq_id, sample_id, int(KodeNack.INPUT_MENGANDUNG_INFINITE), idx)
                return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_NACK, p))[0]

        flags = STATUS_FLAG_OK
        if seq_id != self._expected_seq:
            self.out_of_order += 1
            flags |= STATUS_FLAG_OUT_OF_ORDER
        self._expected_seq = (seq_id + 1) & 0xFFFFFFFF
        self._last_sample = (seq_id, sample_id)
        self.processed += 1

        # Skor fixture deterministik khusus uji protokol (TIDAK dipakai untuk klaim inferensi model).
        scores = [1.0 / self.num_classes for _ in range(self.num_classes)]
        pred_idx = 0
        pred_lbl = 1
        p = struct.pack(
            f"<IIHIhBBBBIf{self.num_classes}f",
            seq_id,
            self.boot_nonce,
            batch_id,
            sample_id,
            actual_label,
            flags,
            pred_idx,
            pred_lbl,
            self.num_classes,
            0,
            scores[0],
            *scores,
        )
        return SerialFrameStreamDecoder().feed_and_pop(encode_frame(PKT_RESULT_ACK, p))[0]

    def close(self) -> None:
        pass

"""Unit test protokol biner serial Replay v1 & skenario ketahanan (Chapter 8).

Catatan: Seluruh pengujian di file ini berjalan di komputer host menggunakan
`SimulatedProtocolEndpointTransport` (simulasi pengujian protokol), BUKAN klaim
hasil inferensi perangkat fisik ESP32-S3.
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
TOOLS_DIR = ROOT_DIR / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from protocol_replay import (  # noqa: E402
    CrcMismatchError,
    KodeNack,
    MODE_REPLAY,
    PKT_END_ACK,
    PKT_HELLO_ACK,
    PKT_NACK,
    PKT_RESULT_ACK,
    STATUS_FLAG_OK,
    STATUS_FLAG_OUT_OF_ORDER,
    SerialFrameStreamDecoder,
    SimulatedProtocolEndpointTransport,
    crc16_ccitt_false,
    decode_end_ack,
    decode_hello_ack,
    decode_nack,
    decode_result_ack,
    encode_end_run,
    encode_frame,
    encode_hello,
    encode_sample,
)


class TestProtocolReplay(unittest.TestCase):
    def test_crc16_ccitt_false_standard_vector(self) -> None:
        self.assertEqual(crc16_ccitt_false(b"123456789"), 0x29B1)

    def test_stream_decoder_skips_boot_banner_and_decodes_frame(self) -> None:
        decoder = SerialFrameStreamDecoder()
        raw = b"[BOOT] ESP32-S3 siap\r\n" + encode_hello()
        frames = decoder.feed_and_pop(raw)
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].pkt_type, 0x10)

    def test_corrupted_packet_triggers_crc_error_and_nack(self) -> None:
        good = bytearray(encode_sample(0, 1, 10, 2, [1.0, 2.0, 3.0, 4.0]))
        good[-1] ^= 0xFF
        decoder = SerialFrameStreamDecoder()
        with self.assertRaises(CrcMismatchError):
            decoder.feed_and_pop(bytes(good))

        sim = SimulatedProtocolEndpointTransport(expected_features=4)
        resp = sim.send_and_receive(bytes(good))
        self.assertEqual(resp.pkt_type, PKT_NACK)
        nack = decode_nack(resp.payload)
        self.assertEqual(nack.nack_code, int(KodeNack.CRC_TIDAK_COCOK))

    def test_truncated_packet_triggers_partial_timeout_nack(self) -> None:
        full = encode_sample(0, 1, 10, 2, [1.0, 2.0, 3.0, 4.0])
        truncated = full[:8]
        sim = SimulatedProtocolEndpointTransport(expected_features=4)
        resp = sim.send_and_receive(truncated)
        self.assertEqual(resp.pkt_type, PKT_NACK)
        self.assertEqual(decode_nack(resp.payload).nack_code, int(KodeNack.TIMEOUT_FRAME_PARSIAL))

    def test_reject_non_replay_mode(self) -> None:
        sim = SimulatedProtocolEndpointTransport(expected_features=4)
        sim.send_and_receive(encode_hello())
        bad_mode_pkt = encode_sample(0, 1, 11, 2, [1.0, 2.0, 3.0, 4.0], mode=0x02)
        resp = sim.send_and_receive(bad_mode_pkt)
        self.assertEqual(resp.pkt_type, PKT_NACK)
        self.assertEqual(decode_nack(resp.payload).nack_code, int(KodeNack.MODE_TIDAK_DIDUKUNG))

    def test_wrong_feature_count_nan_and_infinite_rejected(self) -> None:
        sim = SimulatedProtocolEndpointTransport(expected_features=4)
        sim.send_and_receive(encode_hello())

        r_dim = sim.send_and_receive(encode_sample(0, 1, 1, 1, [1.0, 2.0, 3.0]))
        self.assertEqual(decode_nack(r_dim.payload).nack_code, int(KodeNack.JUMLAH_FITUR_TIDAK_SESUAI))

        r_nan = sim.send_and_receive(encode_sample(1, 1, 2, 1, [1.0, 2.0, math.nan, 4.0]))
        n_nan = decode_nack(r_nan.payload)
        self.assertEqual(n_nan.nack_code, int(KodeNack.INPUT_MENGANDUNG_NAN))
        self.assertEqual(n_nan.detail, 2)

        r_inf = sim.send_and_receive(encode_sample(2, 1, 3, 1, [1.0, 2.0, 3.0, -math.inf]))
        n_inf = decode_nack(r_inf.payload)
        self.assertEqual(n_inf.nack_code, int(KodeNack.INPUT_MENGANDUNG_INFINITE))
        self.assertEqual(n_inf.detail, 3)

    def test_duplicate_out_of_order_and_device_restart(self) -> None:
        sim = SimulatedProtocolEndpointTransport(expected_features=2, boot_nonce=0x11112222)
        h_resp = sim.send_and_receive(encode_hello())
        self.assertEqual(h_resp.pkt_type, PKT_HELLO_ACK)
        self.assertEqual(decode_hello_ack(h_resp.payload).boot_nonce, 0x11112222)

        r0 = sim.send_and_receive(encode_sample(0, 1, 100, 3, [0.5, -0.5], mode=MODE_REPLAY))
        self.assertEqual(r0.pkt_type, PKT_RESULT_ACK)
        self.assertEqual(decode_result_ack(r0.payload).status_flags, STATUS_FLAG_OK)

        r_dup = sim.send_and_receive(encode_sample(0, 1, 100, 3, [0.5, -0.5]))
        self.assertEqual(r_dup.pkt_type, PKT_NACK)
        self.assertEqual(decode_nack(r_dup.payload).nack_code, int(KodeNack.SAMPEL_DUPLIKAT_DITOLAK))

        r_ooo = sim.send_and_receive(encode_sample(4, 1, 104, 3, [1.5, -1.5]))
        self.assertEqual(r_ooo.pkt_type, PKT_RESULT_ACK)
        self.assertEqual(decode_result_ack(r_ooo.payload).status_flags, STATUS_FLAG_OUT_OF_ORDER)

        sim.trigger_simulated_restart(0x9999AAAA)
        r_rst = sim.send_and_receive(encode_sample(0, 1, 105, 3, [0.1, 0.2]))
        self.assertEqual(decode_result_ack(r_rst.payload).boot_nonce, 0x9999AAAA)

        end_resp = sim.send_and_receive(encode_end_run())
        self.assertEqual(end_resp.pkt_type, PKT_END_ACK)
        self.assertEqual(decode_end_ack(end_resp.payload).processed_count, 3)

    def test_unknown_packet_type_nacked(self) -> None:
        sim = SimulatedProtocolEndpointTransport(expected_features=2)
        resp = sim.send_and_receive(encode_frame(0x77, b""))
        self.assertEqual(resp.pkt_type, PKT_NACK)
        self.assertEqual(decode_nack(resp.payload).nack_code, int(KodeNack.TIPE_PAKET_TIDAK_DIKENAL))


if __name__ == "__main__":
    unittest.main()

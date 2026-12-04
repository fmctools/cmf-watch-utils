import asyncio
import unittest
from unittest import mock
from types import SimpleNamespace

from cmf_watch_utils import cmf_watch as cw
from cmf_watch_utils import ota_client
from cmf_watch_utils.ota_client import DEDUPE_WINDOW, Ota


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def make(window=None):
    args = SimpleNamespace(ota_write=None)
    if window is not None:
        args.dedupe_window = window
    ota = Ota(args, image=b"\0" * 16)
    ota.clock = Clock()
    return ota


def a042_frame(offset):
    # A plaintext watch -> phone data request like the ones seen twice in #35.
    return cw.build_frame(0xFFFF, 0xA042, offset.to_bytes(4, "big") + (2403).to_bytes(4, "big"),
                          plaintext_no_crc=True)


class DedupeTests(unittest.TestCase):
    def test_default_window(self):
        self.assertEqual(make().dedupe_window, DEDUPE_WINDOW)

    def test_immediate_copy_is_dropped(self):
        ota = make()
        frame = a042_frame(0x400)
        ota.on_notify(None, frame)
        ota.clock.now += 0.003
        ota.on_notify(None, bytearray(frame))
        self.assertEqual(ota.rx.qsize(), 1)
        self.assertEqual((ota.notify_received, ota.notify_dropped), (2, 1))

    def test_watch_rerequest_after_window_is_kept(self):
        ota = make()
        frame = a042_frame(0x400)
        ota.on_notify(None, frame)
        ota.clock.now += 1.5  # the watch re-requests a range about 1.5 s later
        ota.on_notify(None, frame)
        self.assertEqual(ota.rx.qsize(), 2)
        self.assertEqual(ota.notify_dropped, 0)

    def test_different_frames_are_kept(self):
        ota = make()
        ota.on_notify(None, a042_frame(0x400))
        ota.on_notify(None, a042_frame(0xC00))
        self.assertEqual(ota.rx.qsize(), 2)

    def test_every_frame_doubled_yields_each_once(self):
        ota = make()
        for offset in range(0, 0x400 * 8, 0x400):
            frame = a042_frame(offset)
            ota.on_notify(None, frame)
            ota.clock.now += 0.002
            ota.on_notify(None, frame)
            ota.clock.now += 0.05
        self.assertEqual(ota.rx.qsize(), 8)
        self.assertEqual(ota.notify_dropped, 8)

    def test_zero_window_disables(self):
        ota = make(window=0)
        frame = a042_frame(0x400)
        ota.on_notify(None, frame)
        ota.on_notify(None, frame)
        self.assertEqual(ota.rx.qsize(), 2)

    def test_interleaved_copies_are_dropped(self):
        # two different notifications inside the same duplication gap arrive as A B A B
        ota = make()
        a, b = a042_frame(0x400), a042_frame(0x800)
        for frame in (a, b, a, b):
            ota.on_notify(None, frame)
            ota.clock.now += 0.001
        self.assertEqual(ota.rx.qsize(), 2)
        self.assertEqual(ota.notify_dropped, 2)

    def test_frame_split_over_two_notifications_and_doubled(self):
        # at MTU 23 a frame arrives in pieces; each piece doubled (N1 N1 N2 N2) still parses once
        ota = make()
        frame = cw.build_frame(0xFFFF, 0xA042, bytes(range(19)), plaintext_no_crc=True)
        self.assertGreater(len(frame), 20)
        n1, n2 = frame[:20], frame[20:]
        for piece in (n1, n1, n2, n2):
            ota.on_notify(None, piece)
            ota.clock.now += 0.002
        self.assertEqual(ota.rx.qsize(), 1)
        self.assertEqual(ota.notify_dropped, 2)

    def test_copy_at_window_edge_is_kept(self):
        ota = make()
        frame = a042_frame(0x400)
        ota.on_notify(None, frame)
        ota.clock.now += DEDUPE_WINDOW
        ota.on_notify(None, frame)
        self.assertEqual(ota.rx.qsize(), 2)

    def test_distinct_fragmented_requests_with_identical_tails(self):
        ota = make()
        for offset in (0x400, 0x800):
            payload = offset.to_bytes(4, "big") + (2403).to_bytes(4, "big") + bytes(5)
            frame = cw.build_frame(0xFFFF, 0xA042, payload, plaintext_no_crc=True)
            ota.on_notify(None, frame[:20])
            self.assertEqual(ota.rx.qsize(), offset // 0x400 - 1)
            ota.on_notify(None, frame[20:])
        self.assertEqual(ota.rx.qsize(), 2)
        self.assertEqual(ota.notify_dropped, 0)
        for offset in (0x400, 0x800):
            self.assertEqual(int.from_bytes(ota.rx.get_nowait()[4][:4], "big"), offset)

    def test_fragmented_messages_on_two_characteristics(self):
        ota = make()
        frame = cw.build_frame(0xFFFF, 0xA042, bytes(range(19)), plaintext_no_crc=True)
        for part in (frame[:20], frame[20:]):
            ota.on_notify(1, part)
            ota.on_notify(2, part)
        self.assertEqual(ota.rx.qsize(), 1)
        self.assertEqual(ota.notify_dropped, 1)

    def test_distinct_encrypted_messages_can_share_a_first_fragment(self):
        ota = make()
        ota.key = bytes(range(16))
        payloads = [bytes(32) + bytes([value]) for value in (1, 2)]
        frames = [cw.build_frame(0xFFFF, 0xA042, payload, key=ota.key) for payload in payloads]
        self.assertEqual(frames[0][:20], frames[1][:20])
        for frame in frames:
            for offset in range(0, len(frame), 20):
                ota.on_notify(None, frame[offset:offset + 20])
        self.assertEqual(ota.rx.qsize(), 2)
        for payload in payloads:
            item = ota.rx.get_nowait()
            self.assertEqual(ota.decrypt(item[4], item[5]), payload)

    def test_identical_continuations_are_preserved_with_and_without_copies(self):
        key = bytes(range(16))
        first = b"a" * 16
        cipher = cw.aes_enc(key, first)[:16]
        second = bytes(a ^ b ^ c for a, b, c in zip(first, cw.IV, cipher))
        payload = first + second
        frame = cw.build_frame(0xFFFF, 0xA042, payload, key=key)
        self.assertEqual(frame[11:27], frame[27:43])
        for doubled in (False, True):
            ota = make()
            ota.key = key
            for part in (frame[:11], frame[11:27], frame[27:43], frame[43:]):
                ota.on_notify(None, part)
                if doubled:
                    ota.on_notify(None, part)
            self.assertEqual(ota.rx.qsize(), 1)
            item = ota.rx.get_nowait()
            self.assertEqual(ota.decrypt(item[4], item[5]), payload)

    def test_every_split_of_an_encrypted_frame_with_duplicate_fragments(self):
        for cut in range(1, 43):
            ota = make()
            ota.key = bytes(range(16))
            payload = bytes(range(13))
            frame = cw.build_frame(0xFFFF, 0xA042, payload, key=ota.key)
            for part in (frame[:cut], frame[cut:]):
                ota.on_notify(None, part)
                ota.on_notify(None, part)
            self.assertEqual(ota.rx.qsize(), 1, cut)
            item = ota.rx.get_nowait()
            self.assertEqual(ota.decrypt(item[4], item[5]), payload, cut)

    def test_corrupt_encrypted_frame_does_not_poison_the_next_frame(self):
        ota = make()
        ota.key = bytes(range(16))
        frame = cw.build_frame(0xFFFF, 0xA042, bytes(range(13)), key=ota.key)
        broken = bytearray(frame)
        broken[-1] ^= 1
        ota.on_notify(None, broken)
        self.assertEqual(ota.rx.qsize(), 0)
        ota.on_notify(None, frame)
        self.assertEqual(ota.rx.qsize(), 1)

    def test_ambiguous_crc_less_fragments_fail_instead_of_emitting_wrong_data(self):
        ota = make()
        payload = bytes(range(9)) + b"b" * 20 + b"c" * 20 + b"d" * 20
        frame = cw.build_frame(0xFFFF, 0xA042, payload, plaintext_no_crc=True)
        for part in (frame[:20], frame[20:40], frame[20:40], frame[40:60]):
            ota.on_notify(None, part)
        with self.assertRaisesRegex(ValueError, "Ambiguous CRC-less"):
            asyncio.run(ota.receive(0.1))

    def test_doubled_small_fragments_across_many_encrypted_frames(self):
        for width in range(1, 21):
            ota = make()
            ota.key = bytes(range(16))
            for offset in range(20):
                payload = offset.to_bytes(4, "big") + (2403).to_bytes(4, "big") + bytes(5)
                frame = cw.build_frame(0xFFFF, 0xA042, payload, key=ota.key)
                for start in range(0, len(frame), width):
                    piece = frame[start:start + width]
                    ota.on_notify(1, piece)
                    ota.on_notify(1, piece)
                item = ota.rx.get_nowait()
                self.assertIsInstance(item, tuple, (width, offset, item))
                self.assertEqual(ota.decrypt(item[4], item[5]), payload, (width, offset))
                self.assertEqual(ota.rx.qsize(), 0, (width, offset))

    def test_single_final_fragment_is_flushed_after_an_earlier_duplicate(self):
        async def receive():
            ota = make(window=0.01)
            ota.key = bytes(range(16))
            payload = bytes(range(13))
            frame = cw.build_frame(0xFFFF, 0xA042, payload, key=ota.key)
            ota.on_notify(1, frame[:20])
            ota.on_notify(1, frame[:20])
            ota.on_notify(1, frame[20:])
            item = await ota.receive(0.5)
            self.assertEqual(ota.decrypt(item[4], item[5]), payload)
        asyncio.run(receive())

    def test_large_encrypted_frames_remain_bounded_under_duplicate_delivery(self):
        for length in (33, 64, 256):
            for width in (1, 7, 20):
                ota = make()
                ota.key = bytes(range(16))
                payload = bytes(index % 251 for index in range(length))
                frame = cw.build_frame(0xFFFF, 0xA042, payload, key=ota.key)
                for start in range(0, len(frame), width):
                    piece = frame[start:start + width]
                    ota.on_notify(1, piece)
                    ota.on_notify(1, piece)
                item = ota.rx.get_nowait()
                self.assertEqual(ota.decrypt(item[4], item[5]), payload, (length, width))
                self.assertEqual(ota.rx.qsize(), 0)

    def test_integrity_must_cover_every_frame_in_a_coalesced_notification(self):
        ota = make()
        first = cw.build_frame(0xFFFF, 0xA042, bytes(range(8)))
        second = a042_frame(0x400)
        frames, remaining, verified = ota.notification_frames(first + second)
        self.assertEqual(len(frames), 2)
        self.assertEqual(remaining, b"")
        self.assertFalse(verified)


class FindTests(unittest.TestCase):
    def scan(self, *devices, address=None):
        args = SimpleNamespace(ota_write=None, address=address)
        ota = Ota(args, image=b"\0" * 16)
        ota.log = lambda msg: None

        async def discover(timeout):
            return list(devices)

        with mock.patch.object(ota_client.BleakScanner, "discover", discover):
            return asyncio.run(ota.find())

    def test_single_watch_of_either_model(self):
        for name in ("CMF Watch Pro 2-AAAA", "CMF Watch 3 Pro-AAAA"):
            dev = SimpleNamespace(name=name, address="AA:BB:CC:DD:EE:FF")
            self.assertIs(self.scan(dev, SimpleNamespace(name="Phone", address="11:22:33:44:55:66")), dev)

    def test_two_watches_need_an_address(self):
        w2 = SimpleNamespace(name="CMF Watch Pro 2-AAAA", address="AA:BB:CC:DD:EE:01")
        w3 = SimpleNamespace(name="CMF Watch 3 Pro-BBBB", address="AA:BB:CC:DD:EE:02")
        with self.assertRaises(SystemExit) as e:
            self.scan(w2, w3)
        self.assertIn("pass --address", str(e.exception))
        self.assertIs(self.scan(w2, w3, address="aa:bb:cc:dd:ee:02"), w3)


if __name__ == "__main__":
    unittest.main()

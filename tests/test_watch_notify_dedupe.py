import asyncio
import unittest
from unittest import mock

from cmf_watch_utils import cmf_watch as cw


class FakeClient:
    def __init__(self):
        self.handlers = {}

    async def start_notify(self, uuid, handler):
        self.handlers[uuid] = handler


def a064_frame(offset):
    return cw.build_frame(0xFFFF, 0xA064, offset.to_bytes(4, "big") + (3072).to_bytes(4, "big"),
                          plaintext_no_crc=True)


class WatchNotifyDedupeTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        patcher = mock.patch.object(cw.time, "monotonic", lambda: self.now)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.watch = cw.Watch(verbose=False)
        self.watch.client = FakeClient()
        asyncio.run(self.watch.attach())

    def deliver(self, uuid, frame):
        self.watch.client.handlers[uuid](None, bytearray(frame))

    def test_default_window_matches_ota_client(self):
        self.assertEqual(cw.Watch().dedupe_window, 0.2)

    def test_immediate_copy_is_dropped_on_both_channels(self):
        frame = a064_frame(276480)
        for uuid, queue in ((cw.DAT_N, self.watch.data), (cw.CMD_N, self.watch.rx)):
            self.deliver(uuid, frame)
            self.now += 0.003
            self.deliver(uuid, frame)
            self.assertEqual(queue.qsize(), 1)
        self.assertEqual(self.watch.dropped, 2)

    def test_rerequest_after_window_is_kept(self):
        frame = a064_frame(276480)
        self.deliver(cw.DAT_N, frame)
        self.now += 1.0
        self.deliver(cw.DAT_N, frame)
        self.assertEqual(self.watch.data.qsize(), 2)
        self.assertEqual(self.watch.dropped, 0)

    def test_different_frames_are_kept(self):
        self.deliver(cw.DAT_N, a064_frame(276480))
        self.deliver(cw.DAT_N, a064_frame(279552))
        self.assertEqual(self.watch.data.qsize(), 2)

    def test_disabled_window_keeps_copies(self):
        self.watch.dedupe_window = 0
        frame = a064_frame(276480)
        self.deliver(cw.DAT_N, frame)
        self.deliver(cw.DAT_N, frame)
        self.assertEqual(self.watch.data.qsize(), 2)


if __name__ == "__main__":
    unittest.main()

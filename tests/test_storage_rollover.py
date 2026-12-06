import asyncio
import struct
import unittest
from contextlib import redirect_stderr
import io

from cmf_watch_utils.storage.profile import WP3_PROFILE
from cmf_watch_utils.storage.reader import quiet_log, restore_log
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from cmf_watch_utils.storage.shell import ACK, Shell, packet


def frame(command, body):
    return struct.pack("<BBBH", 0x1d, command, 0x81, len(body)) + body


class StockLogPeer:
    def __init__(self):
        self.read = self.write = 0
        self.buffers = [bytearray() for _ in range(8)]
        self.dropped = self.wraps = 0
        self.commands = []
        self.codes = []
        self.notify = None

    async def start_notify(self, uuid, callback):
        self.notify = callback

    def emit(self, raw):
        for offset in range(0, len(raw), 244):
            self.notify(None, raw[offset:offset + 244])

    def advance(self):
        self.write = (self.write + 1) & 255
        self.wraps += self.write == 0

    def save(self, data):
        while data:
            if ((self.write - self.read) & 0xffffffff) >= 8:
                self.dropped += len(data)
                return
            buf = self.buffers[self.write & 7]
            count = min(len(data), 504 - len(buf))
            buf.extend(data[:count])
            data = data[count:]
            if len(buf) == 504:
                self.advance()

    def flush(self):
        while self.read != self.write:
            while self.read != self.write:
                buf = self.buffers[self.read & 7]
                self.emit(frame(0xf0, struct.pack("<BH", 255, len(buf)) + buf))
                buf.clear()
                self.read = (self.read + 1) & 255
            if self.buffers[self.write & 7]:
                self.advance()

    @staticmethod
    def data(address, size):
        return bytes((address + i) & 255 for i in range(size))

    async def write_gatt_char(self, uuid, wire, response):
        body = wire[5:]
        while body:
            kind, length = struct.unpack_from("<BH", body)
            value, body = body[3:3 + length], body[3 + length:]
            if kind == 0:
                self.codes.append(struct.unpack("<H", value)[0])
                continue
            command = value.decode("ascii")
            self.commands.append(command)
            _, _, address, count = command.split()
            address, size = int(address, 16), int(count, 16) * 4
            for offset in range(0, size, 16):
                data = self.data(address + offset, min(16, size - offset))
                words = " ".join(f"{v:08x}" for v in struct.unpack("<" + "I" * (len(data) // 4), data))
                self.save(f"{address + offset:08x}: {words}    ................\n".encode("ascii"))
            self.flush()
        self.emit(frame(0x10, ACK))


class RolloverTests(unittest.IsolatedAsyncioTestCase):
    async def test_unbounded_output_reproduces_stock_counter_wrap_loss(self):
        peer = StockLogPeer()
        shell = Shell(peer, timeout=.1)
        await shell.open()
        with redirect_stderr(io.StringIO()):
            for offset in range(0, 64 * 1024, 512):
                data = await shell.memory(0x12024000 + offset, 512)
                self.assertEqual(data, peer.data(0x12024000 + offset, 512))
                if shell.memory_retries:
                    break
        self.assertGreater(peer.wraps, 0)
        self.assertGreater(peer.dropped, 0)
        self.assertGreater(shell.memory_retries, 0)
        self.assertLess(offset, 32 * 1024)

    async def test_wp3_requested_data_survives_repeated_wraps_without_retry(self):
        peer = StockLogPeer()
        shell = Shell(peer, timeout=.1, profile=WP3_PROFILE)
        await shell.open()
        peer.read = peer.write = 255
        for offset in range(0, 64 * 1024, 512):
            data = await shell.memory(0x12024000 + offset, 512)
            self.assertEqual(data, peer.data(0x12024000 + offset, 512))
        self.assertEqual(peer.codes, [1, 0x21])
        self.assertGreaterEqual(peer.wraps, 4)
        self.assertGreater(peer.dropped, 0)
        self.assertEqual(shell.memory_retries, 0)
        self.assertIsNone(shell.frames.error)
        for target, padding in zip(peer.commands[::2], peer.commands[1::2]):
            self.assertLessEqual(int(target.split()[-1], 16), 16)
            self.assertEqual(padding, "dbg mdw 10000000 20")

    async def test_wp3_single_short_response_is_flushed_before_ack(self):
        peer = StockLogPeer()
        shell = Shell(peer, timeout=.1, profile=WP3_PROFILE)
        await shell.open()
        self.assertEqual(await shell.memory(0x38000000, 4), peer.data(0x38000000, 4))
        self.assertFalse(shell.frames.buffer)

    async def test_wp3_direct_oversized_or_batched_reads_are_rejected_before_write(self):
        peer = StockLogPeer()
        shell = Shell(peer, profile=WP3_PROFILE)
        for commands in ("dbg mdw 12000000 80", ["dbg mdw 12000000 10", "dbg mdw 12000040 10"]):
            with self.assertRaises(ValueError):
                await shell.request(commands, lambda _: True)
        self.assertEqual(peer.commands, [])
        for address, size in ((0x123ffff0, 64), (0x12000000, 514)):
            with self.assertRaises(ValueError):
                await shell.memory(address, size)
        self.assertEqual(peer.commands, [])


class LogAcknowledgementTests(unittest.IsolatedAsyncioTestCase):
    async def test_success_ack_does_not_clear_pending_restore_without_flag_change(self):
        state = SimpleNamespace(meta={"runtimeLogRestoreRequired": True}, save=lambda: None)
        shell = SimpleNamespace(request=AsyncMock(return_value=""))
        with patch("cmf_watch_utils.storage.reader.log_enabled", AsyncMock(return_value=False)):
            with self.assertRaisesRegex(ValueError, "not restored"):
                await restore_log(shell, state)
        self.assertTrue(state.meta["runtimeLogRestoreRequired"])
        self.assertTrue(shell.request.call_args.args[1](""))

    async def test_disable_ack_does_not_allow_reads_when_logging_is_still_enabled(self):
        state = SimpleNamespace(meta={"runtimeLogRestoreRequired": False}, save=lambda: None)
        shell = SimpleNamespace(request=AsyncMock(return_value=""))
        with patch("cmf_watch_utils.storage.reader.log_enabled", AsyncMock(return_value=True)):
            with self.assertRaisesRegex(ValueError, "did not pause"):
                async with quiet_log(shell, state):
                    self.fail("Capture started without verifying logging was disabled")
        self.assertFalse(state.meta["runtimeLogRestoreRequired"])
        self.assertEqual(shell.request.await_count, 2)

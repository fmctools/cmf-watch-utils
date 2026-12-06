import asyncio
import struct
import unittest
from contextlib import redirect_stderr
import io

from cmf_watch_utils.storage.profile import WP3_PROFILE, get_profile, check_firmware, PAGE
from cmf_watch_utils.storage.reader import NandReader, quiet_log, restore_log
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from cmf_watch_utils.storage.shell import ACK, Shell, ShortDebugReply, packet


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


class QueuePositionPeer(StockLogPeer):
    context = 0x38050000

    def data(self, address, size):
        if address == 0x38023c5c and size == 4:
            return struct.pack("<I", self.context)
        if address == self.context + 4 and size == 8:
            return bytes([0, 255, 255, self.read, self.write, 0, 0, 0])
        return super().data(address, size)


class RolloverTests(unittest.IsolatedAsyncioTestCase):
    async def test_unbounded_output_reproduces_stock_counter_wrap_loss(self):
        peer = StockLogPeer()
        shell = Shell(peer, timeout=.1)
        await shell.open()
        with redirect_stderr(io.StringIO()):
            for offset in range(0, 64 * 1024, 512):
                try:
                    data = await shell.memory(0x12024000 + offset, 512)
                except TimeoutError:
                    break
                self.assertEqual(data, peer.data(0x12024000 + offset, 512))
        self.assertGreater(peer.wraps, 0)
        self.assertGreater(peer.dropped, 0)
        self.assertIsInstance(shell.frames.error, TimeoutError)
        self.assertLess(offset, 32 * 1024)

    async def test_wp3_large_reads_retry_short_replies_without_waiting_for_timeout(self):
        peer = StockLogPeer()
        shell = Shell(peer, timeout=60, profile=WP3_PROFILE)
        await shell.open()
        peer.read = peer.write = 255
        for offset in range(0, 64 * 1024, 512):
            data = await shell.memory(0x12024000 + offset, 512)
            self.assertEqual(data, peer.data(0x12024000 + offset, 512))
        self.assertEqual(peer.codes, [1, 0x21])
        self.assertGreaterEqual(peer.wraps, 3)
        self.assertGreater(peer.dropped, 0)
        self.assertGreater(shell.memory_retries, 0)
        self.assertIsNone(shell.frames.error)
        self.assertTrue(all(command.split()[-1] == "80" for command in peer.commands))
        self.assertLess(len(peer.commands), 140)

    async def test_wp3_single_short_response_is_flushed_before_ack(self):
        peer = StockLogPeer()
        shell = Shell(peer, timeout=.1, profile=WP3_PROFILE)
        await shell.open()
        self.assertEqual(await shell.memory(0x38000000, 4), peer.data(0x38000000, 4))
        self.assertFalse(shell.frames.buffer)

    async def test_wp3_oversized_reads_or_transactions_are_rejected_before_write(self):
        peer = StockLogPeer()
        shell = Shell(peer, profile=WP3_PROFILE)
        for commands in ("dbg mdw 12000000 100", ["dbg mdw 12000000 10"] * 8):
            with self.assertRaises(ValueError):
                await shell.request(commands, lambda _: True)
        self.assertEqual(peer.commands, [])
        for address, size in ((0x123ffff0, 64), (0x12000000, 514)):
            with self.assertRaises(ValueError):
                await shell.memory(address, size)
        self.assertEqual(peer.commands, [])


    async def test_terminal_ack_without_requested_bytes_is_retried_and_rejected(self):
        peer = StockLogPeer()
        shell = Shell(peer, timeout=1, profile=WP3_PROFILE)
        await shell.open()
        calls = []
        async def ack_only(uuid, wire, response):
            calls.append(wire)
            peer.emit(frame(0x10, ACK))
        peer.write_gatt_char = ack_only
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(ShortDebugReply):
                await asyncio.wait_for(shell.memory(0x12024000, 512), .5)
        self.assertEqual(len(calls), 3)
        self.assertEqual(shell.memory_retries, 2)

    async def test_complete_data_without_ack_is_never_accepted(self):
        peer = StockLogPeer()
        shell = Shell(peer, timeout=.02, profile=WP3_PROFILE)
        await shell.open()
        original_emit = peer.emit
        peer.emit = lambda raw: original_emit(raw) if raw[1] != 0x10 else None
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(TimeoutError):
                await shell.memory(0x12024000, 512)
        self.assertEqual(shell.memory_retries, 0)


    async def test_page_batch_is_correct_at_every_counter_start_position(self):
        ranges = [(0x38010000 + i * 512, 512) for i in range(4)] + [(0x3800fff8, 8)]
        for start in range(256):
            peer = StockLogPeer()
            shell = Shell(peer, timeout=60, profile=WP3_PROFILE)
            peer.notify = shell.frames.notify
            peer.read = peer.write = start
            with redirect_stderr(io.StringIO()):
                actual = await asyncio.wait_for(shell.memories(ranges), 1)
            self.assertEqual(actual, [peer.data(address, size) for address, size in ranges])
            self.assertLessEqual(shell.memory_retries, 1)
            self.assertIsNone(shell.frames.error)


    async def test_two_buffer_chunks_at_every_counter_start_position(self):
        ranges = [(0x38010000 + offset, min(224, PAGE - offset)) for offset in range(0, PAGE, 224)]
        ranges.append((0x3800fff8, 8))
        expected = [StockLogPeer.data(address, size) for address, size in ranges]
        for start in range(256):
            peer = StockLogPeer()
            shell = Shell(peer, timeout=60, profile=WP3_PROFILE)
            peer.notify = shell.frames.notify
            peer.read = peer.write = start
            with redirect_stderr(io.StringIO()):
                self.assertEqual(await asyncio.wait_for(shell.memories(ranges), 1), expected)
            self.assertLessEqual(shell.memory_retries, 1)

    async def test_two_buffer_chunks_do_not_keep_failing_after_alignment(self):
        peer = StockLogPeer()
        shell = Shell(peer, timeout=60, profile=WP3_PROFILE)
        peer.notify = shell.frames.notify
        peer.read = peer.write = 1
        for page in range(64):
            ranges = [(0x38010000 + offset, min(224, PAGE - offset)) for offset in range(0, PAGE, 224)]
            ranges.append((0x3800fff8, 8))
            with redirect_stderr(io.StringIO()):
                actual = await asyncio.wait_for(shell.memories(ranges), 1)
            self.assertEqual(actual, [peer.data(address, size) for address, size in ranges])
        self.assertGreaterEqual(peer.wraps, 5)
        self.assertEqual(shell.memory_retries, 1)


    async def test_queue_snapshot_matches_writer_at_all_start_positions(self):
        for start in range(256):
            peer = QueuePositionPeer()
            peer.read = peer.write = start
            shell = Shell(peer, timeout=60, profile=WP3_PROFILE)
            peer.notify = shell.frames.notify
            await shell.sync_log_queue()
            self.assertTrue(shell._queue_supported)
            position, frames = shell._queue_anchor
            self.assertEqual((position + shell.frames.data_frames - frames) & 255, peer.write)

    async def test_guarded_page_reads_never_lose_requested_bytes_at_any_start(self):
        for start in range(256):
            peer = QueuePositionPeer()
            peer.read = peer.write = start
            shell = Shell(peer, timeout=60, profile=WP3_PROFILE)
            peer.notify = shell.frames.notify
            await shell.sync_log_queue()
            for _ in range(3):
                await shell.memories([(0x3800fff0, 8), (0x3800fff8, 8)])
                step = await shell.nand_read_step()
                ranges = [(0x38010000 + offset, min(step, PAGE - offset)) for offset in range(0, PAGE, step)]
                ranges.append((0x3800fff8, 8))
                actual = await asyncio.wait_for(shell.memories(ranges), 1)
                self.assertEqual(actual, [peer.data(address, size) for address, size in ranges])
            self.assertEqual(shell.memory_retries, 0)

    async def test_invalid_queue_pointer_keeps_the_existing_read_path(self):
        for pointer in (0, 0x38000001, 0x40000000, 0x387ffffc):
            shell = Shell(SimpleNamespace(), profile=WP3_PROFILE)
            shell.memory = AsyncMock(return_value=struct.pack("<I", pointer))
            await shell.sync_log_queue()
            self.assertFalse(shell._queue_supported)
            self.assertEqual(await shell.nand_read_step(), 512)
            self.assertEqual(shell.memory.await_count, 1)

    async def test_nonempty_queue_snapshot_does_not_enable_the_guard(self):
        shell = Shell(SimpleNamespace(), profile=WP3_PROFILE)
        shell.memory = AsyncMock(side_effect=[struct.pack("<I", 0x38050000), bytes([0, 255, 255, 2, 3, 0, 0, 0])])
        await shell.sync_log_queue()
        self.assertFalse(shell._queue_supported)
        self.assertEqual(await shell.nand_read_step(), 512)


    async def test_queue_guard_is_not_started_for_unverified_firmware(self):
        shell = SimpleNamespace(memory=AsyncMock(return_value=bytes(16)), sync_log_queue=AsyncMock())
        with self.assertRaisesRegex(ValueError, "Unsupported firmware"):
            await check_firmware(shell, WP3_PROFILE)
        shell.sync_log_queue.assert_not_called()

    async def test_unexpected_short_reply_requires_a_fresh_queue_snapshot(self):
        peer = QueuePositionPeer()
        shell = Shell(peer, timeout=60, profile=WP3_PROFILE)
        peer.notify = shell.frames.notify
        shell._queue_supported = True
        shell._queue_anchor = (0, 0)
        peer.read = peer.write = 255
        with redirect_stderr(io.StringIO()):
            self.assertEqual(await shell.memory(0x38010000, 512), peer.data(0x38010000, 512))
        self.assertIsNone(shell._queue_anchor)
        await shell.nand_read_step()
        self.assertIsNotNone(shell._queue_anchor)
        position, frames = shell._queue_anchor
        self.assertEqual((position + shell.frames.data_frames - frames) & 255, peer.write)


class BatchedNandTests(unittest.IsolatedAsyncioTestCase):
    async def test_page_data_and_cache_guard_are_read_in_two_transactions(self):
        selected = get_profile(WP3_PROFILE)
        header = struct.pack("<II", 1, 0)
        data = [bytes([i]) * 512 for i in range(4)]
        shell = SimpleNamespace(profile=selected, memories=AsyncMock(side_effect=[
            [header, bytes(8)], [*data, header]]))
        self.assertEqual(await NandReader(shell).page(0), b"".join(data))
        self.assertEqual(shell.memories.await_count, 2)
        self.assertEqual(shell.memories.call_args_list[0].kwargs["before"], "dbg fread spinand_flash 0x0")
        self.assertTrue(shell.memories.call_args_list[0].kwargs["ready"]("fread 512b: offset=0x0,"))
        self.assertFalse(shell.memories.call_args_list[0].kwargs["ready"]("fread 512b: offset=0x800,"))
        self.assertEqual(shell.memories.call_args_list[1].args[0][-1], (selected.cache_items[0], 8))

    async def test_page_is_rejected_when_trailing_cache_header_changes(self):
        selected = get_profile(WP3_PROFILE)
        for after in (struct.pack("<II", 1, 4), struct.pack("<II", 3, 0)):
            shell = SimpleNamespace(profile=selected, memories=AsyncMock(side_effect=[
                [struct.pack("<II", 1, 0), bytes(8)], [*[bytes(512)] * 4, after]]))
            with self.assertRaisesRegex(ValueError, "cache changed"):
                await NandReader(shell).page(0)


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
        self.assertEqual(shell.request.await_count, 1)

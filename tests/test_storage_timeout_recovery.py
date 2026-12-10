import asyncio
from contextlib import asynccontextmanager
import io
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from cmf_watch_utils.storage import capture
from cmf_watch_utils.storage.profile import PROFILE, PAGE
from cmf_watch_utils.storage.progress import Progress
from cmf_watch_utils.storage.reader import LogRestoreError, quiet_log
from cmf_watch_utils.storage.shell import ACK, Shell, DebugShellTimeout, DebugTransportError
from cmf_watch_utils.storage.store import Capture


def frame(command, body):
    return struct.pack("<BBBH", 0x1d, command, 0x81, len(body)) + body


class TimeoutTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_partial_frame_timeout_poisoned_and_late_ack_cannot_allow_cleanup_write(self):
        client = SimpleNamespace(write_gatt_char=AsyncMock())
        shell = Shell(client, timeout=.01, allow_log_control=True)
        async def write(*args, **kwargs):
            shell.frames.notify(None, frame(0xf0, bytes(64))[:8])
        client.write_gatt_char.side_effect = write
        with self.assertRaises(DebugShellTimeout):
            await shell.memory(0x38010000, 8)
        self.assertEqual(client.write_gatt_char.await_count, 1)
        shell.frames.notify(None, frame(0x10, ACK))
        with self.assertRaises(DebugShellTimeout):
            await shell.request("actlog rt_log enable", lambda _: True)
        self.assertEqual(client.write_gatt_char.await_count, 1)
        self.assertEqual(shell.memory_retries, 0)

    async def test_disconnect_wakes_pending_read_without_waiting_for_deadline(self):
        shell = Shell(SimpleNamespace(write_gatt_char=AsyncMock()), timeout=60)
        task = asyncio.create_task(shell.memory(0x38010000, 4))
        await asyncio.sleep(.01)
        shell.connection_lost()
        with self.assertRaises(DebugTransportError):
            await asyncio.wait_for(task, .5)

    async def test_write_timeout_poisoned_before_any_cleanup_request(self):
        async def stalled(*args, **kwargs):
            await asyncio.sleep(60)
        client = SimpleNamespace(write_gatt_char=AsyncMock(side_effect=stalled))
        shell = Shell(client, timeout=.01, allow_log_control=True)
        with self.assertRaises(DebugShellTimeout):
            await shell.memory(0x38010000, 4)
        with self.assertRaises(DebugShellTimeout):
            await shell.request("actlog rt_log enable", lambda _: True)
        self.assertEqual(client.write_gatt_char.await_count, 1)

    async def test_capture_error_and_cleanup_error_are_both_retained(self):
        shell = SimpleNamespace(request=AsyncMock())
        state = SimpleNamespace(meta={"runtimeLogRestoreRequired": False}, save=lambda: None)
        original = DebugShellTimeout("original read timed out")
        cleanup = DebugTransportError("cleanup connection lost")
        with patch("cmf_watch_utils.storage.reader.log_enabled", AsyncMock(side_effect=[True, False, cleanup])):
            with self.assertRaises(LogRestoreError) as caught:
                async with quiet_log(shell, state):
                    raise original
        self.assertIs(caught.exception.capture_error, original)
        self.assertIs(caught.exception.restore_error, cleanup)
        self.assertIn("original read timed out", str(caught.exception))
        self.assertIn("cleanup connection lost", str(caught.exception))
        self.assertTrue(state.meta["runtimeLogRestoreRequired"])


class RecoveryControlTests(unittest.IsolatedAsyncioTestCase):
    def args(self, directory):
        return SimpleNamespace(address="AA:BB:CC:DD:EE:FF", profile=PROFILE, timeout=1,
                               region="nand", output=directory, resume=False,
                               max_pages=None, allow_log_writeback=True)

    async def test_timeout_reconnects_and_preserves_saved_page(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            c = Capture(folder, "nand", "AA:BB:CC:DD:EE:FF", {})
            c.put(0, bytes(PAGE));c.close()
            options = self.args(folder);options.resume = True
            opened = []
            @asynccontextmanager
            async def connect(args, reporter=None):
                shell = object();opened.append(shell)
                yield shell
            restore_error = LogRestoreError(DebugShellTimeout("page timed out"), DebugShellTimeout("cleanup timed out"))
            async def dump(args, reporter=None, existing=None):
                if len(opened) == 1:
                    raise restore_error
                self.assertTrue(args.resume)
                c = Capture(folder, "nand", args.address, {}, True)
                try:
                    self.assertEqual(c.page(0), bytes(PAGE))
                    c.put(PAGE, bytes([1]) * PAGE)
                finally:c.close()
                return {"status": "incomplete", "savedPages": 2}
            with patch.object(capture, "connect", connect), \
                 patch.object(capture, "check_firmware", AsyncMock(return_value={})), \
                 patch.object(capture, "dump", side_effect=dump), \
                 patch.object(capture.asyncio, "sleep", AsyncMock()):
                result = await capture.recover_dump(options, Progress("off", stream=io.StringIO()), {})
            self.assertEqual(result["savedPages"], 2)
            self.assertEqual(len(opened), 2)
            self.assertIsNot(opened[0], opened[1])

    async def test_integrity_failure_recovers_logging_but_never_resumes_capture(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            c = Capture(folder, "nand", "AA:BB:CC:DD:EE:FF", {})
            c.meta["runtimeLogRestoreRequired"] = True;c.save();c.close()
            primary = ValueError("Live resume boundary differs")
            error = LogRestoreError(primary, DebugShellTimeout("cleanup timed out"))
            recover = AsyncMock(return_value={"runtimeLogRestoreRequired": False})
            with patch.object(capture, "recover_restore", recover):
                with self.assertRaises(ValueError) as caught:
                    await capture.finish_failure(error, self.args(folder), expected_evidence={})
            self.assertIs(caught.exception, primary)
            recover.assert_awaited_once()

    async def test_failed_final_cleanup_keeps_requirement_and_reports_original_timeout(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            c = Capture(folder, "nand", "AA:BB:CC:DD:EE:FF", {})
            c.meta["runtimeLogRestoreRequired"] = True;c.save();c.close()
            with patch.object(capture, "recover_restore", AsyncMock(side_effect=DebugTransportError("watch unavailable"))):
                with self.assertRaises(LogRestoreError) as caught:
                    await capture.finish_failure(DebugShellTimeout("page timeout"), self.args(folder))
            self.assertIn("page timeout", str(caught.exception))
            self.assertIn("watch unavailable", str(caught.exception))
            c = Capture(folder)
            try:self.assertTrue(c.meta["runtimeLogRestoreRequired"])
            finally:c.close()

    async def test_fresh_restore_rejects_changed_firmware_before_logging_command(self):
        @asynccontextmanager
        async def connect(*args, **kwargs):
            yield object()
        args = SimpleNamespace(allow_log_writeback=True, profile=PROFILE)
        restore = AsyncMock()
        with patch.object(capture, "connect", connect), \
             patch.object(capture, "check_firmware", AsyncMock(return_value={"changed": True})), \
             patch.object(capture, "restore", restore):
            with self.assertRaisesRegex(ValueError, "changed before runtime-log recovery"):
                await capture.recover_restore(args, expected_evidence={})
        restore.assert_not_awaited()

    async def test_restore_retries_transport_failures_on_fresh_connections(self):
        opened = []
        @asynccontextmanager
        async def connect(*args, **kwargs):
            shell = object()
            opened.append(shell)
            yield shell
        restore = AsyncMock(side_effect=[DebugShellTimeout("lost reply"), {"runtimeLogRestoreRequired": False}])
        args = SimpleNamespace(allow_log_writeback=True, profile=PROFILE)
        with patch.object(capture, "connect", connect), \
             patch.object(capture, "restore", restore), \
             patch.object(capture.asyncio, "sleep", AsyncMock()):
            result = await capture.recover_restore(args)
        self.assertFalse(result["runtimeLogRestoreRequired"])
        self.assertEqual(len(opened), 2)
        self.assertIsNot(opened[0], opened[1])

    async def test_restore_transport_retries_are_bounded(self):
        @asynccontextmanager
        async def connect(*args, **kwargs):
            yield object()
        restore = AsyncMock(side_effect=DebugShellTimeout("lost reply"))
        args = SimpleNamespace(allow_log_writeback=True, profile=PROFILE)
        with patch.object(capture, "connect", connect), \
             patch.object(capture, "restore", restore), \
             patch.object(capture.asyncio, "sleep", AsyncMock()):
            with self.assertRaises(DebugShellTimeout):
                await capture.recover_restore(args)
        self.assertEqual(restore.await_count, 3)

    async def test_cancellation_recovers_pending_logging_and_still_stops(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            c = Capture(folder, "nand", "AA:BB:CC:DD:EE:FF", {})
            c.meta["runtimeLogRestoreRequired"] = True
            c.save()
            c.close()
            recover = AsyncMock(return_value={"runtimeLogRestoreRequired": False})
            with patch.object(capture, "recover_restore", recover):
                with self.assertRaises(asyncio.CancelledError):
                    await capture.finish_failure(asyncio.CancelledError(), self.args(folder))
            recover.assert_awaited_once()

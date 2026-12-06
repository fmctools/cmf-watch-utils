import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from cmf_watch_utils.storage import capture
from cmf_watch_utils.storage.reader import LogRestoreError
from cmf_watch_utils.storage.profile import PAGE, PROFILE
from cmf_watch_utils.storage.shell import DebugStreamError
from cmf_watch_utils.storage.store import Capture


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    def options(self, folder, **kwargs):
        return SimpleNamespace(address="AA:BB:CC:DD:EE:FF", profile=PROFILE,
                               timeout=1, allow_log_writeback=False, region="nor",
                               output=Path(folder), resume=False, max_pages=kwargs.get("max_pages"))

    async def test_broken_page_is_discarded_and_saved_pages_checked_after_fresh_connection(self):
        with tempfile.TemporaryDirectory() as folder:
            options = self.options(folder)
            events = []
            shells = []
            reads = []
            reporter = SimpleNamespace(warning=lambda text: events.append("warning"))

            @asynccontextmanager
            async def connect(args, reporter=None):
                shell = SimpleNamespace(profile=SimpleNamespace(name=PROFILE), memory_retries=0)
                shells.append(shell)
                events.append("open")
                try:
                    yield shell
                finally:
                    events.append("close")

            async def read_page(shell, offset):
                reads.append((len(shells), offset))
                if len(shells) == 1 and offset == PAGE:
                    raise DebugStreamError("broken stream")
                return bytes([offset // PAGE]) * PAGE

            collect_pages = capture.collect_pages
            async def bounded(c, read, max_pages, reporter=None):
                return await collect_pages(c, read, max_pages=2, progress=lambda _: None)

            async def dump(args, reporter=None, existing=None):
                return await original_dump(args, existing=existing)

            original_dump = capture.dump
            with patch.object(capture, "connect", connect), \
                 patch.object(capture, "check_firmware", AsyncMock(return_value={})), \
                 patch.object(capture, "nor_page", side_effect=read_page), \
                 patch.object(capture, "collect_pages", side_effect=bounded), \
                 patch.object(capture, "dump", side_effect=dump), \
                 patch.object(capture.asyncio, "sleep", AsyncMock()):
                result = await capture.recover_dump(options, reporter, {})
            self.assertEqual(events, ["open", "close", "warning", "open", "close"])
            self.assertIsNot(shells[0], shells[1])
            self.assertEqual(reads, [(1, 0), (1, PAGE), (2, 0), (2, PAGE), (2, PAGE * 2)])
            self.assertEqual(result["savedPages"], 3)
            self.assertFalse(options.resume)
            c = Capture(Path(folder))
            try:
                self.assertEqual(c.verify(), {0, PAGE, PAGE * 2})
                self.assertEqual(c.page(0), bytes(PAGE))
                self.assertEqual(len(c.meta["sessions"]), 2)
                self.assertTrue(all(s["ended"] for s in c.meta["sessions"]))
                self.assertEqual(c.meta["status"], "incomplete")
            finally:
                c.close()

    async def exercise(self, errors, *, changed=False, sample=False):
        events = []
        reporter = SimpleNamespace(warning=lambda text: events.append("warning"))
        @asynccontextmanager
        async def connect(args, reporter=None):
            events.append("open")
            try:
                yield object()
            finally:
                events.append("close")
        with tempfile.TemporaryDirectory() as folder:
            options = self.options(folder, max_pages=8 if sample else None)
            dump = AsyncMock(side_effect=errors)
            checks = AsyncMock(side_effect=[{}, {"changed": True}]) if changed else AsyncMock(return_value={})
            with patch.object(capture, "connect", connect), \
                 patch.object(capture, "check_firmware", checks), \
                 patch.object(capture, "dump", dump), \
                 patch.object(capture.asyncio, "sleep", AsyncMock()):
                try:
                    result = await capture.recover_dump(options, reporter, {})
                    return result, events, dump.await_count
                except Exception as error:
                    return error, events, dump.await_count

    async def test_reconnect_limit_is_three_and_original_error_retained(self):
        error = DebugStreamError("broken stream")
        result, events, count = await self.exercise([error] * 4)
        self.assertIs(result, error)
        self.assertEqual(count, 4)
        self.assertEqual(events.count("warning"), 3)
        self.assertEqual(events.count("close"), 4)

    async def test_changed_firmware_stops_before_more_reads(self):
        result, events, count = await self.exercise([DebugStreamError("broken stream")], changed=True)
        self.assertIsInstance(result, ValueError)
        self.assertIn("changed after confirmation", str(result))
        self.assertEqual(count, 1)
        self.assertEqual(events.count("open"), 2)

    async def test_integrity_and_reported_flash_errors_are_not_retried(self):
        for message in ("Live resume boundary differs", "Missing or corrupt saved page", "Watch reported a debug-shell read failure"):
            with self.subTest(message=message):
                result, events, count = await self.exercise([ValueError(message)])
                self.assertEqual(str(result), message)
                self.assertEqual(count, 1)
                self.assertNotIn("warning", events)

    async def test_quick_test_does_not_reset_its_page_budget(self):
        result, events, count = await self.exercise([DebugStreamError("broken stream")], sample=True)
        self.assertIsInstance(result, DebugStreamError)
        self.assertEqual(count, 1)

    async def test_log_restore_failure_caused_by_broken_stream_can_reconnect(self):
        error = LogRestoreError(DebugStreamError("broken stream"), DebugStreamError("broken stream"))
        result, events, count = await self.exercise([error, {"status": "verified"}])
        self.assertEqual(result, {"status": "verified"})
        self.assertEqual(count, 2)
        self.assertEqual(events.count("warning"), 1)

    async def test_other_log_restore_failure_does_not_reconnect(self):
        error = RuntimeError("runtime-log restoration is still required")
        error.__cause__ = ValueError("Runtime logging was not restored")
        result, events, count = await self.exercise([error])
        self.assertIs(result, error)
        self.assertEqual(count, 1)

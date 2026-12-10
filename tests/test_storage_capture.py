import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import sqlite3
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from cmf_watch_utils.cli import parser
from cmf_watch_utils.storage import capture, profile
from cmf_watch_utils.storage.formats import fat16, fat_files, sdfs_files
from cmf_watch_utils.storage.reader import NandReader, quiet_log
from cmf_watch_utils.storage.shell import ACK, LogFrames, Shell, ShortDebugReply, memory_rows, packet
from cmf_watch_utils.storage.store import Capture, capture_lock
from fwkit import sdfs


def frame(command, body):
    return struct.pack("<BBBH", 0x1d, command, 0x81, len(body)) + body


def memory_text(address, data):
    return "\n".join(f"{address + offset:08x}: " + " ".join(
        f"{word:08x}" for word in struct.unpack("<" + "I" * (len(data[offset:offset + 16]) // 4),
                                                data[offset:offset + 16]))
                     for offset in range(0, len(data), 16))


class ShellTests(unittest.IsolatedAsyncioTestCase):
    async def test_fragmented_frames_and_multiple_frames(self):
        text = b"10000000: 04030201 08070605\n"
        body = struct.pack("<BH", 0, len(text)) + text
        raw = frame(0x10, ACK) + frame(0xf0, body)
        for width in range(1, len(raw) + 1):
            frames = LogFrames()
            for start in range(0, len(raw), width):
                frames.notify(None, raw[start:start + width])
            self.assertEqual(frames.queue.get_nowait(), (0x10, ACK))
            self.assertEqual(frames.queue.get_nowait(), (0xf0, body))
            self.assertTrue(frames.queue.empty())

    async def test_request_is_one_bounded_gatt_write(self):
        client = SimpleNamespace(mtu_size=23, write_gatt_char=AsyncMock())
        shell = Shell(client)
        wire = packet(1, b"dbg mdw 12000000 80")
        await shell.send(wire)
        self.assertEqual(client.write_gatt_char.await_count, 1)
        self.assertEqual(client.write_gatt_char.call_args.args[1], wire)
        with self.assertRaises(ValueError):
            await shell.send(bytes(245))

    async def test_bad_frame_is_not_silently_accepted(self):
        frames = LogFrames()
        frames.notify(None, b"\0\0\0\0\0")
        self.assertIsInstance(frames.queue.get_nowait(), ValueError)

    async def test_framing_failure_poisoned_until_reconnect_and_has_safe_context(self):
        client = SimpleNamespace(write_gatt_char=AsyncMock())
        shell = Shell(client)
        shell.frames.notify(None, frame(0x10, ACK))
        shell.frames.notify(None, b"\0\0\0\0\0PRIVATE")
        with self.assertRaisesRegex(ValueError, "stream offset") as raised:
            await shell.memory(0x12000000, 4)
        self.assertIn("Reconnect and resume", str(raised.exception))
        self.assertNotIn("PRIVATE", str(raised.exception))
        client.write_gatt_char.assert_not_awaited()
        shell.frames.notify(None, frame(0x10, ACK))
        with self.assertRaises(ValueError):
            shell.drain()
        self.assertIsNone(Shell(client).frames.error)

    async def test_framing_failure_during_request_is_not_retried(self):
        client = SimpleNamespace()
        shell = Shell(client)
        async def write(*args, **kwargs):
            shell.frames.notify(None, b"\0" * 5)
        client.write_gatt_char = AsyncMock(side_effect=write)
        with self.assertRaisesRegex(ValueError, "request: dbg mdw"):
            await shell.memory(0x12000000, 4)
        self.assertEqual(client.write_gatt_char.await_count, 1)
        self.assertEqual(shell.memory_retries, 0)

    async def test_allowlist_and_consent_before_send(self):
        client = SimpleNamespace(mtu_size=247, write_gatt_char=AsyncMock())
        shell = Shell(client)
        for command in ("dbg mww 38000000 0", "reboot", "dbg fread spinand_flash 0x0",
                        "dbg mdw 0 80", "dbg mdw 12000000 100", "actlog rt_log disable"):
            with self.subTest(command=command), self.assertRaises(ValueError):
                await shell.request(command, lambda _: True)
        client.write_gatt_char.assert_not_called()

    async def test_memory_requires_every_byte_and_ack(self):
        client = SimpleNamespace(mtu_size=23)
        shell = Shell(client, timeout=.02)
        async def write(uuid, value, response):
            shell.frames.notify(None, frame(0x10, ACK))
            text = b"10000000: 04030201\n"
            shell.frames.notify(None, frame(0xf0, struct.pack("<BH", 0, len(text)) + text))
        client.write_gatt_char = write
        with self.assertRaises(TimeoutError):
            await shell.memory(0x10000000, 8)

    async def test_error_strings_in_memory_ascii_are_data(self):
        phrases = ("nand read error", "nand write error", "flash read fail",
                   "exceed storage capacity", "malloc fail", "command not found")
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                client = SimpleNamespace()
                shell = Shell(client, timeout=.05)
                text = ("12019000: 04030201 08070605    " + phrase + "\n").encode()
                async def write(*args, **kwargs):
                    shell.frames.notify(None, frame(0x10, ACK))
                    for fragment in (text[:18], text[18:]):
                        shell.frames.notify(None, frame(0xf0, struct.pack("<BH", 0, len(fragment)) + fragment))
                client.write_gatt_char = AsyncMock(side_effect=write)
                self.assertEqual(await shell.memory(0x12019000, 8), bytes(range(1, 9)))

    async def test_real_read_failures_still_stop_with_safe_category(self):
        for phrase in ("nand read error", "nand write error", "flash read fail",
                       "exceed storage capacity", "malloc fail", "command not found"):
            with self.subTest(phrase=phrase):
                client = SimpleNamespace()
                shell = Shell(client, timeout=.05)
                text = ("[driver] " + phrase + " PRIVATE\n").encode()
                async def write(*args, **kwargs):
                    shell.frames.notify(None, frame(0x10, ACK))
                    shell.frames.notify(None, frame(0xf0, struct.pack("<BH", 0, len(text)) + text))
                client.write_gatt_char = AsyncMock(side_effect=write)
                with self.assertRaisesRegex(ValueError, phrase) as raised:
                    await shell.memory(0x12019000, 8)
                self.assertNotIn("PRIVATE", str(raised.exception))
                self.assertEqual(client.write_gatt_char.await_count, 1)

    async def test_memory_decoding_and_conflicting_rows(self):
        self.assertEqual(bytes(memory_rows("10000000: 04030201 08070605\n").values()), bytes(range(1, 9)))
        with self.assertRaises(ValueError):
            memory_rows("10000000: 04030201\n10000000: 04030202\n")


class CacheTests(unittest.IsolatedAsyncioTestCase):
    def shell(self, flags=1, changed=False, sector=0):
        class Cache:
            request = AsyncMock()
            reads = 0
            async def memory(self, address, size):
                if address == profile.CACHE_ITEMS[0] and size == 8:
                    self.reads += 1
                    return struct.pack("<II", flags, sector + int(changed and self.reads > 1))
                if address == profile.CACHE_ITEMS[1] and size == 8:
                    return bytes(8)
                return bytes([37]) * size
        return Cache()

    async def test_valid_cached_page(self):
        self.assertEqual(await NandReader(self.shell()).page(0), bytes([37]) * profile.PAGE)

    async def test_dirty_wrong_and_changing_cache_are_rejected(self):
        for shell in (self.shell(flags=3), self.shell(sector=4), self.shell(changed=True)):
            with self.assertRaises(ValueError):
                await NandReader(shell).page(0)

    async def test_unaligned_page_is_rejected(self):
        with self.assertRaises(ValueError):
            await NandReader(self.shell()).page(1)

    async def test_unsupported_firmware_stops_at_first_code_read(self):
        shell = SimpleNamespace(memory=AsyncMock(return_value=bytes(16)))
        with self.assertRaisesRegex(ValueError, "Unsupported firmware"):
            await profile.check_firmware(shell)
        self.assertEqual(shell.memory.await_count, 1)

    async def test_nand_consent_checked_before_connect(self):
        args = SimpleNamespace(profile=profile.PROFILE, region="nand", allow_log_writeback=False)
        with patch.object(capture, "connect") as connect:
            with self.assertRaisesRegex(ValueError, "consent"):
                await capture.dump(args)
            connect.assert_not_called()


class LogRestoreTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, enabled=True, fail_enable=False, cancelled=False):
        class Log:
            state = enabled
            commands = []
            async def memory(self, address, size):
                if address == 0x38038edc:
                    return struct.pack("<I", 0x38010000)
                return struct.pack("<I", 4 if self.state else 0)
            async def request(self, command, expect):
                self.commands.append(command)
                if command.endswith("enable") and fail_enable:
                    raise OSError("Disconnected")
                self.state = command.endswith("enable")
        log = Log()
        manifest = SimpleNamespace(meta={"runtimeLogRestoreRequired":False},save=lambda:None)
        try:
            async with quiet_log(log, manifest):
                self.assertFalse(log.state)
                if cancelled:
                    raise asyncio.CancelledError()
        except (asyncio.CancelledError, RuntimeError):
            if not cancelled and not fail_enable:
                raise
        return log, manifest

    async def test_logging_restored_on_success_and_cancellation(self):
        for cancelled in (False, True):
            log, state = await self.exercise(cancelled=cancelled)
            self.assertTrue(log.state)
            self.assertFalse(state.meta["runtimeLogRestoreRequired"])
            self.assertEqual(len(log.commands), 2)

    async def test_originally_disabled_stays_disabled(self):
        log, state = await self.exercise(enabled=False)
        self.assertFalse(log.state)
        self.assertEqual(log.commands, [])

    async def test_failed_restore_leaves_persistent_requirement(self):
        log, state = await self.exercise(fail_enable=True)
        self.assertFalse(log.state)
        self.assertTrue(state.meta["runtimeLogRestoreRequired"])


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.capture = Capture(self.root, "nor", "AA:BB:CC:DD:EE:FF", {"profile":"test"})
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.capture.close)

    def test_resume_device_and_layout_binding(self):
        self.capture.put(0, bytes(profile.PAGE))
        resumed = Capture(self.root, "nor", "aa:bb:cc:dd:ee:ff", {"profile":"test"}, True)
        self.addCleanup(resumed.close)
        self.assertEqual(resumed.verify(), {0})
        for region, address, evidence in (("nand","AA:BB:CC:DD:EE:FF",{"profile":"test"}),
                                           ("nor","AA:BB:CC:DD:EE:01",{"profile":"test"}),
                                           ("nor","AA:BB:CC:DD:EE:FF",{"profile":"other"})):
            with self.assertRaisesRegex(ValueError, "another device"):
                Capture(self.root, region, address, evidence, True)

    def test_corrupt_database_page_is_rejected(self):
        self.capture.put(0, bytes(profile.PAGE))
        self.capture.db.execute("UPDATE pages SET data=?", (bytes([1]) * profile.PAGE,))
        self.capture.db.commit()
        with self.assertRaisesRegex(ValueError, "corrupt"):
            self.capture.verify()

    def test_invalid_or_incomplete_capture_cannot_export(self):
        with self.assertRaises(ValueError):
            self.capture.put(1, bytes(profile.PAGE))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.capture.finish()

    def test_capture_lock_prevents_a_second_writer(self):
        with capture_lock(self.root):
            with self.assertRaises(ValueError):
                with capture_lock(self.root):
                    self.fail("Second writer acquired lock")

    def test_complete_export_hash_and_truncation(self):
        data = bytes(profile.PAGE)
        self.capture.db.executemany("INSERT INTO pages VALUES (?,?,?)",
            [(offset, data, profile.digest(data)) for offset in range(0, profile.NOR_BYTES, profile.PAGE)])
        self.capture.db.commit()
        result = self.capture.finish()
        self.assertEqual(result["bytes"], profile.NOR_BYTES)
        self.assertEqual(self.capture.verify_export()["status"], "verified")
        Path(result["file"]).write_bytes(b"short")
        with self.assertRaises(ValueError):
            self.capture.verify_export()


class ResumeLoopTests(unittest.IsolatedAsyncioTestCase):
    async def test_interrupted_capture_resumes_without_replacing_saved_pages(self):
        with tempfile.TemporaryDirectory() as folder:
            c = Capture(Path(folder), "nor", "test-address", {})
            try:
                c.meta["sizeBytes"] = profile.PAGE * 3
                calls = []
                async def read(offset):
                    calls.append(offset)
                    return bytes([offset // profile.PAGE]) * profile.PAGE
                first = await capture.collect_pages(c, read, max_pages=1, progress=lambda _:None)
                self.assertEqual(first["savedPages"], 1)
                second = await capture.collect_pages(c, read, progress=lambda _:None)
                self.assertEqual(second["status"], "pages-complete")
                self.assertEqual(c.verify(), {0, profile.PAGE, profile.PAGE * 2})
                self.assertEqual(c.page(0), bytes(profile.PAGE))
                with self.assertRaisesRegex(ValueError, "boundary"):
                    await capture.collect_pages(c, AsyncMock(return_value=bytes([99]) * profile.PAGE))
            finally:
                c.close()


def fat_volume():
    data = bytearray(10 * 1024 * 1024)
    data[510:512] = b"\x55\xaa"
    struct.pack_into("<H", data, 11, 512)
    data[13] = 2
    struct.pack_into("<H", data, 14, 4)
    data[16] = 2
    struct.pack_into("<H", data, 17, 512)
    struct.pack_into("<H", data, 19, 20480)
    struct.pack_into("<H", data, 22, 40)
    for base in (4 * 512, 44 * 512):
        struct.pack_into("<HH", data, base, 0xfff8, 0xffff)
    return data


class FormatTests(unittest.TestCase):
    def test_fat_free_space_and_matching_copies(self):
        data = fat_volume()
        parsed = fat16(data)
        self.assertEqual(parsed["freeBytes"], 10426368)
        data[44 * 512 + 4] = 1
        with self.assertRaisesRegex(ValueError, "copies differ"):
            fat16(data)

    def test_fat_cycle_and_cross_links_are_rejected(self):
        data = fat_volume()
        for base in (4 * 512, 44 * 512):
            struct.pack_into("<HH", data, base + 4, 3, 2)
        root = 84 * 512
        data[root:root + 11] = b"TEST    BIN"
        struct.pack_into("<H", data, root + 26, 2)
        struct.pack_into("<I", data, root + 28, 2048)
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            fat_files(data, fat16(data))

    def test_sdfs_checksums_names_and_corruption(self):
        original = sdfs.pack([("sans.font", b"abcd"), ("test.wfc", b"xyzw")])
        files, total, valid = sdfs_files(original)
        self.assertTrue(valid)
        self.assertEqual(sum(f["bytes"] for f in files), 8)
        self.assertEqual(files[0]["name"], "File 0001")
        self.assertEqual(sdfs_files(original, True)[0][0]["name"], "sans.font")
        bad = bytearray(original)
        bad[files[0]["offset"]] ^= 1
        self.assertFalse(sdfs_files(bad)[0][0]["checksumValid"])
        bad = bytearray(original)
        bad[32] ^= 1
        with self.assertRaisesRegex(ValueError, "table checksum"):
            sdfs_files(bad)

    def test_cli_disallows_unknown_profiles_and_requires_paths(self):
        with self.assertRaises(SystemExit):
            parser().parse_args(["storage","dump","--profile","wp3","--address","test",
                                 "--region","nor","--output","example"])
        args = parser().parse_args(["storage","preview","--nor","nor.bin","--nand","nand.bin",
                                    "--output","preview","--label","Separate capture"])
        self.assertEqual(args.label, "Separate capture")




def partition_table():
    table = bytearray(744)
    struct.pack_into("<4sBBHHH", table, 0, b"ACPT", 1, 1, 744, 2, 24)
    struct.pack_into("<8sBBBBIII", table, 16, b"fw0_sys", 0, 1, 0, 0, 0x24000, 0x100000, 0x24000)
    struct.pack_into("<8sBBBBIII", table, 40, b"udisk", 0, 40, 32, 0, 0, 10 * 1048576, 0)
    import zlib
    struct.pack_into("<I", table, 740, zlib.crc32(table[:740]))
    return bytes(table)


class PreflightTests(unittest.IsolatedAsyncioTestCase):
    async def check(self, changed=None):
        table = partition_table()
        code = bytes(range(16))
        mapping = struct.pack("<II", 0x1200001f, 0) + bytes(56)
        values = {0x10000200: code, 0x10000000: b"ACTHHTCA" + bytes(56),
                  0x12024000: b"ACTHHTCA" + bytes(56),
                  0x3802a1a8: struct.pack("<I", profile.NAND_BYTES // 512),
                  0x38002af8: struct.pack("<I", profile.NOR_BYTES),
                  0x3802a1a4: struct.pack("<I", 0xcd7171cd),
                  0x40010300: mapping, 0x11800000: table[:512],
                  0x11800200: table[512:], 0x12001000: table[:64]}
        values.update(changed or {})
        shell = SimpleNamespace(memory=AsyncMock(side_effect=lambda address,size: values[address][:size]),
                                request=AsyncMock())
        with patch.object(profile, "CODE", ((0x10000200,16,profile.digest(code)),)):
            result = await profile.check_firmware(shell)
        shell.request.assert_not_called()
        return result

    async def test_verified_mapping_capacity_and_chip_recorded(self):
        result = await self.check()
        self.assertEqual(result["nandChipId"], "0xcd7171cd")
        self.assertEqual(len(result["partitions"]), 2)
        self.assertIsNone(result["norChipId"])

    async def test_unknown_chip_geometry_mapping_and_table_rejected(self):
        for address, data in ((0x3802a1a4, bytes(4)), (0x3802a1a8, bytes(4)),
                              (0x38002af8, bytes(4)), (0x40010300,bytes(64)),
                              (0x11800000,b"ACPT" + bytes(508)),
                              (0x12024000, bytes(64))):
            with self.subTest(address=address), self.assertRaises(ValueError):
                await self.check({address:data})

    async def test_completed_resume_does_not_rewrite_old_session(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            manifest = SimpleNamespace(meta={"status":"complete","sessions":[{"ended":"old"}]},
                                       verify_export=lambda:{"status":"verified"},
                                       close=lambda:None,save=lambda:None)
            @asynccontextmanager
            async def connection(args):
                yield SimpleNamespace()
            args = SimpleNamespace(profile=profile.PROFILE,region="nor",allow_log_writeback=False,
                                   output=directory,resume=True,address="example")
            with patch.object(capture,"connect",connection), patch.object(capture,"check_firmware",AsyncMock(return_value={})), patch.object(capture,"Capture",return_value=manifest):
                self.assertEqual(await capture.dump(args), {"status":"verified"})
            self.assertEqual(manifest.meta["sessions"][0]["ended"], "old")


class DiscoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_waits_for_name_and_matches_explicit_identifier(self):
        device = SimpleNamespace(address="TEST-WATCH", name=None)
        advertisement = SimpleNamespace(local_name="CMF Watch Pro 2")
        async def discover(callback, timeout):
            self.assertFalse(callback(device, SimpleNamespace(local_name=None)))
            self.assertFalse(callback(SimpleNamespace(address="OTHER",name="CMF Watch Pro 2"), advertisement))
            self.assertTrue(callback(device, advertisement))
            return device
        class Client:
            def __init__(self, *args, **kwargs): pass
            async def __aenter__(self): return self
            async def __aexit__(self, *args): pass
        args = SimpleNamespace(address="test-watch", timeout=2, allow_log_writeback=False)
        with patch.object(capture.BleakScanner,"find_device_by_filter",side_effect=discover), patch.object(capture,"BleakClient",Client), patch.object(capture.Shell,"open",AsyncMock()):
            async with capture.connect(args) as shell:
                self.assertIsInstance(shell, Shell)

class MemoryDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_retry_requires_one_whole_response(self):
        shell = Shell(SimpleNamespace(), timeout=.01)
        shell.request = AsyncMock(side_effect=[ShortDebugReply("partial"), memory_text(0x12004000,bytes(512))])
        self.assertEqual(await shell.memory(0x12004000,512),bytes(512))
        self.assertEqual(shell.request.await_count,2)
        self.assertEqual(shell.memory_retries,1)
        self.assertEqual(shell.request.call_args_list[0].args[0], shell.request.call_args_list[1].args[0])

    async def test_retry_is_bounded_and_does_not_retry_broken_frame(self):
        for buffered,expected in ((b"",1),(b"partial",1)):
            shell=Shell(SimpleNamespace(),timeout=.01)
            shell.frames.buffer.extend(buffered)
            shell.request=AsyncMock(side_effect=TimeoutError("partial"))
            with self.assertRaises(TimeoutError):
                await shell.memory(0x12004000,512)
            self.assertEqual(shell.request.await_count,expected)

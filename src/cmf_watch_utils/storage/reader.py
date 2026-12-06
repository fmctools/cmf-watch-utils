from contextlib import asynccontextmanager
import re
import struct

from .profile import PAGE, WP3_PROFILE, get_profile


class LogRestoreError(RuntimeError):
    def __init__(self, capture_error, restore_error):
        self.capture_error = capture_error
        self.restore_error = restore_error
        original = f" Capture error: {capture_error}." if capture_error is not None else ""
        super().__init__("Runtime-log restoration is still required. Reconnect and resume the collection "
                         f"or run storage restore-log.{original} Restoration error: {restore_error}")


async def nor_page(shell, offset):
    selected = getattr(shell, "profile", get_profile())
    return b"".join([await shell.memory(selected.raw_nor + offset + part, 512)
                     for part in range(0, PAGE, 512)])


def cache_header(header, offset):
    flags, sector = struct.unpack("<II", header)
    return flags & 3 == 1 and sector == offset // 512


class NandReader:
    def __init__(self, shell):
        self.shell = shell
        self.profile = getattr(shell, "profile", get_profile())

    async def load(self, offset):
        def ready(text):
            match = re.search(r"fread 512b: offset=0x([0-9a-fA-F]+),", text)
            return match is not None and int(match[1], 16) == offset
        await self.shell.request(f"dbg fread spinand_flash 0x{offset:x}", ready)

    async def page(self, offset):
        if offset % PAGE:
            raise ValueError("Unaligned NAND page")
        if not 0 <= offset <= self.profile.nand_bytes - PAGE:
            raise ValueError("NAND page outside the verified logical capacity")
        batched = self.profile.name == WP3_PROFILE and hasattr(self.shell, "memories")
        if batched:
            def ready(text):
                match = re.search(r"fread 512b: offset=0x([0-9a-fA-F]+),", text)
                return match is not None and int(match[1], 16) == offset
            headers = await self.shell.memories([(address, 8) for address in self.profile.cache_items],
                                               before=f"dbg fread spinand_flash 0x{offset:x}", ready=ready)
        else:
            await self.load(offset)
            headers = [await self.shell.memory(address, 8) for address in self.profile.cache_items]
        found = [(address, header) for address, header in zip(self.profile.cache_items, headers)
                 if cache_header(header, offset)]
        if len(found) != 1:
            raise ValueError("NAND adapter did not expose one valid, clean page")
        address, before = found[0]
        step = await self.shell.nand_read_step() if batched and hasattr(self.shell, "nand_read_step") else 512
        ranges = [(address + 8 + part, min(step, PAGE - part)) for part in range(0, PAGE, step)]
        if batched:
            chunks = await self.shell.memories([*ranges, (address, 8)])
            data, after = b"".join(chunks[:-1]), chunks[-1]
        else:
            data = b"".join([await self.shell.memory(start, size) for start, size in ranges])
            after = await self.shell.memory(address, 8)
        if before != after or not cache_header(after, offset):
            raise ValueError("NAND cache changed during capture; reconnect and resume")
        return data


async def log_enabled(shell):
    selected = getattr(shell, "profile", get_profile())
    pointer = struct.unpack("<I", await shell.memory(selected.logger_pointer, 4))[0]
    if not 0x38000000 <= pointer <= 0x38800000 - selected.logger_flag_offset - 4:
        raise ValueError("Invalid runtime-log context")
    address = (pointer + selected.logger_flag_offset) & ~3
    index = (pointer + selected.logger_flag_offset) - address
    return bool((await shell.memory(address, 4))[index] & 4)


async def restore_log(shell, capture, reporter=None):
    if capture.meta["runtimeLogRestoreRequired"]:
        if reporter:
            reporter.phase("Restoring and checking runtime logging")
        if not await log_enabled(shell):
            await shell.request("actlog rt_log enable", lambda text: True)
        if not await log_enabled(shell):
            raise ValueError("Runtime logging was not restored; run storage restore-log")
        capture.meta["runtimeLogRestoreRequired"] = False
        capture.save()


@asynccontextmanager
async def quiet_log(shell, capture, reporter=None):
    await restore_log(shell, capture, reporter)
    if reporter:
        reporter.phase("Checking NAND runtime logging")
    original = await log_enabled(shell)
    if original:
        capture.meta["runtimeLogRestoreRequired"] = True
        capture.save()
    capture_error = None
    try:
        if original:
            if reporter:
                reporter.phase("Pausing runtime-log writeback during capture")
            await shell.request("actlog rt_log disable", lambda text: True)
            if await log_enabled(shell):
                raise ValueError("Runtime logging did not pause")
        yield
    except BaseException as error:
        capture_error = error
        raise
    finally:
        if original:
            try:
                await restore_log(shell, capture, reporter)
            except BaseException as error:
                raise LogRestoreError(capture_error, error) from error

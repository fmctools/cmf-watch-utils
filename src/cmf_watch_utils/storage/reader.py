from contextlib import asynccontextmanager
import re
import struct

from .profile import PAGE, get_profile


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
        await self.load(offset)
        found = []
        for address in self.profile.cache_items:
            header = await self.shell.memory(address, 8)
            if cache_header(header, offset):
                found.append((address, header))
        if len(found) != 1:
            raise ValueError("NAND adapter did not expose one valid, clean page")
        address, before = found[0]
        data = b"".join([await self.shell.memory(address + 8 + part, 512)
                         for part in range(0, PAGE, 512)])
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
        await shell.request("actlog rt_log enable", lambda text: "actlog rt_log enable" in text)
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
    try:
        if original:
            if reporter:
                reporter.phase("Pausing runtime-log writeback during capture")
            await shell.request("actlog rt_log disable", lambda text: "actlog rt_log disable" in text)
            if await log_enabled(shell):
                raise ValueError("Runtime logging did not pause")
        yield
    finally:
        if original:
            try:
                await restore_log(shell, capture, reporter)
            except BaseException as error:
                raise RuntimeError("Capture stopped; runtime-log restoration is still required. "
                                   "Reconnect and run storage restore-log with this capture directory.") from error

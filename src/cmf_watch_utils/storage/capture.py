import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import sys

from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

from .profile import PROFILE, PAGE, check_firmware
from .reader import NandReader, nor_page, quiet_log, restore_log
from .shell import Shell, SERVICE
from .store import Capture, capture_lock, now


@asynccontextmanager
async def connect(args):
    def selected(device, advertisement):
        name = advertisement.local_name or device.name or ""
        return device.address.casefold() == args.address.casefold() and name.startswith("CMF Watch Pro 2")
    device = await BleakScanner.find_device_by_filter(selected, timeout=args.timeout)
    if device is None:
        raise ValueError("The selected WP2 is not advertising. Disconnect other phone clients and retry.")
    options = {"winrt": {"use_cached_services": False}} if sys.platform == "win32" else {}
    async with BleakClient(device, timeout=args.timeout, services=[SERVICE], **options) as client:
        shell = Shell(client, args.timeout, args.allow_log_writeback)
        await shell.open()
        yield shell


async def collect_pages(capture, read_page, max_pages=None, progress=print):
    offsets = capture.verify()
    if offsets:
        boundary = max(offsets)
        for offset in sorted({min(offsets), boundary}):
            if await read_page(offset) != capture.page(offset):
                raise ValueError("Live resume boundary differs from saved data; start a new capture")
    written = 0
    for offset in range(0, capture.meta["sizeBytes"], PAGE):
        if offset in offsets:
            continue
        if max_pages is not None and written >= max_pages:
            return {"status": "incomplete", "savedPages": len(offsets) + written,
                    "totalPages": capture.meta["sizeBytes"] // PAGE}
        capture.put(offset, await read_page(offset))
        written += 1
        if written % 32 == 0:
            progress(f"Captured {len(offsets) + written}/{capture.meta['sizeBytes'] // PAGE} pages")
    for offset in sorted({0, capture.meta["sizeBytes"] - PAGE}):
        if await read_page(offset) != capture.page(offset):
            raise ValueError("Capture boundary changed; the live capture is inconsistent")
    return {"status": "pages-complete"}


async def dump(args):
    if args.profile != PROFILE:
        raise ValueError("Unsupported storage profile")
    if args.region == "nand" and not args.allow_log_writeback:
        raise ValueError("NAND reads can flush existing dirty log pages; add --allow-log-writeback to consent")
    directory = Path(args.output)
    if not args.resume and directory.exists() and any(p.name != "capture.lock" for p in directory.iterdir()):
        raise ValueError("Output must be empty for a new capture; use --resume for an existing capture")
    with capture_lock(directory):
        async with connect(args) as shell:
            evidence = await check_firmware(shell)
            capture = Capture(directory, args.region, args.address, evidence, args.resume)
            session = None
            try:
                if args.resume and capture.meta["status"] == "complete":
                    if args.region == "nand":
                        await restore_log(shell, capture)
                    return capture.verify_export()
                session = {"started": now(), "ended": None}
                capture.meta["sessions"].append(session)
                capture.save()
                async def acquire():
                    read_page = NandReader(shell).page if args.region == "nand" else lambda offset: nor_page(shell, offset)
                    result = await collect_pages(capture, read_page, args.max_pages)
                    if await check_firmware(shell) != evidence:
                        raise ValueError("Firmware, NOR mapping or partition table changed during capture")
                    return capture.finish() if result["status"] == "pages-complete" else result
                if args.region == "nand":
                    async with quiet_log(shell, capture):
                        return await acquire()
                return await acquire()
            finally:
                if session is not None:
                    session["ended"] = now()
                    session["memoryReadRetries"] = getattr(shell, "memory_retries", 0)
                    capture.save()
                capture.close()


async def restore(args):
    with capture_lock(args.capture):
        async with connect(args) as shell:
            evidence = await check_firmware(shell)
            capture = Capture(args.capture, "nand", args.address, evidence, resume=True)
            try:
                await restore_log(shell, capture)
                return {"runtimeLogRestoreRequired": capture.meta["runtimeLogRestoreRequired"]}
            finally:
                capture.close()


def verify(directory):
    with capture_lock(directory):
        capture = Capture(directory)
        try:
            return capture.verify_export()
        finally:
            capture.close()


def run(args):
    try:
        return asyncio.run(restore(args) if args.storage_command == "restore-log" else dump(args))
    except BleakError as error:
        raise RuntimeError("Bluetooth capture failed; reconnect and resume the same capture directory") from error

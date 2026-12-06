import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
import sys

from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

from .profile import PROFILE, PAGE, check_firmware, get_profile
from .reader import NandReader, nor_page, quiet_log, restore_log
from .shell import Shell, SERVICE, DebugStreamError
from .store import Capture, capture_lock, now
from .progress import Progress


@asynccontextmanager
async def connect(args, reporter=None):
    if reporter:
        reporter.phase("Scanning for the selected watch")
    profile = get_profile(getattr(args, "profile", PROFILE))
    def selected(device, advertisement):
        name = advertisement.local_name or device.name or ""
        return device.address.casefold() == args.address.casefold() and name.casefold().startswith(profile.advertisement.casefold())
    device = await BleakScanner.find_device_by_filter(selected, timeout=args.timeout)
    if device is None:
        raise ValueError("The selected watch is not advertising. Disconnect other phone clients and retry.")
    options = {"winrt": {"use_cached_services": False}} if sys.platform == "win32" else {}
    if reporter:
        reporter.phase("Connecting to the watch")
    async with BleakClient(device, timeout=args.timeout, services=[SERVICE], **options) as client:
        shell = Shell(client, args.timeout, args.allow_log_writeback, profile.name)
        shell.progress = reporter
        if reporter:
            reporter.phase("Opening the debug service")
        await shell.open()
        yield shell


@asynccontextmanager
async def connection(args, existing=None, reporter=None):
    if existing is not None:
        if existing.profile.name != args.profile:
            raise ValueError("Connection profile does not match the requested capture")
        existing.progress = reporter
        existing.allow_log_control = args.allow_log_writeback
        yield existing
    else:
        manager = connect(args, reporter=reporter) if reporter else connect(args)
        async with manager as shell:
            yield shell


async def collect_pages(capture, read_page, max_pages=None, progress=print, reporter=None):
    if reporter:
        reporter.phase("Checking saved page hashes")
    offsets = capture.verify()
    if offsets:
        if reporter:
            reporter.phase("Checking live resume boundaries")
        boundary = max(offsets)
        for offset in sorted({min(offsets), boundary}):
            if await read_page(offset) != capture.page(offset):
                raise ValueError("Live resume boundary differs from saved data; start a new capture")
    written = 0
    if reporter:
        reporter.begin(capture.meta.get("region", "storage"), capture.meta["sizeBytes"] // PAGE, len(offsets), max_pages)
    for offset in range(0, capture.meta["sizeBytes"], PAGE):
        if offset in offsets:
            continue
        if max_pages is not None and written >= max_pages:
            return {"status": "incomplete", "savedPages": len(offsets) + written,
                    "totalPages": capture.meta["sizeBytes"] // PAGE}
        capture.put(offset, await read_page(offset))
        written += 1
        if reporter:
            reporter.advance(len(offsets) + written)
        elif written % 32 == 0:
            progress(f"Captured {len(offsets) + written}/{capture.meta['sizeBytes'] // PAGE} pages")
    if reporter:
        reporter.phase("Checking first and last captured pages")
    for offset in sorted({0, capture.meta["sizeBytes"] - PAGE}):
        if await read_page(offset) != capture.page(offset):
            raise ValueError("Capture boundary changed; the live capture is inconsistent")
    return {"status": "pages-complete"}


async def dump(args, reporter=None, existing=None):
    get_profile(args.profile)
    if args.region == "nand" and not args.allow_log_writeback:
        raise ValueError("NAND reads can flush existing dirty log pages; add --allow-log-writeback to consent")
    directory = Path(args.output)
    if not args.resume and directory.exists() and any(p.name != "capture.lock" for p in directory.iterdir()):
        raise ValueError("Output must be empty for a new capture; use --resume for an existing capture")
    with capture_lock(directory):
        async with connection(args, existing, reporter) as shell:
            if reporter:
                reporter.phase("Checking firmware, chip and storage layout")
            evidence = await check_firmware(shell, args.profile)
            capture = Capture(directory, args.region, args.address, evidence, args.resume, profile=args.profile)
            session = None
            try:
                if args.resume and capture.meta["status"] == "complete":
                    if args.region == "nand":
                        await restore_log(shell, capture, reporter)
                    if reporter:
                        reporter.phase("Verifying the completed dump")
                    return capture.verify_export()
                session = {"started": now(), "ended": None}
                capture.meta["sessions"].append(session)
                capture.save()
                async def acquire():
                    read_page = NandReader(shell).page if args.region == "nand" else lambda offset: nor_page(shell, offset)
                    result = await collect_pages(capture, read_page, args.max_pages, reporter=reporter)
                    if reporter:
                        reporter.phase("Rechecking firmware and storage mapping")
                    if await check_firmware(shell, args.profile) != evidence:
                        raise ValueError("Firmware, NOR mapping or partition table changed during capture")
                    if result["status"] == "pages-complete":
                        if reporter:
                            reporter.phase("Verifying pages and exporting the dump")
                        return capture.finish()
                    return result
                if args.region == "nand":
                    async with quiet_log(shell, capture, reporter):
                        return await acquire()
                return await acquire()
            finally:
                if session is not None:
                    session["ended"] = now()
                    session["memoryReadRetries"] = getattr(shell, "memory_retries", 0)
                    capture.save()
                capture.close()


async def recover_dump(args, reporter, expected_evidence):
    options = SimpleNamespace(**vars(args))
    for attempt in range(4):
        try:
            async with connect(options, reporter=reporter) as shell:
                current = await check_firmware(shell, options.profile, require_supported_chip=False)
                if current != expected_evidence:
                    raise ValueError("Device identity or storage layout changed after confirmation; reconnect and retry")
                return await dump(options, reporter=reporter, existing=shell)
        except (ValueError, RuntimeError) as error:
            cause = error
            while cause.__cause__ is not None:
                cause = cause.__cause__
            if not isinstance(cause, DebugStreamError) or attempt == 3 or options.max_pages is not None:
                raise
            options.resume = (Path(options.output) / "capture.json").is_file()
            reporter.warning(f"Debug stream interrupted. Reconnecting and rechecking saved pages ({attempt + 1}/3). {cause}")
            await asyncio.sleep(2)


async def restore(args, reporter=None, existing=None):
    with capture_lock(args.capture):
        async with connection(args, existing, reporter) as shell:
            if reporter:
                reporter.phase("Checking firmware, chip and storage layout")
            evidence = await check_firmware(shell, args.profile)
            capture = Capture(args.capture, "nand", args.address, evidence, resume=True, profile=args.profile)
            try:
                await restore_log(shell, capture, reporter)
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
        with Progress(getattr(args, "progress", "auto")) as reporter:
            result = asyncio.run(restore(args, reporter) if args.storage_command == "restore-log" else dump(args, reporter))
            if args.storage_command == "restore-log":
                reporter.finish("Runtime-log recovery check complete.")
            elif result.get("status") == "incomplete":
                reporter.finish(f"Paused with {result['savedPages']}/{result['totalPages']} pages saved. Use --resume to continue.")
            else:
                reporter.finish("Capture verified and exported.")
            return result
    except BleakError as error:
        raise RuntimeError("Bluetooth capture failed; reconnect and resume the same capture directory") from error

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
import sys

from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

from .profile import PROFILE, PAGE, check_firmware, get_profile
from .reader import LogRestoreError, NandReader, nor_page, quiet_log, restore_log
from .shell import Shell, SERVICE, is_transport_error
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
    active_shell = None
    def disconnected(client):
        if active_shell is not None:
            active_shell.connection_lost()
    async with BleakClient(device, timeout=args.timeout, services=[SERVICE], disconnected_callback=disconnected, **options) as client:
        shell = Shell(client, args.timeout, args.allow_log_writeback, profile.name)
        active_shell = shell
        shell.progress = reporter
        if reporter:
            reporter.phase("Opening the debug service")
        try:
            await shell.open()
            yield shell
        finally:
            active_shell = None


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


def capture_failure(error):
    if isinstance(error, LogRestoreError):
        return error.capture_error if error.capture_error is not None else error.restore_error
    return error


def log_recovery_pending(args):
    if args.region != "nand":
        return False
    path = Path(args.output) / "capture.json"
    return path.is_file() and json.loads(path.read_text(encoding="utf-8")).get("runtimeLogRestoreRequired", False)


async def recover_restore(args, reporter=None, expected_evidence=None):
    if not args.allow_log_writeback:
        raise ValueError("Runtime-log recovery requires the original log-writeback consent")
    for attempt in range(3):
        try:
            async with connect(args, reporter=reporter) as shell:
                if expected_evidence is not None:
                    current = await check_firmware(shell, args.profile)
                    if current != expected_evidence:
                        raise ValueError("Device identity or storage layout changed before runtime-log recovery")
                return await restore(args, reporter=reporter, existing=shell)
        except Exception as error:
            if not is_transport_error(error) or attempt == 2:
                raise
            if reporter:
                reporter.warning(f"Runtime-log recovery connection failed; reconnecting ({attempt + 1}/2). {error}")
            await asyncio.sleep(2)


async def finish_failure(error, args, reporter=None, expected_evidence=None):
    original = capture_failure(error)
    if log_recovery_pending(args):
        recovery = SimpleNamespace(**vars(args), capture=Path(args.output))
        try:
            await recover_restore(recovery, reporter, expected_evidence)
        except BaseException as cleanup_error:
            raise LogRestoreError(original, cleanup_error) from cleanup_error
        if reporter:
            reporter.message("Runtime logging restored and verified on a fresh connection.")
    raise original


async def recover_dump(args, reporter, expected_evidence):
    options = SimpleNamespace(**vars(args))
    for attempt in range(4):
        try:
            async with connect(options, reporter=reporter) as shell:
                current = await check_firmware(shell, options.profile, require_supported_chip=False)
                if current != expected_evidence:
                    raise ValueError("Device identity or storage layout changed after confirmation; reconnect and retry")
                return await dump(options, reporter=reporter, existing=shell)
        except BaseException as error:
            original = capture_failure(error)
            if not is_transport_error(original) or attempt == 3 or options.max_pages is not None:
                await finish_failure(error, options, reporter, expected_evidence)
            options.resume = (Path(options.output) / "capture.json").is_file()
            reporter.warning(f"Debug connection interrupted. Reconnecting, recovering runtime logging and rechecking saved pages "
                             f"({attempt + 1}/3). {original}")
            await asyncio.sleep(2)


async def managed_dump(args, reporter=None):
    try:
        return await dump(args, reporter)
    except BaseException as error:
        await finish_failure(error, args, reporter)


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
            result = asyncio.run(recover_restore(args, reporter) if args.storage_command == "restore-log" else managed_dump(args, reporter))
            if args.storage_command == "restore-log":
                reporter.finish("Runtime-log recovery check complete.")
            elif result.get("status") == "incomplete":
                reporter.finish(f"Paused with {result['savedPages']}/{result['totalPages']} pages saved. Use --resume to continue.")
            else:
                reporter.finish("Capture verified and exported.")
            return result
    except BleakError as error:
        raise RuntimeError("Bluetooth capture failed; reconnect and resume the same capture directory") from error

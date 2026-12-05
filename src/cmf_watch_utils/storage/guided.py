from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import secrets
import shutil
from types import SimpleNamespace

from bleak import BleakScanner

from . import capture
from .analyze import analyze
from .explorer import render
from .profile import PROFILES, check_firmware, get_profile
from .store import Capture, atomic_json, capture_lock, now

SAMPLE_PAGES = 8
FORMAT = "cmf-storage-collection"


@dataclass(frozen=True)
class Watch:
    address: str
    name: str
    profile: str


def default_root():
    return Path.home() / "cmf-watch-captures"


async def discover(timeout):
    found = await BleakScanner.discover(timeout=timeout, return_adv=True)
    watches = {}
    for device, advertisement in found.values():
        name = advertisement.local_name or device.name or ""
        for selected in PROFILES.values():
            if name.casefold().startswith(selected.advertisement.casefold()):
                watches[device.address.casefold()] = Watch(device.address, name, selected.name)
    return sorted(watches.values(), key=lambda watch: (watch.name, watch.address))


def read_plan(root):
    plan = json.loads((root / "collection.json").read_text(encoding="utf-8"))
    if (plan.get("format") != FORMAT or plan.get("schemaVersion") != 1 or
            not isinstance(plan.get("salt"), str) or len(plan["salt"]) != 32 or
            not isinstance(plan.get("deviceBinding"), str) or
            not isinstance(plan.get("allowLogWriteback"), bool)):
        raise ValueError("Unsupported collection folder; choose a new output folder")
    get_profile(plan.get("profile"))
    return plan


def belongs(plan, watch):
    return (plan["profile"] == watch.profile and
            plan["deviceBinding"] == Capture.binding(watch.address, plan["salt"]))


def finished(root):
    for region in ("nor", "nand"):
        path = root / region / "capture.json"
        if not path.is_file():
            return False
        meta = json.loads(path.read_text(encoding="utf-8"))
        if meta.get("status") != "complete" or meta.get("runtimeLogRestoreRequired"):
            return False
    return any(root.glob("explorer*/index.html"))


def candidates(base, watch):
    result = []
    if base.is_dir():
        for path in base.glob("*/collection.json"):
            try:
                plan = read_plan(path.parent)
                if belongs(plan, watch) and not finished(path.parent):
                    result.append(path.parent)
            except (OSError, ValueError, KeyError):
                continue
    return sorted(result, reverse=True)


def unused(base, name):
    path = base / name
    index = 2
    while path.exists():
        path = base / f"{Path(name).stem}-{index}{Path(name).suffix}"
        index += 1
    return path


def new_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def yes(reporter, question, default=False):
    while True:
        reply = reporter.prompt(question + (" [Y/n]" if default else " [y/N]")).lower()
        if not reply:
            return default
        if reply in ("y", "yes"):
            return True
        if reply in ("n", "no"):
            return False
        reporter.message("Enter y or n.")


async def select_watch(args, reporter, interactive):
    while True:
        reporter.phase("Scanning for nearby CMF watches")
        watches = await discover(args.timeout)
        if args.address:
            matches = [watch for watch in watches if watch.address.casefold() == args.address.casefold()]
            if not matches:
                raise ValueError("Selected watch not found. Keep it nearby and disconnect another Bluetooth client.")
            watch = matches[0]
        elif len(watches) == 1:
            watch = watches[0]
        elif watches:
            reporter.message("Select your watch:")
            for index, item in enumerate(watches, 1):
                reporter.message(f"  {index}. {item.name} (identifier ending {item.address[-5:]})")
            while True:
                answer = reporter.prompt("Watch number, or q to cancel:")
                if answer.lower() == "q":
                    return None
                if answer.isdecimal() and 1 <= int(answer) <= len(watches):
                    watch = watches[int(answer) - 1]
                    break
                reporter.message(f"Enter a number from 1 to {len(watches)}.")
        else:
            reporter.message("No supported watch found. Keep it nearby; disconnect Nothing X if it holds the connection.")
            if not interactive or not yes(reporter, "Scan again?", default=True):
                return None
            continue
        if args.profile and args.profile != watch.profile:
            raise ValueError("Selected profile does not match the advertised watch model")
        reporter.message(f"Selected: {watch.name}")
        return watch


def choose_folder(args, watch, reporter, interactive):
    if args.output:
        root = args.output
        if (root / "collection.json").is_file():
            plan = read_plan(root)
            if not belongs(plan, watch):
                raise ValueError("That collection belongs to another watch or profile. Choose a new output folder.")
            if not interactive and not args.resume:
                raise ValueError("Use --resume to continue an existing collection without prompting.")
            if not args.resume and interactive and not yes(reporter, f"Resume the collection in {root}?", default=True):
                return None, None
            return root, plan
        if args.resume:
            raise ValueError("No guided collection exists in that folder")
        if root.exists() and any(root.iterdir()):
            raise ValueError("Output folder is not empty. Choose a new folder; existing files will not be replaced.")
        return root, None
    base = default_root()
    previous = candidates(base, watch)
    if previous:
        latest = previous[0]
        reporter.message("If the watch was updated or reset, start a new collection instead of resuming.")
        if args.resume or (interactive and yes(reporter, f"Resume the unfinished collection in {latest}?", default=True)):
            return latest, read_plan(latest)
    if args.resume:
        raise ValueError("No unfinished collection found for this watch")
    name = get_profile(watch.profile).model + "-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    return unused(base, name), None


def choose_mode(args, reporter):
    if args.sample:
        return "sample"
    if args.full:
        return "full"
    reporter.message("What would you like to do?\n  1. Quick test: identify the watch and check a few pages (recommended first)\n  2. Full collection: read both regions and build Storage Explorer; this can take hours")
    while True:
        answer = reporter.prompt("Choose 1 or 2 [1]:")
        if answer in ("", "1"):
            return "sample"
        if answer == "2":
            return "full"
        reporter.message("Enter 1 or 2.")


def check_space(root, selected, mode, resuming):
    parent = root
    while not parent.exists():
        parent = parent.parent
    minimum = 4 * 1048576
    if mode == "full":
        minimum = 3 * (selected.nor_bytes + selected.nand_bytes) + 16 * 1048576
        if resuming:
            saved_bytes = sum(path.stat().st_size for region in ("nor", "nand")
                              for path in (root / region / "pages.sqlite3", root / region / f"{region}.bin")
                              if path.is_file())
            minimum = max(16 * 1048576, minimum - saved_bytes)
    if shutil.disk_usage(parent).free < minimum:
        raise ValueError("Not enough free space in the output location. Choose another folder with --output.")


def inspect_capture(directory, reporter):
    with capture_lock(directory):
        item = Capture(directory)
        try:
            reporter.phase("Verifying saved data")
            if item.meta["status"] == "complete":
                result = item.verify_export()
                result["complete"] = True
            else:
                result = {"complete": False, "savedPages": len(item.verify()),
                          "totalPages": item.meta["sizeBytes"] // item.meta["pageBytes"]}
            return result
        finally:
            item.close()


async def collect(args, reporter, interactive):
    if not interactive:
        if not args.address or not (args.sample or args.full):
            raise ValueError("Non-interactive collection needs --address and either --sample or --full.")
        existing_permission = False
        if args.output and (args.output / "collection.json").is_file():
            existing_permission = read_plan(args.output)["allowLogWriteback"]
        if not args.allow_log_writeback and not existing_permission:
            raise ValueError("NAND collection requires --allow-log-writeback. Run without --no-input in a terminal for the guided consent prompt.")
    reporter.message("CMF Storage Collector\nReads storage without flashing firmware or resetting the watch.")
    watch = await select_watch(args, reporter, interactive)
    if watch is None:
        reporter.finish("No collection started.")
        return {"status": "cancelled"}
    root, plan = choose_folder(args, watch, reporter, interactive)
    if root is None:
        reporter.finish("No collection started.")
        return {"status": "cancelled"}
    try:
        return await collect_job(args, reporter, watch, root, plan)
    except BaseException:
        if (root / "collection.json").is_file():
            reporter.finish(f"Collection stopped. Saved pages remain in: {root}")
            reporter.message("Run cmf-watch-utils storage collect again to resume. Use --output with this folder if it is outside the default location.")
            if recovery_hint(root):
                reporter.message("Runtime-log recovery is pending; guided resume retries it before collecting more pages.")
        raise


async def collect_job(args, reporter, watch, root, plan):
    selected = get_profile(watch.profile)
    resuming = plan is not None
    connection_args = SimpleNamespace(address=watch.address, profile=watch.profile, timeout=args.timeout,
                                      allow_log_writeback=bool(plan and plan["allowLogWriteback"]))
    reporter.message(f"Files: {root}")
    with capture_lock(root):
        if plan is None:
            salt = secrets.token_hex(16)
            plan = {"format": FORMAT, "schemaVersion": 1, "profile": watch.profile,
                    "salt": salt, "deviceBinding": Capture.binding(watch.address, salt),
                    "allowLogWriteback": False, "started": now()}
            atomic_json(root / "collection.json", plan)
        async with capture.connect(connection_args, reporter=reporter) as shell:
            reporter.phase("Identifying the chip and checking compatibility")
            evidence = await check_firmware(shell, watch.profile, require_supported_chip=False)
            report_path = unused(root, "identification.json")
            new_json(report_path, evidence)
            identity = evidence.get("nandIdentity", {})
            reporter.message(f"NAND: {identity.get('manufacturer') or 'Unknown manufacturer'}; ID {evidence.get('nandChipId', 'unknown')}")
            if not evidence.get("captureSupported", False):
                reporter.finish(f"Identification saved to {report_path}. This hardware is not supported for collection.")
                return {"status": "unsupported", "identification": str(report_path), "directory": str(root)}
            selected = get_profile(watch.profile, evidence)
            reporter.message(f"Logical NAND: {selected.nand_bytes / 1048576:g} MiB")
            if selected.experimental:
                reporter.message("WP3 collection is experimental: verified with stock firmware in QEMU, not on physical WP3 hardware.")
            pending = root / "nand" / "capture.json"
            if plan and pending.is_file() and json.loads(pending.read_text(encoding="utf-8")).get("runtimeLogRestoreRequired"):
                if not plan["allowLogWriteback"]:
                    raise ValueError("Pending runtime-log recovery needs the original writeback consent.")
                recovery = SimpleNamespace(**vars(connection_args), capture=root / "nand")
                recovery.allow_log_writeback = True
                await capture.restore(recovery, reporter=reporter, existing=shell)
                reporter.message("Recovered runtime logging from the interrupted collection.")
        mode = choose_mode(args, reporter)
        check_space(root, selected, mode, resuming)
        permission = args.allow_log_writeback or bool(plan and plan["allowLogWriteback"])
        if not permission:
            reporter.message("NAND reads can flush existing dirty log pages. Logging is paused temporarily and restored afterward.")
            permission = yes(reporter, "Allow this log writeback and start collection?")
        if not permission:
            reporter.finish(f"No storage read started. Identification report: {report_path}")
            return {"status": "cancelled", "identification": str(report_path)}
        plan["allowLogWriteback"] = True
        atomic_json(root / "collection.json", plan)
        connection_args.allow_log_writeback = True
        reporter.phase("Reconnecting for collection")
        async with capture.connect(connection_args, reporter=reporter) as shell:
            current = await check_firmware(shell, watch.profile, require_supported_chip=False)
            if current != evidence:
                raise ValueError("Device identity or storage layout changed after confirmation; reconnect and retry")
            captures = {}
            for index, region in enumerate(("nor", "nand"), 1):
                reporter.context = f"{index}/3"
                region_args = SimpleNamespace(**vars(connection_args), region=region, output=root / region,
                                             resume=(root / region / "capture.json").exists(),
                                             max_pages=SAMPLE_PAGES if mode == "sample" else None)
                region_args.allow_log_writeback = region == "nand"
                result = await capture.dump(region_args, reporter=reporter, existing=shell)
                if result.get("status") == "verified":
                    captures[region] = {**result, "complete": True}
                else:
                    captures[region] = inspect_capture(root / region, reporter)
                reporter.finish(f"{region.upper()}: " + ("complete and verified." if captures[region]["complete"] else
                                                         f"{captures[region]['savedPages']} pages saved and checked; capture is partial."))
        reporter.context = "3/3"
        if all(item["complete"] for item in captures.values()):
            reporter.phase("Building the offline Storage Explorer")
            preview = render(analyze(root / "nor", root / "nand", profile=watch.profile), unused(root, "explorer"))
            reporter.finish(f"Collection complete. Open: {preview['index']}")
            status = "complete"
        else:
            preview = None
            reporter.finish("Quick test complete. Full storage has not been collected; Explorer is generated after a full collection.")
            reporter.message("Run cmf-watch-utils storage collect again and choose Full collection to continue from these pages.")
            status = "sample-complete"
        return {"status": status, "profile": watch.profile, "directory": str(root),
                "identification": str(report_path), "captures": captures,
                "explorer": preview["index"] if preview else None}


def recovery_hint(root):
    path = root / "nand" / "capture.json"
    try:
        return path.is_file() and json.loads(path.read_text(encoding="utf-8")).get("runtimeLogRestoreRequired", False)
    except (OSError, ValueError):
        return False

import asyncio
import json
import sys
from pathlib import Path

from . import capture, guided
from .progress import Progress
from .analyze import analyze
from .explorer import render
from .profile import PROFILE, PROFILES, check_firmware


def path(value):
    return Path(value).expanduser().resolve()


def positive(value):
    result = int(value)
    if result <= 0:
        import argparse
        raise argparse.ArgumentTypeError("expected a positive integer")
    return result


def output(data):
    print(json.dumps(data, indent=2))


def command_dump(args):
    output(capture.run(args))


def command_verify(args):
    output(capture.verify(args.capture))


def command_analyze(args):
    payload = analyze(args.nor, args.nand, args.label, args.file_names, args.profile)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    output({"file": str(args.output), "nodes": payload["nodes"], "mode": "captured_contents"})


def command_preview(args):
    output(render(analyze(args.nor, args.nand, args.label, args.file_names, args.profile), args.output))


async def probe(args, reporter=None):
    async with capture.connect(args, reporter=reporter) as shell:
        return await check_firmware(shell, args.profile, require_supported_chip=False)


def command_probe(args):
    with Progress(getattr(args, 'progress', 'auto')) as reporter:
        result = asyncio.run(probe(args, reporter))
        reporter.finish('Compatibility check complete.')
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2)
            handle.write("\n")
    output(result)


def command_collect(args):
    from bleak.exc import BleakError
    try:
        with Progress(args.progress) as reporter:
            result = asyncio.run(guided.collect(args, reporter, sys.stdin.isatty() and not args.no_input))
    except BleakError as error:
        raise RuntimeError(f"Bluetooth connection failed: {error}. Disconnect other Bluetooth clients and retry.") from error
    if args.json:
        output(result)


def progress_option(parser):
    parser.add_argument("--progress", choices=["auto", "plain", "off"], default="auto",
                        help="Live terminal progress, periodic text, or no progress; messages use stderr")


def bluetooth(parser):
    parser.add_argument("--address", required=True, help="Explicit watch Bluetooth address or OS device identifier")
    parser.add_argument("--timeout", type=positive, default=12)
    progress_option(parser)
    parser.add_argument("--profile", choices=list(PROFILES), default=PROFILE, help="WP3 is experimental; full XTX logical-NAND/NOR capture and QEMU recovery tested")


def inputs(parser):
    parser.add_argument("--nor", type=path, required=True, help="4 MiB NOR dump or completed NOR capture directory")
    parser.add_argument("--nand", type=path, required=True, help="123 or 246 MiB logical NAND dump or completed NAND capture directory")
    parser.add_argument("--output", type=path, required=True)
    parser.add_argument("--profile", choices=list(PROFILES), help="Storage profile; auto-detected from verified NOR code when omitted")
    parser.add_argument("--label", default=None, help="Label this capture without changing the stock research")
    parser.add_argument("--file-names", action="store_true", help="Include captured file names; preview metadata may then contain personal information")


def register(commands):
    storage = commands.add_parser("storage", help="Capture supported watch storage and inspect local dumps")
    subs = storage.add_subparsers(dest="storage_command", required=True)
    item = subs.add_parser("collect", help="Guided watch selection, capture, verification and offline Explorer",
                           description="Find your watch, check compatibility, then choose a quick test or full collection. "
                                       "The guided flow verifies saved pages and generates Storage Explorer after a full collection.",
                           epilog="Start: cmf-watch-utils storage collect | Resume a custom folder: "
                                  "cmf-watch-utils storage collect --output PATH")
    item.add_argument("--address", help="Select a particular Bluetooth identifier instead of choosing from a list")
    item.add_argument("--profile", choices=list(PROFILES), help="Normally selected automatically from the watch model")
    item.add_argument("--output", type=path, help="New collection folder, or an existing guided collection to resume")
    item.add_argument("--resume", action="store_true", help="Resume the selected watch's unfinished collection")
    mode = item.add_mutually_exclusive_group()
    mode.add_argument("--sample", action="store_true", help="Quick test: up to eight new pages per region")
    mode.add_argument("--full", action="store_true", help="Collect both complete regions and generate Storage Explorer")
    item.add_argument("--allow-log-writeback", action="store_true",
                      help="Permit existing dirty-log writeback and temporary log pause/restore without asking")
    item.add_argument("--no-input", action="store_true", help="Require explicit address, mode and writeback consent")
    item.add_argument("--json", action="store_true", help="Also write the final result as JSON to stdout")
    item.add_argument("--timeout", type=positive, default=12)
    progress_option(item)
    item.set_defaults(handler=command_collect)
    item = subs.add_parser("probe", help="Verify the supported firmware code and storage mappings")
    bluetooth(item)
    item.add_argument("--output", type=path, help="Save identification as a new JSON file")
    item.set_defaults(handler=command_probe, allow_log_writeback=False)
    item = subs.add_parser("dump", help="Read NOR or logical NAND over the existing debug shell")
    bluetooth(item)
    item.add_argument("--region", choices=["nor", "nand"], required=True)
    item.add_argument("--output", type=path, required=True)
    item.add_argument("--resume", action="store_true")
    item.add_argument("--allow-log-writeback", action="store_true",
                      help="Consent to NAND adapter writeback of already-dirty log pages and temporary runtime-log pause/restore")
    item.add_argument("--max-pages", type=positive, help="Stop after this many new pages; resume later")
    item.set_defaults(handler=command_dump)
    item = subs.add_parser("verify", help="Check a completed capture and exported dump offline")
    item.add_argument("--capture", type=path, required=True)
    item.set_defaults(handler=command_verify)
    item = subs.add_parser("restore-log", help="Restore runtime logging after an interrupted NAND capture")
    bluetooth(item)
    item.add_argument("--capture", type=path, required=True)
    item.set_defaults(handler=command_dump, allow_log_writeback=True)
    item = subs.add_parser("analyze", help="Create separate Explorer metadata from local watch dumps")
    inputs(item)
    item.set_defaults(handler=command_analyze)
    item = subs.add_parser("preview", help="Generate a separate offline Storage Explorer from dumps")
    inputs(item)
    item.set_defaults(handler=command_preview)

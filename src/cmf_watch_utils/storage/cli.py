import asyncio
import json
from pathlib import Path

from . import capture
from .analyze import analyze
from .explorer import render
from .profile import PROFILE, check_firmware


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
    payload = analyze(args.nor, args.nand, args.label, args.file_names)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    output({"file": str(args.output), "nodes": payload["nodes"], "mode": "captured_contents"})


def command_preview(args):
    output(render(analyze(args.nor, args.nand, args.label, args.file_names), args.output))


async def probe(args):
    async with capture.connect(args) as shell:
        return await check_firmware(shell)


def command_probe(args):
    output(asyncio.run(probe(args)))


def bluetooth(parser):
    parser.add_argument("--address", required=True, help="Explicit WP2 Bluetooth address or OS device identifier")
    parser.add_argument("--timeout", type=positive, default=12)
    parser.add_argument("--profile", choices=[PROFILE], default=PROFILE)


def inputs(parser):
    parser.add_argument("--nor", type=path, required=True, help="4 MiB NOR dump or completed NOR capture directory")
    parser.add_argument("--nand", type=path, required=True, help="123 MiB logical NAND dump or completed NAND capture directory")
    parser.add_argument("--output", type=path, required=True)
    parser.add_argument("--label", default="WP2 capture", help="Label this capture without changing the stock research")
    parser.add_argument("--file-names", action="store_true", help="Include captured file names; preview metadata may then contain personal information")


def register(commands):
    storage = commands.add_parser("storage", help="Capture WP2 storage and inspect local dumps")
    subs = storage.add_subparsers(dest="storage_command", required=True)
    item = subs.add_parser("probe", help="Verify the supported firmware code and storage mappings")
    bluetooth(item)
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
    item = subs.add_parser("analyze", help="Create separate Explorer metadata from local WP2 dumps")
    inputs(item)
    item.set_defaults(handler=command_analyze)
    item = subs.add_parser("preview", help="Generate a separate offline Storage Explorer from dumps")
    inputs(item)
    item.set_defaults(handler=command_preview)

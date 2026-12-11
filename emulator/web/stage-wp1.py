import argparse
import hashlib
import json
from pathlib import Path
import shutil

parser = argparse.ArgumentParser(description="Stage a local experimental WP1 browser session")
parser.add_argument("--nor", type=Path, required=True)
parser.add_argument("--app", type=Path, required=True)
parser.add_argument("--rom", type=Path, required=True)
parser.add_argument("--runtime", type=Path, help="Fresh WP1-enabled Wasm build output")
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
files = {"nor.bin": args.nor, "app.bin": args.app, "probe-rom.bin": args.rom}
if args.nor.stat().st_size != 32 * 1024**2 or args.rom.stat().st_size != 65536:
    parser.error("Expected synthetic 32 MiB NOR and 64 KiB WP1 compatibility ROM")
if not 8 <= args.app.stat().st_size <= 0x1a0000:
    parser.error("Invalid WP1 application size")
profile = None
if args.runtime:
    profile = json.loads((args.runtime / "build-profile.json").read_text())
    if profile.get("machine") != "wp1-startup-probe":
        parser.error("--runtime must be a fresh --experimental-wp1 Wasm build")
    for name in ("qemu-system-arm", "qemu-system-arm.wasm", "qemu-system-arm.worker.js"):
        if not (args.runtime / name).is_file():
            parser.error(f"Missing runtime file: {name}")
web = Path(__file__).resolve().parent
args.output.mkdir(parents=True, exist_ok=False)
page = args.output / "emulator/watch-pro"
page.mkdir(parents=True)
for name in ("wp1.html", "wp1.mjs", "wp1.css", "style.css", "favicon.svg"):
    shutil.copyfile(web / name, page / ("index.html" if name == "wp1.html" else name))
fixtures = page / "fixtures"
fixtures.mkdir()
manifest = {"profile": "wp1-experimental-onboarding", "machine": "wp1-startup-probe", "files": {}}
for name, source in files.items():
    shutil.copyfile(source, fixtures / name)
    manifest["files"][name] = {"bytes": source.stat().st_size, "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
(fixtures / "manifest.json").write_text(json.dumps(manifest, indent=2))
if args.runtime:
    runtime = page / "runtime"
    runtime.mkdir()
    shutil.copyfile(args.runtime / "build-profile.json", runtime / "build-profile.json")
    for source, target in (("qemu-system-arm", "qemu-system-arm.js"), ("qemu-system-arm.wasm", "qemu-system-arm.wasm"), ("qemu-system-arm.worker.js", "qemu-system-arm.worker.js")):
        shutil.copyfile(args.runtime / source, runtime / target)
print(args.output.resolve())
print("Open /emulator/watch-pro/ using emulator/web/serve.py; WP1 runtime must be built with --experimental-wp1")

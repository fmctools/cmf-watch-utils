import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
from page import render_page

parser = argparse.ArgumentParser(description="Stage a local experimental WP1 browser session")
parser.add_argument("--hosted", action="store_true", help="Enable isolation setup for static HTTPS hosting")
parser.add_argument("--nor", type=Path, required=True)
parser.add_argument("--app", type=Path, required=True)
parser.add_argument("--watch-face-preview", action="store_true", help="Prepare the verified stock app to enter the watch face without setup")
parser.add_argument("--apps-app", type=Path, help="Verified experimental WP1 Apps application image")
parser.add_argument("--apps-loader", type=Path, help="WP1 loader package matching --apps-app")
parser.add_argument("--rom", type=Path, required=True)
parser.add_argument("--runtime", type=Path, help="Fresh WP1-enabled Wasm build output")
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--frames-dir", type=Path, help="WP1 dark-grey.png, ash-grey.png, silver.png and orange.png frame artwork")
args = parser.parse_args()
preview = None
if args.watch_face_preview:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
    from cmf_watch_utils.emu.preview import wp1_ui_preview
    try:
        preview = wp1_ui_preview(args.app.read_bytes())
    except (OSError, ValueError) as error:
        parser.error(str(error))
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
    if profile.get("browserControls") != 2:
        parser.error("WP1 controls require a fresh runtime with browserControls version 2")
    hook = int.from_bytes(args.rom.read_bytes()[0x68b0:0x68b4], "little")
    if not hook & 1 or not 0x8001 <= hook < 0x10000:
        parser.error("WP1 controls require the current compatibility ROM")
    for name in ("qemu-system-arm", "qemu-system-arm.wasm", "qemu-system-arm.worker.js"):
        if not (args.runtime / name).is_file():
            parser.error(f"Missing runtime file: {name}")
if bool(args.apps_app) != bool(args.apps_loader):
    parser.error("--apps-app and --apps-loader must be supplied together")
if args.apps_app:
    if not 520 <= args.apps_app.stat().st_size <= 0x1a0000:
        parser.error("Invalid WP1 Apps application size")
    files["apps.bin"] = args.apps_app
    if not 96 <= args.apps_loader.stat().st_size <= 262208:
        parser.error("Invalid WP1 loader package size")
    files["loader.pkg"] = args.apps_loader
web = Path(__file__).resolve().parent
frame_sources = {}
frame_colors = {"01": "dark-grey", "07": "ash-grey", "02": "silver", "05": "orange"}
if args.frames_dir:
    for color in frame_colors.values():
        source = args.frames_dir / f"{color}.png"
        if not source.is_file():
            parser.error(f"--frames-dir is missing {source.name}")
        frame_sources[color] = source
else:
    inventory = web.parents[1] / "site/public/reference/artwork"
    manifest = inventory / "inventory.json"
    if manifest.is_file():
        for item in json.loads(manifest.read_text(encoding="utf-8")):
            if item["model"] != "Watch Pro" or item["colorId"] not in frame_colors:
                continue
            record = item["views"]["globalImageUrl"]
            source = inventory / record["file"]
            if not source.resolve().is_relative_to(inventory.resolve()):
                parser.error("Artwork path is outside the inventory")
            if hashlib.sha256(source.read_bytes()).hexdigest() != record["sha256"]:
                parser.error(f"Artwork integrity check failed: {source.name}")
            frame_sources[frame_colors[item["colorId"]]] = source
if frame_sources and len(frame_sources) != len(frame_colors):
    parser.error("The WP1 artwork inventory is incomplete; provide --frames-dir with all four colors")
args.output.mkdir(parents=True, exist_ok=False)
page = args.output / "emulator/watch-pro"
page.mkdir(parents=True)
attributes = (("data-hosted",) if args.hosted else ()) + (("data-frames-ready",) if frame_sources else ()) + (("data-apps-ready",) if args.apps_app else ())
if args.hosted:
    shutil.copyfile(web / "isolation-worker.js", page / "isolation-worker.js")
(page / "index.html").write_text(render_page("wp1-stock", attributes, model_selector=True), encoding="utf-8")
for name in ("wp1.mjs", "wp1-lifecycle.mjs", "face.mjs", "speaker.mjs", "pcm-playback.mjs", "boot-controls.mjs", "simulation-controls.mjs", "storage-controls.mjs", "catalog.mjs", "preload.mjs", "download.mjs", "wp1-firmware.mjs", "hosted-isolation.mjs", "wp1.css", "wp1-geometry.mjs", "style.css", "favicon.svg", "persistence.mjs", "frame.mjs", "app-storage.mjs", "wp1-app-storage.mjs", "wp1-app-picker.mjs"):
    shutil.copyfile(web / name, page / name)
if frame_sources:
    frames = page / "frames"
    frames.mkdir()
    for color, source in frame_sources.items():
        shutil.copyfile(source, frames / f"{color}.png")
fixtures = page / "fixtures"
fixtures.mkdir()
manifest = {"profile": "wp1-experimental-onboarding", "machine": "wp1-startup-probe", "files": {}}
for name, source in files.items():
    target = fixtures / name
    if name == "app.bin" and preview is not None:
        target.write_bytes(preview)
    else:
        shutil.copyfile(source, target)
    payload = target.read_bytes()
    manifest["files"][name] = {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
(fixtures / "manifest.json").write_text(json.dumps(manifest, indent=2))
if args.runtime:
    runtime = page / "runtime"
    runtime.mkdir()
    shutil.copyfile(args.runtime / "build-profile.json", runtime / "build-profile.json")
    for source, target in (("qemu-system-arm", "qemu-system-arm.js"), ("qemu-system-arm.wasm", "qemu-system-arm.wasm"), ("qemu-system-arm.worker.js", "qemu-system-arm.worker.js")):
        shutil.copyfile(args.runtime / source, runtime / target)
print(args.output.resolve())
print("Open /emulator/watch-pro/ using emulator/web/serve.py; WP1 runtime must be built with --experimental-wp1")

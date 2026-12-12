import argparse
import importlib.util
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description="Prepare the stock Watch Pro browser publication")
parser.add_argument("--image", type=Path, required=True)
parser.add_argument("--runtime", type=Path, required=True)
parser.add_argument("--work", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--channel", default="chrome", help="Installed Playwright Chromium channel")
args = parser.parse_args()
if args.work.exists() or args.output.exists():
    parser.error("--work and --output must be new directories")
spec = importlib.util.spec_from_file_location("emulator_build", ROOT / "emulator/build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
sdk = build.prepare_sdk(args.work, "rom")
header = "zephyr/framework/include/display/sw_draw.h"
build.fetch(f"https://raw.githubusercontent.com/lvgl/lv_port_actions_technology/{build.SDK_COMMIT}/action_technology_sdk/{header}", sdk / header)
subprocess.run([sys.executable, str(ROOT / "emulator/wp1/build-rom.py"), "--sdk-root", str(sdk), "--output", str(args.work / "rom")], check=True)
subprocess.run([sys.executable, str(ROOT / "emulator/wp1/prepare.py"), "--image", str(args.image), "--writable-mib", "4", "--format-writable", "--output", str(args.work / "fixtures")], check=True)
subprocess.run([sys.executable, str(ROOT / "emulator/web/stage-wp1.py"), "--nor", str(args.work / "fixtures/nor.bin"), "--app", str(args.work / "fixtures/app.bin"), "--rom", str(args.work / "rom/probe-rom.bin"), "--runtime", str(args.runtime), "--output", str(args.output), "--watch-face-preview", "--hosted"], check=True)

subprocess.run([sys.executable, str(ROOT / "emulator/web/initialize_wp1.py"), str(args.output), "--channel", args.channel], check=True)

subprocess.run([sys.executable, str(ROOT / "emulator/web/version_wp1.py"), str(args.output)], check=True)

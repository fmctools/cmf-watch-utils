import base64
from dataclasses import replace
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from cmf_watch_utils.cli import parser
from cmf_watch_utils.emu import image, vm
from cmf_watch_utils.emu.profiles import PROFILES, Profile, WP2, WP3
from fwkit import aota

ROOT = Path(__file__).resolve().parents[1]


def seal(app, payload=True):
    size = struct.unpack_from("<I", app, 0x18)[0]
    if payload:
        struct.pack_into("<I", app, 0x1c, 0xffffffff - aota.sum32(app[512:512 + size]))
    struct.pack_into("<I", app, 0x20, 0)
    struct.pack_into("<I", app, 0x20, 0xffffffff - aota.sum32(app[:512]))
    return app


def application():
    app = bytearray(544)
    app[:8] = b"ACTHHTCA"
    struct.pack_into("<I", app, 0x18, 32)
    struct.pack_into("<H", app, 0x24, 512)
    struct.pack_into("<II", app, 512, 0x2ff68000, 0x10000209)
    return seal(app)


def cases():
    valid = application()
    yield "valid", valid, True
    yield "partition padding", valid + b"\xff" * 64, True
    yield "unaligned trailing padding", valid + b"\xff", True
    for name, offset in [("payload corruption", 530), ("header corruption", 0x30), ("bad magic", 0)]:
        app = valid.copy()
        app[offset] ^= 1
        yield name, app, False
    app = valid.copy()
    struct.pack_into("<I", app, 0x1c, 0)
    yield "stale payload checksum with valid header", seal(app, False), False
    for name, offset, value in [("zero payload", 0x18, 0), ("unaligned payload", 0x18, 31),
                                ("truncated payload", 0x18, 36), ("encrypted", 0x2c, 4)]:
        app = valid.copy()
        struct.pack_into("<I", app, offset, value)
        yield name, seal(app, False), False
    app = valid.copy()
    struct.pack_into("<H", app, 0x24, 56)
    yield "wrong header size", seal(app, False), False
    for name, offset, value in [("bad stack", 512, 0), ("non Thumb reset", 516, 0x10000208),
                                ("reset in header", 516, 0x10000001),
                                ("reset beyond payload", 516, 0x10000241)]:
        app = valid.copy()
        struct.pack_into("<I", app, offset, value)
        yield name, seal(app) + b"\xff" * 64, False
    yield "short", valid[:16], False
    yield "oversized", valid + bytes(WP2.app.size), False


def package(app, model):
    resources = b"sdfs.bin" + bytes(24)
    parts = [("app.bin", bytes(app)), ("sdfs.bin", resources)]
    nodes = "".join(
        f"<partition><file_name>{name}</file_name><file_size>{len(data)}</file_size>"
        f"<orig_size>{len(data)}</orig_size><checksum>{aota.crc32(data)}</checksum>"
        f"<file_id>{part.file_id}</file_id><storage_id>0</storage_id></partition>"
        for (name, data), part in zip(parts, [model.app, model.sdfs]))
    xml = (f"<ota_firmware><firmware_version><board_name>{model.board}</board_name>"
           f"</firmware_version><partitions>{nodes}</partitions></ota_firmware>").encode()
    header = bytearray(aota.HDR_SIZE)
    header[:4] = b"AOTA"
    header[0x60:0x60 + len(model.board)] = model.board.encode()
    struct.pack_into("<H", header, 0x12, aota.HDR_SIZE)
    return aota.build(header, xml, parts, b"")


def full_package(model, resources):
    parts = [("TEMP.bin", package(application(), model)), *resources.items()]
    ids = {"TEMP.bin": (model.temp.file_id, 2)}
    nodes = "".join(
        f"<partition><file_name>{name}</file_name><file_size>{len(data)}</file_size>"
        f"<orig_size>{len(data)}</orig_size><checksum>{aota.crc32(data)}</checksum>"
        f"<file_id>{ids.get(name, (0x30 + i, 0))[0]}</file_id><storage_id>{ids.get(name, (0, 0))[1]}</storage_id>"
        f"</partition>"
        for i, (name, data) in enumerate(parts))
    xml = (f"<ota_firmware><firmware_version><board_name>{model.board}</board_name>"
           f"</firmware_version><partitions>{nodes}</partitions></ota_firmware>").encode()
    header = bytearray(aota.HDR_SIZE)
    header[:4] = b"AOTA"
    header[0x60:0x60 + len(model.board)] = model.board.encode()
    struct.pack_into("<H", header, 0x12, aota.HDR_SIZE)
    return aota.build(header, xml, parts, b"AGPS" + bytes(4) + struct.pack("<QQ", 8, 0) + bytes(8))


class BootImages(unittest.TestCase):
    def test_changed_resources_need_the_resources_opt_in(self):
        names = ["res.bin", "fonts.bin", "res_e.bin", "sdfs_k.bin"]
        data = full_package(WP2, {name: b"sdfs.bin" + bytes(56) for name in names})
        with self.assertRaisesRegex(ValueError, "changes stock resources"):
            image.report(data, WP2)
        self.assertEqual(image.report(data, WP2, True)["app_bytes"], len(application()))
        args = parser().parse_args(["emu", "ota", "--protocol", "stock", "--hci-port", "1", "--image", "x.bin", "--resources"])
        self.assertTrue(args.resources)

    def test_ota_integrity_checks_are_independent(self):
        data = package(application(), WP2)
        image.container(data, WP2)
        for offset, message in [(4, "header CRC"), (24, "data CRC"),
                                (0x210, "file CRC"), (0x21c, "file CRC"),
                                (0x14, "bounds"), (0x12, "data CRC")]:
            with self.subTest(offset=offset):
                bad = bytearray(data)
                bad[offset] ^= 1
                if offset != 4:
                    struct.pack_into("<I", bad, 4, aota.crc32(bad[8:1024]))
                with self.assertRaisesRegex(ValueError, message):
                    image.container(bad, WP2)

    def test_desktop_rejects_invalid_wp2_boot_images(self):
        for model in [WP2]:
            for name, app, accepted in cases():
                with self.subTest(model=model.name, case=name):
                    if accepted:
                        model.validate_app(app)
                    else:
                        with self.assertRaises(ValueError):
                            model.validate_app(app)

    def test_wp3_direct_validation_is_unchanged(self):
        app = application()
        app[530] ^= 1
        WP3.validate_app(app)
        struct.pack_into("<I", app, 516, 0)
        with self.assertRaisesRegex(ValueError, "vectors"):
            WP3.validate_app(app)

    def test_package_checks_boot_image_even_when_container_crcs_are_valid(self):
        for model in [WP2, WP3]:
            app = application()
            app[530] ^= 1
            data = package(app, model)
            image.container(data, model)
            with self.subTest(model=model.name), self.assertRaisesRegex(ValueError, "checksum"):
                image.inner_payload(data, model)

    def test_browser_matches_desktop_and_checks_restored_nor(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is required for browser validation tests")
        rows = [{"name": name, "app": base64.b64encode(app).decode(), "accepted": accepted}
                for name, app, accepted in cases()]
        script = """
import {validateApplication, validateBootFiles} from './emulator/web/boot-image.mjs';
let input = ''; for await (const chunk of process.stdin) input += chunk;
const rows = JSON.parse(input); const results = [];
for (const row of rows) {
  const app = Uint8Array.from(Buffer.from(row.app, 'base64'));
  let accepted = true; try { validateApplication(app); } catch { accepted = false; }
  results.push({name: row.name, accepted});
  if (app.length <= 0x34b000) {
    const nor = new Uint8Array(0x400000).fill(0xff); nor.set(app, 0x24000);
    let restored = true; try { validateBootFiles([['nor.bin', nor]]); } catch { restored = false; }
    if (restored !== row.accepted) throw Error('NOR validation: ' + row.name);
  }
}
const good = Uint8Array.from(Buffer.from(rows[0].app, 'base64'));
const nor = new Uint8Array(0x400000).fill(0xff); nor.set(good, 0x24000);
const bad = good.slice(); bad[530] ^= 1;
let rejected = false;
try { validateBootFiles([['nor.bin', nor], ['app.bin', bad]]); } catch { rejected = true; }
if (!rejected) throw Error('Kernel application bypassed validation');
validateApplication(bad, 'wp3');
const wp3BadVector = good.slice(); new DataView(wp3BadVector.buffer).setUint32(516, 0, true);
let wp3Rejected = false; try { validateApplication(wp3BadVector, 'wp3'); } catch { wp3Rejected = true; }
if (!wp3Rejected) throw Error('WP3 vector validation regressed');
console.log(JSON.stringify(results));
"""
        result = subprocess.run([node, "--input-type=module", "-e", script], cwd=ROOT,
                                input=json.dumps(rows), capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), [{"name": r["name"], "accepted": r["accepted"]} for r in rows])

    def test_desktop_rejects_raw_app_and_nor_before_writing_run_files(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            model = replace(WP2, nand_bytes=2048)
            profile = replace(PROFILES["wp2-stock"], model=model)
            app = application()
            app[530] ^= 1
            (folder / "app.bin").write_bytes(app)
            nor = bytearray(b"\xff" * model.nor_bytes)
            model.app.stage(nor, app)
            (folder / "nor.bin").write_bytes(nor)
            (folder / "nand.bin").write_bytes(bytes(2048))
            (folder / "nand-id.bin").write_bytes(bytes(model.nand_id_bytes))
            (folder / "compat.bin").write_bytes(bytes(65536))
            for option, filename in [("--app", "app.bin"), ("--nor", "nor.bin")]:
                output = folder / option[2:]
                args = parser().parse_args(["emu", "run", "--fixtures", str(folder),
                    "--output", str(output), "--rom", str(folder / "compat.bin"),
                    "--qemu", "unused-qemu", option, str(folder / filename)])
                with self.subTest(option=option), patch.object(Profile, "fixtures", return_value=(
                        folder / "nor.bin", folder / "nand.bin", folder / "nand-id.bin")):
                    with self.assertRaisesRegex(ValueError, "payload checksum"):
                        vm.run(args, profile)
                    self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()

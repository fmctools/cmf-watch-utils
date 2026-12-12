import hashlib
import struct

from fwkit.aota import sum32


def watch_face_preview(app, rom):
    preview = bytearray(app)
    launcher_entry = 0x45154
    setup_stub = 0x7f80
    autosleep_timeout = 0x155b4a
    # Mark local setup complete with the stock state 0x59 setter, call the
    # original state 0x58 getter, then continue the launcher.
    setup_code = bytes.fromhex(
        "10b5 0120 03b4 6846 034b 9847 02b0 5820 024b 9847 024a 1047"
    ) + struct.pack("<3I", 0x100dba49, 0x101c6ec3, 0x1004515d)
    setup_end = setup_stub + len(setup_code)
    if rom[setup_stub:setup_end] != bytes(len(setup_code)):
        raise ValueError("Watch 3 Pro preview setup stub needs unused compatibility ROM space")
    for offset, expected, replacement in (
        (launcher_entry, bytes.fromhex("10b5 5820 81f1b3fe"),
         struct.pack("<2I", 0xf000f8df, setup_stub | 1)),
        (autosleep_timeout, bytes.fromhex("02fb00f4"), bytes.fromhex("6ff00004")),
    ):
        if app[offset:offset + len(expected)] != expected:
            raise ValueError(f"Unexpected Watch 3 Pro preview instruction at {offset:#x}")
        preview[offset:offset + len(expected)] = replacement
    size = struct.unpack_from("<I", preview, 24)[0]
    struct.pack_into("<I", preview, 28, 0xffffffff - sum32(preview[512:512 + size]))
    struct.pack_into("<I", preview, 32, 0)
    struct.pack_into("<I", preview, 32, 0xffffffff - sum32(preview[:512]))
    rom[setup_stub:setup_end] = setup_code
    return preview


WP1_APP_SHA256 = "c1575158e9c741dffedbf7b4ecdf2372036f0616521d10a5433feb29f8a280f1"


def wp1_ui_preview(app):
    if hashlib.sha256(app).hexdigest() != WP1_APP_SHA256:
        raise ValueError("WP1 UI preview requires the verified 11.0.0.57 application")
    size = struct.unpack_from("<I", app, 24)[0]
    if size > len(app) - 512 or sum32(app[:512]) != 0xffffffff:
        raise ValueError("Invalid WP1 application header")
    if (sum32(app[512:512+size]) + struct.unpack_from("<I", app, 28)[0]) & 0xffffffff != 0xffffffff:
        raise ValueError("Invalid WP1 application body checksum")
    preview = bytearray(app)
    for offset, expected, replacement in (
        (0x49196, bytes.fromhex("45d1"), bytes.fromhex("45e0")),
        (0x491d0, bytes.fromhex("2dd1"), bytes.fromhex("2de0")),
        (0x4b90a, bytes.fromhex("13b1"), bytes.fromhex("00bf")),
        (0x78002, bytes.fromhex("3fb9"), bytes.fromhex("07e0")),
    ):
        if offset+2 > size+512 or app[offset:offset+2] != expected:
            raise ValueError(f"Unexpected WP1 preview navigation at {offset:#x}")
        preview[offset:offset+2] = replacement
    struct.pack_into("<I", preview, 28, 0xffffffff - sum32(preview[512:512+size]))
    struct.pack_into("<I", preview, 32, 0)
    struct.pack_into("<I", preview, 32, 0xffffffff - sum32(preview[:512]))
    return bytes(preview)

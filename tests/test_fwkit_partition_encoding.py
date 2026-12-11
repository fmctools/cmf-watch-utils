import contextlib
import io
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from fwkit import aota, sdfs, cli
from fwkit.image import Image

def fixture(compressed):
    raw = sdfs.pack([("test.txt", b"original")])
    payload = aota.pack_chunks(raw) if compressed else raw
    xml = ("<ota_firmware><partition><file_name>res.bin</file_name>"
           f"<file_size>0x{len(payload):x}</file_size><checksum>0x{aota.crc32(raw):x}</checksum>"
           "</partition></ota_firmware>").encode()
    header = bytearray(1024)
    header[:4] = b"AOTA"
    return aota.build(header, xml, [("res.bin", payload)], b"AGPS-test"), raw

class PartitionEncodingTests(unittest.TestCase):
    def test_unchanged_roundtrip_both_encodings(self):
        for compressed in (False, True):
            with self.subTest(compressed=compressed):
                blob, raw = fixture(compressed)
                image = Image(blob)
                self.assertEqual(image.decompressed("res.bin"), raw)
                self.assertEqual(image.build(), blob)

    def test_edit_preserves_original_encoding(self):
        for compressed in (False, True):
            with self.subTest(compressed=compressed):
                blob, _ = fixture(compressed)
                image = Image(blob)
                image.edit_sdfs("res.bin", "test.txt", b"replacement")
                rebuilt = Image(image.build())
                self.assertEqual(rebuilt.stored("res.bin")[:4], b"LZMA" if compressed else b"sdfs")
                self.assertEqual(sdfs.unpack(rebuilt.decompressed("res.bin"))["test.txt"], b"replacement")
                self.assertTrue(aota.verify_header(rebuilt.header))
                end = aota.agps_offset(rebuilt.header)
                self.assertEqual(struct.unpack_from("<I", rebuilt.header, 0x18)[0],
                                 aota.crc32(rebuilt.data[1024:end]))
                self.assertTrue(all(aota.verify_entry(rebuilt.data, e) for e in rebuilt.entries))

    def test_body_crc_excludes_trailer(self):
        blob, _ = fixture(False)
        hdr, entries = aota.parse(blob)
        parts = [(e.name, e.stored(blob)) for e in entries[1:]]
        for trailer in (b"", b"different trailer"):
            rebuilt = aota.build(hdr, entries[0].stored(blob), parts, trailer)
            self.assertEqual(rebuilt[0x18:0x1c], blob[0x18:0x1c])
            self.assertTrue(aota.verify_header(rebuilt[:1024]))

    def test_unknown_encoding_rejected(self):
        blob, _ = fixture(False)
        image = Image(blob)
        image.set_stored("res.bin", b"UNKNOWN FORMAT".ljust(32, b" "))
        with self.assertRaises(ValueError):
            image.decompressed("res.bin")

    def test_raw_wrong_type_rejected(self):
        blob, _ = fixture(False)
        with self.assertRaises(ValueError):
            Image(blob).set_decompressed("res.bin", b"not an SDFS image")

    def test_cli_unpack_and_pack(self):
        for compressed in (False, True):
            with self.subTest(compressed=compressed), tempfile.TemporaryDirectory() as tmp:
                directory = Path(tmp)
                blob, raw = fixture(compressed)
                source = directory / "input.bin"
                source.write_bytes(blob)
                unpacked = directory / "unpacked"
                with contextlib.redirect_stdout(io.StringIO()):
                    cli.cmd_unpack(SimpleNamespace(image=str(source), outdir=str(unpacked), no_raw=False))
                    output = directory / "output.bin"
                    cli.cmd_pack(SimpleNamespace(dir=str(unpacked), out=str(output)))
                self.assertEqual((unpacked / "raw/res.bin.bin").read_bytes(), raw)
                self.assertEqual(output.read_bytes(), blob)

if __name__ == "__main__":
    unittest.main()


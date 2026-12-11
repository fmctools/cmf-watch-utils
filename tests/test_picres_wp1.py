import struct
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from fwkit import cli, png
from fwkit import picres, lz4


class PictureResourceVariants(unittest.TestCase):
    def resource(self, subtype=0, pictures=None):
        header = struct.pack("<4sIIII", b"RES\x19", 0xC0000000, 0x200, subtype, 0)
        return picres.PicRes(header, pictures or [
            picres.Pic("PIC1", 14, 1, 1, lz4.compress(b"\x00\xf8"))])

    def test_both_header_variants_round_trip(self):
        for subtype in (0, 0x20000):
            with self.subTest(subtype=subtype):
                data = picres.build(self.resource(subtype))
                self.assertTrue(picres.is_picres(data))
                self.assertEqual(picres.build(picres.parse(data)), data)
                self.assertEqual(struct.unpack_from("<I", data, 12)[0], subtype)

    def test_extended_length_and_padding(self):
        picture = picres.Pic("PIC754", 14, 360, 360, bytes(100551), b"\xa5")
        data = picres.build(self.resource(pictures=[picture]))
        parsed = picres.parse(data)
        self.assertEqual(data[31], 1)
        self.assertEqual(parsed.pics[0].body, picture.body)
        self.assertEqual(picres.build(parsed), data)

    def test_argb8888_preserves_alpha(self):
        picture = picres.Pic("PIC1", 15, 2, 1,
                             lz4.compress(bytes([30, 20, 10, 0, 60, 50, 40, 128])))
        self.assertEqual(picres.decode_rgba(picture), bytes([10, 20, 30, 0, 40, 50, 60, 128]))
        self.assertEqual(picres.decode(picture), bytes([10, 20, 30, 40, 50, 60]))

    def test_png_export_import_preserves_alpha(self):
        pixels = bytes([10, 20, 30, 0, 40, 50, 60, 128])
        picture = picres.Pic("PIC1", 15, 2, 1,
                             picres.encode_body(2, 1, pixels, 15, rgba=True))
        original = picres.build(self.resource(pictures=[picture]))
        with tempfile.TemporaryDirectory() as folder:
            source, preview, result = [Path(folder) / name for name in ("input.res", "preview.png", "output.res")]
            source.write_bytes(original)
            cli.cmd_pic_decode(SimpleNamespace(file=source, key="1", out=preview))
            self.assertEqual(png.decode_rgba(preview.read_bytes()), (2, 1, pixels))
            cli.cmd_pic_set(SimpleNamespace(file=source, key="1", input=preview, out=result))
            self.assertEqual(result.read_bytes(), original)

    def test_rgb565_is_opaque(self):
        picture = self.resource().pics[0]
        self.assertEqual(picres.decode_rgba(picture), bytes([255, 0, 0, 255]))

    def test_string_table_not_picture(self):
        data = bytearray(picres.build(self.resource()))
        data[22] = 3
        data[23:26] = b"STR"
        self.assertFalse(picres.is_picres(bytes(data)))

    def test_truncated_and_reversed_payload_rejected(self):
        data = picres.build(self.resource(pictures=self.resource().pics * 2))
        with self.assertRaises(ValueError):
            picres.parse(data[:-2])
        bad = bytearray(data)
        struct.pack_into("<I", bad, 32, 0)
        with self.assertRaises(ValueError):
            picres.parse(bytes(bad))


if __name__ == "__main__":
    unittest.main()

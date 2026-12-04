import struct
import unittest

from cmf_watch_utils.cmf_watch import (
    DEFAULT_NAME_PREFIX,
    matches_name,
    parse_a055,
    wf_same_id_warning,
)
from fwkit import wfdl


class NameMatchTests(unittest.TestCase):
    def test_default_prefixes_cover_both_models(self):
        self.assertTrue(matches_name("CMF Watch Pro 2-1A2B", DEFAULT_NAME_PREFIX))
        self.assertTrue(matches_name("CMF Watch 3 Pro-1A2B", DEFAULT_NAME_PREFIX))
        self.assertFalse(matches_name("Some Door Lock", DEFAULT_NAME_PREFIX))
        self.assertFalse(matches_name(None, DEFAULT_NAME_PREFIX))


class A055Tests(unittest.TestCase):
    def test_watch_pro_2_documented_sample(self):
        # From devices/cmf-watch-pro-2/protocol/ble.md: 3 ids, capacity byte 7.
        payload = bytes.fromhex("01020307" "45010000" "d03f5171" "dc9c4d3a")
        dials = parse_a055(payload)
        self.assertEqual(dials["count"], 3)
        self.assertEqual(dials["capacity"], 7)
        self.assertEqual(dials["ids"], [325, 1901150160, 978164956])

    def test_watch_3_pro_after_append(self):
        # Watch 3 Pro 1.0.1.77 after appending one face to seven listed dials.
        payload = bytes.fromhex(
            "0107080e" "14010000" "93010000" "9c010000" "35030000"
            "36030000" "37030000" "38030000" "23a25948")
        dials = parse_a055(payload)
        self.assertEqual((dials["byte1"], dials["count"], dials["capacity"]), (7, 8, 14))
        self.assertEqual(dials["ids"][-1], 0x4859A223)
        self.assertEqual(len(dials["ids"]), dials["count"])

    def test_sentinel_is_skipped(self):
        dials = parse_a055(bytes.fromhex("01000107" "ffffffff" "14010000"))
        self.assertEqual(dials["ids"], [276])

    def test_short_payload(self):
        with self.assertRaises(ValueError):
            parse_a055(b"\x01\x02")


class WfFlashHelperTests(unittest.TestCase):
    def test_same_id_warning(self):
        warning = wf_same_id_warning(12345, 12345)
        self.assertIsNotNone(warning)
        self.assertIn("0x0A", warning)
        self.assertIsNotNone(wf_same_id_warning(0x100000000 + 12345, 12345))
        self.assertIsNone(wf_same_id_warning(0, 12345))
        self.assertIsNone(wf_same_id_warning(12345, 67890))


class WfdlSyncTests(unittest.TestCase):
    @staticmethod
    def make_header():
        hdr = bytearray(wfdl.HDR)
        hdr[4:8] = b"\x01\x00\x00\x00"
        return bytes(hdr)

    def test_sync_propagates_child_edits_on_build(self):
        leaf = wfdl.Node(tag=0x01, value=b"\x01\x00\x02\x00" + b"\x00" * 28)
        group = wfdl.Node(
            tag=0x68,
            value=bytes([0x01]) + struct.pack("<H", len(leaf.value)) + leaf.value,
            children=[leaf],
        )
        root = wfdl.Node(
            tag=0x21,
            value=bytes([0x68]) + struct.pack("<H", len(group.value)) + group.value,
            children=[group],
        )
        wf = wfdl.Watchface(
            header=self.make_header(), tree=[root], tree_sec=b"", resources=[])

        updated = b"\x09\x00\x0a\x00" + b"\x00" * 28
        leaf.value = updated
        wf.sync()
        parsed = wfdl.parse(wf.build(validate=False))
        self.assertEqual(parsed.tree[0].find(0x01)[0].value, updated)

    def test_sync_rebuilds_resource_offsets(self):
        value = bytearray(25)
        value[18] = 0x01
        struct.pack_into("<H", value, 19, 1)
        image = wfdl.Node(
            tag=0x01,
            value=bytes(value),
            ref=wfdl.Ref(tail=18, kind=0x01, images=[0]),
        )
        frame = wfdl.Node(tag=0x48, value=b"\x00")
        root = wfdl.Node(
            tag=0x21,
            value=b"".join(
                bytes([node.tag]) + struct.pack("<H", len(node.value)) + node.value
                for node in (image, frame)
            ),
            children=[image, frame],
        )
        wf = wfdl.Watchface(
            header=self.make_header(),
            tree=[root],
            tree_sec=b"",
            resources=[wfdl.Resource(cf=14, w=1, h=1, data=b"\x01")],
        )

        frame.value = b"\x00" * 10
        wf.sync()
        blob = wf.build(validate=False)
        parsed = wfdl.parse(blob)
        self.assertEqual(parsed.tree[0].find(0x01)[0].ref.images, [0])
        self.assertEqual(parsed.tree[0].find(0x48)[0].value, frame.value)
        self.assertEqual(parsed.resources[0].offset, wfdl.HDR + len(parsed.tree_sec))
        self.assertEqual(parsed.build(), blob)

    def make_stride_face(self, kind, sizes):
        value = bytearray(25 + 2 * len(sizes))
        value[18] = kind
        struct.pack_into("<H", value, 19, len(sizes))
        for index, size in enumerate(sizes):
            struct.pack_into("<H", value, 25 + 2 * index, (size + 8) & 0xFFFF)
        node = wfdl.Node(tag=0x01, value=bytes(value),
                         ref=wfdl.Ref(tail=18, kind=kind, images=list(range(len(sizes)))))
        root = wfdl.Node(tag=0x21, value=bytes([1]) + struct.pack("<H", len(value)) + bytes(value),
                         children=[node])
        return wfdl.Watchface(header=self.make_header(), tree=[root], tree_sec=b"",
                             resources=[wfdl.Resource(cf=4, w=270, h=270, data=bytes(size))
                                        for size in sizes])

    def test_sync_preserves_terminal_stride_encoding_for_large_resources(self):
        for kind in (0x61, 0x71):
            for sizes in ([72961], [20, 72961]):
                face = self.make_stride_face(kind, sizes)
                original = face.build()
                parsed = wfdl.parse(original)
                parsed.sync()
                self.assertEqual(parsed.build(), original)
                parsed.tree[0].children[0].value = b"\x09" + parsed.tree[0].children[0].value[1:]
                parsed.sync()
                rebuilt = wfdl.parse(parsed.build())
                self.assertEqual(rebuilt.tree[0].children[0].value[0], 9)
                self.assertEqual(rebuilt.tree[0].children[0].ref.images, list(range(len(sizes))))
                self.assertEqual(rebuilt.build(), parsed.build())

    def test_oversized_intermediate_stride_is_rejected_without_wrapping(self):
        for kind in (0x61, 0x71):
            face = self.make_stride_face(kind, [72961, 20])
            with self.assertRaisesRegex(ValueError, "16-bit intermediate image stride"):
                face.build()


if __name__ == "__main__":
    unittest.main()

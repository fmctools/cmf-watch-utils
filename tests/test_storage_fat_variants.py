import struct
import unittest

from cmf_watch_utils.storage.analyze import partition_node
from cmf_watch_utils.storage.formats import fat16, fat_files


def volume(copies=1, total=63488, spc=4, fat_sectors=479):
    data = bytearray(total * 512)
    data[:3] = bytes.fromhex("ebfe90")
    data[510:512] = bytes.fromhex("55aa")
    struct.pack_into("<HBHBHH", data, 11, 512, spc, 1, copies, 512, total if total < 65536 else 0)
    if total >= 65536:
        struct.pack_into("<I", data, 32, total)
    struct.pack_into("<H", data, 22, fat_sectors)
    for index in range(copies):
        struct.pack_into("<HHH", data, (1 + index * fat_sectors) * 512, 0xfff8, 0xffff, 0xffff)
    root = (1 + copies * fat_sectors) * 512
    data[root:root + 11] = b"EXAMPLE BIN"
    struct.pack_into("<H", data, root + 26, 2)
    struct.pack_into("<I", data, root + 28, 23)
    return data


class FatVariantTests(unittest.TestCase):
    def test_single_and_duplicate_tables_preserve_directory_and_free_space(self):
        for copies in (1, 2):
            with self.subTest(copies=copies):
                data = volume(copies)
                geometry = fat16(data)
                self.assertEqual(geometry["fatCopies"], copies)
                self.assertEqual(geometry["freeBytes"], geometry["dataBytes"] - 2048)
                files = fat_files(data, geometry)
                self.assertEqual(files[0]["bytes"], 2048)
                self.assertEqual(files[0]["name"], "Entry 00001")
                self.assertEqual(fat_files(data, geometry, True)[0]["name"], "EXAMPLE.BIN")

    def test_detects_fat_volume_without_partition_name_assumptions(self):
        data = volume()
        for name in ("udisk", "res_f", "another"):
            node = partition_node({"name": name, "offset": 0, "bytes": len(data), "space": "nand", "fileId": 40}, data, False)
            self.assertIn("Single captured FAT", node["note"])
            self.assertNotIn("both", node["note"])
            self.assertEqual(sum(child["bytes"] for child in node["children"]), len(data))
            self.assertNotIn("EXAMPLE", str(node))

    def test_wp3_recording_role_survives_filesystem_parsing(self):
        data = volume(total=224256, spc=8)
        part = {"name": "res_f", "offset": 0, "bytes": len(data), "space": "nand", "fileId": 15}
        node = partition_node(part, data, False, "wp3")
        self.assertEqual(node["role"], "Voice recording storage")
        self.assertIn("Single captured FAT", node["note"])
        self.assertIn("/NAND2:", node["note"])
        self.assertIn("manage.info", node["note"])
        self.assertNotIn("EXAMPLE", str(node))
        self.assertEqual(sum(child["bytes"] for child in node["children"]), len(data))
        legacy = partition_node(part, data, False, "wp2")
        self.assertNotIn("/NAND2:", legacy["note"])
        self.assertNotEqual(legacy["role"], "Voice recording storage")

    def test_single_table_still_rejects_invalid_links_and_truncation(self):
        data = volume()
        struct.pack_into("<H", data, 516, 0xfff0)
        with self.assertRaisesRegex(ValueError, "cluster link"):
            fat16(data)
        with self.assertRaisesRegex(ValueError, "geometry"):
            fat16(data[:1024])

    def test_invalid_table_counts_and_cluster_sizes_fail(self):
        for copies in (0, 3, 255):
            data = volume()
            data[16] = copies
            with self.assertRaisesRegex(ValueError, "geometry"):
                fat16(data)
        for spc in (0, 3, 255):
            data = volume()
            data[13] = spc
            with self.assertRaisesRegex(ValueError, "geometry"):
                fat16(data)

    def test_conflicting_duplicate_table_is_not_accepted(self):
        data = volume(2)
        data[(1 + 479) * 512 + 4] ^= 1
        with self.assertRaisesRegex(ValueError, "copies differ"):
            fat16(data)

    def test_large_single_table_volume_uses_32_bit_sector_count(self):
        data = volume(total=224256, spc=8)
        geometry = fat16(data)
        self.assertEqual(geometry["clusters"], 27968)
        self.assertEqual(geometry["clusterBytes"], 4096)
        self.assertEqual(geometry["fatCopies"], 1)
        self.assertEqual(fat_files(data, geometry)[0]["bytes"], 4096)

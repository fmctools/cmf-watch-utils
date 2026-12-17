import hashlib
import struct
import unittest
from cmf_watch_utils.emu.prepare import empty_app_volume

class EmptyAppVolume(unittest.TestCase):
    def test_existing_wp2_fixture_is_byte_identical(self):
        self.assertEqual(hashlib.sha256(empty_app_volume()).hexdigest(),
                         'cce495d4d69481fefb5dbfacb3e5320698994acf36810e8479fcaaa327293eb1')

    def test_small_volume_has_empty_fat12_allocation_table(self):
        b = empty_app_volume(4 * 1024 * 1024)
        sector, cluster, reserved, fats, root, total, media, fat = struct.unpack_from('<HBHBHHBH', b, 11)
        self.assertEqual((sector, cluster, reserved, fats, root, total, media, fat),
                         (512, 4, 1, 1, 512, 8192, 0xf8, 479))
        self.assertEqual(b[510:512], b'\x55\xaa')
        self.assertEqual(b[512:516], b'\xf8\xff\xff\0')
        self.assertFalse(any(b[516:512 * 512]))
        self.assertEqual(len(b), 4 * 1024 * 1024)
        self.assertTrue(all(x == 255 for x in b[512 * 512:]))

    def test_wp3_fat16_geometry(self):
        volume = empty_app_volume(31 * 1024 * 1024)
        sector, cluster, reserved, fats, root, total, media, fat = struct.unpack_from('<HBHBHHBH', volume, 11)
        self.assertEqual((sector, cluster, total), (512, 4, 63488))
        self.assertEqual((total - reserved - fats * fat - root * 32 // sector) // cluster, 15744)
        self.assertEqual(volume[512:516], bytes([media, 255, 255, 255]))

    def test_invalid_sizes_fail(self):
        for size in [0, 512, 1024 * 1024 + 1, 15 * 1024 * 1024]:
            with self.assertRaises(ValueError): empty_app_volume(size)

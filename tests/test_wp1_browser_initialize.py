import importlib.util
from pathlib import Path
import struct
import unittest
import zlib

spec = importlib.util.spec_from_file_location('initialize_wp1', Path(__file__).resolve().parents[1] / 'emulator/web/initialize_wp1.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture():
    b = bytearray(b'\xff' * (32 * 1024**2))
    parts = [('fw0_sys', 0x10000, 0x1a0000), ('nvram_fa', 0x1b8000, 0x1000),
             ('nvram_us', 0x1bb000, 0x4000), ('res_a', 0x200000, 0x400000),
             ('font', 0x600000, 0x500000), ('dstorage', 0xc00000, 0x200000),
             ('runtimel', 0xe00000, 0x200000), ('fw0_temp', 0x1000000, 0x200000), ('udisk', 0x1200000, 0x400000)]
    t = bytearray(744)
    struct.pack_into('<4sBBHHH4x', t, 0, b'ACPT', 1, 1, 744, len(parts), 24)
    for i, (name, offset, size) in enumerate(parts):
        struct.pack_into('<8sBBBBIII', t, 16 + i * 24, name.encode(), 4, i, 0, 0, offset, size, offset)
    struct.pack_into('<I', t, 740, zlib.crc32(t[:740]))
    b[4096:4840] = t
    return bytes(b)


class BrowserInitialization(unittest.TestCase):
    def test_only_stock_created_settings_and_files_are_retained(self):
        source = fixture()
        candidate = bytearray(source)
        candidate[0x10000] = 7
        candidate[0x1000000] = 8
        candidate[0x1bb000] = 3
        candidate[0x1200000] = 4
        result, changes = module.initialized_image(source, candidate)
        self.assertEqual(result[0x10000], source[0x10000])
        self.assertEqual(result[0x1000000], source[0x1000000])
        self.assertEqual(result[0x1bb000], 3)
        self.assertEqual(result[0x1200000], 4)
        self.assertEqual([p['partition'] for p in changes], ['nvram_us', 'udisk'])
        self.assertEqual(source[0x1bb000], 255)

    def test_resource_and_partition_changes_are_rejected(self):
        source = fixture()
        for address in [0, 4096, 0x200000, 0x600000, len(source) - 1]:
            candidate = bytearray(source)
            candidate[address] ^= 1
            candidate[0x1bb000] = 3
            with self.assertRaisesRegex(ValueError, 'Initialization changed'):
                module.initialized_image(source, candidate)

    def test_incomplete_or_uninitialized_results_are_rejected(self):
        source = fixture()
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            module.initialized_image(source, source[:-1])
        with self.assertRaisesRegex(ValueError, 'not initialized'):
            module.initialized_image(source, source)
        corrupt = bytearray(source)
        corrupt[4836] ^= 1
        with self.assertRaisesRegex(ValueError, 'partition table'):
            module.partitions(corrupt)

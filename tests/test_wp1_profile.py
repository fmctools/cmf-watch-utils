from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from cmf_watch_utils.emu.profiles import PROFILES, WP1, WP2, WP3

class WP1Profile(unittest.TestCase):
    def test_storage_capability_is_explicit(self):
        self.assertFalse(WP1.has_nand)
        self.assertTrue(WP2.has_nand)
        self.assertTrue(WP3.has_nand)
        self.assertIsNone(PROFILES["wp1-stock"].nand_filename)
        self.assertTrue(PROFILES["wp1-stock"].experimental)

    def test_nor_only_fixtures_do_not_need_fake_nand(self):
        profile=PROFILES["wp1-stock"]
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);nor=root/"nor.bin"
            with nor.open("wb") as stream:stream.truncate(WP1.nor_bytes)
            with patch.object(type(profile),"stock_app",return_value=b"verified") as verify:
                self.assertEqual(profile.fixtures(root),(nor,None,None))
                verify.assert_called_once()
            self.assertEqual([p.name for p in root.iterdir()],["nor.bin"])

    def test_missing_and_wrong_size_fail_before_boot(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with self.assertRaisesRegex(ValueError,"Expected"):PROFILES["wp1-stock"].fixtures(root)
            (root/"nor.bin").write_bytes(b"short")
            with self.assertRaisesRegex(ValueError,"Expected"):PROFILES["wp1-stock"].fixtures(root)

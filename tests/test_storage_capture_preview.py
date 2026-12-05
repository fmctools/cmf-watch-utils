import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from cmf_watch_utils.storage import analyze as analyzer
from cmf_watch_utils.storage.explorer import render
from cmf_watch_utils.storage.profile import NOR_BYTES, NAND_BYTES, digest
from test_storage_capture import partition_table


class CapturePreviewTests(unittest.TestCase):
    def test_raw_dump_analysis_uses_capture_table_and_separate_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            nor = bytearray(NOR_BYTES)
            nor[0x1000:0x1000 + 744] = partition_table()
            code = bytes(range(16))
            nor[0x24200:0x24210] = code
            nor_path, nand_path = base / "nor.bin", base / "nand.bin"
            nor_path.write_bytes(nor)
            with nand_path.open("wb") as handle:
                handle.truncate(NAND_BYTES)
            label = "</script><img src=x onerror=alert(1)>"
            with patch.object(analyzer, "CODE", ((0x10000200,16,digest(code)),)):
                payload = analyzer.analyze(nor_path, nand_path, label)
            self.assertEqual(payload["tree"]["name"], label)
            self.assertIsNone(payload["capture"]["sources"][0]["chipId"])
            self.assertFalse(payload["capture"]["fileNamesIncluded"])
            children = payload["tree"]["children"][0]["children"][0]["children"]
            udisk = next(n for n in children if n["name"] == "udisk")
            self.assertEqual(udisk["offset"], 0)
            self.assertEqual(udisk["bytes"], 10 * 1048576)
            self.assertIn("unverified", udisk["verification"])
            self.assertNotIn("children", udisk)
            preview = base / "preview"
            result = render(payload, preview)
            self.assertTrue(result["rangesAndParentSumsValid"])
            html = (preview / "index.html").read_text(encoding="utf-8")
            raw = re.search(r'<script id="storage-data" type="application/json">(.*?)</script>', html, re.S)[1]
            self.assertNotIn("<", raw)
            self.assertEqual(json.loads(raw)["tree"]["name"], label)
            downloaded = json.loads((preview / "downloads/wp2-storage-structure.v1.json").read_text())
            self.assertEqual(downloaded["schemaVersion"], "1.1.0")
            self.assertIsNone(downloaded["scope"]["stockPackageSha256"])
            self.assertFalse(downloaded["scope"]["factoryFreeSpaceVerified"])
            self.assertIn("Captured storage", html)
            before = (preview / "index.html").read_bytes()
            with self.assertRaises(ValueError):
                render(payload, preview)
            self.assertEqual((preview / "index.html").read_bytes(), before)
            repeated = base / "repeated"
            render(payload, repeated)
            self.assertEqual((repeated / "index.html").read_bytes(), before)

    def test_wrong_region_size_rejected_before_analysis(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "short.bin"
            path.write_bytes(bytes(2048))
            with self.assertRaisesRegex(ValueError, "Expected"):
                analyzer.analyze(path, path)

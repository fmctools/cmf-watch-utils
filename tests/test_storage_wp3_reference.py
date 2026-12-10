import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("wp3_reference_exports", ROOT / "tools/storage_explorer/reference_exports.py")
exports = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exports)


class WP3ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads((ROOT / "tools/storage_explorer/data.wp3.json").read_text(encoding="utf-8"))
        self.data = exports.make_structure(self.payload)

    def test_complete_layout_is_balanced_without_personal_usage(self):
        self.assertEqual(self.data["model"]["id"], "cmf-watch-pro-3")
        self.assertEqual(self.data["physicalMainCapacityBytes"], 260 * 1048576)
        parts = [n for n in self.data["nodes"] if "partitionFileId" in n]
        self.assertEqual(len(parts), 26)
        self.assertEqual(sum(n["sizeBytes"] for n in parts), 250 * 1048576)
        self.assertFalse(self.data["scope"]["personalValuesIncluded"])
        self.assertFalse(self.data["scope"]["installedAppsIncluded"])
        self.assertFalse(self.data["scope"]["factoryFreeSpaceVerified"])
        self.assertNotIn("capture", self.data)
        self.assertFalse(any(n["category"] == "free" for n in self.data["nodes"]))

    def test_filesystems_and_resource_roles_are_separate(self):
        nodes = {n["name"]: n for n in self.data["nodes"]}
        self.assertEqual(nodes["res_f"]["category"], "filesystem")
        self.assertEqual(nodes["udisk"]["category"], "filesystem")
        self.assertEqual(nodes["res_f"]["evidence"]["Cluster bytes"], "4096")
        self.assertEqual(nodes["udisk"]["evidence"]["Cluster bytes"], "2048")
        self.assertEqual(nodes["res_d"]["role"], "Built-in watch faces")
        self.assertEqual(nodes["res_b"]["role"], "GNSS patch and UI font")
        self.assertEqual(len([n for n in self.data["nodes"] if n["name"].endswith(".wfc")]), 7)
        self.assertEqual(len([n for n in self.data["nodes"] if n["name"].endswith(".ajs")]), 19)

    def test_credit_and_stock_provenance_survive_downloads(self):
        md = exports.reference_markdown(self.data)
        self.assertIn("https://github.com/ypx13", md)
        self.assertIn("Physical-device NOR and logical-NAND dumps", md)
        self.assertIn(self.payload["stockPackage"]["sha256"], md)
        html = (ROOT / "site/public/storage-explorer/watch-pro-3/index.html").read_text(encoding="utf-8")
        self.assertIn("https://github.com/ypx13", html)
        self.assertNotIn("experimental WP3 profile", html)
        self.assertNotIn("__STORAGE_DATA__", html)
        self.assertIn("/storage-explorer/watch-pro-2/", html)
        self.assertIn('256 MiB NAND <span class="muted">/</span> 4 MiB NOR', html)

    def test_recording_volume_provenance_survives_exports(self):
        node = next(n for n in self.data["nodes"] if n["name"] == "res_f")
        self.assertEqual(node["role"], "Voice recording storage")
        self.assertEqual(node["partitionFileId"], 15)
        self.assertEqual(node["range"]["startByte"], 0x05F80000)
        self.assertEqual(node["evidence"]["Stock mount"], "/NAND2:")
        self.assertIn("not an empty volume", node["description"])
        self.assertFalse(any(n["name"] == "manage.info" for n in self.data["nodes"]))
        md = exports.reference_markdown(self.data)
        self.assertIn("/NAND2:", md)
        self.assertIn("0x100f5910", md)
        self.assertFalse(self.data["scope"]["personalValuesIncluded"])

    def test_binary_record_areas_are_balanced_reservations(self):
        parent = next(n for n in self.data["nodes"] if n["name"] == "dstorage")
        children = [n for n in self.data["nodes"] if n["id"] in parent["children"]]
        areas = [n for n in children if "Type ID" in n["evidence"]]
        self.assertEqual(len(areas), 15)
        self.assertEqual(sum(n["sizeBytes"] for n in areas), 0x1e0000)
        self.assertEqual(sum(n["sizeBytes"] for n in children), 0x200000)
        end = parent["range"]["startByte"]
        for node in sorted(children, key=lambda n: n["range"]["startByte"]):
            self.assertEqual(node["range"]["startByte"], end)
            end = node["range"]["endByteExclusive"]
            self.assertNotEqual(node["category"], "free")
            if "Configured slots" in node["evidence"]:
                self.assertEqual(int(node["evidence"]["Configured slots"]) * int(node["evidence"]["Slot stride bytes"]), node["sizeBytes"])
        self.assertEqual(end, parent["range"]["endByteExclusive"])
        names = {n["name"] for n in areas}
        self.assertIn("GPS records", names)
        self.assertIn("Schedule records", names)
        self.assertIn("Motion records", names)
        self.assertIn("AI coach course records", names)

    def test_settings_and_diagnostics_remain_separate(self):
        parts = {n["partitionFileId"]: n for n in self.data["nodes"] if "partitionFileId" in n and n["addressSpace"] == "nor-physical"}
        self.assertEqual(parts[6]["role"], "Factory configuration")
        self.assertEqual(parts[7]["role"], "Factory writable configuration")
        self.assertNotEqual(parts[6]["range"], parts[7]["range"])
        self.assertEqual(parts[251]["name"], "logbuf")
        self.assertEqual(parts[253]["name"], "coredump")
        duplicate_ids = [n for n in self.data["nodes"] if n.get("partitionFileId") == 248]
        self.assertEqual({n["addressSpace"] for n in duplicate_ids}, {"nor-physical", "nand-logical"})

    def test_unknown_reference_model_is_not_guessed(self):
        self.payload["reference"]["model"] = "unknown"
        with self.assertRaisesRegex(ValueError, "Unsupported storage reference model"):
            exports.make_structure(self.payload)

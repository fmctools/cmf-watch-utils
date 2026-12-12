from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PREPARE = Path(__file__).resolve().parents[1] / "emulator/wp1/prepare.py"


class FixtureGuards(unittest.TestCase):
    def invoke(self, image, output, *options):
        return subprocess.run(
            [sys.executable, "-O", str(PREPARE), "--image", str(image), "--output", str(output), *options],
            capture_output=True, text=True, timeout=15,
        )

    def test_rejects_unknown_firmware_without_creating_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / "unknown.bin"
            image.write_bytes(b"not a supported firmware")
            output = root / "new-parent/fixture"
            result = self.invoke(image, output)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Only the verified stock WP1", result.stderr)
            self.assertFalse(output.parent.exists())
            self.assertEqual(image.read_bytes(), b"not a supported firmware")

    def test_existing_fixture_is_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "fixture"
            output.mkdir()
            saved = output / "nor.bin"
            saved.write_bytes(b"existing guest state")
            result = self.invoke(root / "missing.bin", output)
            self.assertEqual(result.returncode, 2)
            self.assertIn("existing fixtures are never overwritten", result.stderr)
            self.assertEqual(saved.read_bytes(), b"existing guest state")
            self.assertEqual(list(output.iterdir()), [saved])

    def test_rejects_out_of_bounds_writable_capacity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "fixture"
            for capacity in (0, 15):
                with self.subTest(capacity=capacity):
                    result = self.invoke(root / "missing.bin", output,
                                         "--writable-mib", str(capacity))
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("--writable-mib", result.stderr)
                    self.assertFalse(output.exists())

    def test_missing_image_has_actionable_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = self.invoke(root / "missing.bin", root / "fixture")
            self.assertEqual(result.returncode, 2)
            self.assertIn("Cannot read firmware", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse((root / "fixture").exists())


if __name__ == "__main__":
    unittest.main()

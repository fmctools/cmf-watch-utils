import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('version_wp1', Path(__file__).resolve().parents[1] / 'emulator/web/version_wp1.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class VersionedAssets(unittest.TestCase):
    def fixture(self, root):
        page = root / 'emulator/watch-pro'
        (page / 'fixtures').mkdir(parents=True)
        (page / 'runtime').mkdir()
        (page / 'fixtures/manifest.json').write_text(json.dumps({'initialization': {'verifiedBootWithoutSetupReboot': True}}))
        (page / 'fixtures/nor.bin').write_bytes(b'nor')
        (page / 'runtime/qemu-system-arm.wasm').write_bytes(b'wasm')
        (page / 'index.html').write_text(' '.join(f'"./{n}"' for n in ('wp1.mjs', 'style.css', 'wp1.css')))
        for name in ('wp1.mjs', 'wp1.css', 'style.css', 'isolation-worker.js', 'favicon.svg'):
            (page / name).write_text(name)
        return page

    def test_bundle_is_complete_and_worker_scope_stays_at_page(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); page = self.fixture(root)
            bundle = module.version_assets(root)
            self.assertEqual((page / bundle / 'fixtures/nor.bin').read_bytes(), b'nor')
            self.assertTrue((page / bundle / 'runtime/qemu-system-arm.wasm').is_file())
            self.assertTrue((page / 'isolation-worker.js').is_file())
            self.assertTrue((page / 'favicon.svg').is_file())
            self.assertFalse((page / 'wp1.mjs').exists())
            self.assertIn(f'"./{bundle}/wp1.mjs"', (page / 'index.html').read_text())
            self.assertFalse((page / 'fixtures').exists())

    def test_fixture_changes_get_different_urls(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.fixture(Path(a)); page = self.fixture(Path(b))
            (page / 'fixtures/nor.bin').write_bytes(b'new nor')
            self.assertNotEqual(module.version_assets(Path(a)), module.version_assets(Path(b)))

    def test_reject_uninitialized_input_without_moving_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); page = self.fixture(root)
            (page / 'fixtures/manifest.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'Initialize'):
                module.version_assets(root)
            self.assertTrue((page / 'wp1.mjs').is_file())


if __name__ == '__main__':
    unittest.main()

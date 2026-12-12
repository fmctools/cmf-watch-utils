import importlib.util
from html.parser import HTMLParser
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('web_page', ROOT / 'emulator/web/page.py')
page = importlib.util.module_from_spec(spec)
spec.loader.exec_module(page)

class Elements(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.elements = {}
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if 'id' in data:
            if data['id'] in self.elements:
                raise AssertionError('Duplicate ID: ' + data['id'])
            self.elements[data['id']] = (tag, data)

class SharedWP1Page(unittest.TestCase):
    def test_shared_shell_and_model_geometry(self):
        html = page.render_page('wp1-stock', model_selector=True)
        elements = Elements(html).elements
        for item in ['fullscreen', 'start', 'stop', 'capture', 'crown', 'log', 'motor-log', 'copy-log', 'save-log', 'status', 'notification', 'orientation-pad']:
            self.assertIn(item, elements)
        for css in ['workspace', 'control-strip', 'side-panels', 'diagnostics']:
            self.assertIn('class="' + css + '"', html)
        self.assertEqual(elements['panel'][1]['width'], '410')
        self.assertEqual(elements['panel'][1]['height'], '502')
        self.assertIn('Press side button', elements['crown'][1]['aria-label'])
        self.assertIn('Firmware 11.0.0.57', html)
        self.assertNotIn('wp1-controls', html)
        self.assertNotIn('Stock language selection and pairing are the current boundary', html)

    def test_unverified_controls_hidden_and_no_raw_form(self):
        html = page.render_page('wp1-stock')
        elements = Elements(html).elements
        for item in ['light-controls', 'gyro-controls', 'apps-profile', 'raw-applications']:
            self.assertIn('hidden', elements[item][1])
        self.assertNotIn('sensor-fields', elements)
        self.assertNotIn('optical-clear-events', html)
        self.assertIn('/devices/cmf-watch-pro/emulator/#browser-controls-and-downloads', html)
        self.assertNotIn('gpio', html.lower())
        self.assertEqual(elements['battery'][1]['min'], '0')
        self.assertEqual(elements['battery'][1]['max'], '100')
        for item in ['fmc-firmware-catalog', 'face-catalog', 'watch-face-upload', 'cache-downloads', 'persist-watch', 'share-session']:
            self.assertNotIn('hidden', elements[item][1])

    def test_frame_options_use_existing_selector(self):
        html = page.render_page('wp1-stock', ('data-frames-ready',))
        self.assertIn('data-frames-ready', html)
        self.assertNotIn('<label class="frame-color" hidden>', html)
        for color in ['dark-grey', 'ash-grey', 'silver', 'orange']:
            self.assertIn(f'<option value="{color}">', html)
        self.assertIn('id="frame-file"', html)
        self.assertIn('id="show-frame"', html)
        self.assertIn('id="capture-frame"', html)

    def test_existing_models_keep_existing_runtime_and_geometry(self):
        for model, name in [('wp2-stock','Watch Pro 2'), ('wp3-stock','Watch 3 Pro')]:
            html = page.render_page(model, model_selector=True)
            self.assertIn('<script type="module" src="./watch.js">', html)
            self.assertIn(name, html)
            self.assertEqual(Elements(html).elements['panel'][1]['width'], '466')
            self.assertNotIn('wp1.css', html)
            self.assertIn('href="../watch-pro/"', html)

if __name__ == '__main__':
    unittest.main()

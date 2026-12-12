from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent
ROUTES = {"wp2-stock": "watch-pro-2", "wp3-stock": "watch-pro-3"}
OG_IMAGES = {"wp2-stock": "og-watch-emulator.png", "wp3-stock": "og-watch-3-pro.png"}
FRAME_FILES = {
    "wp2-stock": ("dark-grey.png", "light-grey.png", "blue.png", "orange.png"),
    "wp3-stock": ("dark-grey.png", "light-grey.png", "light-green.webp", "orange.png"),
}


def render_page(profile, attributes=(), *, model_selector=False):
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    if profile == "wp1-stock":
        return render_wp1_page(html, attributes, model_selector)
    if profile == "wp3-stock":
        attributes = (*attributes, 'data-model="wp3"')
        html = html.replace("Watch Pro 2", "Watch 3 Pro")
        html = html.replace("/emulator/watch-pro-2/", "/emulator/watch-pro-3/")
        html = html.replace('<option value="blue">Blue</option>',
                            '<option value="light-green" data-format="webp">Light Green</option>')
        html = html.replace('<option value="orange">Orange</option>',
                            '<option value="orange" selected>Orange</option>')
        html = html.replace('          <option value="bad-apple">Bad Apple</option>\n', '')
        html = html.replace("Watch 3 Pro AOTA package.", "Watch 3 Pro AOTA package with application and SDFS resources.")
        html = html.replace("Replaces Activity Mood", "Replaces Duskscape")
        html = html.replace("og-watch-emulator.png", OG_IMAGES[profile])
        html = html.replace("CMF Watch 3 Pro with a green dot-matrix watch face beside the words CMF Watch Emulator.",
                            "CMF Watch 3 Pro with an orange strap and analog watch face beside the words CMF Watch Emulator.")
    if model_selector:
        current = "Watch 3 Pro" if profile == "wp3-stock" else "Watch Pro 2"
        alternate = "wp2-stock" if profile == "wp3-stock" else "wp3-stock"
        other = "Watch Pro 2" if alternate == "wp2-stock" else "Watch 3 Pro"
        selector = (f'<div class="model-picker"><h1><button type="button" id="model-toggle" '
                    f'aria-controls="model-list" aria-expanded="false">{current}<svg viewBox="0 0 16 16" aria-hidden="true">'
                    '<path d="m4 6 4 4 4-4"/></svg></button></h1>'
                    '<nav id="model-list" hidden aria-label="Watch models">'
                    f'<a href="../{ROUTES[profile]}/" aria-current="page">{current}</a>'
                    f'<a href="../{ROUTES[alternate]}/">{other}</a>'
                    '<a href="../watch-pro/">Watch Pro</a></nav></div>')
        html = html.replace(f"<h1>{current}</h1>", selector)
    if attributes:
        html = html.replace("<body>", f"<body {' '.join(attributes)}>", 1)
    return html


def render_wp1_page(html, attributes, model_selector):
    html = html.replace("Watch Pro 2", "Watch Pro").replace("watch-pro-2/", "watch-pro/")
    html = html.replace('width="466" height="466"', 'width="410" height="502"')
    html = html.replace('Firmware 1.0.0.73', 'Firmware 11.0.0.57')
    html = html.replace('Explore stock firmware, preview watch faces, test custom builds and simulate device inputs.',
                        'Explore stock firmware and simulate supported device inputs.')
    html = re.sub(r'<meta property="og:image[^>]*>\n', '', html)
    html = re.sub(r'      <small><a[^>]+>Test an OTA update on desktop</a>.*?</small>\n', '', html)
    html = html.replace('src="./watch.js"', 'src="./wp1.mjs"')
    html = html.replace('</head>', '<link rel="stylesheet" href="./wp1.css">\n</head>')
    html = html.replace('<body>', '<body ' + ' '.join((*attributes, 'data-model="wp1"')) + '>')
    html = html.replace('aria-label="Press crown" title="Press crown (Space)"',
                        'aria-label="Press side button" title="Press side button (Space)"')
    for identifier in ("watch-sound", "storage-status", "protect-storage", "protect-storage-help", "storage-usage", "clear-downloads", "clear-watch-storage", "vibration-control", "health-controls", "light-controls",
                       "gyro-controls", "share-session", "apply-boot", "fmc-firmware-catalog", "apps-profile",
                       "firmware-package", "raw-applications", "face-catalog", "watch-face-upload",
                       "advanced-boot-files", "display-demo-guide", "bad-apple-guide"):
        html = re.sub(r'(<[a-z][^>]*\bid="' + identifier + r'"[^>]*)(>)',
                      lambda m: m[0] if re.search(r'\bhidden\b', m[1]) else m[1] + ' hidden>', html)
    html = html.replace('<div class="roller">', '<div class="roller" hidden>')
    html = re.sub(r'(<select id="frame-color">).*?(</select>)',
                  r'\1<option value="dark-grey">Dark Grey</option><option value="ash-grey">Ash Grey</option><option value="silver">Silver</option><option value="orange">Orange</option>\2', html, flags=re.S)
    if 'data-frames-ready' not in attributes:
        html = html.replace('<label class="frame-color">', '<label class="frame-color" hidden>')
    for identifier in ("watch-sound", "cache-downloads", "persist-watch"):
        html = re.sub(r'(<label[^>]*)(>\s*<input[^>]*\bid="' + identifier + r'"[^>]*>.*?</label>)',
                      r'\1 hidden\2', html, flags=re.S)
    html = re.sub(r'(<div class="panel-actions")(><button id="save-watch-storage".*?</div>)',
                  r'\1 hidden\2', html, flags=re.S)
    html = re.sub(r'\s*<small>Saves this watch.*?</small>', '', html, flags=re.S)
    html = re.sub(r'\s*<small>Clearing watch storage.*?</small>', '', html, flags=re.S)
    html = html.replace('id="battery-label">Battery level', 'id="battery-label">Battery voltage')
    html = html.replace('for="battery">69%', 'for="battery">4.10 V')
    html = html.replace('id="battery" type="range" min="0" max="100" value="69"',
                        'id="battery" type="range" min="2500" max="4500" step="10" value="4100"')
    html = html.replace('id="boot-presets" class="field" hidden', 'id="boot-presets" class="field"')
    html = re.sub(r'(<select id="boot-preset">).*?(</select>)',
                  r'\1<option value="stock">Stock firmware · 11.0.0.57</option>\2', html, flags=re.S)
    html = html.replace('<option value="stock">Stock firmware · 11.0.0.57</option>',
                        '<option value="stock">Stock firmware · 11.0.0.57</option>'
                        + ('<option value="apps">Apps firmware · experimental</option>' if 'data-apps-ready' in attributes else '')
                        + '<option value="custom">Custom firmware</option>')
    html = html.replace('id="apply-boot" type="button" hidden', 'id="apply-boot" type="button"')
    html = html.replace('accept=".wp2app" multiple aria-label="Add app packages"',
                        'accept=".wp2app" multiple aria-label="Add Watch Pro canvas packages"')
    if model_selector:
        html = html.replace('<h1>Watch Pro</h1>', '<div class="model-picker"><h1><button type="button" id="model-toggle" aria-controls="model-list" aria-expanded="false">Watch Pro<svg viewBox="0 0 16 16" aria-hidden="true"><path d="m4 6 4 4 4-4"/></svg></button></h1><nav id="model-list" hidden aria-label="Watch models"><a href="../watch-pro/" aria-current="page">Watch Pro</a><a href="../watch-pro-2/">Watch Pro 2</a><a href="../watch-pro-3/">Watch 3 Pro</a></nav></div>')
    return html

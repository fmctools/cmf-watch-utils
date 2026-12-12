import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil


def version_assets(site):
    page = Path(site) / 'emulator/watch-pro'
    manifest = json.loads((page / 'fixtures/manifest.json').read_text(encoding='utf-8'))
    if not manifest.get('initialization', {}).get('verifiedBootWithoutSetupReboot'):
        raise ValueError('Initialize and verify stock storage before publishing assets')
    if (page / 'assets').exists():
        raise ValueError('WP1 assets are already versioned')
    html = (page / 'index.html').read_text(encoding='utf-8')
    names = ('wp1.mjs', 'style.css', 'wp1.css')
    if any(f'"./{name}"' not in html for name in names):
        raise ValueError('WP1 page does not reference the expected local assets')
    sources = sorted(p for p in page.rglob('*') if p.is_file() and p.name not in ('index.html', 'isolation-worker.js', 'favicon.svg'))
    digest = sha256()
    for source in sources:
        digest.update(source.relative_to(page).as_posix().encode() + b'\0')
        with source.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(chunk)
    relative = 'assets/' + digest.hexdigest()[:16]
    destination = page / relative
    for source in sources:
        target = destination / source.relative_to(page)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(source, target)
    for directory in ('fixtures', 'runtime', 'frames'):
        folder = page / directory
        if folder.exists():
            folder.rmdir()
    for name in names:
        html = html.replace(f'"./{name}"', f'"./{relative}/{name}"')
    (page / 'index.html').write_text(html, encoding='utf-8')
    return relative


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Publish a verified WP1 browser image as one content-versioned bundle')
    parser.add_argument('site', type=Path)
    print(version_assets(parser.parse_args().site))

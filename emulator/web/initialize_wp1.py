import argparse
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import struct
from threading import Thread
import time
import zlib

PREVIEW_SHA256 = '206717b2b31aa92e553b1270cc5ac70258e7edbb4a193079a64f6b86c9753038'
SOURCE_SHA256 = 'bc8a19964dad07841e58f6e82052b449151d6efb35759705b015a625c5427bcd'
WRITABLE = {'nvram_fa', 'nvram_us', 'dstorage', 'runtimel', 'udisk'}


def partitions(image):
    if len(image) != 32 * 1024**2:
        raise ValueError('Expected a synthetic 32 MiB WP1 NOR image')
    table = image[4096:4840]
    if table[:4] != b'ACPT' or struct.unpack_from('<H', table, 6)[0] != 744 or zlib.crc32(table[:740]) != struct.unpack_from('<I', table, 740)[0]:
        raise ValueError('Invalid WP1 partition table')
    count = struct.unpack_from('<H', table, 8)[0]
    if not 1 <= count <= 30:
        raise ValueError('Invalid WP1 partition count')
    result = []
    for index in range(count):
        at = 16 + 24 * index
        name = table[at:at + 8].split(b'\0')[0].decode('ascii')
        offset, size = struct.unpack_from('<II', table, at + 12)
        if not size or offset + size > len(image) or any(offset < p[1] + p[2] and offset + size > p[1] for p in result):
            raise ValueError('Invalid or overlapping WP1 partitions')
        result.append((name, offset, size))
    return result


def initialized_image(source, captured):
    layout = partitions(source)
    if len(captured) != len(source):
        raise ValueError('Incomplete initialized NOR snapshot')
    result = bytearray(captured)
    for name, offset, size in layout:
        if name in {'fw0_sys', 'fw0_temp'}:
            result[offset:offset + size] = source[offset:offset + size]
    cursor, changes = 0, []
    for name, offset, size in sorted((p for p in layout if p[0] in WRITABLE), key=lambda p: p[1]):
        if result[cursor:offset] != source[cursor:offset]:
            raise ValueError('Initialization changed firmware, resources or partition metadata')
        changed = sum(a != b for a, b in zip(source[offset:offset + size], result[offset:offset + size]))
        if changed:
            changes.append({'partition': name, 'offset': offset, 'bytes': size, 'changedBytes': changed})
        cursor = offset + size
    if result[cursor:] != source[cursor:]:
        raise ValueError('Initialization changed data outside writable partitions')
    if not any(p['partition'] in {'nvram_fa', 'nvram_us'} for p in changes):
        raise ValueError('Stock settings were not initialized')
    return bytes(result), changes


BOOT = """async initialized => {
    const base = '/emulator/watch-pro/';
    const names = ['nor.bin', 'app.bin', 'probe-rom.bin'];
    const files = await Promise.all(names.map(async name => {
        const url = initialized && name === 'nor.bin' ? '/__initialized_nor.bin' : base + 'fixtures/' + name;
        const response = await fetch(url);
        if (!response.ok) throw Error('Missing initializer input: ' + name);
        return new Uint8Array(await response.arrayBuffer());
    }));
    const script = new URL(base + 'runtime/qemu-system-arm.js', location.href).href;
    const {default: createQemu} = await import(script);
    globalThis.initializerRuntime = await createQemu({
        mainScriptUrlOrBlob: script,
        locateFile: name => new URL(base + 'runtime/' + name, location.href).href,
        onAbort: reason => { globalThis.initializerError = String(reason); },
        onExit: code => { globalThis.initializerError = 'QEMU exited: ' + code; },
        arguments: ['-M', 'wp1-startup-probe', '-L', '/watch', '-bios', '/watch/nor.bin',
            '-kernel', '/watch/app.bin', '-display', 'none', '-monitor', 'none',
            '-chardev', 'ringbuf,id=wp1-web-uart,size=65536', '-serial', 'chardev:wp1-web-uart',
            '-icount', 'shift=3,align=off'],
        preRun: [module => {
            module.FS.mkdir('/watch');
            names.forEach((name, i) => module.FS.writeFile('/watch/' + name, files[i]));
            module.FS.writeFile('/watch/input.txt', 'power 69 0\\n');
            Object.assign(module.ENV, {QEMU_WP1_INPUT: '/watch/input.txt', QEMU_WP1_UART_LOG: '/watch/uart.log'});
        }]
    });
}"""


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
        self.send_header('Cross-Origin-Embedder-Policy', 'require-corp')
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_GET(self):
        if self.path == '/__initialize.html':
            payload, mime = b'<!doctype html><title>WP1 fixture initialization</title>', 'text/html'
        elif self.path == '/__initialized_nor.bin' and self.server.candidate is not None:
            payload, mime = self.server.candidate, 'application/octet-stream'
        else:
            return super().do_GET()
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        if self.path != '/__capture' or self.headers.get('Origin') != f'http://127.0.0.1:{self.server.server_port}':
            self.send_error(403)
            return
        if self.headers.get('Content-Length') != str(32 * 1024**2):
            self.send_error(400)
            return
        self.connection.settimeout(30)
        payload = self.rfile.read(32 * 1024**2)
        if len(payload) != 32 * 1024**2:
            self.send_error(400)
            return
        self.server.capture = payload
        self.send_response(204)
        self.end_headers()


def initialize(site, channel='chrome', timeout=600000):
    from playwright.sync_api import sync_playwright, TimeoutError as BrowserTimeout
    site = Path(site).resolve()
    fixtures = site / 'emulator/watch-pro/fixtures'
    manifest_path = fixtures / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest.get('machine') != 'wp1-startup-probe' or manifest.get('initialization'):
        raise ValueError('Stage a fresh WP1 stock preview before initialization')
    for name in ['nor.bin', 'app.bin', 'probe-rom.bin']:
        data = (fixtures / name).read_bytes()
        if manifest['files'][name] != {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}:
            raise ValueError('Fixture integrity check failed: ' + name)
    if hashlib.sha256((fixtures / 'app.bin').read_bytes()).hexdigest() != PREVIEW_SHA256:
        raise ValueError('Initialization requires the pinned stock WP1 UI preview')
    source = (fixtures / 'nor.bin').read_bytes()
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError('Use the pinned stock fixture prepared with --writable-mib 4 --format-writable')
    layout = partitions(source)
    for name, offset, size in layout:
        if name.startswith('nvram_') and source[offset:offset + size] != b'\xff' * size:
            raise ValueError('Initialization accepts only fresh virtual settings, not an existing capture or save')
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(site)))
    server.candidate = server.capture = None
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    report = {'schemaVersion': 1, 'firmware': '11.0.0.57', 'sourceSha256': hashlib.sha256(source).hexdigest()}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel=channel)
            try:
                for warmed in [False, True]:
                    print('Verifying initialized WP1 boot...' if warmed else 'Initializing stock WP1 storage once during preparation...', flush=True)
                    context = browser.new_context()
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(f'http://127.0.0.1:{server.server_port}/__initialize.html')
                    started = time.monotonic()
                    page.evaluate(f'() => {{ ({BOOT})({str(warmed).lower()}).catch(e => globalThis.initializerError = String(e)); }}')
                    deadline = time.monotonic() + timeout / 1000
                    while True:
                        try:
                            page.wait_for_function(r"""() => {
                                if (globalThis.initializerError) throw Error(globalThis.initializerError);
                                const f = globalThis.initializerRuntime?.FS;
                                if (!f) return false;
                                let log; try { log = f.readFile('/watch/uart.log', {encoding:'utf8'}); } catch { return false; }
                                if (/ZEPHYR FATAL|ASSERTION FAIL|HARD FAULT/.test(log)) throw Error('Stock initialization failed');
                                globalThis.initializerProgress = {
                                    uartBytes: log.length,
                                    boots: (log.match(/Booting Zephyr/g) || []).length,
                                    reboots: (log.match(/system reboot, type/g) || []).length,
                                    launcher: log.includes('default_app: launcher'),
                                    capacities: [...log.matchAll(/capacity st:(\d+)/g)].map(m => Number(m[1]))
                                };
                                return initializerProgress.launcher && initializerProgress.capacities.includes(69);
                            }""", polling=1000, timeout=min(15000, max(1, (deadline - time.monotonic()) * 1000)))
                            break
                        except BrowserTimeout:
                            progress = page.evaluate('globalThis.initializerProgress || {}')
                            print('Stock initialization progress: ' + json.dumps(progress), flush=True)
                            if time.monotonic() >= deadline:
                                raise RuntimeError('Stock initialization exceeded its build timeout: ' + json.dumps(progress))
                    log = page.evaluate("initializerRuntime.FS.readFile('/watch/uart.log', {encoding:'utf8'})")
                    reboots = log.count('system reboot, type')
                    if warmed and reboots:
                        raise ValueError('Initialized stock storage still requests a setup reboot')
                    if errors:
                        raise ValueError('Initializer browser errors: ' + '; '.join(errors))
                    report['validationBoot' if warmed else 'initialBoot'] = {'seconds': round(time.monotonic() - started, 3), 'reboots': reboots, 'ready': True}
                    if not warmed:
                        page.evaluate("""() => {
                            const f = initializerRuntime.FS, stream = f.open('/watch/input.txt','a');
                            const bytes = new TextEncoder().encode('snapshot 1\\n');
                            try { f.write(stream,bytes,0,bytes.length); } finally { f.close(stream); }
                        }""")
                        page.wait_for_function("""() => {
                            try { return initializerRuntime.FS.readFile('/watch/storage.ack',{encoding:'utf8'}) === '1 ok'; }
                            catch { return false; }
                        }""", timeout=30000)
                        page.evaluate("""async () => {
                            const response = await fetch('/__capture',{method:'POST',body:initializerRuntime.FS.readFile('/watch/storage.nor')});
                            if (!response.ok) throw Error('Snapshot export failed');
                        }""")
                        server.candidate, report['changedPartitions'] = initialized_image(source, server.capture)
                    context.close()
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    report['sha256'] = hashlib.sha256(server.candidate).hexdigest()
    manifest['files']['nor.bin'] = {'bytes': len(server.candidate), 'sha256': report['sha256']}
    manifest['initialization'] = {'firmware': '11.0.0.57', 'verifiedBootWithoutSetupReboot': True}
    (fixtures / 'nor.bin').write_bytes(server.candidate)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    (fixtures / 'initialization.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('WP1 storage initialized and verified; firmware and resources preserved.', flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Initialize fresh WP1 browser fixtures using stock firmware, then verify a boot without the setup reboot')
    parser.add_argument('site', type=Path)
    parser.add_argument('--channel', default='chrome')
    args = parser.parse_args()
    initialize(args.site, args.channel)

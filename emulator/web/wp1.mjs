const $ = id => document.getElementById(id);
const panel = $('panel');
const context = panel.getContext('2d', {alpha: false});
const pixels = context.createImageData(410, 502);
const header = 'P6\n410 502\n255\n';
let runtime, poll, started = false, pointer, touchPoint = [0, 0];
const fields = [
  ['accel-x-mg', 'Acceleration X (mg)', -16000, 16000, 0],
  ['accel-y-mg', 'Acceleration Y (mg)', -16000, 16000, 0],
  ['accel-z-mg', 'Acceleration Z (mg)', -16000, 16000, 1000],
  ['battery-mv', 'Battery (mV)', 2500, 4500, 4100],
  ['charger-present', 'Charger connected (0/1)', 0, 1, 0],
  ['charge-current-ma', 'Charge current (mA)', 0, 256, 0],
  ['ntc-adc', 'NTC raw ADC', 0, 16383, 6000],
  ['soc-temperature-adc', 'SoC temperature raw ADC', 0, 4095, 2504],
  ['mic-amplitude', 'Synthetic microphone amplitude', 0, 32767, 0],
  ['optical-ppg0', 'Optical PPG0 sample', 0, 4095, 0],
  ['optical-ppg1', 'Optical PPG1 sample', 0, 4095, 0],
  ['optical-proximity', 'Optical proximity', 0, 255, 0],
  ['optical-bio', 'Optical BIO sample', 0, 65535, 0],
  ['optical-revision', 'Experimental optical revision (-1 absent)', -1, 255, -1],
  ['optical-clear-events', 'Experimental optical event clearing (0/1)', 0, 1, 0],
  ['gps-latitude-e7', 'GPS latitude (degrees × 10000000)', -900000000, 900000000, 125666667],
  ['gps-longitude-e7', 'GPS longitude (degrees × 10000000)', -1800000000, 1800000000, 452000000],
  ['gps-altitude-m', 'GPS altitude (m)', -1000, 100000, 12],
  ['gps-fix', 'GPS fix valid (0/1)', 0, 1, 1],
];
for (const [id, title, min, max, value] of fields) {
  const label = document.createElement('label');
  label.textContent = title;
  const input = document.createElement('input');
  Object.assign(input, {id, type: 'number', min, max, step: 1, value, required: true});
  label.append(input);
  $('sensor-fields').append(label);
}
$('model').onchange = () => location.assign(`../${$('model').value}/`);
function input(line) {
  if (!runtime || !started) return;
  const fs = runtime.FS;
  const size = fs.stat('/watch/input.txt').size;
  if (size > 65536) {
    try {
      const ack = Number(fs.readFile('/watch/input.txt.ack', {encoding: 'utf8'}));
      if (ack === size) fs.writeFile('/watch/input.txt', '');
    } catch {}
  }
  const stream = fs.open('/watch/input.txt', 'a');
  const bytes = new TextEncoder().encode(line + '\n');
  try { runtime.FS.write(stream, bytes, 0, bytes.length); }
  finally { runtime.FS.close(stream); }
}
function point(event) {
  const rect = panel.getBoundingClientRect();
  return [Math.max(0, Math.min(409, Math.round((event.clientX - rect.left) * 409 / rect.width))),
    Math.max(0, Math.min(501, Math.round((event.clientY - rect.top) * 501 / rect.height)))];
}
panel.onpointerdown = event => {
  if (!started || pointer !== undefined) return;
  pointer = event.pointerId;
  panel.setPointerCapture(pointer);
  panel.focus();
  touchPoint = point(event);
  input(`touch ${touchPoint.join(' ')} 1`);
};
panel.onpointermove = event => {
  if (event.pointerId === pointer) { touchPoint = point(event); input(`touch ${touchPoint.join(' ')} 1`); }
};
function release(event) {
  if (event.pointerId !== pointer) return;
  input(`touch ${touchPoint.join(' ')} 0`);
  pointer = undefined;
}
panel.onpointerup = release;
panel.onpointercancel = release;
panel.onlostpointercapture = release;
$('button').onpointerdown = event => {
  if (!started) return;
  $('button').setPointerCapture(event.pointerId);
  input('button 1');
};
$('button').onpointerup = $('button').onpointercancel = $('button').onlostpointercapture = () => input('button 0');
for (const element of [panel, $('button')]) {
  element.onkeydown = event => {
    if (event.code === 'Space') { event.preventDefault(); if (!event.repeat) input('button 1'); }
  };
  element.onkeyup = event => {
    if (event.code === 'Space') { event.preventDefault(); input('button 0'); }
  };
}
window.addEventListener('blur', () => { input('button 0'); if (pointer !== undefined) input('touch 0 0 0'); pointer = undefined; });
$('sensors').onsubmit = event => {
  event.preventDefault();
  if (!$('sensors').reportValidity()) return;
  for (const [id] of fields) input(`sensor ${id} ${$(id).valueAsNumber}`);
  $('status').textContent = 'Synthetic inputs sent. Stock drivers may filter or ignore them.';
};
function stopped(message) {
  started = false;
  clearInterval(poll);
  for (const id of ['button', 'capture', 'apply']) $(id).disabled = true;
  $('start').disabled = false;
  $('start').textContent = 'Retry';
  $('status').textContent = message;
}
function update() {
  if (!runtime) return;
  try {
    const data = runtime.FS.readFile('/watch/frame.ppm');
    if (data.length === header.length + 410 * 502 * 3 &&
        [...header].every((c, i) => data[i] === c.charCodeAt(0))) {
      for (let i = 0, source = header.length; i < pixels.data.length; i += 4, source += 3) {
        pixels.data[i] = data[source]; pixels.data[i + 1] = data[source + 1];
        pixels.data[i + 2] = data[source + 2]; pixels.data[i + 3] = 255;
      }
      context.putImageData(pixels, 0, 0);
    }
  } catch {}
  try {
    const fs = runtime.FS;
    const size = fs.stat('/watch/uart.log').size;
    const stream = fs.open('/watch/uart.log', 'r');
    const bytes = new Uint8Array(Math.min(size, 100000));
    try { fs.read(stream, bytes, 0, bytes.length, size - bytes.length); }
    finally { fs.close(stream); }
    $('log').textContent = new TextDecoder().decode(bytes);

  } catch {}
}
$('stop').onclick = () => location.reload();
$('capture').onclick = () => panel.toBlob(blob => {
  if (!blob) return;
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url; anchor.download = 'watch-pro.png'; anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
$('start').onclick = async () => {
  if (runtime) { location.reload(); return; }
  $('start').disabled = true;
  $('stop').disabled = false;
  $('status').textContent = 'Loading local WP1 runtime and synthetic flash…';
  try {
    if (!crossOriginIsolated || typeof SharedArrayBuffer === 'undefined') throw Error('Serve this page with emulator/web/serve.py for cross-origin isolation.');
    const profile = await fetch('./runtime/build-profile.json').then(response => {
      if (!response.ok) throw Error('Missing WP1 runtime build-profile.json. Build locally with --experimental-wp1.');
      return response.json();
    });
    if (profile.machine !== 'wp1-startup-probe') throw Error('This runtime was not built for experimental WP1.');
    const manifestResponse = await fetch('./fixtures/manifest.json');
    if (!manifestResponse.ok) throw Error('Missing local fixture manifest.');
    const manifest = await manifestResponse.json();
    if (manifest.machine !== 'wp1-startup-probe') throw Error('Incorrect fixture machine.');
    const files = await Promise.all(['nor.bin', 'app.bin', 'probe-rom.bin'].map(async name => {
      const response = await fetch(`./fixtures/${name}`);
      if (!response.ok) throw Error(`Missing local fixture: ${name}`);
      const data = new Uint8Array(await response.arrayBuffer());
      const expected = manifest.files?.[name];
      const hash = [...new Uint8Array(await crypto.subtle.digest('SHA-256', data))].map(byte => byte.toString(16).padStart(2, '0')).join('');
      if (!expected || data.length !== expected.bytes || hash !== expected.sha256) throw Error(`Fixture integrity check failed: ${name}`);
      return [name, data];
    }));
    const scriptURL = new URL('./runtime/qemu-system-arm.js', import.meta.url).href;
    const {default: createQemu} = await import(scriptURL);
    runtime = await createQemu({
      mainScriptUrlOrBlob: scriptURL,
      locateFile: name => new URL(`./runtime/${name}`, import.meta.url).href,
      print: line => { $('log').textContent = ($('log').textContent + '\n' + line).slice(-100000); },
      printErr: line => { $('log').textContent = ($('log').textContent + '\n' + line).slice(-100000); },
      onAbort: reason => stopped(`Runtime aborted: ${reason}`),
      onExit: code => stopped(`Runtime exited (${code}).`),
      arguments: ['-M', 'wp1-startup-probe', '-L', '/watch', '-bios', '/watch/nor.bin',
        '-kernel', '/watch/app.bin', '-display', 'none', '-monitor', 'none',
        '-chardev', 'ringbuf,id=wp1-web-uart,size=65536', '-serial', 'chardev:wp1-web-uart', '-icount', 'shift=3,align=off'],
      preRun: [module => {
        module.FS.mkdir('/watch');
        for (const [name, data] of files) module.FS.writeFile(`/watch/${name}`, data);
        module.FS.writeFile('/watch/input.txt', '');
        Object.assign(module.ENV, {QEMU_WP1_FRAME: '/watch/frame.ppm', QEMU_WP1_INPUT: '/watch/input.txt', QEMU_WP1_UART_LOG: '/watch/uart.log'});
      }],
    });
    started = true;
    for (const id of ['button', 'capture', 'apply']) $(id).disabled = false;
    $('status').textContent = 'Running experimental WP1 onboarding. Initial storage setup may reboot the guest.';
    poll = setInterval(update, 66);
    setTimeout(() => { if (started) input(`time ${Math.floor(Date.now() / 1000)} ${-new Date().getTimezoneOffset() * 60}`); }, 8000);
  } catch (error) { stopped(error.message); }
};

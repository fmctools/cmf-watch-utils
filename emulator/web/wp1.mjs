import {prepareHostedIsolation} from './hosted-isolation.mjs';
import {geometry, screenPath} from './wp1-geometry.mjs';
import {setupFrame} from './frame.mjs';
import {preferences, restoreSettings, saveSettings, setPreference, saveBootDraft, takeBootDraft} from './persistence.mjs';
import {setupWp1Apps} from './wp1-app-picker.mjs';
import {installWp1Apps, validateWp1Image, validateWp1Loader} from './wp1-app-storage.mjs';
const $ = id => document.getElementById(id);
const panel = $('panel');
const context = panel.getContext('2d', {alpha: false});
const pixels = context.createImageData(410, 502);
const header = 'P6\n410 502\n255\n';
let runtime, poll, started = false, booting = false, pointer, touchPoint = [0, 0];
const settings = document.querySelector('.advanced');
const frame = setupFrame({allowBuiltIn: document.body.hasAttribute('data-frames-ready')});
restoreSettings('wp1', settings);
$('remember-settings').checked = preferences().remember !== false;
settings.addEventListener('change', () => saveSettings('wp1', settings));
$('remember-settings').onchange = event => setPreference('remember', event.target.checked);
$('clear-settings').onclick = () => { setPreference('wp1', {}); status('Remembered Watch Pro settings cleared.'); };
const bootPreset = $('boot-preset');
const appPicker = setupWp1Apps(status, selectionChanged);
const appFile = $('app-file');
const loaderFile = $('apps-loader-file');
const applyBoot = $('apply-boot');
for (const row of document.querySelectorAll('#apps-profile [data-apps-override]')) row.hidden = true;
$('apps-catalog').closest('.field').hidden = true;
loaderFile.closest('[data-apps-override]').hidden = false;
$('sdfs-file').closest('.field').hidden = true;
for (const hint of $('raw-applications').querySelectorAll('small')) hint.hidden = true;
const appHint = appFile.closest('.field').querySelector('small');
if (appHint) { appHint.hidden = false; appHint.textContent = 'Choose an extracted Watch Pro app.bin image, not a complete firmware update package.'; }
$('apps-firmware-selection').value = 'Stock 11.0.0.57 with Apps';
$('apps-loader-selection').value = 'Watch Pro canvas API 1.0';
function bootOptions() {
  $('apps-profile').hidden = bootPreset.value !== 'apps';
  $('raw-applications').hidden = bootPreset.value !== 'custom';
  applyBoot.textContent = runtime ? 'Apply and restart' : 'Boot selection';
}
function selectionChanged() {
  bootOptions();
  if (runtime) status('Selection changed. Choose Apply and restart to use it.');
}
bootPreset.onchange = selectionChanged;
function showAppFile() {
  const file = appFile.files[0], row = appFile.closest('.file-row');
  row.querySelector('.file-name').textContent = file?.name || 'Select file';
  row.querySelector('.clear-file').hidden = !file;
  selectionChanged();
}
appFile.onchange = showAppFile;
appFile.closest('.file-row').querySelector('.clear-file').onclick = () => { appFile.value = ''; showAppFile(); };
function showLoaderFile() {
  const file = loaderFile.files[0], row = loaderFile.closest('.file-row');
  row.querySelector('.file-name').textContent = file?.name || 'Use bundled loader';
  row.querySelector('.clear-file').hidden = !file;
  selectionChanged();
}
loaderFile.onchange = showLoaderFile;
const clearLoader = loaderFile.closest('.file-row').querySelector('.clear-file');
clearLoader.setAttribute('aria-label', 'Use bundled Watch Pro loader');
clearLoader.title = 'Use bundled loader';
clearLoader.onclick = () => { loaderFile.value = ''; showLoaderFile(); };
showLoaderFile();
async function restartSelection(autoStart = true, stock = false) {
  const token = crypto.randomUUID();
  try {
    await saveBootDraft('wp1', token, {
      preset: stock ? 'stock' : bootPreset.value,
      apps: stock ? [] : appPicker.files,
      app: stock ? undefined : appFile.files[0],
      loader: stock ? undefined : loaderFile.files[0],
      autoStart,
    });
    const url = new URL(location.href);
    url.searchParams.set('boot-draft', token);
    location.replace(url);
  } catch (error) { status('Could not preserve the boot selection: ' + error.message, true); }
}
bootOptions();
function status(message, error = false) {
  $('status').textContent = message;
  $('status').toggleAttribute('data-error', error);
  $('notification').hidden = !message;
}
const modelToggle = $('model-toggle');
function showModels(open) { $('model-list').hidden = !open; modelToggle.setAttribute('aria-expanded', String(open)); }
modelToggle.onclick = () => showModels($('model-list').hidden);
modelToggle.closest('.model-picker').onkeydown = event => { if (event.key === 'Escape') { showModels(false); modelToggle.focus(); } };
document.addEventListener('click', event => { if (!modelToggle.closest('.model-picker').contains(event.target)) showModels(false); });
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
$('crown').onpointerdown = event => {
  if (!started) return;
  $('crown').setPointerCapture(event.pointerId);
  input('button 1');
};
$('crown').onpointerup = $('crown').onpointercancel = $('crown').onlostpointercapture = () => input('button 0');
for (const element of [panel, $('crown')]) {
  element.onkeydown = event => {
    if (event.code === 'Space') { event.preventDefault(); if (!event.repeat) input('button 1'); }
  };
  element.onkeyup = event => {
    if (event.code === 'Space') { event.preventDefault(); input('button 0'); }
  };
}
window.addEventListener('blur', () => { input('button 0'); if (pointer !== undefined) input('touch 0 0 0'); pointer = undefined; });
function stopped(message) {
  started = false;
  clearInterval(poll);
  for (const id of ['crown', 'capture']) $(id).disabled = true;
  $('start').disabled = false;
  $('stop').disabled = true;
  $('start').setAttribute('aria-label', 'Restart emulation');
  $('start').title = 'Restart emulation';
  $('recover').hidden = false;
  $('recover').textContent = 'Restart';
  status(message, true);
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
      $('offline').hidden = true;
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
    $('log').scrollTop = $('log').scrollHeight;

  } catch {}
  try {
    const data = runtime.FS.readFile('/watch/motor.log', {encoding:'utf8'});
    $('motor-log').textContent = 'Virtual ms | Duty ‰ | Hz\n' + data;
    $('motor-log').scrollTop = $('motor-log').scrollHeight;
    const last = data.trim().split('\n').at(-1)?.trim().split(/\s+/).map(Number);
    if (last?.length === 3) $('motor-status').textContent = last[1] ? 'On' : 'Off';
  } catch {}

}
$('stop').onclick = () => restartSelection(false);
$('recover').onclick = () => restartSelection();
$('hard-reset').onclick = () => restartSelection(true, true);
function saveBlob(blob, name) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url; anchor.download = name; anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
$('capture').onclick = () => {
  if (!$('capture-frame').checked) {
    const shot = document.createElement('canvas');
    shot.width = 410; shot.height = 502;
    const image = shot.getContext('2d');
    screenPath(image, 0, 0, 410, 502);
    image.clip(); image.drawImage(panel, 0, 0);
    shot.toBlob(blob => { if (blob) saveBlob(blob, 'watch-pro.png'); });
    return;
  }
  const artwork = frame.image;
  const snapshot = document.createElement('canvas');
  const image = snapshot.getContext('2d');
  if (artwork) {
    snapshot.width = artwork.naturalWidth; snapshot.height = artwork.naturalHeight;
    const [left,top,width,height] = geometry.bounds;
    const sx = snapshot.width / geometry.artworkSize[0], sy = snapshot.height / geometry.artworkSize[1];
    image.drawImage(artwork, 0, 0);
    screenPath(image,left*sx,top*sy,width*sx,height*sy); image.clip();
    image.imageSmoothingEnabled = false; image.drawImage(panel,left*sx,top*sy,width*sx,height*sy);
  } else {
    snapshot.width = 426; snapshot.height = 518;
    image.fillStyle = '#383838'; image.beginPath(); image.roundRect(0, 0, 426, 518, 128); image.fill();
    screenPath(image,8,8,410,502); image.clip(); image.drawImage(panel, 8, 8);
  }
  snapshot.toBlob(blob => { if (blob) saveBlob(blob, 'watch-pro-framed.png'); });
};
const frameFile = $('frame-file');
frameFile.onchange = () => frame.setFile(frameFile.files[0]);
frameFile.closest('.file-row').querySelector('.clear-file').onclick = () => { frameFile.value = ''; frame.setFile(); frameFile.focus(); };
$('hosted-frames').hidden = false;
frame.load();
for (const [copy, save, log] of [['copy-log','save-log','log'], ['copy-motor-log','save-motor-log','motor-log']]) {
  $(copy).onclick = async () => {
    const feedback = $(copy).parentElement.querySelector('.log-feedback');
    try { await navigator.clipboard.writeText($(log).textContent); feedback.textContent = 'Copied'; }
    catch { feedback.textContent = 'Copy unavailable. Use Save log.'; }
  };
  $(save).onclick = () => saveBlob(new Blob([$(log).textContent], {type: 'text/plain'}), `watch-pro-${log}.log`);
}
$('start').onclick = async () => {
  if (booting) return;
  if (runtime) { await restartSelection(); return; }
  booting = true;
  $('start').disabled = true;
  $('stop').disabled = false;
  status('Loading Watch Pro firmware...');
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
    const names = ['nor.bin', 'app.bin', 'probe-rom.bin'];
    if (bootPreset.value === 'apps') names.push('apps.bin', 'loader.pkg');
    const files = await Promise.all(names.map(async name => {
      const response = await fetch(`./fixtures/${name}`);
      if (!response.ok) throw Error(`Missing local fixture: ${name}`);
      const data = new Uint8Array(await response.arrayBuffer());
      const expected = manifest.files?.[name];
      const hash = [...new Uint8Array(await crypto.subtle.digest('SHA-256', data))].map(byte => byte.toString(16).padStart(2, '0')).join('');
      if (!expected || data.length !== expected.bytes || hash !== expected.sha256) throw Error(`Fixture integrity check failed: ${name}`);
      return [name, data];
    }));
    const prepared = Object.fromEntries(files);
    if (bootPreset.value === 'custom') {
      const file = appFile.files[0];
      if (!file) throw Error('Choose the Watch Pro application image to boot.');
      if (file.size > 0x1a0000) throw Error('The Watch Pro application image exceeds its virtual partition.');
      prepared['app.bin'] = validateWp1Image(new Uint8Array(await file.arrayBuffer()));
    } else if (bootPreset.value === 'apps') {
      if (!prepared['apps.bin']) throw Error('This local build has no Watch Pro Apps firmware.');
      status('Installing selected apps in virtual storage...');
      prepared['app.bin'] = validateWp1Image(prepared['apps.bin']);
      const selectedLoader = loaderFile.files[0];
      if (selectedLoader?.size > 262208) throw Error('The loader package exceeds the Watch Pro limit.');
      const loader = validateWp1Loader(selectedLoader ? new Uint8Array(await selectedLoader.arrayBuffer()) : prepared['loader.pkg']);
      prepared['nor.bin'] = installWp1Apps(prepared['nor.bin'], await appPicker.packages(), loader);
      delete prepared['apps.bin']; delete prepared['loader.pkg'];
    }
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
        for (const [name, data] of Object.entries(prepared)) module.FS.writeFile(`/watch/${name}`, data);
        module.FS.writeFile('/watch/input.txt', '');
        Object.assign(module.ENV, {QEMU_WP1_FRAME: '/watch/frame.ppm', QEMU_WP1_INPUT: '/watch/input.txt', QEMU_WP1_UART_LOG: '/watch/uart.log', QEMU_WP1_MOTOR_LOG: '/watch/motor.log'});
      }],
    });
    started = true;
    bootOptions();
    for (const id of ['crown', 'capture']) $(id).disabled = false;
    status('');
    sendPower(); sendGps(); showOrientation();
    poll = setInterval(update, 66);
    setTimeout(() => { if (started) input(`time ${Math.floor(Date.now() / 1000)} ${-new Date().getTimezoneOffset() * 60}`); }, 8000);
  } catch (error) {
    if (runtime) stopped(error.message);
    else {
      $('start').disabled = false; $('stop').disabled = true;
      status(error.message, true);
    }
  } finally { booting = false; }
};
applyBoot.onclick = () => $('start').onclick();

function sendSensor(name, value) { if (Number.isFinite(value)) input(`sensor ${name} ${Math.round(value)}`); }
function sendPower() {
  $('battery-level').textContent = `${($('battery').valueAsNumber / 1000).toFixed(2)} V`;
  sendSensor('battery-mv', $('battery').valueAsNumber);
  sendSensor('charger-present', Number($('charger').checked));
}
$('battery').oninput = sendPower;
$('charger').onchange = sendPower;
function sendGps() {
  const lat = $('gps-lat'), lon = $('gps-lon');
  if (!lat.checkValidity() || !lon.checkValidity()) return;
  sendSensor('gps-latitude-e7', lat.valueAsNumber * 10000000);
  sendSensor('gps-longitude-e7', lon.valueAsNumber * 10000000);
  sendSensor('gps-fix', Number($('gps-enabled').checked));
}
for (const id of ['gps-lat', 'gps-lon', 'gps-enabled']) $(id).onchange = sendGps;
function updateBrightness() {
  $('brightness-level').value = `${$('brightness').value}%`;
  panel.style.filter = `brightness(${$('brightness').valueAsNumber / 100})`;
}
$('brightness').oninput = updateBrightness;
$('show-frame').onchange = () => $('case').classList.toggle('frameless', !$('show-frame').checked);
$('show-frame').onchange(); updateBrightness(); sendPower();
const device = document.querySelector('.device-card');
function updateFullscreen() {
  const expanded = document.fullscreenElement === device || device.classList.contains('expanded');
  const label = expanded ? 'Exit fullscreen' : 'Expand watch view';
  $('fullscreen').setAttribute('aria-label', label); $('fullscreen').title = label;
}
$('fullscreen').onclick = async () => {
  if (device.classList.contains('expanded')) device.classList.remove('expanded');
  else if (document.fullscreenElement === device) await document.exitFullscreen();
  else { try { await device.requestFullscreen(); } catch { device.classList.add('expanded'); } }
  updateFullscreen();
};
document.addEventListener('fullscreenchange', updateFullscreen);
document.addEventListener('keydown', event => { if (event.key === 'Escape') { device.classList.remove('expanded'); updateFullscreen(); } });
const orientationPad = $('orientation-pad');
const axes = [...$('orientation-axes').querySelectorAll('input')];
let pitch = 0, roll = 0, gravity = axes.map(axis => axis.valueAsNumber), drag;
function showOrientation() {
  $('orientation-model').style.transform = `rotateY(${roll}deg) rotateX(${pitch}deg)`;
  $('orientation-reading').textContent = `X ${gravity[0]} · Y ${gravity[1]} · Z ${gravity[2]} mg`;
  gravity.forEach((value, i) => sendSensor(`accel-${'xyz'[i]}-mg`, value));
}
function setOrientation(nextPitch, nextRoll) {
  pitch = nextPitch % 360; roll = nextRoll % 360;
  const x = pitch * Math.PI / 180, y = roll * Math.PI / 180;
  gravity = [-Math.sin(y), Math.cos(y)*Math.sin(x), Math.cos(y)*Math.cos(x)].map(value => Math.round(value * 1000) || 0);
  axes.forEach((axis, i) => { axis.value = gravity[i]; }); showOrientation();
}
$('orientation-reading').onclick = () => {
  const editor = $('orientation-axes'); editor.hidden = !editor.hidden;
  $('orientation-reading').setAttribute('aria-expanded', String(!editor.hidden));
  if (!editor.hidden) axes[0].focus();
};
axes.forEach(axis => { axis.onchange = () => { if (axes.every(value => value.checkValidity())) { gravity = axes.map(value => value.valueAsNumber); showOrientation(); } }; });
orientationPad.onpointerdown = event => {
  if (event.button !== 0 || drag) return;
  orientationPad.focus(); orientationPad.setPointerCapture(event.pointerId);
  drag = {id:event.pointerId, x:event.clientX, y:event.clientY, pitch, roll};
};
orientationPad.onpointermove = event => { if (drag?.id === event.pointerId) setOrientation(drag.pitch-(event.clientY-drag.y)*2, drag.roll+(event.clientX-drag.x)*2); };
orientationPad.onlostpointercapture = () => { drag = undefined; };
orientationPad.onkeydown = event => {
  switch(event.key) {
    case 'ArrowUp': setOrientation(pitch+5,roll); break;
    case 'ArrowDown': setOrientation(pitch-5,roll); break;
    case 'ArrowLeft': setOrientation(pitch,roll-5); break;
    case 'ArrowRight': setOrientation(pitch,roll+5); break;
    case 'Home': setOrientation(0,0); break;
    default: return;
  }
  event.preventDefault(); event.stopPropagation();
};
$('reset-orientation').onclick = () => setOrientation(0,0);
$('reset-simulation').onclick = () => {
  $('brightness').value = 100; updateBrightness();
  $('battery').value = 4100; $('charger').checked = false; sendPower();
  $('gps-enabled').checked = false; $('gps-lat').value = $('gps-lon').value = 0; sendGps();
  setOrientation(0,0); saveSettings('wp1',settings);
};
showOrientation();

(async () => {
  const url = new URL(location.href), token = url.searchParams.get('boot-draft');
  if (!await prepareHostedIsolation({status, controls: [$('start'), applyBoot]})) return;
  if (!token) {
    if (document.body.hasAttribute('data-hosted') && !url.searchParams.has('idle')) await $('start').onclick();
    return;
  }
  url.searchParams.delete('boot-draft');
  history.replaceState(null, '', url);
  try {
    const draft = await takeBootDraft('wp1', token);
    if (!draft) throw Error('The saved boot selection expired. Select the files again.');
    if ([...bootPreset.options].some(option => option.value === draft.preset)) bootPreset.value = draft.preset;
    await appPicker.restore(draft.apps || []);
    if (draft.app instanceof File) {
      const transfer = new DataTransfer(); transfer.items.add(draft.app);
      appFile.files = transfer.files; showAppFile();
    }
    if (draft.loader instanceof File) {
      const transfer = new DataTransfer(); transfer.items.add(draft.loader);
      loaderFile.files = transfer.files; showLoaderFile();
    }
    bootOptions();
    if (draft.autoStart) await $('start').onclick();
  } catch (error) { status(error.message, true); }
})();

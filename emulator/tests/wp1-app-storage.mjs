import {test} from 'node:test';
import assert from 'node:assert/strict';
import {crc32} from '../web/app-storage.mjs';
import {populateWp1AppVolume, installWp1Apps, wp1AppVolume, validateWp1Loader, validateWp1Image, validateWp1App} from '../web/wp1-app-storage.mjs';

const dv = b => new DataView(b.buffer, b.byteOffset, b.byteLength);
function packageBytes(size = 700) {
  const bytes = new Uint8Array(64 + size), v = dv(bytes);
  bytes.set(new TextEncoder().encode('WP2A')); v.setUint16(4, 1, true);
  bytes.set(new TextEncoder().encode('Example'), 8);
  v.setUint32(36, size, true);
  for (let i = 64; i < bytes.length; i++) bytes[i] = i % 251;
  v.setUint32(48, crc32(bytes.subarray(64)), true);
  v.setUint32(52, crc32(bytes.subarray(0, 52)), true);
  return bytes;
}
function volume() {
  const bytes = new Uint8Array(1048576), v = dv(bytes);
  v.setUint16(11, 512, true); bytes[13] = 1; v.setUint16(14, 1, true);
  bytes[16] = 2; v.setUint16(17, 128, true); v.setUint16(19, 2048, true);
  bytes[21] = 0xf8; v.setUint16(22, 6, true); v.setUint16(510, 0xaa55, true);
  bytes.set([0xf8, 255, 255], 512); bytes.set([0xf8, 255, 255], 7 * 512);
  return bytes;
}
function chain(bytes, at) {
  const v = dv(bytes), firstData = 21 * 512, output = [];
  let cluster = v.getUint16(at + 26, true);
  while (cluster < 0xff8) {
    output.push(...bytes.subarray(firstData + (cluster - 2) * 512, firstData + (cluster - 1) * 512));
    const w = v.getUint16(512 + Math.floor(cluster * 3 / 2), true);
    cluster = cluster & 1 ? w >>> 4 : w & 0xfff;
  }
  return Uint8Array.from(output).subarray(0, v.getUint32(at + 28, true));
}
function root(bytes) {
  const slots = [], start = 13 * 512;
  for (let index = 0; index < 128; index++) {
    const at = start + index * 32;
    if (!bytes[at]) break;
    if (bytes[at] !== 0xe5) slots.push({at, name: new TextDecoder().decode(bytes.subarray(at, at + 11))});
  }
  return slots;
}
function nor() {
  const bytes = new Uint8Array(32 * 1048576), t = bytes.subarray(0x1000, 0x1000 + 744), v = dv(t);
  t.set(new TextEncoder().encode('ACPT')); v.setUint16(6, 744, true);
  v.setUint16(8, 1, true); v.setUint16(10, 24, true); t.set(new TextEncoder().encode('udisk'), 16);
  t[24] = 4; t[25] = 40; v.setUint32(28, 0x1200000, true);
  v.setUint32(32, 1048576, true); v.setUint32(36, 0x1200000, true);
  v.setUint32(740, crc32(t.subarray(0, 740)), true);
  bytes.set(volume(), 0x1200000);
  return bytes;
}

test('WP1 FAT12 files round-trip and replacement preserves unrelated files and input', () => {
  const input = volume(), v = dv(input), firstData = 21 * 512, rootStart = 13 * 512;
  input.set(new TextEncoder().encode('KEEP    TXT'), rootStart); input[rootStart + 11] = 0x20;
  v.setUint16(rootStart + 26, 2, true); v.setUint32(rootStart + 28, 5, true);
  input.set([1, 2, 3, 4, 5], firstData);
  for (const offset of [512, 7 * 512]) v.setUint16(offset + 3, 0xfff, true);
  const before = input.slice(), one = packageBytes(700), two = packageBytes(1600);
  const output = populateWp1AppVolume(input, [one, two]);
  assert.deepEqual(input, before);
  const files = root(output);
  assert.deepEqual(files.map(f => f.name), ['KEEP    TXT', 'W1A00   BIN', 'W1A01   BIN']);
  assert.deepEqual(chain(output, files[0].at), Uint8Array.from([1, 2, 3, 4, 5]));
  assert.deepEqual(chain(output, files[1].at), one);
  assert.deepEqual(chain(output, files[2].at), two);
  assert.deepEqual(output.subarray(512, 7 * 512), output.subarray(7 * 512, 13 * 512));
  const replaced = populateWp1AppVolume(output, [two]);
  const remain = root(replaced);
  assert.deepEqual(remain.map(f => f.name), ['KEEP    TXT', 'W1A00   BIN']);
  assert.deepEqual(chain(replaced, remain[1].at), two);
  assert.deepEqual(chain(replaced, remain[0].at), Uint8Array.from([1, 2, 3, 4, 5]));
});

test('WP1 accepts sixteen slots and clearing releases only app entries', () => {
  const filled = populateWp1AppVolume(volume(), Array.from({length: 16}, () => packageBytes()));
  assert.equal(root(filled).length, 16);
  assert.equal(root(populateWp1AppVolume(filled, [])).length, 0);
  assert.throws(() => populateWp1AppVolume(volume(), Array(17).fill(packageBytes())), /sixteen/);
});

test('WP1 rejects bad packages, newer ABI and oversized images before changing input', () => {
  for (const type of ['crc', 'abi', 'size']) {
    const app = packageBytes(type === 'size' ? 16385 : 700), v = dv(app);
    if (type === 'crc') app[65] ^= 1;
    if (type === 'abi') { app[7] = 1; v.setUint32(52, crc32(app.subarray(0, 52)), true); }
    const input = volume(), before = input.slice();
    assert.throws(() => populateWp1AppVolume(input, [app]));
    assert.deepEqual(input, before);
  }
});

test('WP1 rejects FAT disagreement and cyclic, cross-linked and broken chains', () => {
  const valid = populateWp1AppVolume(volume(), [packageBytes(900), packageBytes(900)]);
  const rootStart = 13 * 512;
  for (const type of ['mirror', 'cycle', 'crosslink', 'broken']) {
    const bad = valid.slice(), v = dv(bad);
    if (type === 'mirror') bad[512 + 5] ^= 1;
    if (type === 'crosslink') v.setUint16(rootStart + 32 + 26, v.getUint16(rootStart + 26, true), true);
    if (['cycle', 'broken'].includes(type)) {
      const cluster = v.getUint16(rootStart + 26, true);
      for (const start of [512, 7 * 512]) {
        const at = start + Math.floor(cluster * 3 / 2), old = v.getUint16(at, true);
        const next = type === 'cycle' ? cluster : 0;
        v.setUint16(at, cluster & 1 ? (old & 15) | next << 4 : (old & 0xf000) | next, true);
      }
    }
    assert.throws(() => populateWp1AppVolume(bad, []), /chain|cluster|disagree/);
  }
});

test('WP1 installer refuses full directories and exhaustion without changing input', () => {
  const input = volume(), start = 13 * 512;
  for (let i = 0; i < 128; i++) { input.set(new TextEncoder().encode(String(i).padStart(8, '0') + 'TXT'), start + i * 32); input[start + i * 32 + 11] = 0x20; }
  assert.throws(() => populateWp1AppVolume(input, [packageBytes()]), /directory is full/);
  const full = volume();
  full.fill(255, 512 + 3, 7 * 512); full.fill(255, 7 * 512 + 3, 13 * 512);
  const before = full.slice();
  assert.throws(() => populateWp1AppVolume(full, [packageBytes()]), /Not enough/);
  assert.deepEqual(full, before);
});

test('WP1 guarded NOR mapping changes only the synthetic app volume', () => {
  const input = nor(), before = input.slice(), {start, size} = wp1AppVolume(input);
  const output = installWp1Apps(input, [packageBytes()]);
  assert.deepEqual(input, before);
  assert.deepEqual(output.subarray(0, start), input.subarray(0, start));
  assert.deepEqual(output.subarray(start + size), input.subarray(start + size));
  const bad = input.slice(); bad[0x1000 + 40] ^= 1;
  assert.throws(() => installWp1Apps(bad, []), /partition table/);
  assert.throws(() => installWp1Apps(new Uint8Array(10), []), /32 MiB/);
});

function loaderBytes() {
  const bytes = packageBytes(40), v = dv(bytes), image = bytes.subarray(64);
  image.fill(0); bytes[6] = 1; v.setUint32(40, 32, true);
  image.set(new TextEncoder().encode('W1LD')); v.setUint16(68, 1, true);
  v.setUint16(70, 410, true); v.setUint16(72, 502, true);
  image.set([0xc1, 0x57, 0x51, 0x58, 0xe9, 0xc7, 0x41, 0xdf], 12);
  for (const [at, value] of [[84, 33], [88, 35], [92, 37]]) v.setUint32(at, value, true);
  v.setUint32(48, crc32(image), true); v.setUint32(52, crc32(bytes.subarray(0, 52)), true);
  return bytes;
}
test('WP1 installs and replaces a separately checked loader without deleting apps', () => {
  const app = packageBytes(), loader = loaderBytes();
  validateWp1Loader(loader);
  const output = populateWp1AppVolume(volume(), [app], loader), files = root(output);
  assert.deepEqual(files.map(f => f.name), ['W1A00   BIN', 'W1LOAD  BIN']);
  assert.deepEqual(chain(output, files[1].at), loader);
  assert.deepEqual(chain(output, files[0].at), app);
  const replaced = populateWp1AppVolume(output, [app], loader);
  assert.equal(root(replaced).length, 2);
  const cleared = populateWp1AppVolume(replaced, []);
  assert.deepEqual(root(cleared).map(f => f.name), ['W1LOAD  BIN']);
  const bad = loader.slice(), v = dv(bad);
  bad[76] ^= 1;
  v.setUint32(48, crc32(bad.subarray(64)), true); v.setUint32(52, crc32(bad.subarray(0, 52)), true);
  assert.throws(() => validateWp1Loader(bad), /built for Watch Pro/);
  v.setUint32(84, 32, true); v.setUint32(48, crc32(bad.subarray(64)), true);
  v.setUint32(52, crc32(bad.subarray(0, 52)), true);
  assert.throws(() => validateWp1Loader(bad));
});

function imageBytes(trailer = 0) {
  const bytes = new Uint8Array(520 + trailer), v = dv(bytes);
  bytes.set(new TextEncoder().encode('ACTHHTCA'));
  v.setUint32(24, 8, true); v.setUint32(512, 0x01010000, true); v.setUint32(516, 0x10000201, true);
  v.setUint32(28, (0xffffffff - 0x01010000 - 0x10000201) >>> 0, true);
  let sum = 0;
  for (let at = 0; at < 512; at += 4) sum = (sum + v.getUint32(at, true)) >>> 0;
  v.setUint32(32, (0xffffffff - sum) >>> 0, true);
  return bytes;
}
test('WP1 application validation follows the declared ACTH span and rejects wrong vectors and corrupt checksums', () => {
  validateWp1Image(imageBytes()); validateWp1Image(imageBytes(480));
  for (const at of [0, 24, 28, 32, 512, 516]) {
    const bad = imageBytes(); bad[at] ^= 1;
    assert.throws(() => validateWp1Image(bad));
  }
  assert.throws(() => validateWp1Image(new Uint8Array(10)));
});

test('WP1 standard icons retain the 16 KiB code bound and require a valid code entry', () => {
  const prefix=16+96*96*3;
  const bytes=packageBytes(prefix+16384),v=dv(bytes);
  bytes.set(new TextEncoder().encode('WP2I'),64);bytes[68]=1;bytes[69]=5;
  v.setUint16(70,96,true);v.setUint16(72,96,true);v.setUint16(74,0,true);v.setUint32(76,96*96*3,true);
  v.setUint32(40,prefix,true);
  const seal=()=>{v.setUint32(48,crc32(bytes.subarray(64)),true);v.setUint32(52,crc32(bytes.subarray(0,52)),true);};
  seal();assert.equal(validateWp1App(bytes),bytes);
  v.setUint32(40,0,true);seal();assert.throws(()=>validateWp1App(bytes),/app icon/);
  v.setUint32(40,prefix,true);v.setUint16(70,95,true);seal();assert.throws(()=>validateWp1App(bytes),/app icon/);
  assert.throws(()=>validateWp1App(packageBytes(16385)),/app icon/);
});

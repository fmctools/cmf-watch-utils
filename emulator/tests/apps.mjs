import {test} from 'node:test';
import assert from 'node:assert/strict';
import {gzipSync} from 'node:zlib';
import {populateAppVolume, validateAppPackage} from '../web/app-storage.mjs';
import {parsePreload, resolvePreload, catalogDownloadRevision} from '../web/preload.mjs';

test('catalog download identity ignores counters but changes for a replaced file', () => {
  const record = {id: 'example', collectionId: 'firmwares', image: 'firmware_unique.bin', updated: 'before', downloads: 1};
  const revision = catalogDownloadRevision(record);
  assert.equal(catalogDownloadRevision({...record, updated: 'after', downloads: 2}), revision);
  assert.notEqual(catalogDownloadRevision({...record, image: 'firmware_replaced.bin'}), revision);
  assert.ok(catalogDownloadRevision({id: 'app', package: 'app_unique.wp2app'}));
  assert.equal(catalogDownloadRevision({id: 'unknown', version: '1.0'}), '');
});

function volume() {
  const bytes = new Uint8Array(10 * 1024 * 1024);
  const view = new DataView(bytes.buffer);
  view.setUint16(11, 512, true);
  bytes[13] = 4;
  view.setUint16(14, 1, true);
  bytes[16] = 1;
  view.setUint16(17, 512, true);
  view.setUint16(19, 20480, true);
  view.setUint16(22, 479, true);
  view.setUint16(510, 0xaa55, true);
  view.setUint32(512, 0xfffffff8, true);
  return bytes;
}

test('app files survive FAT chain traversal and input is unchanged', () => {
  const input = volume();
  const payload = Uint8Array.from({length: 7213}, (_, i) => i % 251);
  const output = populateAppVolume(input, [{name: 'L.pkg', bytes: payload}]);
  const view = new DataView(output.buffer);
  const root = 480 * 512;
  const clusterOffset = cluster => 512 * 512 + (cluster - 2) * 2048;
  const directory = clusterOffset(view.getUint16(root + 26, true));
  let cluster = view.getUint16(directory + 64 + 26, true);
  const recovered = [];
  while (cluster < 0xfff8) {
    recovered.push(...output.subarray(clusterOffset(cluster), clusterOffset(cluster) + 2048));
    cluster = view.getUint16(512 + cluster * 2, true);
  }
  assert.deepEqual(Uint8Array.from(recovered.slice(0, payload.length)), payload);
  assert.deepEqual(input, volume());
  assert.throws(() => populateAppVolume(output, [{name: '0.pkg', bytes: payload}]), /already exists/);
});

test('preload URLs reject ambiguous firmware and deduplicate app IDs', () => {
  assert.throws(() => parsePreload('?firmware=kqbnulphohzw2wb&firmware=kqbnulphohzw2wb'), /only one/);
  assert.throws(() => parsePreload('?app=../file'), /Invalid/);
  assert.deepEqual(parsePreload('?app=pyccglfsfijw463&app=pyccglfsfijw463').apps, ['pyccglfsfijw463']);
});

test('unsupported model app preload fails before downloading', async () => {
  await assert.rejects(resolvePreload({apps: ['pyccglfsfijw463']}, 'unknown', () => {
    throw Error('Unexpected network call');
  }), /No verified/);
});

function crc32(bytes) {
  const gzip = gzipSync(bytes);
  return gzip.readUInt32LE(gzip.length - 8);
}

function appPackage({kind = 0, size = 16, icons = 0} = {}) {
  const bodyEnd = 64 + size;
  const bytes = Buffer.alloc(bodyEnd + (icons ? 12 + icons * 4800 : 0));
  bytes.write('WP2A');
  bytes.writeUInt16LE(1, 4);
  bytes[6] = kind;
  bytes.write('test', 8);
  bytes.writeUInt32LE(size, 36);
  bytes.writeUInt32LE(crc32(bytes.subarray(64, bodyEnd)), 48);
  bytes.writeUInt32LE(crc32(bytes.subarray(0, 52)), 52);
  if (icons) {
    bytes.write('WP2W', bodyEnd);
    bytes.set([1, icons, 40, 0], bodyEnd + 4);
    bytes.fill(0xff, bodyEnd + 12);
    bytes.writeUInt32LE(crc32(bytes.subarray(bodyEnd + 12)), bodyEnd + 8);
  }
  return bytes;
}

test('app validation preserves widget icon trailers and supports the stub 11 loader limit', () => {
  const plain = appPackage();
  assert.equal(validateAppPackage(plain), plain);
  const decorated = appPackage({icons: 3});
  assert.equal(validateAppPackage(decorated), decorated);
  const loader = appPackage({kind: 1, size: 131072});
  assert.equal(validateAppPackage(loader, 1), loader);
  assert.throws(() => validateAppPackage(appPackage({kind: 1, size: 131073}), 1), /incompatible/);
  assert.throws(() => validateAppPackage(appPackage({kind: 1, icons: 1}), 1), /incompatible/);
});

test('widget icon trailers reject bad metadata, incorrect length, and corrupt pixels', () => {
  const ok = appPackage({icons: 1});
  for (const [offset, value] of [[80, 0], [84, 2], [85, 0], [85, 17], [86, 39], [87, 1], [92, 0]]) {
    const copy = Buffer.from(ok);
    copy[offset] = value;
    assert.throws(() => validateAppPackage(copy), /widget icon trailer/i);
  }
  assert.throws(() => validateAppPackage(ok.subarray(0, 91)), /truncated/);
  assert.throws(() => validateAppPackage(ok.subarray(0, -1)), /widget icon trailer/i);
  const badImage = Buffer.from(ok);
  badImage[64] = 1;
  assert.throws(() => validateAppPackage(badImage), /incompatible/);
});

test('WP3 Apps preset resolves its own firmware and loader', async () => {
  const result = await resolvePreload({apps: [], loader: 'mpbt5dxo5ub4qsl'}, 'wp3', async url => {
    const id = url.split('/').pop();
    const kind = id === 'mpbt5dxo5ub4qsl' ? 'loader' : 'patched';
    return Response.json({id, device: 'watch_3_pro', published: true, kind});
  });
  assert.equal(result.firmware.id, 'htlnxi9413x1m1n');
  assert.equal(result.loader.kind, 'loader');
});

test('loader model is mandatory and apps stay model independent', () => {
  const loader = appPackage({kind: 1, size: 128});
  assert.throws(() => validateAppPackage(loader, 1, 'wp3'));
  loader[56] = 2;
  assert.equal(validateAppPackage(loader, 1, 'wp3'), loader);
  assert.throws(() => validateAppPackage(loader, 1, 'wp2'));
  loader[57] = 1;
  assert.throws(() => validateAppPackage(loader, 1, 'wp3'));
});

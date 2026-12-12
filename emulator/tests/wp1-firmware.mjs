import assert from 'node:assert/strict';
import { test } from 'node:test';
import { crc32 } from '../web/app-storage.mjs';
import {
  sum32,
  parseWp1Aota,
  installWp1Firmware,
  unpackWp1Sdfs,
  packWp1Sdfs,
  stageWp1Resource,
  wp1Partitions,
  validateWp1Face,
  normalizeWp1Face
} from '../web/wp1-firmware.mjs';
const enc = new TextEncoder(),
  view = (b) => new DataView(b.buffer, b.byteOffset, b.byteLength);
const image = () => {
  const b = new Uint8Array(528),
    d = view(b);
  b.set(enc.encode('ACTHHTCA'));
  d.setUint32(24, 16, true);
  d.setUint32(512, 0x01006000, true);
  d.setUint32(516, 0x10000209, true);
  d.setUint32(28, ~sum32(b.subarray(512)) >>> 0, true);
  d.setUint32(32, ~sum32(b.subarray(0, 512)) >>> 0, true);
  return b;
};
function aota(parts, { trailer = false, badXml = false } = {}) {
  let xml =
    '<ota_firmware><firmware_version><board_name>ats3085c_jx_watch_ext_nor_max</board_name></firmware_version><partitions>';
  for (const [n, b] of parts)
    xml += `<partition><file_name>${n}</file_name><file_size>${b.length + (badXml ? 1 : 0)}</file_size><checksum>${crc32(b)}</checksum></partition>`;
  xml += '</partitions></ota_firmware>';
  const list = [['ota.xml', enc.encode(xml)], ...parts],
    end = 1024 + list.reduce((n, [, b]) => n + b.length, 0),
    bytes = new Uint8Array(end + (trailer ? 24 : 0)),
    d = view(bytes);
  bytes.set(enc.encode('AOTA'));
  bytes.set(enc.encode('ats3085c_jx_watch_ext_no'), 96);
  d.setUint32(12, list.length, true);
  d.setUint32(20, end, true);
  let at = 1024;
  list.forEach(([name, b], i) => {
    const p = 512 + 32 * i;
    bytes.set(enc.encode(name), p);
    d.setUint32(p + 16, at, true);
    d.setUint32(p + 20, b.length, true);
    d.setUint32(p + 28, crc32(b), true);
    bytes.set(b, at);
    at += b.length;
  });
  d.setUint32(24, crc32(bytes.subarray(1024, end)), true);
  d.setUint32(4, crc32(bytes.subarray(8, 1024)), true);
  if (trailer) bytes.set(enc.encode('AGPS'), end);
  return bytes;
}
function nor() {
  const b = new Uint8Array(32 * 1024 ** 2).fill(255),
    d = view(b),
    parts = [
      ['fw0_para', 4096, 4096],
      ['fw0_sys', 65536, 0x1a0000],
      ['fw0_sdfs', 0x1b0000, 0x8000],
      ['nvram_fa', 0x1b8000, 4096],
      ['nvram_fa', 0x1b9000, 8192],
      ['res_a', 0x200000, 65536],
      ['font', 0x600000, 65536],
      ['res_b', 0xb00000, 65536],
      ['sdfs_k', 0xb80000, 65536]
    ];
  b.fill(0, 4096, 4840);
  b.set(enc.encode('ACPT'), 4096);
  d.setUint16(4102, 744, true);
  d.setUint16(4104, parts.length, true);
  parts.forEach(([name, start, size], i) => {
    const p = 4112 + 24 * i;
    b.set(enc.encode(name), p);
    d.setUint32(p + 12, start, true);
    d.setUint32(p + 16, size, true);
    d.setUint32(p + 20, start, true);
  });
  d.setUint32(4836, crc32(b.subarray(4096, 4836)), true);
  return b;
}
test('WP1 OTA installation validates nested data and preserves unrelated storage', () => {
  const fs = packWp1Sdfs(new Map([['demo.bin', new Uint8Array([1, 2, 3, 4])]]), 65536),
    app = image(),
    nested = aota([
      ['app.bin', app],
      ['sdfs.bin', fs]
    ]),
    ota = aota(
      [
        ['TEMP.bin', nested],
        ['res.bin', fs],
        ['fonts.bin', fs],
        ['res_b.bin', fs],
        ['sdfs_k.bin', fs]
      ],
      { trailer: true }
    );
  const original = nor(),
    before = original.slice(),
    installed = installWp1Firmware(original, ota);
  assert.deepEqual(original, before);
  assert.deepEqual(installed.app, app);
  assert.deepEqual(installed.nor.subarray(0x10000, 0x10000 + app.length), app);
  assert.deepEqual(installed.nor.subarray(0x1b8000, 0x1bb000), before.subarray(0x1b8000, 0x1bb000));
  const broken = ota.slice();
  broken[1200] ^= 1;
  assert.throws(() => installWp1Firmware(original, broken), /checksum/);
  assert.throws(() => parseWp1Aota(ota.subarray(0, ota.length - 1), true), /trailer/);
  const tail = ota.slice();
  view(tail).setUint32(tail.length - 16, 1, true);
  assert.throws(() => parseWp1Aota(tail, true), /trailer/);
  assert.throws(() => parseWp1Aota(aota([['one.bin', new Uint8Array(4)]], { badXml: true })), /XML/);
});
test('SDFS rejects modified payloads and keeps every file on an unchanged rebuild', () => {
  const fs = packWp1Sdfs(
    new Map([
      ['one', new Uint8Array([1, 2, 3, 4])],
      ['two', new Uint8Array([5, 6, 7, 8])]
    ]),
    4096
  );
  assert.deepEqual(packWp1Sdfs(unpackWp1Sdfs(fs), 4096), fs);
  const broken = fs.slice();
  broken[broken.length - 64] ^= 1;
  assert.throws(() => unpackWp1Sdfs(broken), /checksum/);
});
test('resource growth preserves fonts, both factory stores and every other partition', () => {
  const original = nor(),
    before = original.slice(),
    payload = new Uint8Array(90000).fill(7),
    result = stageWp1Resource(original, 'res_a', payload),
    parts = wp1Partitions(result);
  assert.deepEqual(original, before);
  for (const [name, p] of wp1Partitions(original))
    if (name !== 'res_a' && name !== 'fw0_para')
      assert.deepEqual(
        result.subarray(p.offset, p.offset + p.size),
        original.subarray(p.offset, p.offset + p.size)
      );
  const p = parts.get('res_a');
  assert.deepEqual(result.subarray(p.offset, p.offset + payload.length), payload);
  assert.throws(() => stageWp1Resource(original, 'res_a', new Uint8Array(32 * 1024 ** 2)), /do not fit/);
});
test('wrong model vectors and truncated face data fail before any image is changed', () => {
  assert.throws(() => validateWp1Face(new Uint8Array(74)), /watch-face/);
  const b = image();
  view(b).setUint32(512, 0x38000000, true);
  assert.throws(
    () => installWp1Firmware(nor(), aota([['TEMP.bin', aota([['app.bin', b]])]], { trailer: true })),
    /invalid vectors/
  );
});

test('custom normal scenes become built-in scenes with relocated image references and unchanged pixels', () => {
  const rawCrc = (bytes) => {
    let value = 0;
    for (const b of bytes) {
      value ^= b;
      for (let i = 0; i < 8; i++) value = (value >>> 1) ^ (value & 1 ? 0xedb88320 : 0);
    }
    return value >>> 0;
  };
  const tlv = (tag, value) => {
    const b = new Uint8Array(3 + value.length);
    b[0] = tag;
    view(b).setUint16(1, value.length, true);
    b.set(value, 3);
    return b;
  };
  const join = (parts) => {
    const b = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
    let at = 0;
    for (const p of parts) {
      b.set(p, at);
      at += p.length;
    }
    return b;
  };
  const attributes = new Uint8Array(25);
  attributes[18] = 1;
  view(attributes).setUint16(19, 1, true);
  let tree = tlv(0x21, join([tlv(0x86, new Uint8Array(64)), tlv(0x30, tlv(1, attributes))]));
  const start = 39 + tree.length;
  view(attributes).setUint32(21, start, true);
  tree = tlv(0x21, join([tlv(0x86, new Uint8Array(64)), tlv(0x30, tlv(1, attributes))]));
  const resource = new Uint8Array(11);
  view(resource).setUint32(0, 4 | (1 << 10) | (1 << 21), true);
  view(resource).setUint32(4, 3, true);
  resource.set([0x20, 0x34, 0x12], 8);
  const end = start + resource.length,
    b = new Uint8Array(end + 36),
    d = view(b);
  d.setUint32(4, 1, true);
  d.setUint32(24, end, true);
  d.setUint32(28, resource.length, true);
  d.setUint32(32, rawCrc(resource), true);
  b[36] = 0x20;
  d.setUint16(37, tree.length, true);
  b.set(tree, 39);
  b.set(resource, start);
  d.setUint32(0, rawCrc(b.subarray(4, start)), true);
  b.set(b.subarray(0, 36), end);
  const before = b.slice(),
    normalized = normalizeWp1Face(b),
    newStart = 39 + view(normalized).getUint16(37, true);
  assert.deepEqual(b, before);
  assert.equal(normalized[39], 0x30);
  assert.equal(view(normalized).getUint32(66, true), newStart);
  assert.deepEqual(normalized.subarray(newStart, normalized.length - 36), resource);
  assert.deepEqual(normalizeWp1Face(normalized), normalized);
  validateWp1Face(normalized);
});

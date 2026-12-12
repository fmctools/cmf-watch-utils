import { unpackLz4 } from './face.mjs';
import { crc32 } from './app-storage.mjs';
import { validateWp1Image } from './wp1-app-storage.mjs';
const text = new TextDecoder();
const encoder = new TextEncoder();
const view = (bytes) => new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
const nameAt = (bytes) => text.decode(bytes).split('\0')[0];
const align = (value) => Math.ceil(value / 64) * 64;
export function sum32(bytes) {
  const data = view(bytes);
  let sum = 0;
  for (let i = 0; i + 4 <= bytes.length; i += 4) sum = (sum + data.getUint32(i, true)) >>> 0;
  return sum;
}
export function wp1Partitions(nor) {
  if (nor.length !== 32 * 1024 ** 2) throw Error('Expected a prepared Watch Pro virtual NOR image.');
  const data = view(nor),
    table = nor.subarray(4096, 4096 + 744);
  if (
    nameAt(table.subarray(0, 4)) !== 'ACPT' ||
    data.getUint16(4102, true) !== 744 ||
    crc32(table.subarray(0, 740)) !== data.getUint32(4836, true)
  )
    throw Error('Invalid Watch Pro virtual partition table.');
  const count = data.getUint16(4104, true),
    result = new Map(),
    ranges = [];
  if (!count || count > 30) throw Error('Invalid virtual partition count.');
  for (let i = 0; i < count; i++) {
    const at = 4112 + i * 24,
      name = nameAt(nor.subarray(at, at + 8));
    const offset = data.getUint32(at + 12, true),
      size = data.getUint32(at + 16, true);
    if (
      !name ||
      (result.has(name) && name !== 'nvram_fa') ||
      !size ||
      offset + size > nor.length ||
      ranges.some(([a, b]) => offset < b && offset + size > a)
    )
      throw Error('Invalid virtual partition bounds.');
    ranges.push([offset, offset + size]);
    result.set(result.has(name) ? `${name}#${i}` : name, { offset, size });
  }
  return result;
}
export function unpackWp1Sdfs(bytes) {
  const data = view(bytes);
  if (bytes.length < 32 || nameAt(bytes.subarray(0, 8)) !== 'sdfs.bin')
    throw Error('Expected a Watch Pro SDFS resource image.');
  const count = data.getUint32(12, true),
    end = data.getUint32(16, true),
    start = align(32 + count * 32);
  if (
    !count ||
    count > 4096 ||
    end > bytes.length ||
    start > end ||
    sum32(bytes.subarray(32, 32 + 32 * count)) !== data.getUint32(24, true) ||
    sum32(bytes.subarray(start, end)) !== data.getUint32(28, true)
  )
    throw Error('Invalid SDFS table or checksum.');
  const result = new Map(),
    ranges = [];
  for (let i = 0; i < count; i++) {
    const at = 32 + i * 32,
      name = nameAt(bytes.subarray(at, at + 12)),
      offset = data.getUint32(at + 12, true),
      size = data.getUint32(at + 16, true);
    if (
      !name ||
      result.has(name) ||
      offset < start ||
      offset + size > end ||
      ranges.some(([a, b]) => offset < b && offset + size > a) ||
      sum32(bytes.subarray(offset, offset + size)) !== data.getUint32(at + 28, true)
    )
      throw Error('Invalid SDFS file bounds or checksum.');
    ranges.push([offset, offset + size]);
    result.set(name, bytes.slice(offset, offset + size));
  }
  return result;
}
export function packWp1Sdfs(entries, capacity) {
  const start = align(32 + entries.size * 32),
    end = start + [...entries.values()].reduce((n, b) => n + align(b.length), 0);
  if (end > capacity) throw Error('The selected resources do not fit this virtual partition.');
  const bytes = new Uint8Array(end),
    data = view(bytes);
  bytes.set(encoder.encode('sdfs.bin'));
  data.setUint32(12, entries.size, true);
  data.setUint32(16, end, true);
  let at = 32,
    offset = start;
  for (const [name, b] of entries) {
    if (encoder.encode(name).length > 12) throw Error('SDFS filename is too long.');
    bytes.set(encoder.encode(name), at);
    bytes.set(b, offset);
    data.setUint32(at + 12, offset, true);
    data.setUint32(at + 16, b.length, true);
    data.setUint32(at + 28, sum32(b), true);
    at += 32;
    offset += align(b.length);
  }
  data.setUint32(24, sum32(bytes.subarray(32, at)), true);
  data.setUint32(28, sum32(bytes.subarray(start)), true);
  return bytes;
}
export function parseWp1Aota(bytes, requireTrailer = false) {
  if (bytes.length < 1024 || bytes.length > 32 * 1024 ** 2 || nameAt(bytes.subarray(0, 4)) !== 'AOTA')
    throw Error('Choose a Watch Pro AOTA firmware package.');
  const data = view(bytes),
    count = data.getUint32(12, true),
    end = data.getUint32(20, true);
  if (
    !count ||
    count > 16 ||
    end < 1024 ||
    end > bytes.length ||
    crc32(bytes.subarray(8, 1024)) !== data.getUint32(4, true) ||
    crc32(bytes.subarray(1024, end)) !== data.getUint32(24, true)
  )
    throw Error('Invalid firmware header, length or checksum.');
  if (
    requireTrailer &&
    (bytes.length - end < 24 ||
      nameAt(bytes.subarray(end, end + 4)) !== 'AGPS' ||
      data.getUint32(end + 8, true) !== bytes.length - end - 24)
  )
    throw Error('The Watch Pro firmware has a missing or malformed AGPS trailer.');
  const board = nameAt(bytes.subarray(96, 128));
  if (!board.startsWith('ats3085c_jx_watch_ext_no'))
    throw Error('This firmware package is not for Watch Pro.');
  const entries = new Map(),
    ranges = [];
  for (let i = 0; i < count; i++) {
    const at = 512 + 32 * i,
      name = nameAt(bytes.subarray(at, at + 16)),
      offset = data.getUint32(at + 16, true),
      size = data.getUint32(at + 20, true);
    if (
      !name ||
      entries.has(name) ||
      offset < 1024 ||
      offset + size > end ||
      ranges.some(([a, b]) => offset < b && offset + size > a) ||
      crc32(bytes.subarray(offset, offset + size)) !== data.getUint32(at + 28, true)
    )
      throw Error('Invalid firmware payload bounds or checksum.');
    ranges.push([offset, offset + size]);
    entries.set(name, bytes.slice(offset, offset + size));
  }
  const xml = text.decode(entries.get('ota.xml') || new Uint8Array());
  if (!xml.includes('<board_name>ats3085c_jx_watch_ext_nor_max</board_name>'))
    throw Error('Missing Watch Pro firmware metadata.');
  const partitions = [...xml.matchAll(/<partition>([\s\S]*?)<\/partition>/g)];
  if (partitions.length !== entries.size - 1) throw Error('Firmware XML and payload table disagree.');
  const seen = new Set();
  for (const [, part] of partitions) {
    const field = (n) => part.match(new RegExp(`<${n}>([^<]+)</${n}>`))?.[1].trim();
    const name = field('file_name'),
      b = entries.get(name);
    if (
      !b ||
      seen.has(name) ||
      Number(field('file_size')) !== b.length ||
      Number(field('checksum')) !== crc32(b)
    )
      throw Error('Firmware XML sizes or checksums disagree with its payloads.');
    seen.add(name);
  }
  return entries;
}
export function installWp1Firmware(input, bytes) {
  const parts = parseWp1Aota(bytes, true),
    nested = parseWp1Aota(parts.get('TEMP.bin') || new Uint8Array());
  const app = validateWp1Image(nested.get('app.bin') || new Uint8Array()),
    result = input.slice(),
    layout = wp1Partitions(result);
  const payloads = new Map([
    ['fw0_sys', app],
    ['fw0_sdfs', nested.get('sdfs.bin')]
  ]);
  for (const [file, name] of [
    ['res.bin', 'res_a'],
    ['fonts.bin', 'font'],
    ['res_b.bin', 'res_b'],
    ['sdfs_k.bin', 'sdfs_k']
  ])
    payloads.set(name, parts.get(file));
  if (
    [...parts.keys()].some(
      (n) => !['ota.xml', 'TEMP.bin', 'res.bin', 'fonts.bin', 'res_b.bin', 'sdfs_k.bin'].includes(n)
    )
  )
    throw Error('This firmware contains unsupported Watch Pro partitions.');
  for (const [name, b] of payloads) {
    if (!b) throw Error(`Firmware is missing ${name}.`);
    const p = layout.get(name);
    if (!p || b.length > p.size) throw Error(`Firmware exceeds the ${name} virtual partition.`);
    if (name !== 'fw0_sys') unpackWp1Sdfs(b);
    result.fill(255, p.offset, p.offset + p.size);
    result.set(b, p.offset);
  }
  return { nor: result, app };
}
function faceCrc(bytes) {
  let crc = 0;
  for (const b of bytes) {
    crc ^= b;
    for (let i = 0; i < 8; i++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
  }
  return crc >>> 0;
}
export function validateWp1Face(bytes) {
  if (bytes.length < 75 || bytes.length > 3021359) throw Error('Choose a Watch Pro watch-face file.');
  const data = view(bytes),
    end = bytes.length - 36,
    resources = 39 + data.getUint16(37, true);
  if (
    data.getUint32(4, true) !== 1 ||
    bytes[36] !== 32 ||
    resources > end ||
    data.getUint32(24, true) !== end ||
    data.getUint32(28, true) !== end - resources ||
    !bytes.subarray(0, 36).every((b, i) => b === bytes[end + i]) ||
    faceCrc(bytes.subarray(4, resources)) !== data.getUint32(0, true) ||
    faceCrc(bytes.subarray(resources, end)) !== data.getUint32(32, true)
  )
    throw Error('Invalid Watch Pro face header or checksums.');
  let at = resources,
    total = 0;
  while (at < end) {
    if (end - at < 8) throw Error('Truncated face resource.');
    const h = data.getUint32(at, true),
      size = data.getUint32(at + 4, true),
      w = (h >>> 10) & 2047,
      height = h >>> 21;
    if (!w || !height || w > 1024 || height > 1024 || at + 8 + size > end)
      throw Error('This face has resources outside the supported image resource limits.');
    const cf = h & 31,
      bpp = { 4: 2, 5: 3, 13: 0.5, 14: 1, 24: 4 }[cf];
    if (!bpp) throw Error('This face uses an image encoding not supported by the Watch Pro preview.');
    const expected = Math.ceil(w * height * bpp);
    total += expected;
    if (total > 32 * 1024 ** 2) throw Error('This face exceeds the decoded resource limit.');
    unpackLz4(bytes.subarray(at + 8, at + 8 + size), expected);
    at += 8 + size;
  }
  return bytes;
}
export function stageWp1Resource(input, name, payload) {
  const layout = wp1Partitions(input),
    p = layout.get(name);
  if (!p) throw Error('Missing virtual resource partition.');
  const result = input.slice(),
    data = view(result);
  let offset = p.offset,
    size = p.size;
  if (payload.length > size) {
    size = Math.ceil(payload.length / 65536) * 65536;
    const occupied = [
      [0, 65536],
      ...[...layout].filter(([key]) => key !== name).map(([, part]) => [part.offset, part.offset + part.size])
    ].sort((a, b) => a[0] - b[0]);
    let cursor = 65536;
    offset = -1;
    for (const [start, end] of [...occupied, [result.length, result.length]]) {
      cursor = Math.ceil(cursor / 65536) * 65536;
      if (start - cursor >= size) {
        offset = cursor;
        break;
      }
      cursor = Math.max(cursor, end);
    }
    if (offset < 0) throw Error('The selected resources do not fit in this virtual watch storage.');
    const count = data.getUint16(4104, true);
    for (let i = 0; i < count; i++) {
      const at = 4112 + i * 24;
      if (nameAt(result.subarray(at, at + 8)) === name) {
        data.setUint32(at + 12, offset, true);
        data.setUint32(at + 16, size, true);
        data.setUint32(at + 20, offset, true);
        break;
      }
    }
    data.setUint32(4836, crc32(result.subarray(4096, 4836)), true);
  }
  result.fill(255, offset, offset + size);
  result.set(payload, offset);
  wp1Partitions(result);
  return result;
}
export function normalizeWp1Face(input) {
  validateWp1Face(input);
  const data = view(input),
    oldStart = 39 + data.getUint16(37, true),
    end = input.length - 36;
  const offsets = new Set();
  for (let at = oldStart; at < end; at += 8 + data.getUint32(at + 4, true)) offsets.add(at);
  const leaves = new Set([2, 0x40, 0x48, 0x5a, 0x5b, 0x5f, 0x86]);
  function parse(bytes, depth = 0, lenient = false) {
    const nodes = [];
    let at = 0;
    while (at < bytes.length) {
      if (at + 3 > bytes.length || at + 3 + view(bytes).getUint16(at + 1, true) > bytes.length) {
        if (lenient) return;
        throw Error('Invalid watch-face scene structure.');
      }
      const tag = bytes[at],
        length = view(bytes).getUint16(at + 1, true),
        value = bytes.slice(at + 3, at + 3 + length);
      const tail = tag === 1 ? 18 : tag === 8 ? 5 : -1;
      let references = [];
      if (tail >= 0 && tail + 7 <= value.length) {
        const d = view(value),
          kind = value[tail],
          count = d.getUint16(tail + 1, true),
          first = d.getUint32(tail + 3, true);
        if (count && offsets.has(first)) {
          if (kind === 1 && tail + 3 + 4 * count === value.length) {
            references = Array.from({ length: count }, (_, i) => tail + 3 + 4 * i);
            if (!references.every((p) => offsets.has(d.getUint32(p, true))))
              throw Error('Invalid scene image reference.');
          } else if ((kind === 0x61 || kind === 0x71) && tail + 7 + 2 * count === value.length)
            references = [tail + 3];
        }
      }
      const children =
        !references.length && !leaves.has(tag) && depth < 12 ? parse(value, depth + 1, true) : undefined;
      nodes.push({ tag, value, children, references });
      at += 3 + length;
    }
    return nodes;
  }
  function encode(nodes, delta) {
    const encoded = nodes.map((n) => {
      const value = n.children ? encode(n.children, delta) : n.value.slice();
      for (const p of n.references) view(value).setUint32(p, view(value).getUint32(p, true) + delta, true);
      if (value.length > 65535) throw Error('Watch-face scene exceeds the format limit.');
      const out = new Uint8Array(3 + value.length);
      out[0] = n.tag;
      view(out).setUint16(1, value.length, true);
      out.set(value, 3);
      return out;
    });
    const out = new Uint8Array(encoded.reduce((n, b) => n + b.length, 0));
    let at = 0;
    for (const b of encoded) {
      out.set(b, at);
      at += b.length;
    }
    return out;
  }
  const tree = parse(input.slice(39, oldStart)),
    main = tree.filter((n) => n.tag === 0x21);
  if (!main.length) return input;
  if (main.length !== 1 || !main[0].children) throw Error('This face has an invalid normal scene.');
  const nodes = main[0].children.filter((n) => n.tag !== 0x86),
    length = encode(nodes, 0).length,
    newStart = 39 + length;
  if (length > 65535) throw Error('Watch-face scene exceeds the format limit.');
  const newEnd = newStart + end - oldStart,
    result = new Uint8Array(newEnd + 36),
    d = view(result);
  result.set(input.subarray(0, 36));
  result[36] = 0x20;
  d.setUint16(37, length, true);
  result.set(encode(nodes, newStart - oldStart), 39);
  result.set(input.subarray(oldStart, end), newStart);
  d.setUint32(24, newEnd, true);
  d.setUint32(28, end - oldStart, true);
  d.setUint32(32, faceCrc(result.subarray(newStart, newEnd)), true);
  d.setUint32(0, faceCrc(result.subarray(4, newStart)), true);
  result.set(result.subarray(0, 36), newEnd);
  validateWp1Face(result);
  return result;
}
export function installWp1Face(input, bytes) {
  bytes = normalizeWp1Face(bytes);
  const layout = wp1Partitions(input),
    p = layout.get('res_a');
  if (!p) throw Error('Missing Watch Pro resource partition.');
  const entries = unpackWp1Sdfs(input.subarray(p.offset, p.offset + p.size));
  if (!entries.has('default1.wfc')) throw Error('This firmware has no stock face slot to replace.');
  entries.set('default1.wfc', bytes);
  const packed = packWp1Sdfs(entries, 32 * 1024 ** 2);
  return stageWp1Resource(input, 'res_a', packed);
}

export async function wp1StockPreview(input) {
  validateWp1Image(input);
  const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', input)), (b) =>
    b.toString(16).padStart(2, '0')
  ).join('');
  if (digest !== 'c1575158e9c741dffedbf7b4ecdf2372036f0616521d10a5433feb29f8a280f1') return input;
  const result = input.slice(),
    data = view(result),
    size = data.getUint32(24, true);
  for (const [offset, expected, replacement] of [
    [0x49196, [0x45, 0xd1], [0x45, 0xe0]],
    [0x491d0, [0x2d, 0xd1], [0x2d, 0xe0]],
    [0x4b90a, [0x13, 0xb1], [0, 0xbf]],
    [0x78002, [0x3f, 0xb9], [7, 0xe0]]
  ]) {
    if (!expected.every((value, i) => result[offset + i] === value))
      throw Error('The stock preview does not match this firmware.');
    result.set(replacement, offset);
  }
  data.setUint32(28, ~sum32(result.subarray(512, 512 + size)) >>> 0, true);
  data.setUint32(32, 0, true);
  data.setUint32(32, ~sum32(result.subarray(0, 512)) >>> 0, true);
  return result;
}

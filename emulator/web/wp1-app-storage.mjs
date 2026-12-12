import {crc32, validateAppPackage} from './app-storage.mjs';

const decoder = new TextDecoder();
const encoder = new TextEncoder();
const view = bytes => new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
const owned = /^W1A(?:0[0-9]|1[0-5]) {3}BIN$/;

export function validateWp1App(bytes) {
  validateAppPackage(bytes);
  const data = view(bytes);
  const size=data.getUint32(36,true), entry=data.getUint32(40,true), image=bytes.subarray(64,64+size);
  const hasIcon=decoder.decode(image.subarray(0,4))==='WP2I';
  const prefix=16+96*96*3;
  const iconValid=hasIcon && image.length>=prefix && image[4]===1 && image[5]===5 &&
    data.getUint16(70,true)===96 && data.getUint16(72,true)===96 && data.getUint16(74,true)===0 && data.getUint32(76,true)===96*96*3;
  if ((hasIcon && (!iconValid || entry<prefix)) || size>(hasIcon ? prefix+16384 : 16384)) {
    throw Error('Watch Pro apps support up to 16 KiB of code plus a standard 96-pixel app icon.');
  }
  if (bytes[7] !== 0 || data.getUint32(40, true) % 2 ||
      bytes.length !== 64 + data.getUint32(36, true) + data.getUint32(44, true) * 4) {
    throw Error('This Watch Pro loader accepts canvas API 1.0 packages up to 16 KiB of code with an optional standard app icon, without widget trailers.');
  }
  return bytes;
}

export function validateWp1Loader(bytes) {
  validateAppPackage(bytes, 1);
  const data = view(bytes), image = bytes.subarray(64);
  const tag = [0xc1, 0x57, 0x51, 0x58, 0xe9, 0xc7, 0x41, 0xdf];
  if (bytes[7] !== 0 || image.length < 32 || decoder.decode(image.subarray(0, 4)) !== 'W1LD' ||
      data.getUint16(68, true) !== 1 || data.getUint16(70, true) !== 410 ||
      data.getUint16(72, true) !== 502 || data.getUint16(74, true) !== 0 ||
      tag.some((value, index) => image[12 + index] !== value)) throw Error('Choose a loader built for Watch Pro 11.0.0.57.');
  for (const offset of [20, 24, 28]) {
    const entry = data.getUint32(64 + offset, true);
    if (!(entry & 1) || entry < 33 || entry >= data.getUint32(36, true)) throw Error('Invalid Watch Pro loader entry point.');
  }
  if (data.getUint32(84, true) !== (data.getUint32(40, true) | 1)) throw Error('Invalid Watch Pro loader package entry.');
  return bytes;
}

export function wp1AppVolume(nor) {
  if (nor.length !== 32 * 1024 ** 2) throw Error('Expected a prepared 32 MiB virtual Watch Pro NOR image.');
  const table = nor.subarray(0x1000, 0x1000 + 744);
  const data = view(table);
  if (decoder.decode(table.subarray(0, 4)) !== 'ACPT' || data.getUint16(6, true) !== 744 ||
      data.getUint16(10, true) !== 24 || crc32(table.subarray(0, 740)) !== data.getUint32(740, true)) {
    throw Error('Invalid virtual Watch Pro partition table.');
  }
  const count = data.getUint16(8, true);
  if (!count || 16 + count * 24 > 740) throw Error('Invalid virtual Watch Pro partition count.');
  const ranges = [];
  let volume;
  for (let index = 0; index < count; index++) {
    const at = 16 + index * 24;
    const start = data.getUint32(at + 12, true);
    const size = data.getUint32(at + 16, true);
    if (!size || start + size > nor.length || data.getUint32(at + 20, true) !== start ||
        ranges.some(([a, b]) => start < b && start + size > a)) throw Error('Invalid virtual Watch Pro partition bounds.');
    ranges.push([start, start + size]);
    if (table[at + 9] === 40) {
      if (volume || table[at + 8] !== 4 || table[at + 10] !== 0 ||
          decoder.decode(table.subarray(at, at + 8)).replace(/\0.*$/, '') !== 'udisk' ||
          start !== 0x1200000 || size % 1048576 || size > 14 * 1048576) {
        throw Error('Unrecognized virtual Watch Pro app-storage partition.');
      }
      volume = {start, size};
    }
  }
  if (!volume) throw Error('Prepare virtual Watch Pro fixtures with writable storage before adding apps.');
  return volume;
}

export function populateWp1AppVolume(input, packages, loader) {
  if (!Array.isArray(packages) || packages.length > 16) throw Error('Select at most sixteen Watch Pro apps.');
  for (const bytes of packages) validateWp1App(bytes);
  if (loader !== undefined) validateWp1Loader(loader);
  const bytes = input.slice();
  const data = view(bytes);
  if (bytes.length < 512 || data.getUint16(510, true) !== 0xaa55) throw Error('Virtual app storage is not formatted. Prepare it in the desktop emulator first.');
  const sector = data.getUint16(11, true), perCluster = bytes[13];
  const reserved = data.getUint16(14, true), fats = bytes[16];
  const entries = data.getUint16(17, true), fatSectors = data.getUint16(22, true);
  const total = data.getUint16(19, true) || data.getUint32(32, true);
  if (sector !== 512 || !perCluster || perCluster > 128 || (perCluster & (perCluster - 1)) ||
      !reserved || ![1, 2].includes(fats) || !entries || entries > 512 || !fatSectors || total * sector !== bytes.length) {
    throw Error('Unsupported virtual Watch Pro FAT geometry.');
  }
  const fatStart = reserved * sector, fatBytes = fatSectors * sector;
  const rootStart = fatStart + fats * fatBytes;
  const firstData = rootStart + Math.ceil(entries * 32 / sector) * sector;
  const clusterBytes = perCluster * sector;
  const clusters = Math.floor((bytes.length - firstData) / clusterBytes);
  if (clusters < 1 || clusters >= 4085 || Math.ceil((clusters + 2) * 1.5) > fatBytes) throw Error('Expected a bounded FAT12 app volume.');
  for (let copy = 1; copy < fats; copy++) {
    for (let index = 0; index < fatBytes; index++) {
      if (bytes[fatStart + index] !== bytes[fatStart + copy * fatBytes + index]) throw Error('App-storage FAT copies disagree.');
    }
  }
  const fat = index => {
    const word = data.getUint16(fatStart + Math.floor(index * 3 / 2), true);
    return index & 1 ? word >>> 4 : word & 0xfff;
  };
  const setFat = (index, value) => {
    for (let copy = 0; copy < fats; copy++) {
      const at = fatStart + copy * fatBytes + Math.floor(index * 3 / 2);
      const word = data.getUint16(at, true);
      data.setUint16(at, index & 1 ? (word & 15) | value << 4 : (word & 0xf000) | value, true);
    }
  };
  if ((fat(0) & 255) !== bytes[21] || fat(1) < 0xff8) throw Error('Invalid FAT12 reserved entries.');
  const clusterAt = index => firstData + (index - 2) * clusterBytes;
  const chain = start => {
    if (start < 2 || start >= clusters + 2) throw Error('Invalid app-storage starting cluster.');
    const result = [], seen = new Set();
    while (start >= 2 && start < 0xff8) {
      if (start >= clusters + 2 || seen.has(start)) throw Error('Invalid or cyclic app-storage cluster chain.');
      seen.add(start); result.push(start);
      const next = fat(start);
      if (next < 2 || next === 0xff7 || (next >= 0xff0 && next < 0xff8)) throw Error('Broken app-storage cluster chain.');
      start = next;
    }
    if (start < 0xff8 && result.length) throw Error('Unterminated app-storage cluster chain.');
    return result;
  };
  const allocated = new Set(), old = [], slots = [];
  const visit = (start, size, root, depth) => {
    if (depth > 16) throw Error('App-storage directory nesting is too deep.');
    for (let offset = start; offset < start + size; offset += 32) {
      const first = bytes[offset];
      if (!first) {
        if (root) for (let rest = offset; rest < start + size; rest += 32) slots.push(rest);
        break;
      }
      if (first === 0xe5) { if (root) slots.push(offset); continue; }
      const attr = bytes[offset + 11];
      if (attr === 0x0f || attr & 8 || first === 46) continue;
      const name = decoder.decode(bytes.subarray(offset, offset + 11));
      const firstCluster = data.getUint16(offset + 26, true);
      const fileSize = data.getUint32(offset + 28, true);
      if ((!firstCluster && (fileSize || (attr & 16))) || (firstCluster === 1)) throw Error('Invalid app-storage directory entry.');
      const list = firstCluster ? chain(firstCluster) : [];
      if (!(attr & 16) && fileSize > list.length * clusterBytes) throw Error('App-storage file exceeds its cluster chain.');
      for (const cluster of list) {
        if (allocated.has(cluster)) throw Error('App-storage files share a cluster.');
        allocated.add(cluster);
      }
      if (root && (owned.test(name) || (loader !== undefined && name === 'W1LOAD  BIN'))) {
        if (attr & 16) throw Error('An app filename is occupied by a directory.');
        old.push({offset, list}); slots.push(offset);
      } else if (attr & 16) {
        for (const cluster of list) visit(clusterAt(cluster), clusterBytes, false, depth + 1);
      }
    }
  };
  visit(rootStart, entries * 32, true, 0);
  const records = packages.map((bytes, slot) => ({bytes, name: 'W1A' + String(slot).padStart(2, '0') + '   BIN'}));
  if (loader !== undefined) records.push({bytes: loader, name: 'W1LOAD  BIN'});
  if (slots.length < records.length) throw Error('The app-storage root directory is full.');
  for (const {offset, list} of old) {
    bytes[offset] = 0xe5;
    for (const cluster of list) setFat(cluster, 0);
  }
  let cursor = 2;
  records.forEach(({bytes: payload, name}, slot) => {
    const needed = Math.ceil(payload.length / clusterBytes), list = [];
    while (cursor < clusters + 2 && list.length < needed) {
      if (!fat(cursor)) list.push(cursor);
      cursor++;
    }
    if (list.length !== needed) throw Error('Not enough free virtual app storage.');
    for (const [index, cluster] of list.entries()) {
      setFat(cluster, list[index + 1] ?? 0xfff);
      bytes.fill(0, clusterAt(cluster), clusterAt(cluster) + clusterBytes);
      bytes.set(payload.subarray(index * clusterBytes, (index + 1) * clusterBytes), clusterAt(cluster));
    }
    const at = slots[slot];
    bytes.fill(0, at, at + 32);
    bytes.set(encoder.encode(name), at);
    bytes[at + 11] = 0x20;
    data.setUint16(at + 26, list[0], true);
    data.setUint32(at + 28, payload.length, true);
  });
  return bytes;
}

export function installWp1Apps(input, packages, loader) {
  const {start, size} = wp1AppVolume(input);
  const volume = populateWp1AppVolume(input.subarray(start, start + size), packages, loader);
  const output = input.slice();
  output.set(volume, start);
  return output;
}

export function validateWp1Image(bytes) {
  if (bytes.length < 520 || bytes.length > 0x1a0000 || bytes.length % 4 ||
      decoder.decode(bytes.subarray(0, 8)) !== 'ACTHHTCA') throw Error('Choose a Watch Pro ACTH application image.');
  const data = view(bytes), size = data.getUint32(24, true);
  const stack = data.getUint32(512, true), reset = data.getUint32(516, true);
  const sum = (from, length) => {
    let total = 0;
    for (let offset = from; offset < from + length; offset += 4) total = (total + data.getUint32(offset, true)) >>> 0;
    return total;
  };
  if (size < 8 || size % 4 || size > bytes.length - 512 || stack % 8 || stack < 0x01000000 || stack >= 0x0101b800 ||
      !(reset & 1) || reset < 0x10000200 || reset >= 0x10000000 + bytes.length ||
      sum(0, 512) !== 0xffffffff || ((sum(512, size) + data.getUint32(28, true)) >>> 0) !== 0xffffffff) {
    throw Error('The Watch Pro application has invalid vectors, size or checksums.');
  }
  return bytes;
}

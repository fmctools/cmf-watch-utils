const HEADER = 0x200;
const APP_OFFSET = 0x24000;
const APP_BYTES = 0x34b000;

function sum32(bytes, start, end) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let sum = 0;
  for (let offset = start; offset < end; offset += 4) sum = (sum + view.getUint32(offset, true)) >>> 0;
  return sum;
}

export function validateApplication(bytes, model = 'wp2') {
  if (!(bytes instanceof Uint8Array) || bytes.length < HEADER + 8 || bytes.length > APP_BYTES) {
    throw Error('Application size does not fit the selected watch.');
  }
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (model === 'wp3') {
    const sp = view.getUint32(HEADER, true);
    const reset = view.getUint32(HEADER + 4, true);
    if (new TextDecoder().decode(bytes.subarray(0, 8)) !== 'ACTHHTCA' ||
        sp < 0x2ff00000 || sp >= 0x30000000 || !(reset & 1) ||
        reset < 0x10000200 || reset >= 0x10000000 + bytes.length) {
      throw Error('Expected an ACTH application with valid boot vectors.');
    }
    return;
  }
  if (model !== 'wp2') throw Error('Unsupported watch model.');
  if (new TextDecoder().decode(bytes.subarray(0, 8)) !== 'ACTHHTCA' || view.getUint16(0x24, true) !== HEADER) {
    throw Error('Invalid ACTH application header.');
  }
  const size = view.getUint32(0x18, true);
  const end = HEADER + size;
  if (!size || size % 4 || end > bytes.length) throw Error('Invalid ACTH application payload size.');
  if (view.getUint32(0x2c, true) & 4) throw Error('Encrypted ACTH applications are not supported by the emulator.');
  if (sum32(bytes, 0, HEADER) !== 0xffffffff) throw Error('ACTH application header checksum mismatch.');
  if (((sum32(bytes, HEADER, end) + view.getUint32(0x1c, true)) >>> 0) !== 0xffffffff) {
    throw Error('ACTH application payload checksum mismatch.');
  }
  const sp = view.getUint32(HEADER, true);
  const reset = view.getUint32(HEADER + 4, true);
  if (sp < 0x2ff00000 || sp >= 0x30000000 || !(reset & 1) ||
      reset < 0x10000000 + HEADER || reset >= 0x10000000 + end) {
    throw Error('Application vectors do not match the selected watch.');
  }
}

export function validateBootFiles(files) {
  const nor = files.find(([name]) => name === 'nor.bin')?.[1];
  if (!(nor instanceof Uint8Array) || nor.length !== 0x400000) throw Error('Invalid virtual NOR size.');
  validateApplication(nor.subarray(APP_OFFSET, APP_OFFSET + APP_BYTES));
  const app = files.find(([name]) => name === 'app.bin')?.[1];
  if (app) validateApplication(app);
}

const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8", {fatal:true});
export const utf8 = (text) => encoder.encode(text);
export const text = (data) => decoder.decode(data);
export const bytes = (...values) => Uint8Array.of(...values);
export function join(...parts) {
  const out = new Uint8Array(parts.reduce((n, part) => n + part.length, 0));
  let offset = 0;
  for (const part of parts) {
    out.set(part, offset);
    offset += part.length;
  }
  return out;
}
export const view = (array) => new DataView(array.buffer, array.byteOffset, array.byteLength);
export const u32 = (value) => {
  const data = new Uint8Array(4);
  view(data).setUint32(0, value, true);
  return data;
};
export function crc32(data) {
  let crc = 0xffffffff;
  for (const byte of data) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit++) crc = (crc >>> 1) ^ (0xedb88320 & -(crc & 1));
  }
  return (crc ^ 0xffffffff) >>> 0;
}
export const equal = (a, b) => a.length === b.length && a.every((byte, i) => byte === b[i]);
export class WatchError extends Error {
  constructor(message, code = "watch", retry = false) {
    super(message);
    this.code = code;
    this.retry = retry;
  }
}
export const delay = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

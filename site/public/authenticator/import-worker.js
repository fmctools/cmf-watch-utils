const sodium = require("libsodium-wrappers-sumo");
import jsQR from "jsqr";

const b64 = (s) => Uint8Array.from(atob(s.replaceAll("-", "+").replaceAll("_", "/")), (c) => c.charCodeAt(0));
const decode = new TextDecoder("utf-8", {fatal:true});

function fields(bytes) {
  let p = 0;
  const result = new Map();
  function read() {
    let n = 0n;
    for (let shift = 0n; shift < 70n && p < bytes.length; shift += 7n) {
      const b = bytes[p++];
      n |= BigInt(b & 127) << shift;
      if (b < 128) return n;
    }
    throw new Error("Invalid Google QR data.");
  }
  while (p < bytes.length) {
    const tag = Number(read());
    const key = tag >>> 3;
    let value;
    if (!key) throw new Error("Invalid Google QR field.");
    switch (tag & 7) {
      case 0: value = read(); break;
      case 2: {
        const len = Number(read());
        if (len > bytes.length - p) throw new Error("Incomplete Google QR data.");
        value = bytes.subarray(p, p + len);
        p += len;
        break;
      }
      case 1: p += 8; break;
      case 5: p += 4; break;
      default: throw new Error("Unsupported Google QR format.");
    }
    if (p > bytes.length) throw new Error("Incomplete Google QR data.");
    if (value !== undefined) {
      if (!result.has(key)) result.set(key, []);
      result.get(key).push(value);
    }
  }
  return result;
}

const first = (data, key) => data.get(key)?.[0];
function migration(link) {
  const url = new URL(link);
  if (url.protocol !== "otpauth-migration:" || url.hostname !== "offline") throw new Error("This QR does not contain a Google Authenticator export.");
  const root = fields(b64(url.searchParams.get("data") || ""));
  const total = Number(first(root, 3) ?? 1n);
  const index = Number(first(root, 4) ?? 0n);
  if (Number(first(root, 2) ?? 1n) !== 1 || total < 1 || total > 50 || index < 0 || index >= total) throw new Error("Unsupported Google migration batch.");
  const entries = [];
  let skipped = 0;
  for (const record of root.get(1) || []) {
    try {
      const r = fields(record);
      const invalid = (key, allowed) => !allowed.includes(first(r, key) ?? 0n);
      const key = first(r, 1);
      if (invalid(4,[0n,1n]) || invalid(5,[0n,1n,2n]) || first(r, 6) !== 2n ||
          !(key instanceof Uint8Array) || key.length < 10 || key.length > 64) throw new Error();
      const label = decode.decode(first(r, 2)).trim();
      const issuer = (first(r, 3) ? decode.decode(first(r, 3)) : "").trim();
      const prefix = issuer + ":";
      const name = issuer && label.startsWith(prefix) ? label.slice(prefix.length).trim() : label;
      if ((!name && !issuer) || /[\p{C}]/u.test(issuer + name)) throw new Error();
      entries.push({key, issuer, name, digits:first(r, 5) === 2n ? 8 : 6, period:30});
    } catch { skipped++; }
  }
  return {entries, skipped, total, index, id:String(first(root, 5) ?? 0n)};
}

async function decrypt(backup, password) {
  const { memLimit, opsLimit, salt } = backup.kdfParams || {};
  const memory = memLimit / 1024;
  if (backup.version !== 1 || !Number.isInteger(memory) || memory < 8 || memory > 1048576 ||
      !Number.isInteger(opsLimit) || opsLimit < 1 || opsLimit > 6) {
    throw new Error("This Ente backup uses unsupported password settings.");
  }
  const s = b64(salt), nonce = b64(backup.encryptionNonce), cipher = b64(backup.encryptedData);
  if (s.length !== 16 || nonce.length !== 24 || cipher.length < 17) throw new Error("Invalid Ente backup.");
  await sodium.ready;
  const key = sodium.crypto_pwhash(32, password, s, opsLimit, memLimit, sodium.crypto_pwhash_ALG_ARGON2ID13);
  try {
    const state = sodium.crypto_secretstream_xchacha20poly1305_init_pull(nonce, key);
    const result = sodium.crypto_secretstream_xchacha20poly1305_pull(state, cipher);
    if (!result) throw new Error();
    try { return decode.decode(result.message); } finally { result.message.fill(0); }
  } catch {
    throw new Error("Wrong export password or damaged backup.");
  } finally { key.fill(0); }
}

self.onmessage = async ({data}) => {
  try {
    let result;
    if (data.kind === "ente") result = await decrypt(data.backup, data.password);
    else if (data.kind === "qr") {
      const {pixels, width, height} = data;
      const qr = jsQR(pixels, width, height);
      result = qr ? (qr.data.startsWith("otpauth://") ? {link:qr.data} : migration(qr.data)) : null;
    } else result = migration(data.link);
    self.postMessage({result});
  } catch (error) { self.postMessage({error:error.message}); }
};

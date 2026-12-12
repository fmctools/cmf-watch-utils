const setupProtocol = "otpauth:";
function base32Decode(text) {
  let bits = 0;
  let buffer = 0;
  const bytes = [];
  for (const char of text) {
    const value = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(char);
    if (value < 0) return new Uint8Array();
    buffer = (buffer << 5) | value;
    bits += 5;
    if (bits >= 8) {
      bits -= 8;
      bytes.push(buffer >>> bits);
      buffer &= (1 << bits) - 1;
    }
  }
  return new Uint8Array(bits < 5 && buffer === 0 ? bytes : []);
}

function parseLink(line) {
  const url = new URL(line);
  if (url.protocol !== setupProtocol || url.hostname !== "totp") throw new Error();
  const algorithm = (url.searchParams.get("algorithm") || "SHA1").toUpperCase();
  const period = Number(url.searchParams.get("period") || 30);
  const digits = Number(url.searchParams.get("digits") || 6);
  const secret = (url.searchParams.get("secret") || "").replace(/=+$/, "").toUpperCase();
  if (["secret", "issuer", "algorithm", "period", "digits"].some((field) => url.searchParams.getAll(field).length > 1)) throw new Error();
  const key = base32Decode(secret);
  const size = key.length;
  if (algorithm !== "SHA1" || size < 10 || size > 64 || ![6, 8].includes(digits) || !Number.isInteger(period) || period < 15 || period > 120) throw new Error();
  const label = decodeURIComponent(url.pathname.slice(1)).trim();
  const split = label.indexOf(":");
  const issuer = (url.searchParams.get("issuer") || (split >= 0 ? label.slice(0, split) : "")).trim();
  const name = (split < 0 ? label : label.slice(split + 1)).trim();
  if ((!issuer && !name) || /[\p{C}]/u.test(issuer + name)) throw new Error();
  return { issuer, name, key, digits, period };
}

export function parseExport(text) {
  const raw = text.replace(/^\uFEFF/, "").trim();
  if (raw.startsWith("{") || raw.startsWith("[")) throw new Error("Choose file to open an Ente backup.");
  if (raw.startsWith("otpauth-migration:")) throw new Error("Scan the Google Authenticator QR codes or choose the saved images.");
  const lines = raw.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const entries = [];
  let skipped = 0;
  for (const line of lines) {
    try {
      entries.push(parseLink(line));
    } catch {
      skipped += 1;
    }
  }
  if (!entries.length) throw new Error("No supported setup links found. Paste a setup link or choose an Ente export.");
  return { entries, skipped };
}

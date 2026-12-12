import {aessiv} from "@noble/ciphers/aes.js";
import {BluetoothWatch} from "./watch-bluetooth.js";
import {bytes, delay, equal, join, text, utf8, view, WatchError} from "./watch-bytes.js";

const REQUEST = utf8("fmc-auth-qemu/request/v1");
const RESPONSE = utf8("fmc-auth-qemu/response/v1");
const APP = "authenticator";
const PIN = /^[0-9]{4}$/;
const LEGACY_ACCOUNTS = 6;
const MAX_ACCOUNTS = 20;

function label(value, limit) {
  const clean = value.replace(/\p{C}/gu, " ").trim().replace(/\s+/gu, " ");
  let out = "";
  let used = 0;
  for (const character of clean) {
    used += utf8(character).length;
    if (used > limit) break;
    out += character;
  }
  return utf8(out);
}

function decodeKey(value, optional = false) {
  let key;
  try {
    key = Uint8Array.from(atob(value || ""), (character) => character.charCodeAt(0));
  } catch {
    throw new WatchError("Enter a valid setup key.");
  }
  if (!(optional && !key.length) && (key.length < 10 || key.length > 64)) {
    throw new WatchError("Enter a valid setup key.");
  }
  return key;
}

function settings({digits, period}) {
  if (![6,8].includes(digits) || !Number.isInteger(period) || period < 15 || period > 120) {
    throw new WatchError("Choose 6 or 8 digits and a refresh interval from 15 to 120 seconds.");
  }
  return [digits, period];
}

function encodedAccounts(accounts) {
  if (!accounts.length || accounts.length > MAX_ACCOUNTS) throw new WatchError("Select at least one account within your watch’s limit.");
  const header = new Uint8Array(3);
  view(header).setInt16(0, -new Date().getTimezoneOffset(), true);
  header[2] = accounts.length;
  const records = accounts.map((account) => {
    const key = decodeKey(account.key);
    const issuer = label(account.issuer || account.name, 46);
    const name = label(account.issuer ? account.name : "", 64);
    if (!issuer.length) throw new WatchError("Enter a service name.");
    return join(bytes(...settings(account), key.length, issuer.length, name.length), key, issuer, name);
  });
  return join(utf8("OTP1"), header, ...records);
}

function base32(data) {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let remaining = 0, value = 0, result = "";
  for (const byte of data) {
    value = (value << 8) | byte;
    remaining += 8;
    while (remaining >= 5) {
      remaining -= 5;
      result += alphabet[(value >>> remaining) & 31];
    }
  }
  return result + (remaining ? alphabet[(value << (5 - remaining)) & 31] : "");
}

export class SecureChannel {
  constructor(watch, slot, key, marker = 83) {
    this.watch = watch;
    this.slot = slot;
    this.key = key;
    this.marker = marker;
    this.last = 0n;
  }

  async send(command) {
    const now = BigInt(Date.now()) * 1000000n;
    this.last = now > this.last ? now : this.last + 1n;
    const stamp = new Uint8Array(8);
    view(stamp).setBigUint64(0, this.last, true);
    await this.watch.send(this.slot, join(bytes(this.marker), stamp, aessiv(this.key, REQUEST, stamp).encrypt(command)));
    return stamp;
  }

  async reply(stamp, type) {
    let clear;
    await this.watch.receive(this.slot, (frame) => {
      if (frame[0] !== this.marker || !equal(frame.subarray(1,9), stamp)) return false;
      try {
        clear = aessiv(this.key, RESPONSE, stamp).decrypt(frame.subarray(9));
        return clear[0] === type;
      } catch {
        return false;
      }
    });
    return clear;
  }

  async command(command) {
    return this.reply(await this.send(command), command[0]);
  }

  async chunks(kind, body, type = kind) {
    let stamp;
    for (let offset = 0; offset < body.length; offset += 98) {
      const header = bytes(kind,0,0,0,0);
      view(header).setUint16(1, offset, true);
      view(header).setUint16(3, body.length, true);
      stamp = await this.send(join(header, body.subarray(offset, offset + 98)));
    }
    return this.reply(stamp, type);
  }
}

const STORE = "fmc-authenticator/v1/";
export class WatchAccounts {
  constructor(onDisconnect) {
    this.watch = new BluetoothWatch(() => {
      this.channel = null;
      onDisconnect();
    });
    this.channel = null;
  }

  get name() { return this.watch.device?.name || ""; }
  get selected() { return Boolean(this.watch.device); }

  async choose() {
    await this.watch.select();
    this.channel = null;
  }

  close() { this.channel = null; this.watch.disconnect(); }

  get storageKey() { return STORE + this.watch.device.id; }

  async attach() {
    await this.watch.connect();
    if (!this.watch.model) await this.watch.identify();
    const app = await this.watch.ping();
    if (app.slot >= this.watch.slots || app.paused) {
      throw new WatchError("Open Authenticator on the watch, then check again.", "app_closed", true);
    }
    if ((await this.watch.info(app.slot))?.name.toLowerCase() !== APP) {
      throw new WatchError("Open Authenticator on the watch, then check again.", "app_closed", true);
    }
    const saved = localStorage.getItem(this.storageKey) || localStorage.getItem(this.storageKey + "/pending");
    if (!saved) throw new WatchError("Link this browser to see the accounts on your watch.", "setup");
    if (this.channel?.slot === app.slot) return;
    const browser = saved.startsWith("B:");
    const key = Uint8Array.from(atob(browser ? saved.slice(2) : saved), (c) => c.charCodeAt(0));
    this.channel = new SecureChannel(this.watch, app.slot, key, browser ? 66 : 83);
  }

  async approve(showCode, signal) {
    await this.watch.connect();
    if (!this.watch.model) await this.watch.identify();
    const app = await this.watch.ping();
    if (app.slot >= this.watch.slots || app.paused || (await this.watch.info(app.slot))?.name.toLowerCase() !== APP) {
      throw new WatchError("Open Authenticator on your watch first.", "app_closed", true);
    }
    let pair;
    try {
      pair = await crypto.subtle.generateKey("X25519", false, ["deriveBits"]);
    } catch {
      throw new WatchError("Update Chrome or Edge to approve the browser connection.");
    }
    const publicKey = new Uint8Array(await crypto.subtle.exportKey("raw", pair.publicKey));
    const commitment = new Uint8Array(await crypto.subtle.digest("SHA-256", publicKey));
    const exchange = async (opcode, data) => {
      signal.throwIfAborted();
      await this.watch.send(app.slot, join(bytes(opcode), data));
      return this.watch.receive(app.slot, (reply) => reply[0] === opcode);
    };
    let answer;
    try {
      answer = await exchange(74, commitment);
    } catch (error) {
      if (error.code === "app_timeout") throw new WatchError("Update Authenticator so it can approve browser access.", "old_app");
      throw error;
    }
    if (answer[1] !== 0 || answer.length !== 34) {
      throw new WatchError(answer[1] === 3 ? "Install Authenticator through FMC before approving access." : "There is already a pairing request on the watch. Try again after it closes.");
    }
    const publicWatch = await crypto.subtle.importKey("raw", answer.subarray(2), "X25519", false, []);
    const shared = new Uint8Array(await crypto.subtle.deriveBits({name:"X25519", public:publicWatch}, pair.privateKey, 256));
    try {
      const key = await crypto.subtle.importKey("raw", shared, "HKDF", false, ["deriveBits"]);
      const derive = async (info, length) => new Uint8Array(await crypto.subtle.deriveBits({
        name:"HKDF", hash:"SHA-256", salt:commitment, info:utf8(info),
      }, key, length));
      const code = view(await derive("FMC pairing display v1",32)).getUint32(0,true) % 1_000_000;
      answer = await exchange(86, publicKey);
      if (answer[1] !== 0) throw new WatchError("The watch couldn’t display the pairing code.");
      showCode(String(code).padStart(6,"0"));
      const handoff = await derive("FMC pairing exchange v1",512);
      try {
        const until = performance.now() + 88_000;
        while (performance.now() < until) {
          signal.throwIfAborted();
          let grant;
          try {
            grant = await exchange(79, commitment);
          } catch (error) {
            if (!["timeout", "app_timeout"].includes(error.code)) throw error;
            if (!this.watch.device?.gatt?.connected) throw error;
            await delay(500);
            continue;
          }
          if (grant[1] === 2) break;
          if (grant[1] === 0 && grant.length === 82) {
            const browserKey = aessiv(handoff, utf8("FMC browser grant v1"), commitment).decrypt(grant.subarray(2));
            try {
              localStorage.setItem(this.storageKey, "B:" + btoa(String.fromCharCode(...browserKey)));
              localStorage.removeItem(this.storageKey + "/pending");
              this.channel = null;
              return;
            } finally { browserKey.fill(0); }
          }
          await delay(500);
        }
        throw new WatchError("The pairing request expired. Try again.");
      } finally { handoff.fill(0); }
    } finally { shared.fill(0); }
  }

  async rows() {
    const accounts = [];
    const details = await this.channel.command(bytes(81,255,2));
    if (details[0] !== 81 || details[2] !== 255 || details[3] !== 2 || ![5,6].includes(details.length)) {
      throw new WatchError("The watch returned an invalid account capacity.", "changed", true);
    }
    const capacity = details[5] ?? LEGACY_ACCOUNTS;
    if (capacity < LEGACY_ACCOUNTS || capacity > MAX_ACCOUNTS || details[1] > capacity) {
      throw new WatchError("The watch returned an invalid account capacity.", "changed", true);
    }
    let vault;
    for (let index = 0; index < capacity; index++) {
      const title = await this.channel.command(bytes(81,index,0));
      vault = ["new","unlocked","locked"][title[4]];
      if (title.length < 5 || !vault || title[1] !== details[1] || title[2] !== index || title[3] !== 0 || title[4] !== details[4]) throw new WatchError("The watch returned an invalid account list.", "changed", true);
      if (!title[1]) break;
      const read = async (field) => {
        const reply = await this.channel.command(bytes(81,index,field));
        if (!equal(reply.subarray(1,5), bytes(title[1],index,field,title[4]))) {
          throw new WatchError("Accounts changed on your watch. Refresh before editing.", "changed", true);
        }
        return reply.subarray(5);
      };
      const name = text(await read(1));
      const config = await read(2);
      if (config.length !== 2) throw new WatchError("Update Authenticator on your watch to use the browser editor.", "setup");
      accounts.push({issuer:text(title.subarray(5)), name, digits:config[0], period:config[1]});
      if (accounts.length === title[1]) break;
    }
    return {accounts, vault, model:1, capacity};
  }

  async perform(action, data) {
    await this.attach();
    const pending = localStorage.getItem(this.storageKey + "/pending");
    let current;
    try {
      current = await this.rows();
    } catch (error) {
      if (error.code === "app_timeout" && pending) {
        this.channel = new SecureChannel(this.watch, this.channel.slot, Uint8Array.from(atob(pending), (c) => c.charCodeAt(0)));
        current = await this.rows();
        localStorage.setItem(this.storageKey, pending);
        localStorage.removeItem(this.storageKey + "/pending");
      } else if (error.code === "app_timeout" && this.channel.marker === 66) {
        throw new WatchError("Unlock Authenticator on your watch, then check again.", "app_closed", true);
      } else throw error;
    }
    if (action === "list") return current;
    if (current.vault === "locked") throw new WatchError("Unlock Authenticator on the watch first.", "locked", true);
    if (JSON.stringify(current.accounts) !== JSON.stringify(data.expected)) {
      throw new WatchError("Accounts changed on the watch. Refresh before editing.", "changed", true);
    }
    const channel = this.channel;
    if (action === "import") {
      if (current.accounts.length + data.accounts.length > current.capacity) throw new WatchError("There isn’t room for all selected accounts.");
      if (current.vault === "new") {
        if (!PIN.test(data.pin)) throw new WatchError("Enter a four-digit PIN.");
        const reply = await channel.command(join(bytes(85), crypto.getRandomValues(new Uint8Array(16)), utf8(data.pin)));
        if (reply[1] !== 0) throw new WatchError("The watch couldn’t set its PIN.");
      }
      const payload = encodedAccounts(data.accounts);
      const reply = await channel.chunks(80, payload);
      if (reply[1] !== 0 || reply[2] !== data.accounts.length) throw new WatchError("The watch couldn’t import these accounts.");
    } else if (["pin","reveal","reset"].includes(action)) {
      const pin = action === "pin" ? data.current_pin : data.pin;
      if (!PIN.test(pin)) throw new WatchError("Enter your four-digit PIN.");
      let body;
      if (action === "pin") {
        if (!PIN.test(data.new_pin) || data.new_pin === pin) throw new WatchError("Choose a different four-digit PIN.");
        body = join(bytes(67), crypto.getRandomValues(new Uint8Array(16)), utf8(pin + data.new_pin));
      } else if (action === "reveal" && current.accounts[data.index]) {
        body = join(bytes(75,data.index), utf8(pin));
      } else if (action === "reset" && data.confirm === true) {
        body = join(bytes(82), utf8(pin));
      } else throw new WatchError("This action could not be confirmed.");
      const reply = await channel.command(body);
      if (reply[1] !== 0) throw new WatchError([
        "", "Current PIN is incorrect.", "The watch couldn’t save the change.",
        "Return to the Authenticator account list.", "Wait five seconds before trying again.",
      ][reply[1]] || "The watch declined the request.");
      if (action === "reveal") return {...current, key:base32(reply.subarray(2))};
      if (action === "pin" && channel.marker === 66 && reply.length === 66) {
        channel.key.fill(0);
        channel.key = reply.slice(2);
        localStorage.setItem(this.storageKey, "B:" + btoa(String.fromCharCode(...channel.key)));
        reply.fill(0);
      }
      if (action === "reset" && channel.marker === 66) {
        localStorage.removeItem(this.storageKey);
        this.channel = null;
        return {accounts:[], vault:"new", model:1, pairAgain:true};
      }
    } else {
      const {index} = data;
      if (!Number.isInteger(index) || !current.accounts[index]) throw new WatchError("Account no longer exists.");
      let reply;
      if (action === "edit") {
        const issuer = label(data.issuer,46), name = label(data.name,64), key = decodeKey(data.key, true);
        if (!issuer.length) throw new WatchError("Enter a service name.");
        const body = join(bytes(69,index,issuer.length | 128,...settings(data),key.length), key, issuer, name);
        reply = await channel.chunks(87, body, 69);
      } else if (action === "move" && current.accounts[data.target]) {
        reply = await channel.command(bytes(77,index,data.target));
      } else if (action === "delete") {
        reply = await channel.command(bytes(68,index));
      } else throw new WatchError("This action isn’t available.");
      if (reply[1] !== 0) throw new WatchError("Return to the Authenticator account list and try again.");
    }
    return this.rows();
  }
}
export {WatchError};

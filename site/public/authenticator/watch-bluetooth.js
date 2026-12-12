import {bytes, crc32, delay, join, text, u32, utf8, view, WatchError} from "./watch-bytes.js";

const SHELL = "77d4ff00-2fe2-2334-0d35-9ccd078f529c";
const FACTORY_SHELL = "77d4e67c-2fe2-2334-0d35-9ccd078f529c";
const DATA = "02f00000-0000-0000-0000-00000000ffe0";
const UUID = {
  commandIn:"0000fff1-0000-1000-8000-00805f9b34fb",
  commandOut:"0000fff2-0000-1000-8000-00805f9b34fb",
  ready:"02f00000-0000-0000-0000-00000000ffe2",
  shellIn:"77d4ff02-2fe2-2334-0d35-9ccd078f529c",
  shellOut:"77d4ff01-2fe2-2334-0d35-9ccd078f529c",
};
const SERVICES = [0xefe7, 0xfff0, 0xffd0, DATA, SHELL, FACTORY_SHELL];
const IV = bytes(0x50,0x51,0x52,0x53,0x54,0x55,0x56,0x57,0x60,0x61,0x62,0x63,0x64,0x65,0x66,0x5a);
const INFO = 0x90a0;
const SEND = 0x90a5;
const PING = 0x90a7;
const EVENT = 0xb0a6;
const FRAME_HEADER = 11;

export class BluetoothWatch {
  constructor(onDisconnect) {
    this.onDisconnect = onDisconnect;
    this.device = null;
    this.key = null;
    this.frameBuffer = new Uint8Array();
    this.shellBuffer = "";
    this.waiters = new Set();
    this.events = [];
    this.notify = (event) => this.frames(event.target.value);
    this.shell = (event) => this.shellReply(event.target.value);
    this.disconnected = () => {
      this.clear();
      this.onDisconnect?.();
    };
  }

  async select() {
    if (!navigator.bluetooth) {
      throw new WatchError("Open this page in Chrome or Edge with Bluetooth available.", "unsupported");
    }
    const device = await navigator.bluetooth.requestDevice({
      filters:[{namePrefix:"CMF Watch"}, {services:[0xefe7]}],
      optionalServices:SERVICES,
    });
    this.disconnect();
    this.device = device;
    device.addEventListener("gattserverdisconnected", this.disconnected);
    return device;
  }

  clear() {
    for (const waiter of this.waiters) waiter.reject(new WatchError("The watch disconnected.", "disconnected", true));
    this.chars?.commandIn?.removeEventListener("characteristicvaluechanged", this.notify);
    this.chars?.shellIn?.removeEventListener("characteristicvaluechanged", this.shell);
    this.chars = null;
    this.key = null;
    this.model = null;
    this.slots = null;
    this.events = [];
    this.frameBuffer = new Uint8Array();
    this.shellBuffer = "";
  }

  disconnect() {
    this.device?.removeEventListener("gattserverdisconnected", this.disconnected);
    this.device?.gatt?.disconnect();
    this.clear();
    this.device = null;
  }

  async connect() {
    if (this.device?.gatt?.connected && this.key) return;
    if (!this.device) throw new WatchError("Select your watch first.", "disconnected", true);
    const gatt = await this.device.gatt.connect();
    const discovered = {};
    for (const service of await gatt.getPrimaryServices()) {
      for (const characteristic of await service.getCharacteristics()) {
        for (const [name, uuid] of Object.entries(UUID)) {
          if (characteristic.uuid.toLowerCase() === uuid) discovered[name] = characteristic;
        }
      }
    }
    if (Object.keys(discovered).length !== Object.keys(UUID).length) {
      throw new WatchError("The selected device doesn’t expose the required watch services.", "services");
    }
    this.chars = discovered;
    discovered.commandIn.addEventListener("characteristicvaluechanged", this.notify);
    discovered.shellIn.addEventListener("characteristicvaluechanged", this.shell);
    for (const name of ["commandIn", "shellIn", "ready"]) await discovered[name].startNotifications();
    await delay(600);
    const key = await this.exchange("shell", (value) => this.write(discovered.shellOut, utf8(value)), "AT GETSECRET\r\n");
    const rawKey = new Uint8Array(key.match(/../g).map((pair) => parseInt(pair, 16)));
    try {
      this.key = await crypto.subtle.importKey("raw", rawKey, "AES-CBC", false, ["encrypt", "decrypt"]);
    } finally {
      rawKey.fill(0);
    }
  }

  shellReply(value) {
    const chunk = new Uint8Array(value.buffer, value.byteOffset, value.byteLength);
    this.shellBuffer = (this.shellBuffer + new TextDecoder().decode(chunk)).slice(-256);
    const matched = /GETSECRET:([0-9a-f]{32}),OK/i.exec(this.shellBuffer);
    const waiter = [...this.waiters].find(({kind}) => kind === "shell");
    if (matched && waiter) {
      this.shellBuffer = "";
      waiter.resolve(matched[1]);
    }
  }

  frames(value) {
    const chunk = new Uint8Array(value.buffer, value.byteOffset, value.byteLength);
    this.frameBuffer = join(this.frameBuffer, chunk);
    for (;;) {
      const marker = this.frameBuffer.indexOf(0xf5);
      if (marker < 0) {
        this.frameBuffer = new Uint8Array();
        return;
      }
      if (marker) this.frameBuffer = this.frameBuffer.slice(marker);
      if (this.frameBuffer.length < FRAME_HEADER) return;
      const h = view(this.frameBuffer);
      const length = h.getUint16(1);
      const command = h.getUint16(9);
      const plainReply = h.getUint16(3) === 0xffff && command === 0x0048;
      if (length > 2048 || (plainReply && length < 4)) {
        this.frameBuffer = this.frameBuffer.slice(1);
        continue;
      }
      const end = FRAME_HEADER + length - (plainReply ? 4 : 0);
      if (this.frameBuffer.length < end) return;
      const body = this.frameBuffer.slice(FRAME_HEADER, end);
      this.frameBuffer = this.frameBuffer.slice(end);
      if (h.getUint16(3) !== 0xffff) continue;
      if (command === EVENT) {
        if (this.events.length === 32) this.events.shift();
        this.events.push(body);
      } else {
        const waiter = [...this.waiters].find(({kind}) => kind === command);
        if (waiter) this.open(body).then(waiter.resolve, () => {});
      }
    }
  }

  async open(body) {
    const result = new Uint8Array(await crypto.subtle.decrypt({name:"AES-CBC", iv:IV}, this.key, body));
    if (result.length < 4 || view(result).getUint32(result.length - 4, true) !== crc32(result.subarray(0,-4))) {
      throw new Error("Invalid watch reply");
    }
    return result.subarray(0,-4);
  }

  async write(characteristic, data) {
    if (characteristic.properties.write) await characteristic.writeValueWithResponse(data);
    else await characteristic.writeValueWithoutResponse(data);
  }

  async exchange(kind, send, data, limit = 5500) {
    let waiter;
    let timer;
    try {
      return await new Promise((resolve, reject) => {
        waiter = {kind, resolve, reject};
        this.waiters.add(waiter);
        timer = setTimeout(() => reject(new WatchError("The watch didn’t respond.", "timeout", true)), limit);
        Promise.resolve().then(() => send(data)).catch(reject);
      });
    } finally {
      clearTimeout(timer);
      this.waiters.delete(waiter);
    }
  }

  async command(id, payload) {
    const encrypted = new Uint8Array(await crypto.subtle.encrypt(
      {name:"AES-CBC", iv:IV}, this.key, join(payload, u32(crc32(payload))),
    ));
    const header = new Uint8Array(FRAME_HEADER);
    const h = view(header);
    header[0] = 0xf5;
    h.setUint16(1, encrypted.length);
    h.setUint16(3, 0xffff);
    h.setUint16(5, 1);
    h.setUint16(7, 1);
    h.setUint16(9, id);
    return this.exchange(id | 0xa000, (frame) => this.write(this.chars.commandOut, frame), join(header, encrypted));
  }

  async call(id, data) {
    const result = await this.command(id, data);
    if (result[0] === 7) throw new WatchError("Open Authenticator on your watch, then check again.", "app_closed", true);
    if (result[0] !== 0) throw new WatchError("The watch declined the request. Return to the account list and try again.");
    return result.subarray(1);
  }

  async identify() {
    const result = await this.call(INFO, bytes(0xfe));
    if (result.length < 5 || (result[5] ?? 1) !== 1) {
      throw new WatchError("Select a Watch Pro 2 with the FMC app loader installed.", "model");
    }
    this.model = 1;
    this.slots = view(result).getUint32(0, true) >= 8 ? 16 : 8;
  }

  async ping() {
    const reply = await this.call(PING, bytes(0));
    if (reply.length !== 2) throw new WatchError("The app loader did not return its status.", "loader");
    return {slot:reply[0], paused:Boolean(reply[1] & 2)};
  }

  async info(slot) {
    const raw = await this.call(INFO, bytes(slot));
    if (raw.length === 0) return null;
    if (raw.length !== 64) throw new WatchError("The watch returned an invalid app record.", "loader");
    const name = text(raw.subarray(8,32)).split("\0")[0];
    return {name, raw};
  }

  async send(slot, packet) {
    await this.call(SEND, join(bytes(slot), packet));
  }

  async receive(slot, matches) {
    const expires = performance.now() + 5000;
    do {
      while (this.events.length) {
        const frame = await this.open(this.events.shift()).catch(() => null);
        if (frame?.[1] === slot && matches(frame.subarray(2))) return frame.subarray(2);
      }
      if (performance.now() >= expires) break;
      await delay(100);
      if (!this.events.length) await this.ping();
    } while (true);
    throw new WatchError("Authenticator didn’t answer. Make sure it is open on the watch.", "app_timeout", true);
  }
}

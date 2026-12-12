import {test} from "node:test";
import assert from "node:assert/strict";
import {WatchAccounts} from "../watch-accounts.js";

test("browser setup generates a fresh key, compares the code and waits for watch approval", async () => {
  const saved = new Map();
  globalThis.localStorage = {
    getItem: (key) => saved.get(key) ?? null,
    setItem: (key, value) => saved.set(key, value),
    removeItem: (key) => saved.delete(key),
  };
  const account = new WatchAccounts();
  let request, key, approved = false;
  account.watch = {
    device: {id: "demo-watch", gatt: {connected: true}}, model: 1, slots: 16,
    connect: async () => {}, ping: async () => ({slot: 0, paused: false}),
    info: async () => ({name: "Authenticator"}),
    send: async (_, bytes) => {
      request = bytes.slice();
      if (request[0] === 74) key = request.slice(1);
    },
    receive: async (_, accept) => {
      if (request[0] === 72) return new Uint8Array([72, account.watch.locked ? 1 : 0]);
      if (request[0] === 74) {
        assert.equal(key.length, 64);
        assert.equal(saved.size, 0);
        const response = new Uint8Array([74, 0]);
        assert.ok(accept(response));
        return response;
      }
      const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", key));
      assert.deepEqual(request.slice(1), digest);
      assert.equal(approved, true);
      const response = new Uint8Array([79, 0]);
      assert.ok(accept(response));
      return response;
    },
  };
  const showCode = asyncCode => {
    const expected = key;
    assert.equal(expected.length, 64);
    assert.match(asyncCode, /^\d{6}$/u);
    assert.equal(saved.size, 0);
    approved = true;
  };
  await account.approve(showCode, new AbortController().signal);
  const stored = saved.get(account.storageKey);
  assert.equal(stored, "T:" + Buffer.from(key).toString("base64"));
  await account.attach();
  assert.equal(account.channel.marker, 66);
  assert.deepEqual(account.channel.key, key);
  account.watch.locked = true;
  await assert.rejects(account.attach(), {code: "locked"});
  assert.equal(saved.get(account.storageKey), stored);
  account.watch.locked = false;
  await account.attach();
  assert.deepEqual(account.channel.key, key);
  saved.set(account.storageKey, "T:invalid!");
  account.channel = null;
  await assert.rejects(account.attach(), {code:"setup"});
  assert.equal(saved.has(account.storageKey), false);
  saved.set(account.storageKey, stored);
  await account.attach();
  const originalRows = account.rows;
  account.rows = async () => { throw Object.assign(new Error("timeout"), {code:"app_timeout"}); };
  await assert.rejects(account.perform("list"), {code:"setup"});
  assert.equal(account.channel, null);
  account.rows = originalRows;
  const first = key.slice();
  saved.clear(); approved = false;
  await account.approve(showCode, new AbortController().signal);
  assert.notDeepEqual(key, first);
});

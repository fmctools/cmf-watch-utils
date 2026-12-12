import assert from 'node:assert/strict';
import { test } from 'node:test';
import { setupPcmPlayback } from '../web/pcm-playback.mjs';

test('WP1 PCM playback schedules signed guest samples and mutes when disabled', () => {
  const oldWindow = globalThis.window, oldAudio = globalThis.AudioContext;
  const sources = [], buffers = [], gains = [];
  globalThis.window = new EventTarget();
  globalThis.AudioContext = class {
    currentTime = 1;
    state = 'running';
    destination = {};
    createGain() { const gain = { gain: { value: 0 }, connect() {} }; gains.push(gain); return gain; }
    createBuffer(channels, length, rate) {
      assert.equal(channels, 1); assert.equal(rate, 32000);
      const data = new Float32Array(length); buffers.push(data); return { getChannelData: () => data };
    }
    createBufferSource() { const source = { connect() {}, start(when) { this.when = when; } }; sources.push(source); return source; }
  };
  try {
    const bytes = new Uint8Array(12 + 16000), data = new DataView(bytes.buffer);
    data.setUint32(0, 32000, true); data.setUint32(4, 8000, true); data.setUint32(8, 1, true);
    for (let i = 0; i < 8000; i++) data.setInt16(12 + i * 2, i % 2 ? -16384 : 16384, true);
    const control = new EventTarget(); control.checked = true;
    const runtime = { FS: { stat: () => ({ ino: 1, mtime: new Date(1) }), readFile: () => bytes } };
    const player = setupPcmPlayback(control, () => runtime, () => true);
    window.dispatchEvent(new Event('pointerup')); player.tick();
    assert.equal(sources.length, 1); assert.equal(buffers[0][0], .5); assert.equal(buffers[0][1], -.5);
    assert.equal(sources[0].when, 1.025); assert.ok(buffers[0].length <= 8000);
    control.checked = false; control.dispatchEvent(new Event('change')); player.tick();
    assert.equal(gains[0].gain.value, 0); assert.equal(sources.length, 1);
  } finally { globalThis.window = oldWindow; globalThis.AudioContext = oldAudio; }
});

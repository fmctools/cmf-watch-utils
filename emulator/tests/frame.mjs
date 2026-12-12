import assert from 'node:assert/strict';
import test from 'node:test';
import {setupFrame} from '../web/frame.mjs';

function controls(run) {
  const previous = {document: globalThis.document, Image: globalThis.Image, create: URL.createObjectURL, revoke: URL.revokeObjectURL};
  const images = [], revoked = [];
  const label = {}, clear = {}, listeners = {};
  const color = {value: 'dark-grey', selectedOptions: [{dataset: {}}], addEventListener: (name, fn) => { listeners[name] = fn; }};
  const box = {dataset: {}, style: {setProperty(name, value) { this[name] = value; }}};
  const file = {value: '', parentElement: {querySelector: () => label}, closest: () => ({querySelector: () => clear})};
  globalThis.document = {getElementById: id => ({'frame-color': color, 'case': box, 'frame-file': file})[id]};
  globalThis.Image = class {constructor() { images.push(this); }};
  let next = 0;
  URL.createObjectURL = () => `blob:frame-${++next}`;
  URL.revokeObjectURL = url => revoked.push(url);
  try { run({images, revoked, label, clear, color, box, file, listeners}); }
  finally { globalThis.document = previous.document; globalThis.Image = previous.Image; URL.createObjectURL = previous.create; URL.revokeObjectURL = previous.revoke; }
}

test('shared frame loader resolves assets beside each model and ignores stale image loads', () => {
  for (const model of ['watch-pro', 'watch-pro-2', 'watch-pro-3']) controls(({images, color, box, listeners}) => {
    const frame = setupFrame({baseURL: `https://example.test/emulator/${model}/watch.js`});
    frame.load();
    assert.equal(images[0].src, `https://example.test/emulator/${model}/frames/dark-grey.png`);
    color.value = 'orange'; listeners.change();
    images[0].onload(); assert.equal(frame.image, undefined);
    images[1].onload(); assert.equal(frame.image, images[1]); assert.equal(box.dataset.frame, 'orange');
  });
});

test('frame overrides keep per-color selections and release replaced object URLs', () => controls(({images, color, label, clear, revoked, listeners}) => {
  const frame = setupFrame();
  frame.setFile({name: 'custom.png'}); images[0].onload();
  assert.equal(label.textContent, 'custom.png'); assert.equal(clear.hidden, false);
  color.value = 'silver'; listeners.change();
  assert.deepEqual(revoked, ['blob:frame-1']); assert.equal(clear.hidden, true);
  color.value = 'dark-grey'; listeners.change(); images.at(-1).onload();
  assert.equal(frame.image.src, 'blob:frame-2');
  frame.setFile(); assert.equal(label.textContent, 'Select file'); assert.equal(clear.hidden, true);
  assert.deepEqual(revoked, ['blob:frame-1', 'blob:frame-2']);
}));

test('hosted pages without bundled frames accept only user-provided artwork', () => controls(({images, box}) => {
  const frame = setupFrame({allowBuiltIn: false});
  frame.load(); assert.equal(images.length, 0); assert.equal(box.dataset.frame, undefined);
  frame.setFile({name:'frame.png'}); images[0].onload(); assert.equal(frame.image, images[0]);
}));

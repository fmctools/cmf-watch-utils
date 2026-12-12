import assert from 'node:assert/strict';
import {test} from 'node:test';
import {prepareHostedIsolation} from '../web/hosted-isolation.mjs';

function fixture({hosted = true, isolated = false, query = '', controlled = false, blocked = false, supported = true} = {}) {
  const state = {replaced: [], messages: [], removed: [], controls: [{disabled: false}], registrations: []};
  const worker = {controller: controlled, addEventListener: (_, fn) => {state.changed = fn;}, removeEventListener: (_, fn) => {state.removed.push(fn);}, register: async path => {state.registrations.push(path); if (blocked) throw Error('blocked');}};
  state.environment = {document: {body: {hasAttribute: () => hosted}}, crossOriginIsolated: isolated, location: {href: 'https://example.test/emulator/watch-pro/' + query, replace: url => state.replaced.push(String(url))}, history: {replaceState: (_, __, url) => {state.cleaned = String(url);}}, navigator: supported ? {serviceWorker: worker} : {}};
  state.run = () => prepareHostedIsolation({status: (...args) => state.messages.push(args), controls: state.controls}, state.environment);
  return state;
}

test('local and isolated sessions proceed without registering a worker', async () => {
  for (const options of [{hosted: false}, {isolated: true}]) {
    const f = fixture(options); assert.equal(await f.run(), true); assert.deepEqual(f.registrations, []);
  }
});
test('hosted first visit waits for control and reloads exactly once', async () => {
  const f = fixture({controlled: true, query: '?idle=1&boot-draft=opaque'});
  assert.equal(await f.run(), false); f.changed();
  assert.equal(f.replaced.length, 1); assert.equal(f.controls[0].disabled, true);
  const u = new URL(f.replaced[0]); assert.equal(u.searchParams.get('boot-draft'), 'opaque'); assert.equal(u.searchParams.get('idle'), '1'); assert.equal(u.searchParams.get('isolation-reload'), '1');
});
test('unsupported and failed isolation cannot cause reload loops', async () => {
  for (const options of [{supported: false}, {query: '?isolation-reload=1'}, {blocked: true}]) {
    const f = fixture(options); assert.equal(await f.run(), false); assert.equal(f.replaced.length, 0); assert.equal(f.messages.at(-1)[1], true); assert.equal(f.controls[0].disabled, true);
  }
});
test('successful isolated reload removes only its marker', async () => {
  const f = fixture({isolated: true, query: '?isolation-reload=1&idle=1'});
  assert.equal(await f.run(), true); const u = new URL(f.cleaned); assert.equal(u.searchParams.has('isolation-reload'), false); assert.equal(u.searchParams.get('idle'), '1');
});

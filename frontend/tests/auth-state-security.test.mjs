import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';

function deferred() {
  let resolve;
  const promise = new Promise(done => { resolve = done; });
  return { promise, resolve };
}
const user = id => ({ id, username: `dummy-${id}`, email: `dummy-${id}@example.test` });
const response = id => Response.json({ data: user(id) });

// Exercise the provider's async identity decisions with deterministic hook slots.
function setup(logoutUser = async () => {}) {
  const slots = []; let cursor = 0;
  const records = new Map([['equifolio_user', JSON.stringify(user(1))]]);
  const requests = [];
  const effects = [];
  const window = new EventTarget();
  const document = new EventTarget();
  document.visibilityState = 'visible';
  const react = {
    createContext: () => ({ Provider: 'provider' }),
    useEffect(effect) { effects.push(effect); },
    useState(initial) {
      const index = cursor++;
      if (!(index in slots)) slots[index] = typeof initial === 'function' ? initial() : initial;
      return [slots[index], value => { slots[index] = typeof value === 'function' ? value(slots[index]) : value; }];
    },
    useRef(initial) {
      const index = cursor++;
      return slots[index] ??= { current: initial };
    },
    Fragment: Symbol.for('react.fragment'),
  };
  const exports = {};
  const code = ts.transpileModule(fs.readFileSync('src/context/AuthContext.tsx', 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX },
  }).outputText;
  vm.runInNewContext(code, { exports, console, window, document, localStorage: {
    getItem: key => records.get(key) ?? null,
    setItem: (key, value) => records.set(key, value),
    removeItem: key => records.delete(key),
  }, fetch: () => {
    const request = deferred(); requests.push(request); return request.promise;
  }, require(name) {
    if (name === 'react') return { default: react, ...react };
    if (name === 'react/jsx-runtime') return { jsx: (type, props, key) => ({ type, props, key }) };
    if (name === '../services/api') return { logoutUser };
    throw new Error(`Unexpected dependency ${name}`);
  } });
  return { requests, records, window, document, startEffects() {
    const cleanups = effects.splice(0).map(effect => effect());
    return () => cleanups.forEach(cleanup => cleanup?.());
  }, render() {
    cursor = 0;
    return exports.AuthProvider({ children: null }).props.value;
  } };
}

test('an older identity response cannot replace the latest account', async () => {
  const h = setup(); const auth = h.render();
  const older = auth.refreshUser(); const newer = auth.refreshUser();
  h.requests[1].resolve(response(2)); await newer;
  h.requests[0].resolve(response(1)); await older;
  assert.equal(h.render().user.id, 2);
  assert.equal(JSON.parse(h.records.get('equifolio_user')).id, 2);
});

test('an obsolete unauthorized response cannot clear a newer authenticated identity', async () => {
  const h = setup(); const auth = h.render();
  const older = auth.refreshUser(); const newer = auth.refreshUser();
  h.requests[1].resolve(response(2)); await newer;
  h.requests[0].resolve(new Response(null, { status: 401 })); await older;
  assert.equal(h.render().user.id, 2);
});

test('an in-flight identity refresh cannot restore a successfully logged-out account', async () => {
  const h = setup(); const auth = h.render();
  const pending = auth.refreshUser(); await auth.logout();
  h.requests[0].resolve(response(1)); await pending;
  assert.equal(h.render().user, null);
});

test('failed logout preserves the displayed account', async () => {
  const h = setup(async () => { throw new Error('dummy logout failure'); });
  await assert.rejects(h.render().logout());
  assert.equal(h.render().user.id, 1);
});

for (const kind of ['storage', 'focus', 'visibilitychange']) {
  test(`revalidates server identity on ${kind} and cleans up listeners`, async () => {
    const h = setup(); h.render(); const cleanup = h.startEffects();
    h.requests[0].resolve(response(1));
    await new Promise(done => setImmediate(done));
    const target = kind === 'visibilitychange' ? h.document : h.window;
    const event = new Event(kind);
    if (kind === 'storage') Object.defineProperty(event, 'key', { value: 'equifolio_user' });
    target.dispatchEvent(event);
    assert.equal(h.requests.length, 2);
    h.requests[1].resolve(response(2));
    await new Promise(done => setImmediate(done));
    assert.equal(h.render().user.id, 2);
    cleanup(); target.dispatchEvent(event);
    assert.equal(h.requests.length, 2);
  });
}

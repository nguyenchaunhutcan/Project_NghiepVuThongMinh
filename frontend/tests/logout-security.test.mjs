import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';

function setup(handler) {
  const records = new Map([['equifolio_user', '{"id":42,"username":"dummy"}'], ['equifolio_token', 'legacy-dummy']]);
  const requests = [];
  const globals = { Headers, Response, console, localStorage: {
    getItem: key => records.get(key) ?? null,
    removeItem: key => records.delete(key),
  }, fetch: async (url, options) => {
    requests.push({ url, options });
    return handler(url, options);
  } };
  const modules = new Map();
  function load(path) {
    if (modules.has(path)) return modules.get(path);
    const exports = {};
    const code = ts.transpileModule(fs.readFileSync(`src/services/${path}.ts`, 'utf8'), {
      compilerOptions: { module: ts.ModuleKind.CommonJS },
    }).outputText;
    vm.runInNewContext(code, { ...globals, exports, require: name => load(name.slice(2)) });
    modules.set(path, exports);
    return exports;
  }
  return { api: load('api'), records, requests };
}

const csrf = () => Response.json({ data: { token: 'dummy-masked-token', headerName: 'X-XSRF-TOKEN' } });

for (const status of [403, 429, 500]) {
  test(`logout rejection ${status} preserves the identity and reports failure`, async () => {
    const h = setup(url => url.endsWith('/csrf') ? csrf() : Response.json({ message: 'Logout rejected' }, { status }));
    await assert.rejects(h.api.logoutUser());
    assert.ok(h.records.has('equifolio_user'));
    assert.equal(h.requests.filter(call => call.url.endsWith('/logout')).length, 1);
  });
}

test('transport failure preserves the identity and reports failure', async () => {
  const h = setup(url => {
    if (url.endsWith('/csrf')) return csrf();
    throw new Error('dummy offline');
  });
  await assert.rejects(h.api.logoutUser());
  assert.ok(h.records.has('equifolio_user'));
});

test('failed CSRF acquisition cannot be reported as logout success', async () => {
  const h = setup(() => Response.json({ status: 'ERROR' }, { status: 503 }));
  await assert.rejects(h.api.logoutUser());
  assert.ok(h.records.has('equifolio_user'));
  assert.equal(h.requests.length, 1);
});

test('successful server logout clears cached identity and legacy token', async () => {
  const h = setup(url => url.endsWith('/csrf') ? csrf() : Response.json({ status: 'SUCCESS' }));
  await h.api.logoutUser();
  assert.equal(h.records.has('equifolio_user'), false);
  assert.equal(h.records.has('equifolio_token'), false);
  const request = h.requests.find(call => call.url.endsWith('/logout'));
  assert.equal(request.options.credentials, 'include');
  assert.equal(request.options.headers.get('X-XSRF-TOKEN'), 'dummy-masked-token');
});

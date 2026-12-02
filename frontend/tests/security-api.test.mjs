import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';

function source(path) {
  return fs.readFileSync(new URL(path, import.meta.url), 'utf8');
}

function execute(path, globals) {
  const code = ts.transpileModule(source(path), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX },
  }).outputText;
  const exports = {};
  vm.runInNewContext(code, { exports, console: { warn() {} }, require(name) {
    if (name === './http') return { apiFetch: (...args) => globals.fetch(...args) };
    if (name === './account') return execute('../src/services/account.ts', globals);
    throw new Error(`Unexpected dependency: ${name}`);
  }, ...globals });
  return exports;
}

test('chat never reads or sends a personal API key, even from an old JS caller', async () => {
  const requests = [];
  const api = execute('../src/services/api.ts', {
    localStorage: { getItem() { throw new Error('Credentials must not be read'); } },
    fetch: async (url, options) => {
      requests.push({ url, options });
      return { ok: true, json: async () => ({ data: { reply: 'mock answer', referenceSources: [] } }) };
    },
  });
  assert.equal((await api.sendCopilotMessage('hello', 'old-client-key')).reply, 'mock answer');
  assert.equal(requests.length, 1);
  assert.equal(requests[0].url, '/api/v1/copilot/chat');
  assert.deepEqual(JSON.parse(requests[0].options.body), { message: 'hello' });
  assert.equal(requests[0].options.credentials, 'include');
  for (const removed of ['saveCopilotApiKey', 'registerTrackedStock', 'triggerMarketSync', 'syncExternalMarket']) {
    assert.equal(api[removed], undefined);
  }
});

test('failed status requests cannot pretend service account authentication is configured', async () => {
  for (const fetch of [async () => ({ ok: false }), async () => { throw new Error('offline'); }]) {
    const api = execute('../src/services/api.ts', { fetch });
    const status = await api.getCopilotStatus();
    assert.equal(status.hasApiKey, false);
    assert.equal(status.serviceAccountLoaded, false);
    assert.equal(status.authMode, 'UNKNOWN');
  }
});

test('startup removes the legacy key before render and tolerates unavailable storage', () => {
  for (const blocked of [false, true]) {
    const events = [];
    execute('../src/main.tsx', {
      document: { getElementById: () => ({}) },
      localStorage: { removeItem(key) {
        events.push(key);
        if (blocked) throw new Error('storage unavailable');
      } },
      require(name) {
        if (name === 'react-dom/client') return { default: { createRoot: () => ({ render: () => events.push('render') }) } };
        if (name === 'react') return { default: { StrictMode: 'strict' } };
        return { default: () => null, jsx: () => null, jsxs: () => null };
      },
    });
    assert.deepEqual(events, ['gemini_api_key', 'render']);
  }
});

test('chat failures are reported and never become fabricated financial replies', async () => {
  for (const fetch of [
    async () => ({ ok: false, status: 503, json: async () => ({ message: 'Upstream unavailable' }) }),
    async () => { throw new Error('offline'); },
    async () => ({ ok: true, json: async () => ({ data: {} }) }),
  ]) {
    const api = execute('../src/services/api.ts', { fetch });
    await assert.rejects(api.sendCopilotMessage('Tỷ trọng vàng?'));
  }
});

test('chat sends only bounded conversational history and carries structured sources', async () => {
  const requests = [];
  const sources = [{ id: '2', kind: 'ALLOCATION', title: 'Phân bổ tài sản', excerpt: 'Vàng 46%, mục tiêu 35%.', url: '' }];
  const api = execute('../src/services/api.ts', {
    fetch: async (url, options) => { requests.push(JSON.parse(options.body)); return { ok: true, json: async () => ({ data: { reply: 'Vàng cao hơn mục tiêu [2].', mode: 'DATA_ONLY', sources } }) }; },
  });
  const history = Array.from({ length: 12 }, (_, i) => ({ role: i % 2 ? 'assistant' : 'user', content: 'a'.repeat(2400), apiKey: 'ignored' }));
  const response = await api.sendCopilotMessage('Vậy còn vàng?', history);
  assert.equal(requests[0].history.length, 8);
  assert.equal(requests[0].history[0].content.length, 2000);
  assert.equal(requests[0].history[0].apiKey, undefined);
  assert.equal(response.sources[0].id, '2');
  assert.equal(response.mode, 'DATA_ONLY');
});

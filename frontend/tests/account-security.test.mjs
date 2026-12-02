import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';
function module(path, globals = {}) {
  const exports = {};
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(new URL(path, import.meta.url), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
  }).outputText, { exports, TextEncoder, require(name) { if (name === './http') return { apiFetch: (...args) => globals.fetch(...args) }; throw new Error(name); }, ...globals });
  return exports;
}
test('password policy counts Unicode characters and rejects BCrypt truncation', () => {
  const { passwordError } = module('../src/utils/passwordPolicy.ts');
  assert.notEqual(passwordError('a'.repeat(11)), '');
  assert.equal(passwordError('a'.repeat(12)), '');
  assert.equal(passwordError('ắ'.repeat(24)), '');
  assert.notEqual(passwordError('ắ'.repeat(25)), '');
  assert.notEqual(passwordError('😀'.repeat(8)), '');
  assert.notEqual(passwordError(' '.repeat(20)), '');
});
test('account API never accepts an account id or stores credentials and uses cookie authentication', async () => {
  const requests = [];
  const api = module('../src/services/account.ts', { fetch: async (url, options) => {
    requests.push({ url, options });
    return { ok: true, json: async () => ({ data: { id: 17 } }) };
  } });
  await api.updateAccount({ username: 'newname', email: 'a@example.test', displayName: 'Name', currentPassword: 'old123' });
  await api.changeAccountPassword('old123', 'new-password-2026');
  assert.deepEqual(requests.map(r => r.url), ['/api/v1/account/profile', '/api/v1/account/password']);
  for (const request of requests) {
    assert.equal(request.options.credentials, 'include');
    assert.equal(request.options.headers.Authorization, undefined);
    assert.equal(JSON.parse(request.options.body).id, undefined);
  }
});
test('invalid CORS/HTML responses become a readable error instead of JSON parser details', async () => {
  const { readAccountResponse } = module('../src/services/account.ts');
  await assert.rejects(readAccountResponse({ ok: false, status: 502, json: async () => { throw new SyntaxError('Unexpected token <'); } }), /máy chủ/);
  await assert.rejects(readAccountResponse({ ok: false, status: 400, json: async () => ({ status: 'VALIDATION_ERROR', data: { password: 'Mật khẩu cần 12 ký tự' } }) }), /12 ký tự/);
});

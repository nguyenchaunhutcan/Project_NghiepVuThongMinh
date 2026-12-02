import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';
function setup(handler) {
 const exports = {}; const calls = [];
 const code = ts.transpileModule(fs.readFileSync('src/services/http.ts','utf8'), {compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText;
 vm.runInNewContext(code, {exports, Headers, fetch:async(url, options) => {
  calls.push({url,options});
  if(url.endsWith('/csrf')) return Response.json({data:{token:'masked-token',headerName:'X-XSRF-TOKEN'}});
  return handler(url,options,calls);
 }});
 return {...exports,calls};
}
test('shares CSRF fetch and attaches protection only to API mutations', async()=>{
 const h=setup(()=>Response.json({}));
 await Promise.all([h.apiFetch('/api/v1/ledger/orders',{method:'POST'}),h.apiFetch('/api/v1/account/profile',{method:'PUT'})]);
 assert.equal(h.calls.filter(c=>c.url.endsWith('/csrf')).length,1);
 assert.equal(h.calls[1].options.headers.get('X-XSRF-TOKEN'),'masked-token');
 await h.apiFetch('https://example.test/data'); assert.equal(h.calls.at(-1).options.headers,undefined);
});
test('retries explicit CSRF rejection once, never retries a server failure or rate limit',async()=>{
 for(const status of [429,500]) {
  const h=setup(()=>Response.json({status:'ERROR'},{status}));
  assert.equal((await h.apiFetch('/api/v1/test',{method:'POST'})).status,status);
  assert.equal(h.calls.length,2);
 }
 const h=setup(()=>Response.json({status:'CSRF_INVALID'},{status:403}));
 assert.equal((await h.apiFetch('/api/v1/test',{method:'POST'})).status,403);
 assert.equal(h.calls.length,4);
});
test('login refreshes the token before the next write',async()=>{
 const h=setup(()=>Response.json({}));
 await h.apiFetch('/api/v1/auth/login',{method:'POST'}); await h.apiFetch('/api/v1/test',{method:'POST'});
 assert.equal(h.calls.filter(c=>c.url.endsWith('/csrf')).length,2);
});

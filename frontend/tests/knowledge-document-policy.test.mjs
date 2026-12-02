import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';

const exports = {};
vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/utils/knowledgeDocumentPolicy.ts', 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
}).outputText, { exports });
const { knowledgeDocumentError: error, KNOWLEDGE_CONTENT_LIMIT: limit } = exports;
const document = { title: 'Ghi chú', source: 'Sách tài chính', content: 'Lãi suất: 5.5%/năm.\nGiá < 100 và > 50.\tGhi chú 😀' };

test('plain Vietnamese text and exact length bounds match backend admission', () => {
  assert.equal(limit, 5000);
  assert.equal(error(document), '');
  assert.equal(error({ ...document, content: 'ắ'.repeat(5000) }), '');
  assert.match(error({ ...document, content: 'a'.repeat(5001) }), /5000/);
  assert.match(error({ ...document, title: 'a'.repeat(121) }), /120/);
  assert.match(error({ ...document, source: 'a'.repeat(501) }), /500/);
  for (const field of ['title', 'source', 'content']) assert.notEqual(error({ ...document, [field]: '  ' }), '');
});

test('links and markup are rejected in all user document fields', () => {
  for (const text of [
    'https://example.test', 'HTTP://example.test/path', 'www.example.com', 'example.vn/path',
    '//example.test', 'ftp://example.test', 'mailto:dummy@example.test', '127.0.0.1:8080',
    'localhost:8080', '[Xem thêm](/tai-lieu)', '<b>Ghi chú</b>', '<script>alert(1)</script>',
    '<!-- ghi chú -->', 'https\u200b://example.test', 'ｈｔｔｐｓ：／／ｅｘａｍｐｌｅ．ｃｏｍ', 'a\u0000b',
  ]) {
    for (const field of ['title', 'source', 'content']) assert.match(error({ ...document, [field]: text }), /văn bản thuần/, `${field}: ${text}`);
  }
});

test('document form blocks invalid submission before sending the request', async () => {
  const ui = {};
  const calls = [];
  const states = [];
  let slot = 0;
  const jsx = (type, props) => ({ type, props });
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/components/personal/KnowledgeLibrary.tsx', 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, jsx: ts.JsxEmit.ReactJSX },
  }).outputText, { exports: ui, FormData: class {
    constructor(values) { this.values = values; }
    get(key) { return this.values[key]; }
  }, require(name) {
    if (name === 'react') return {
      useState(initial) { const index = slot++; return [index === 0 ? true : initial, value => states.push(value)]; },
      useRef: () => ({ current: null }), useEffect: () => {},
    };
    if (name === 'react/jsx-runtime') return { jsx, jsxs: jsx };
    if (name === 'lucide-react') return { Plus: 'plus', Search: 'search' };
    if (name.endsWith('/AuthContext')) return { useAuth: () => ({ isAuthenticated: true, user: { id: 7 } }) };
    if (name.endsWith('/personalTools')) return { personalRequest: async (...args) => { calls.push(args); } };
    if (name.endsWith('/AccountDialog')) return { AccountDialog: 'dialog' };
    if (name.endsWith('/PasswordField')) return { accountInput: '', accountButton: '' };
    if (name.endsWith('/knowledgeDocumentPolicy')) return exports;
    throw new Error(`Unexpected import ${name}`);
  } });
  const nodes = [];
  function walk(node) {
    if (Array.isArray(node)) return node.forEach(walk);
    if (node && typeof node === 'object') { nodes.push(node); walk(node.props?.children); }
  }
  walk(ui.KnowledgeLibrary());
  const form = nodes.find(node => node.type === 'form' && node.props.onSubmit.name === 'ingest');
  assert.ok(form);
  const textarea = nodes.find(node => node.type === 'textarea');
  assert.equal(textarea.props.maxLength, 5000);
  for (const invalid of [{ ...document, content: 'a'.repeat(5001) }, { ...document, source: 'https://example.test' }, { ...document, content: '<b>text</b>' }]) {
    await form.props.onSubmit({ preventDefault() {}, currentTarget: invalid });
  }
  assert.equal(calls.length, 0);
  assert.ok(states.some(value => typeof value === 'string' && value.includes('văn bản thuần')));
  await form.props.onSubmit({ preventDefault() {}, currentTarget: document });
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], 'knowledge/documents');
});

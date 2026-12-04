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

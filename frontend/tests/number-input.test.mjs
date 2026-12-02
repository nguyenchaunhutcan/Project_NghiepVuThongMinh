import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';

const code = ts.transpileModule(fs.readFileSync(new URL('../src/utils/numberInput.ts', import.meta.url), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS },
}).outputText;
const exports = {};
vm.runInNewContext(code, { exports });
const { formatNumberInput, parseNumberInput, numberInputError } = exports;

test('money is grouped without changing the raw numeric value', () => {
  for (const [raw, shown] of [['5000000', '5.000.000'], ['0', '0'], ['', ''], ['123456789012345', '123.456.789.012.345']]) {
    assert.equal(formatNumberInput(raw), shown);
    assert.equal(parseNumberInput(shown), raw);
  }
  assert.equal(parseNumberInput('5.000.000 ₫'), '5000000');
});

test('decimal quantities and trailing commas remain editable', () => {
  assert.equal(parseNumberInput('1.234,50', 4), '1234.50');
  assert.equal(formatNumberInput('1234.50'), '1.234,50');
  assert.equal(parseNumberInput('1,', 4), '1.');
  assert.equal(formatNumberInput('1.'), '1,');
  assert.equal(parseNumberInput(',5', 4), '0.5');
});

test('paste cannot silently convert scientific notation or negative money to a positive amount', () => {
  assert.equal(parseNumberInput('1e6'), null);
  assert.equal(parseNumberInput('abc5000'), null);
  assert.equal(parseNumberInput('1234567890123456'), null);
  assert.equal(parseNumberInput('-5.000'), '-5000');
  assert.notEqual(numberInputError('-5000', 0), '');
});

test('text inputs preserve bounds, lot sizes and decimal steps', () => {
  assert.equal(numberInputError('5000000', 1000, 10000000, 1000), '');
  assert.notEqual(numberInputError('999', 1000), '');
  assert.notEqual(numberInputError('11000000', 1000, 10000000), '');
  assert.notEqual(numberInputError('150', 100, undefined, 100), '');
  assert.equal(numberInputError('0.3', 0.1, undefined, 0.1), '');
  assert.equal(numberInputError(''), '');
});

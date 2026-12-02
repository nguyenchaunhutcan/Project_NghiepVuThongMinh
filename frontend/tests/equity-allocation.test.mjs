import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';
const exports = {};
vm.runInNewContext(ts.transpileModule(fs.readFileSync(new URL('../src/utils/equityAllocation.ts', import.meta.url), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS },
}).outputText, { exports });
const { readEquityRanking, readHistoricalAllocation } = exports;
const snapshot = JSON.parse(fs.readFileSync(new URL('../public/data/equity-ranking.json', import.meta.url)));

test('published reference scores keep provenance and never allow orders', () => {
  const ranking = readEquityRanking(snapshot);
  assert.equal(ranking.predictions.length, 33);
  assert.equal(ranking.predictions.filter(p => p.asset_type === 'ETF').length, 3);
  assert.equal(ranking.production_eligible, false);
  assert.equal(ranking.order_creation_allowed, false);
  assert.throws(() => readEquityRanking({ ...snapshot, production_eligible: true }));
  assert.throws(() => readEquityRanking({ ...snapshot, order_creation_allowed: true }));
});

test('missing, duplicate, or invalid scores fail closed rather than becoming fake ranks', () => {
  for (const value of [null, '<!DOCTYPE html>', {}, { ...snapshot, predictions: [] },
    { ...snapshot, predictions: [snapshot.predictions[0], snapshot.predictions[0]] },
    { ...snapshot, predictions: [{ ...snapshot.predictions[0], ordinal_score: NaN }] }]) {
    assert.throws(() => readEquityRanking(value));
  }
});

test('negative ordinal scores remain ordinal scores without probability conversion', () => {
  const ranking = readEquityRanking({ ...snapshot, predictions: [{ ticker: 'FPT', ordinal_score: -0.5, asset_type: 'STOCK' }] });
  assert.equal(ranking.predictions[0].ordinal_score, -0.5);
});

const allocation = weights => ({ observations: 252, from: '2025-10-23', to: '2026-10-23', optimal: { weights } });
test('allocation must exactly cover selected symbols and fully invest the stock budget', () => {
  assert.equal(readHistoricalAllocation(allocation({ FPT: 0.6, HPG: 0.4 }), ['FPT', 'HPG']).optimal.weights.FPT, 0.6);
  for (const weights of [{ FPT: 1 }, { FPT: 0.4, HPG: 0.4 }, { FPT: 1.1, HPG: -0.1 },
    { FPT: NaN, HPG: 1 }, { FPT: 0.5, TCB: 0.5 }]) {
    assert.throws(() => readHistoricalAllocation(allocation(weights), ['FPT', 'HPG']));
  }
  assert.throws(() => readHistoricalAllocation({ ...allocation({ FPT: 0.5, HPG: 0.5 }), observations: 4 }, ['FPT', 'HPG']));
});

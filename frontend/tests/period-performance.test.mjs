import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';
const exports = {};
vm.runInNewContext(ts.transpileModule(fs.readFileSync(new URL('../src/utils/periodPerformance.ts', import.meta.url), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS },
}).outputText, { exports });
const { periodPerformance } = exports;
const point = (date, navReturn) => ({ date, navReturn });
test('selected period is rebased; annual return compounds over its actual dates', () => {
  const result = periodPerformance([point('2026-01-01', 20), point('2027-07-01', 32)]);
  assert.ok(Math.abs(result.totalReturn - .1) < 1e-12);
  assert.ok(Math.abs(result.annualReturn - (1.1 ** (365.25 / 546) - 1)) < 1e-12);
  assert.ok(result.annualReturn < result.totalReturn);
  assert.equal(result.maxDrawdown, 0);
});
test('drawdown measures the flow-adjusted curve, including intermediate peaks', () => {
  const result = periodPerformance([point('2026-01-01', 0), point('2026-02-01', 20), point('2026-03-01', 8), point('2026-04-01', 15)]);
  assert.ok(Math.abs(result.maxDrawdown - .1) < 1e-12);
  assert.ok(Math.abs(result.totalReturn - .15) < 1e-12);
});
test('insufficient or invalid series are unavailable; total loss remains valid', () => {
  for (const series of [[], [point('2026-01-01', 0)], [point('bad', 0), point('2026-02-01', 1)], [point('2026-02-01', 0), point('2026-01-01', 1)], [point('2026-01-01', 0), point('2026-02-01', NaN)]]) assert.equal(periodPerformance(series), null);
  const loss = periodPerformance([point('2026-01-01', 0), point('2026-02-01', -100)]);
  assert.equal(loss.totalReturn, -1);
  assert.equal(loss.annualReturn, null);
  assert.equal(loss.maxDrawdown, 1);
});

test('new portfolio loss is not extrapolated into a misleading annual loss', () => {
  const recent = periodPerformance([point('2026-10-25', 0), point('2026-10-28', -.1)]);
  assert.ok(Math.abs(recent.totalReturn + .001) < 1e-12);
  assert.equal(recent.annualReturn, null);
  assert.equal(periodPerformance([point('2026-01-01', 0), point('2026-12-31', 10)]).annualReturn, null);
  assert.ok(periodPerformance([point('2026-01-01', 0), point('2027-01-01', 10)]).annualReturn > 0);
});

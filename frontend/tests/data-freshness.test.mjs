import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';
const exports={};vm.runInNewContext(ts.transpileModule(fs.readFileSync(new URL('../src/utils/dataFreshness.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText,{exports});
const {sessionStatus,formatSessionDate,formatSourceTime}=exports;
test('rejects missing and impossible sessions without inventing freshness',()=>{
 assert.equal(formatSessionDate('2026-02-30'),'Chưa rõ');assert.equal(formatSessionDate(undefined),'Chưa rõ');
 assert.equal(sessionStatus(null,new Date('2026-10-27T02:00:00Z')),'Chưa rõ phiên dữ liệu');
 assert.equal(sessionStatus('2026-10-28',new Date('2026-10-27T02:00:00Z')),'Ngày dữ liệu cần kiểm tra');
});
test('uses Vietnam time and completed weekdays rather than a 24 hour timeout',()=>{
 assert.equal(sessionStatus('2026-10-23',new Date('2026-10-26T02:00:00Z')),'Theo phiên tham chiếu');
 assert.equal(sessionStatus('2026-10-26',new Date('2026-10-27T02:00:00Z')),'Theo phiên tham chiếu');
 assert.equal(sessionStatus('2026-10-26',new Date('2026-10-27T10:00:00Z')),'Chưa có phiên mới');
 assert.equal(sessionStatus('2026-10-22',new Date('2026-10-27T02:00:00Z')),'Cần kiểm tra cập nhật');
 assert.equal(sessionStatus('2026-10-27',new Date('2026-10-27T02:00:00Z')),'Giá trong ngày có thể còn cập nhật');
 assert.equal(formatSessionDate('2026-10-27'),'27/10/2026');assert.match(formatSourceTime('2026-10-27T02:30:00Z'),/09:30/);
});

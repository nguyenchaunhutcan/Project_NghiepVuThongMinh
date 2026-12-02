import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';
const exports = {};
vm.runInNewContext(ts.transpileModule(fs.readFileSync(new URL('../src/utils/stockResearch.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText,{exports});
const {parseWatchlist,watchlistKey,searchStock}=exports;
test('watchlist rejects malformed storage, duplicates, arbitrary objects and oversize lists',()=>{
 for(const raw of [null,'broken','{}','null'])assert.equal(parseWatchlist(raw).length,0);
 assert.equal(JSON.stringify(parseWatchlist('["FPT","FPT",{"ticker":"HPG"},"<script>","hpg","VCB"]')),JSON.stringify(['FPT','VCB']));
 assert.equal(parseWatchlist(JSON.stringify(Array.from({length:75},(_,i)=>`A${i}`))).length,50);
});
test('guest and account preferences are isolated and Vietnamese search works without accents',()=>{
 assert.notEqual(watchlistKey(),watchlistKey(1));assert.notEqual(watchlistKey(1),watchlistKey(2));
 assert.ok(searchStock('Ngân hàng Đầu tư').includes(searchStock('dau tu')));
 assert.equal(searchStock(' FPT '),'fpt');
});

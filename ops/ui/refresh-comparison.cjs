// Compile only the comparison view against the pinned rollback module exports.
// Keep the comparison worker, calculation engine and the rest of the UI intact.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ts = require('../../frontend/node_modules/typescript');
const dir = path.resolve(process.argv[2]);
const entry = path.join(dir, 'assets/InvestmentComparisonTab-Bx_hnKG6.js');
const original = fs.readFileSync(entry, 'utf8');
const start = original.indexOf('function A({currentWeights:e,riskScore:t})');
const end = original.indexOf('function j({plan:e,profile:t})',start);
if(start < 0 || end < start) throw Error('Unsupported comparison baseline');
let source = fs.readFileSync(path.join(__dirname,'../../frontend/src/components/optimizer/InvestmentComparison.tsx'),'utf8');
source = source.replace(/^import .*;\r?\n/gm,'').replace("'../../workers/investmentComparison.worker.ts'", "'/assets/investmentComparison.worker-Y_GV2Tk0.js'");
let code = ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2020,module:ts.ModuleKind.ESNext,jsx:ts.JsxEmit.React,jsxFactory:'__comparisonH',jsxFragmentFactory:'x.Fragment'}}).outputText;
code = code.replace('export function InvestmentComparison','function InvestmentComparison');
if (/\bReact\.|\bexport\b|\bimport\s/.test(code)) throw Error('Unbound module dependency');
const aliases = 'const {useEffect,useMemo,useRef,useState}=m; const CartesianGrid=d,ComposedChart=f,Line=s,ResponsiveContainer=c,Tooltip=o,XAxis=u,YAxis=l,NumberInput=p,formatVND=a,useTheme=r,useAuth=i,COMPARISON_LOOKBACK=126,historicalEpisodes=b,STRATEGY_NAMES=h,validateComparisonData=y;';
const helper = 'function __comparisonH(type,props,...children){return x.jsx(type,{...props,...(children.length?{children:children.length===1?children[0]:children}:{})});}';
const updated = original.slice(0,start) + 'const A=(()=>{' + aliases + helper + code + '\nreturn InvestmentComparison;})();' + original.slice(end);
fs.writeFileSync(entry,updated);
console.log('Comparison view compiled: ' + crypto.createHash('sha256').update(updated).digest('hex'));

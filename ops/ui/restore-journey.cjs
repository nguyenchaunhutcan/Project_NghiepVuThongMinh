// Selective release patch: retain the exact rolled-back frontend and compile only
// InvestmentJourney. Refuse other baselines rather than modify an unknown bundle.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ts = require('../../frontend/node_modules/typescript');
const dist = path.resolve(process.argv[2] || '');
const name = 'app-Dn6CL72O.js';
const entry = path.join(dist, 'assets', name);
const original = fs.readFileSync(entry, 'utf8');
const digest = s => crypto.createHash('sha256').update(s).digest('hex');
if (digest(original) !== '751ee78d7d9535b93980ea8db71b9be329631e445691132f3232005d744c0f43') throw Error('Unsupported baseline');
const source = fs.readFileSync(path.join(__dirname, '../../frontend/src/components/guidance/InvestmentJourney.tsx'), 'utf8');
let component = ts.transpileModule(source, {compilerOptions:{target:ts.ScriptTarget.ES2020,module:ts.ModuleKind.ESNext,jsx:ts.JsxEmit.React,jsxFactory:'__journeyH',jsxFragmentFactory:'q.Fragment'}}).outputText;
component = component.replace(/import \{[^}]+\} from ['"]react['"];?/, 'const { useEffect, useRef, useState } = q;');
component = component.replace('export function InvestmentJourney', 'function InvestmentJourney').replace(/export \{\};?\s*$/, '');
if (/\bimport\b|\bexport\b/.test(component)) throw Error('Unexpected compiled imports');
if (/\bReact\./.test(component)) throw Error('Unbound React reference in compiled journey');
const anchor = '(0,J.jsxs)(le,{children:[r===`overview`';
if (original.split(anchor).length !== 2) throw Error('Ambiguous navigation anchor');
const insert = '[`overview`,`survey`,`taa`].includes(r)&&(0,J.jsx)(InvestmentJourney,{activeTab:r,onNavigate:i,userId:e?.id,plan:d}),';
const helper = '\nfunction __journeyH(type,props,...children){return J.jsx(type,{...props,...(children.length?{children:children.length===1?children[0]:children}:{})});}\n';
const patched = original.replace(anchor, insert + anchor) + helper + component;
// Isolate the entire module graph: shared chunks import the original App
// filename. A renamed entry alone would execute both entry modules.
// Include dependency contents so a view change gets a fresh module graph URL.
const dependencySignature = fs.readdirSync(path.join(dist,'assets'),{withFileTypes:true}).filter(item=>item.isFile()).map(item=>item.name).sort().map(name=>name+':'+digest(fs.readFileSync(path.join(dist,'assets',name)))).join('\n');
const release = 'journey-' + digest(patched + dependencySignature).slice(0,12);
const target = path.join(dist,'assets',release);
fs.mkdirSync(target,{recursive:true});
for(const item of fs.readdirSync(path.join(dist,'assets'),{withFileTypes:true})) {
  if(item.isFile()) fs.copyFileSync(path.join(dist,'assets',item.name),path.join(target,item.name));
}
fs.writeFileSync(path.join(target,name),patched);
const index = path.join(dist,'index.html');
const html = fs.readFileSync(index,'utf8');
if (!html.includes('/assets/'+name)) throw Error('Entry missing in HTML');
fs.writeFileSync(index,html.replaceAll('/assets/'+name,'/assets/'+release+'/'+name));
console.log(JSON.stringify({baseline:name,release,sha256:digest(patched)}));

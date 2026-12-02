// Read-only forecasting requests, using a private short-lived session supplied by the operator.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'/tmp/equifolio-ui-tools/node_modules/playwright');
const session=JSON.parse(fs.readFileSync(process.env.FORECAST_SESSION_FILE,'utf8'));
const base=session.base;
(async()=>{const browser=await chromium.launch({headless:true,args:['--no-sandbox']});const checks=[],errors=[];
try{
 const anon=await browser.newContext();assert.equal((await anon.request.get(base+'/api/v1/stock-forecasts/rbf?ticker=FPT')).status(),401);await anon.close();checks.push('anonymous forecast still denied');
 const context=await browser.newContext({viewport:{width:1440,height:1000}});await context.addCookies([{name:'access_token',value:session.token,url:base,httpOnly:true,sameSite:'Lax'}]);await context.addInitScript(()=>localStorage.setItem('equifolio_onboarding_dismissed','true'));
 const get=async path=>{const r=await context.request.get(base+'/api/v1'+path,{timeout:90000});return {status:r.status(),body:await r.json()};};
 const models=await get('/stock-forecasts/models');assert.equal(models.status,200);assert.equal(models.body.data.filter(m=>m.available).length,3);
 const outcomes=[];
 for(const ticker of ['FPT','DBC','VND','QNS']){
  const values=await Promise.all(['logistic','catboost','rbf'].map(async id=>{const r=await get(`/stock-forecasts/${id}?ticker=${ticker}`);assert.equal(r.status,200,JSON.stringify(r));assert.equal(r.body.data.ticker,ticker);assert.ok(r.body.data.historySessions>=61);assert.ok(r.body.data.upScore>=0&&r.body.data.upScore<=1);assert.equal(r.body.data.coverage,ticker==='QNS'?'UNSEEN_SYMBOL':'TRAINING_UNIVERSE');return r.body.data;}));
  assert.equal(new Set(values.map(v=>v.asOf)).size,1);outcomes.push(...values.map(v=>({ticker:v.ticker,model:v.modelId,asOf:v.asOf,score:v.upScore,coverage:v.coverage,historySessions:v.historySessions})));
 }
 checks.push('all three dynamic models forecast former unsupported VN100 symbols and outside-universe QNS with explicit coverage');
 const missing=await get('/stock-forecasts/rbf?ticker=ZZTEST');assert.equal(missing.status,422,JSON.stringify(missing));checks.push('unknown ticker does not receive a fabricated forecast');
 const p=await context.newPage();p.on('pageerror',e=>errors.push(e.message));await p.goto(base);await p.getByRole('button',{name:'Thị trường',exact:true}).click();await p.getByRole('button',{name:'Xem FPT',exact:true}).click();
 await p.getByRole('checkbox',{name:'Nhập mã khác (kể cả ngoài VN100)',exact:true}).check();await p.getByLabel('Mã cần dự báo',{exact:true}).fill('QNS');await p.getByRole('button',{name:'Xem dự báo',exact:true}).click();await p.getByText('Ngoài tập huấn luyện ·',{exact:false}).first().waitFor({timeout:90000});assert.equal(await p.getByText('Ngoài tập huấn luyện ·',{exact:false}).count(),3);checks.push('actual browser accepts arbitrary ticker and displays all three results and support labels');
 await p.getByRole('heading',{name:'Dự báo từng mã',exact:true}).scrollIntoViewIfNeeded();await p.screenshot({path:'/tmp/equifolio-universal-desktop.png'});await p.setViewportSize({width:390,height:844});await p.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth);await p.getByRole('heading',{name:'Dự báo từng mã',exact:true}).scrollIntoViewIfNeeded();await p.screenshot({path:'/tmp/equifolio-universal-mobile.png'});checks.push('mobile 390px has no horizontal overflow');assert.deepEqual(errors,[]);
 fs.writeFileSync('/tmp/equifolio-universal-browser-result.json',JSON.stringify({success:true,checks,outcomes,errors},null,2));console.log(JSON.stringify({success:true,checks}));
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1);});

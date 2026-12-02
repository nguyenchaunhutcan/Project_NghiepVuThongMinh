const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
(async () => {
 const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || '/usr/bin/chromium', args:['--no-sandbox','--disable-dev-shm-usage']});
 const page = await browser.newPage({viewport:{width:1440,height:1000}});
 const errors = [], writes = []; page.on('pageerror', e=>errors.push(e.message));
 let horizon = 20, active = true;
 const weights = {STOCK:.35,GOLD:.35,SAVINGS:.2,CASH:.1};
 await page.route('**/api/**', async route => {
  if (new URL(route.request().url()).pathname === '/api/v1/auth/csrf') return route.fulfill({ json: { data: { token: 'browser-test-csrf', headerName: 'X-XSRF-TOKEN' } } });
  const req=route.request(), pathname=new URL(req.url()).pathname;
  if(req.method() !== 'GET') {const body=req.postDataJSON();writes.push({pathname,body}); if(pathname.endsWith('/allocation-preference')) {horizon=body.horizonSessions;active=body.mode==='TAA';}}
  let data = null;
  if(pathname.endsWith('/auth/me') || pathname.endsWith('/profile')) data={id:17,username:'preview',riskScore:68,riskAversionLambda:3.88};
  if(pathname.endsWith('/ledger/portfolio-valuation')) data={totalNetWorth:1000000000,currentAllocations:weights,holdings:[]};
  if(pathname.endsWith('/optimizer/rebalance-plan')) data={taaEnabled:active,horizonSessions:horizon,targetAllocations:weights,saaTargets:weights,currentAllocations:weights,actions:[],maxDriftPercent:0,driftDetected:false,mlPredictions:[{assetClass:'STOCK',signal:-1,regimeName:'DOWN',confidence:0,deltaWeight:-.1,horizonSessions:horizon,nativeForecast:{available:true,session:'2026-10-23',netScore:-.89}}]};
  await route.fulfill({json:{data}});
 });
 await page.addInitScript(()=>localStorage.setItem('equifolio_onboarding_dismissed','true'));
 await page.goto(process.env.ALLOCATION_UI_URL || 'http://127.0.0.1/');
 await page.getByRole('button',{name:'Phân bổ danh mục',exact:true}).click();
 const select=page.getByRole('combobox',{name:'Kỳ hạn dự báo'});
 for(const [value,label] of [['20','1 tháng'],['60','3 tháng'],['120','6 tháng']]) {
  assert.equal(await select.locator(`option[value="${value}"]`).textContent(),label);
  await select.selectOption(value);
  await page.getByText(`Nghiêng giảm · ${label}`,{exact:true}).first().waitFor();
  assert.equal(writes.at(-1).body.horizonSessions,Number(value));
 }
 assert.equal(await page.getByText('Phân bổ theo tài sản',{exact:true}).count(),0);
 assert.equal(await page.getByText('Bấm để chọn',{exact:true}).count(),0);
 assert.equal(await page.getByText('Cổ phiếu VN-Index',{exact:true}).isVisible(),false);
 await page.getByText('Chi tiết dự báo',{exact:true}).click();
 await page.getByText('Cổ phiếu VN-Index',{exact:true}).waitFor();
 await page.getByText('Chi tiết dự báo',{exact:true}).click();
 while(await page.getByTitle('Đóng thông báo',{exact:true}).count()) await page.getByTitle('Đóng thông báo',{exact:true}).first().click();
 const dir=process.env.SCREENSHOT_DIR || '/tmp/equifolio-allocation';fs.mkdirSync(dir,{recursive:true});
 await page.screenshot({path:path.join(dir,'desktop.png'),fullPage:true});
 await page.setViewportSize({width:390,height:844});
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),JSON.stringify(await page.evaluate(()=>[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,8).map(e=>({tag:e.tagName,cls:e.className,width:e.getBoundingClientRect().width})))));
 await page.screenshot({path:path.join(dir,'mobile.png'),fullPage:true});
 assert.deepEqual(errors,[]);
 assert(writes.every(w=>w.pathname.endsWith('/allocation-preference')));
 console.log('PASS: month labels, numeric session payloads, forecast disclosure, no duplicate breakdown, mobile layout, no JS errors');
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});

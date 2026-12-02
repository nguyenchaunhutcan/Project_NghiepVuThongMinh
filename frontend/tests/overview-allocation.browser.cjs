const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const assert = require('node:assert/strict');
(async () => {
 const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || '/usr/bin/chromium', args: ['--no-sandbox', '--disable-dev-shm-usage'] });
 const page = await browser.newPage({viewport:{width:1440,height:1000}});
 let market = true, omitActive = false; const errors=[]; page.on('pageerror',e=>errors.push(e.message));
 const longTerm = {STOCK:.35,GOLD:.35,SAVINGS:.2,CASH:.1}, tactical = {STOCK:.25,GOLD:.35,SAVINGS:.27,CASH:.13};
 await page.route('**/api/**', async route => {
  if (new URL(route.request().url()).pathname === '/api/v1/auth/csrf') return route.fulfill({ json: { data: { token: 'browser-test-csrf', headerName: 'X-XSRF-TOKEN' } } });
  const p=new URL(route.request().url()).pathname;
  let data=null;
  if(p.endsWith('/auth/me')) data={id:17,username:'preview',riskScore:68,riskAversionLambda:3.88};
  if(p.endsWith('/ledger/portfolio-valuation')) data={totalNetWorth:1000000000,currentAllocations:{STOCK:.21,GOLD:.46,SAVINGS:.12,CASH:.21},stockValue:210000000,goldValue:460000000,savingsValue:120000000,cashBalance:210000000,holdings:[]};
  if(p.endsWith('/optimizer/rebalance-plan')) data={taaEnabled:market,...(!omitActive?{targetAllocations:market?tactical:longTerm}:{}),taaTargets:tactical,saaTargets:longTerm,currentAllocations:longTerm,actions:[],mlPredictions:[],driftDetected:false,maxDriftPercent:0};
  if(p.endsWith('/ledger/history')) data={timeframe:'YTD',status:'READY',points:[]};
  await route.fulfill({json:{data}});
 });
 await page.addInitScript(()=>localStorage.setItem('equifolio_onboarding_dismissed','true'));
 for(const scenario of [{market:true,omit:false,target:25,label:'Theo tín hiệu thị trường'},{market:false,omit:false,target:35,label:'Giữ phân bổ dài hạn'},{market:false,omit:true,target:35,label:'Giữ phân bổ dài hạn'}]) {
  market=scenario.market;omitActive=scenario.omit;
  await page.goto(process.env.OVERVIEW_UI_URL || 'http://127.0.0.1:4173/');
  await page.getByRole('group',{name:`Cổ phiếu: hiện tại 21%, đã đặt 35%${scenario.market ? ', theo thị trường '+scenario.target+'%' : ''}`,exact:true}).waitFor();
  await page.getByText(scenario.label,{exact:true}).waitFor();
  assert.equal(await page.getByText(/mục tiêu SAA|Đang phân bổ theo TAA|Đang phân bổ theo SAA/).count(),0);
  await page.getByRole('button',{name:'Chỉnh tỷ trọng dài hạn',exact:true}).waitFor();
 }
 assert.deepEqual(errors,[]);
 console.log('PASS: selected market and long-term targets, correct mode names, mode-aware fallback, no JS errors');
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});

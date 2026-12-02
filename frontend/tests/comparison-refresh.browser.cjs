const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({args:['--no-sandbox']});
 try {
 const page=await browser.newPage({viewport:{width:1600,height:1050}}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 const latest=JSON.parse(fs.readFileSync('frontend/public/data/investment-comparison-v1.json','utf8'));
 const prior=structuredClone(latest);prior.rows=prior.rows.slice(0,-1);prior.asOf=prior.rows.at(-1).date;prior.metadata.toDate=prior.asOf;
 let current=prior,fail=false,requests=0,posts=0;
 await page.addInitScript(()=>localStorage.setItem('equifolio_onboarding_dismissed','true'));
 await page.clock.install({time:new Date('2026-10-27T10:00:00Z')});
 await page.route('**/api/**',async route=>{
  if(route.request().method()!=='GET')posts++;
  const path=new URL(route.request().url()).pathname;let data=[];
  if(path.endsWith('/auth/me'))data={id:17,username:'preview',riskScore:50};
  if(path.endsWith('/onboarding'))data={steps:15,completed:true};
  if(path.endsWith('/portfolio-valuation'))data={totalNetWorth:0,cashBalance:0,currentAllocations:{},holdings:[]};
  if(path.endsWith('/rebalance-plan'))data={targetAllocations:{},saaTargets:{},actions:[],mlPredictions:[]};
  if(path.endsWith('/history'))data={status:'READY',points:[]};
  await route.fulfill({json:{data}});
 });
 await page.route('**/data/investment-comparison-v1.json',async route=>{
  requests++;
  await route.fulfill(fail?{status:503,json:{message:'temporary failure'}}:{json:current});
 });
 const base=process.env.COMPARISON_TEST_URL||'http://127.0.0.1:4180/app/so-sanh-dau-tu';
 await page.goto(base);const area=page.getByRole('region',{name:'So sánh các cách đầu tư',exact:true});
 const ready=()=>area.getByRole('article',{name:'Kết quả Gửi ngân hàng',exact:true}).waitFor({timeout:30000});await ready();
 const end=area.getByLabel('Ngày kết thúc so sánh',{exact:true}),principal=area.getByLabel('Vốn mô phỏng',{exact:true});
 assert.equal(await end.inputValue(),prior.asOf);
 current=latest;await page.clock.fastForward(60000);
 await area.getByText('Dữ liệu đến '+latest.asOf.split('-').reverse().join('/'),{exact:true}).waitFor();await ready();assert.equal(await end.inputValue(),latest.asOf);
 assert.equal(await page.getByText(/Giải thích thuật ngữ/).count(),0);
 // Background refresh must not apply unsubmitted budgets, or reset a custom date.
 const displayed=await area.getByRole('article',{name:'Kết quả Gửi ngân hàng',exact:true}).locator('p.text-xl').textContent();
 await principal.fill('200000000');
 current=structuredClone(latest);current.rows.at(-1).stock+=1;const refreshed=page.waitForResponse('**/data/investment-comparison-v1.json');await page.evaluate(()=>window.dispatchEvent(new Event('focus')));await refreshed;
 assert.equal(await principal.inputValue(),'200.000.000');assert.equal(await area.getByRole('article',{name:'Kết quả Gửi ngân hàng',exact:true}).locator('p.text-xl').textContent(),displayed);
 await area.getByRole('button',{name:'So sánh',exact:true}).click();await ready();
 await area.getByLabel('Giai đoạn so sánh',{exact:true}).selectOption('CUSTOM');await end.fill(prior.asOf);await area.getByRole('button',{name:'So sánh',exact:true}).click();await ready();
 current=structuredClone(latest);current.rows.at(-1).stock+=2;await page.evaluate(()=>window.dispatchEvent(new Event('focus')));await page.clock.fastForward(60000);await ready();assert.equal(await end.inputValue(),prior.asOf);assert.equal(await principal.inputValue(),'200.000.000');
 // A failed background fetch retains the last verified dataset and chart.
 fail=true;await page.clock.fastForward(60000);await ready();assert(await area.getByLabel('Biểu đồ so sánh đầu tư',{exact:true}).isVisible());
 fail=false;current=prior;await page.evaluate(()=>window.dispatchEvent(new Event('focus')));await page.clock.fastForward(60000);assert(await area.getByText('Dữ liệu đến '+latest.asOf.split('-').reverse().join('/'),{exact:true}).isVisible());
 // Re-entering always revalidates instead of holding a module-scoped stale promise.
 current=latest;const before=requests;await page.getByRole('button',{name:'Tổng quan tài sản',exact:true}).click();assert.equal(await page.getByText(/Giải thích thuật ngữ/).count(),0);await page.getByRole('button',{name:'So sánh đầu tư',exact:true}).click();await ready();assert(requests>before);assert.equal(await end.inputValue(),latest.asOf);
 const dir=process.env.SCREENSHOT_DIR||'/tmp/vnx-comparison-refresh-review';fs.mkdirSync(dir,{recursive:true});
 await page.evaluate(()=>document.fonts.ready);await page.screenshot({path:dir+'/desktop.png',fullPage:true});await page.setViewportSize({width:390,height:844});await page.clock.runFor(300);await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth);await page.screenshot({path:dir+'/mobile.png',fullPage:true});
 assert.deepEqual(errors,[]);assert.equal(posts,0);console.log('PASS: minute/focus refresh advances actual dates, preserves draft/custom period, handles failure/regression, revalidates on navigation, no glossary, mobile, no ledger writes or JS errors');
 } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exit(1)});

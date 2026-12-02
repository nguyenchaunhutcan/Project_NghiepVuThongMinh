// Navigation and network assertions only. Never submits financial/account mutations.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'/tmp/equifolio-ui-tools/node_modules/playwright');
const base=process.env.LAZY_TABS_URL||'http://127.0.0.1:18089';
const tabs=['OverviewTab','MarketTab','LedgerTab','EquityAllocationTab','TaaTab','SavingsTab','SurveyTab','CopilotTab','InvestmentComparisonTab'];
(async()=>{const browser=await chromium.launch({headless:true,args:['--no-sandbox']});const checks=[],errors=[];
try{
 const c=await browser.newContext({viewport:{width:1440,height:1000}});await c.addInitScript(()=>localStorage.setItem('equifolio_onboarding_dismissed','true'));
 const p=await c.newPage();const requests=[];p.on('request',r=>{if(r.url().endsWith('.js'))requests.push(r.url());});p.on('pageerror',e=>errors.push(e.message));
 let release;const gate=new Promise(resolve=>{release=resolve;});await p.route('**/assets/MarketTab-*.js',async route=>{await gate;await route.continue();});
 await p.goto(base);await p.getByRole('region',{name:'Tổng quan tài sản',exact:true}).waitFor();
 const navigation=p.getByRole('complementary',{name:'Điều hướng chính',exact:true});
 assert.deepEqual(await navigation.getByRole('button').allTextContents(),['','Tổng quan tài sản','Phân bổ danh mục','Sổ giao dịch','Sổ tiết kiệm','Thị trường','Tối ưu cổ phiếu','So sánh đầu tư','Khảo sát','Cố vấn']);
 assert.deepEqual(await navigation.locator('nav > div').nth(0).getByRole('button').allTextContents(),['Tổng quan tài sản','Phân bổ danh mục','Sổ giao dịch','Sổ tiết kiệm']);
 assert.deepEqual(await navigation.locator('nav > div').nth(1).getByRole('button').allTextContents(),['Thị trường','Tối ưu cổ phiếu','So sánh đầu tư']);
 const loaded=tab=>requests.filter(url=>url.includes('/'+tab+'-')).length;
 assert.equal(loaded('OverviewTab'),1);for(const tab of tabs.slice(1))assert.equal(loaded(tab),0,tab+' loaded eagerly');
 const initialJs=await p.evaluate(()=>performance.getEntriesByType('resource').filter(r=>r.name.endsWith('.js')).map(r=>({file:r.name.split('/').pop(),encoded:r.encodedBodySize,decoded:r.decodedBodySize})));
 checks.push('initial visit downloads Overview only; eight unopened tab chunks absent');
 await p.getByRole('button',{name:'Thị trường',exact:true}).click();await p.getByText('Đang mở mục…',{exact:true}).waitFor();assert.equal(loaded('MarketTab'),1);
 await p.getByRole('button',{name:'Khảo sát',exact:true}).click();await p.getByText('1. Kỳ hạn đầu tư dự kiến',{exact:true}).waitFor();release();
 await p.getByRole('button',{name:'Thị trường',exact:true}).click();await p.getByLabel('Biểu đồ giá VN-Index',{exact:true}).waitFor();checks.push('slow chunk shows loading while navigation remains usable');
 for(const [label,tab,ready] of [
  ['Sổ giao dịch','LedgerTab',()=>p.getByLabel('Lịch sử giao dịch',{exact:true}).waitFor()],
  ['Tối ưu cổ phiếu','EquityAllocationTab',()=>p.getByText('Chia phần vốn cổ phiếu của bạn',{exact:true}).waitFor()],
  ['Phân bổ danh mục','TaaTab',()=>p.getByText('Chưa có dữ liệu kế hoạch',{exact:true}).or(p.getByText('Cách phân bổ danh mục',{exact:true})).first().waitFor()],
  ['So sánh đầu tư','InvestmentComparisonTab',()=>p.getByRole('heading',{name:'So sánh các cách đầu tư',exact:true}).waitFor()],
  ['Sổ tiết kiệm','SavingsTab',()=>p.getByText('Sổ của bạn',{exact:true}).waitFor()],
  ['Cố vấn','CopilotTab',()=>p.getByRole('heading',{name:'Hỏi về danh mục của bạn',exact:true}).waitFor()],
  ['Tổng quan tài sản','OverviewTab',()=>p.getByRole('region',{name:'Tổng quan tài sản',exact:true}).waitFor()]
 ]){await p.getByRole('button',{name:label,exact:true}).click();await ready();if(tab==='TaaTab'){assert.equal(loaded('InvestmentComparisonTab'),0);assert.equal(await p.getByRole('region',{name:'So sánh các cách đầu tư',exact:true}).count(),0);assert.equal(await p.evaluate(()=>performance.getEntriesByType('resource').filter(r=>r.name.includes('/data/investment-comparison')).length),0);}assert.equal(loaded(tab),1,tab+' should be requested only once');}
 await p.getByRole('button',{name:'Thị trường',exact:true}).click();await p.getByLabel('Biểu đồ giá VN-Index',{exact:true}).waitFor();assert.equal(loaded('MarketTab'),1);await p.getByRole('button',{name:'Xem FPT',exact:true}).click();await p.getByLabel('Biểu đồ giá FPT',{exact:true}).waitFor();checks.push('all nine tabs open; revisiting reuses loaded modules; market chart selection works');
 await p.setViewportSize({width:390,height:844});await p.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth);assert.deepEqual(await p.getByRole('combobox').first().locator('optgroup').evaluateAll(groups=>groups.map(g=>({label:g.label,options:[...g.children].map(o=>o.textContent)}))),[{label:'Danh mục',options:['Tổng quan tài sản','Phân bổ danh mục','Sổ giao dịch','Sổ tiết kiệm']},{label:'Phân tích',options:['Thị trường','Tối ưu cổ phiếu','So sánh đầu tư']},{label:'Cá nhân',options:['Khảo sát','Cố vấn']}]);await p.getByRole('combobox').first().selectOption('comparison');await p.getByRole('heading',{name:'So sánh các cách đầu tư',exact:true}).waitFor();await p.getByRole('combobox').first().selectOption('copilot');await p.getByRole('heading',{name:'Hỏi về danh mục của bạn',exact:true}).waitFor();await p.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth);checks.push('mobile tab selector and layout remain usable');
 // Separate realm: a failed import must not remove the surrounding navigation.
 const broken=await browser.newContext();await broken.addInitScript(()=>localStorage.setItem('equifolio_onboarding_dismissed','true'));const page=await broken.newPage();page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/assets/LedgerTab-*.js',route=>route.abort('failed'));await page.goto(base);await page.getByRole('region',{name:'Tổng quan tài sản',exact:true}).waitFor();await page.getByRole('button',{name:'Sổ giao dịch',exact:true}).click();await page.getByText('Chưa mở được mục này.',{exact:true}).waitFor();await page.getByRole('button',{name:'Khảo sát',exact:true}).click();await page.getByText('1. Kỳ hạn đầu tư dự kiến',{exact:true}).waitFor();
 await page.getByRole('button',{name:'Sổ giao dịch',exact:true}).click();await page.getByText('Chưa mở được mục này.',{exact:true}).waitFor();await page.unroute('**/assets/LedgerTab-*.js');await page.getByRole('button',{name:'Tải lại trang',exact:true}).click();await page.getByRole('region',{name:'Tổng quan tài sản',exact:true}).waitFor();await page.getByRole('button',{name:'Sổ giao dịch',exact:true}).click();await page.getByLabel('Lịch sử giao dịch',{exact:true}).waitFor();checks.push('failed chunk has recoverable error; other tabs work and reload recovers');
 assert.deepEqual(errors,[]);fs.writeFileSync('/tmp/equifolio-lazy-tabs-result.json',JSON.stringify({success:true,checks,initialJs,tabRequests:Object.fromEntries(tabs.map(t=>[t,loaded(t)])),errors},null,2));console.log(JSON.stringify({success:true,checks,initialJs}));
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1);});

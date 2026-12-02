const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');const assert=require('node:assert/strict'),fs=require('node:fs');
(async()=>{
 const browser=await chromium.launch({args:['--no-sandbox']});
 try {
 const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[],deletes=[];page.on('pageerror',e=>errors.push(e.message));
 const fixture=(id,bankName,status)=>({id,bankName,status,principalAmount:100000000,accruedInterest:1209863,termMonths:3,interestRate:4.8,startDate:'2024-10-21',maturityDate:'2025-01-21',autoRollover:false,daysElapsed:736,totalDays:92,progressPercent:100});
 let deposits=[fixture(1,'Vietcombank','SETTLED'),fixture(2,'BIDV','CLOSED'),fixture(3,'ACB','ACTIVE')],fail=false;
 await page.addInitScript(()=>localStorage.setItem('equifolio_onboarding_dismissed','true'));
 await page.route('**/api/**',async route=>{
  const request=route.request(),path=new URL(request.url()).pathname;let data=[];
  if(path==='/api/v1/auth/csrf')return route.fulfill({json:{data:{token:'delete-test-token',headerName:'X-XSRF-TOKEN'}}});
  if(request.method()==='DELETE'){
   assert(/^\/api\/v1\/ledger\/savings\/\d+$/.test(path));assert.equal(request.headers()['x-xsrf-token'],'delete-test-token');deletes.push(path);
   if(fail)return route.fulfill({status:409,json:{message:'Chưa xóa được sổ. Vui lòng thử lại.'}});
   await new Promise(resolve=>setTimeout(resolve,300));deposits=deposits.filter(d=>d.id!==Number(path.split('/').at(-1)));return route.fulfill({json:{status:'SUCCESS',data:null}});
  }
  assert.equal(request.method(),'GET','unexpected financial mutation');
  if(path.endsWith('/auth/me'))data={id:17,username:'preview',riskScore:50};
  if(path.endsWith('/portfolio-valuation'))data={totalNetWorth:100000000,cashBalance:0,currentAllocations:{SAVINGS:1},holdings:[]};
  if(path.endsWith('/rebalance-plan'))data={targetAllocations:{},saaTargets:{},actions:[],mlPredictions:[]};
  if(path.endsWith('/onboarding'))data={steps:15,completed:true};
  if(path.endsWith('/ledger/savings'))data=deposits;
  if(path.endsWith('/savings/simulate'))data={totalContributed:650000000,initialPrincipal:50000000,totalInterestEarned:300000000,futureValue:950000000,wealthMultiplier:1.46,yearlyBreakdown:[]};
  await route.fulfill({json:{data}});
 });
 const url=process.env.SAVINGS_TEST_URL||'http://127.0.0.1:4180/app/so-tiet-kiem';await page.goto(url);
 const target=page.getByRole('button',{name:'Xóa sổ Vietcombank #1',exact:true});await target.waitFor();assert.equal(await page.getByRole('button',{name:/^Xóa sổ /}).count(),2);assert.equal(await page.getByRole('button',{name:'Xóa sổ ACB #3',exact:true}).count(),0);
 const balance=await page.getByRole('region',{name:'Tổng tiền tiết kiệm',exact:true}).innerText();
 await target.click();let dialog=page.getByRole('dialog',{name:'Xóa sổ tiết kiệm',exact:true});await dialog.waitFor();await dialog.getByRole('button',{name:'Hủy bỏ',exact:true}).click();assert.equal(deletes.length,0);assert(await target.isVisible());
 const out=process.env.SCREENSHOT_DIR||'/tmp/vnx-savings-delete-review';fs.mkdirSync(out,{recursive:true});await page.evaluate(()=>document.fonts.ready);await page.screenshot({path:out+'/desktop.png',fullPage:false});
 await target.click();await page.screenshot({path:out+'/confirm-desktop.png',fullPage:false});await page.keyboard.press('Escape');assert(await target.isVisible());
 await target.click();const confirm=dialog.getByRole('button',{name:'Xóa sổ',exact:true});await confirm.click();await dialog.getByRole('button',{name:'Đang xóa…',exact:true}).waitFor();assert(await dialog.getByRole('button',{name:'Đang xóa…',exact:true}).isDisabled());await dialog.waitFor({state:'hidden'});assert.equal(deletes.length,1);assert.equal(await target.count(),0);assert.equal(await page.getByRole('region',{name:'Tổng tiền tiết kiệm',exact:true}).innerText(),balance);
 await page.reload();await page.getByRole('button',{name:'Xóa sổ BIDV #2',exact:true}).waitFor();assert.equal(await target.count(),0,'deleted deposit came back after reload');
 fail=true;await page.getByRole('button',{name:'Xóa sổ BIDV #2',exact:true}).click();await dialog.getByRole('button',{name:'Xóa sổ',exact:true}).click();await dialog.getByRole('alert').waitFor();assert(await page.getByRole('button',{name:'Xóa sổ BIDV #2',exact:true}).count());assert(await dialog.getByRole('button',{name:'Xóa sổ',exact:true}).isEnabled());
 await page.setViewportSize({width:390,height:844});await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth);await page.screenshot({path:out+'/confirm-mobile.png',fullPage:false});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await page.keyboard.press('Escape');await page.screenshot({path:out+'/mobile.png',fullPage:false});
 assert.deepEqual(errors,[]);console.log('PASS: completed-only delete, cancel/Escape, CSRF, pending lock, persistence, errors/retry, unchanged balance, desktop/mobile, no JS errors; API mocked');
 } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exit(1)});

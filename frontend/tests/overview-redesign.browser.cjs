const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
(async () => {
 const browser = await chromium.launch({headless:true,args:['--no-sandbox']});
 const page = await browser.newPage({viewport:{width:1440,height:1000}});
 const errors=[]; page.on('pageerror', error=>errors.push(error.message)); page.on('console', message=>{ if(message.type()==='error' && !message.text().includes('503 (Service Unavailable)')) errors.push(message.text()); });
 let empty=false, failed=false, rebalanceMode='none', hasToken=true, executingDelay=false, executeCalls=0;
 const configured={STOCK:.35,GOLD:.35,SAVINGS:.2,CASH:.1};
 const rebalanceActions=[
  {actionType:'SETTLE_SAVINGS',ticker:'25',assetName:'Vietcombank',earlySettlement:true,estimatedTotalMoney:120000000,note:'Sổ Vietcombank kỳ hạn 6 tháng, đáo hạn 27/04/2027. Rút trước hạn áp dụng lãi suất rút sớm.'},
  {actionType:'BUY',ticker:'FPT',assetName:'FPT Corporation',assetClass:'STOCK',roundedQuantity:100,estimatedTotalMoney:9600000},
  {actionType:'BUY',ticker:'GOLD_SJC',assetName:'Vàng SJC',assetClass:'GOLD',roundedQuantity:5,estimatedTotalMoney:64000000}
 ];
 const allocation={STOCK:.3,GOLD:.2,SAVINGS:.4,CASH:.1};
 const holdings=[
  {ticker:'FPT',assetName:'FPT Corporation',assetClass:'STOCK',accountCode:'STOCK_FPT',quantity:1000,currentPrice:96000,marketValue:96000000},
  {ticker:'GOLD_SJC',assetName:'Vàng SJC',assetClass:'GOLD',accountCode:'GOLD_SJC',quantity:5,currentPrice:12800000,marketValue:64000000},
  {ticker:'VCB',assetName:'Tiết kiệm Vietcombank',assetClass:'SAVINGS',accountCode:'SAVINGS_VCB',quantity:1,currentPrice:128000000,marketValue:128000000},
  {ticker:'VND',assetName:'Tiền mặt',assetClass:'CASH',accountCode:'VND_WALLET',quantity:32000000,currentPrice:1,marketValue:32000000}
 ];
 await page.route('**/api/**', async route=>{
  const path=new URL(route.request().url()).pathname;
  let data=null;
  if(path.endsWith('/csrf')) data={token:'fixture',headerName:'X-XSRF-TOKEN'};
  if(path.endsWith('/auth/me')) data={id:17,username:'preview',displayName:'Nguyễn Minh Anh',email:'preview@example.test',riskScore:68};
  if(path.endsWith('/onboarding')) data={steps:15,completed:true};
  if(path.endsWith('/portfolio-valuation')) data={totalNetWorth:empty?0:320000000,stockValue:empty?0:96000000,goldValue:empty?0:64000000,savingsValue:empty?0:128000000,cashBalance:empty?0:32000000,currentAllocations:empty?{STOCK:0,GOLD:0,SAVINGS:0,CASH:0}:allocation,holdings:empty?[]:holdings,totalCostBasis:280000000,totalUnrealizedPnL:8000000,totalPnLPercent:2.86};
  if(path.endsWith('/rebalance-plan')) data={targetAllocations:allocation,saaTargets:configured,taaTargets:allocation,taaEnabled:rebalanceMode==='tactical',planToken:hasToken?'fixture-plan':undefined,actions:rebalanceMode==='none' || rebalanceMode==='tactical'?[]:rebalanceMode==='early'?rebalanceActions:rebalanceActions.slice(1),mlPredictions:[],driftDetected:rebalanceMode!=='none',maxDriftPercent:20,netCashImpact:46400000,totalEstimatedFees:73600};
  if(path.endsWith('/rebalance/confirm')) { executeCalls++; if(executingDelay) await new Promise(resolve=>setTimeout(resolve,500)); data={updatedPlan:{driftDetected:false}}; }
  if(path.endsWith('/transactions')) data=[];
  if(path.endsWith('/savings')) data=empty?[]:[{bankName:'Vietcombank',principalAmount:128000000,termMonths:6,interestRate:5.5,accruedInterest:340000,maturityDate:'2027-04-27'}];
  if(path.endsWith('/history')) {
   if(failed) return route.fulfill({status:503,json:{message:'Unavailable'}});
   data={status:'READY',points:empty?[]:Array.from({length:40},(_,i)=>({date:new Date(Date.UTC(2026,0,1+i*7)).toISOString().slice(0,10),nav:300000000+i*500000,navReturn:i*.4+Math.sin(i)*2,vniReturn:i*.15+Math.cos(i)*2,vnindex:1200+i})),generatedAt:'2026-10-27T05:00:00Z'};
  }
  if(path.endsWith('/risk-metrics')) data={riskRating:'HISTORICAL',annualizedReturnPercent:17.42};
  await route.fulfill({json:{data}});
 });
 await page.addInitScript(()=>localStorage.setItem('equifolio_onboarding_dismissed','true'));
 const url=process.env.OVERVIEW_UI_URL || 'http://127.0.0.1:4180/app/tong-quan';
 await page.goto(url);
 await page.getByRole('group',{name:'Cổ phiếu: hiện tại 30%, đã đặt 35%',exact:true}).waitFor();
 await page.locator('.recharts-area').waitFor();
 await page.getByText('Đang mở mục…', {exact:true}).waitFor({state:'hidden'});
 await page.evaluate(()=>document.fonts.ready);
 assert.equal(await page.locator('.overview-allocation [role="group"][aria-label*="đã đặt"]').count(),4);
 assert.equal(await page.getByRole('heading',{name:'Tổng quan tài sản',exact:true}).count(),0);
 assert.equal(await page.getByText(/Phiên dữ liệu:|Tính toán danh mục:|Cách đọc thời gian/).count(),0);
 assert.equal(await page.locator('.investment-results summary').count(),0);
 const result=page.getByRole('region',{name:'Kết quả đầu tư',exact:true});
 assert.equal(await result.locator('dt').count(),3);
 await result.getByRole('heading',{name:'Kết quả đầu tư',exact:true}).click();
 assert(await result.locator('dl').isVisible(),'results must remain visible');
 const stocks=page.locator('.allocation-row').filter({hasText:'Cổ phiếu'});
 await stocks.getByText('35%',{exact:true}).waitFor();
 await stocks.getByText('30%',{exact:true}).waitFor();
 await page.getByText('Đã đặt',{exact:true}).waitFor();
 const table=await page.locator('.overview-holdings').boundingBox(), grid=await page.locator('.overview-grid').boundingBox();
 assert(table.y>=grid.y+grid.height-1,'holdings must follow chart and allocation');
 assert(table.width>=grid.width-1,'holdings must span workspace');
 const dir=process.env.SCREENSHOT_DIR || '/tmp/vnx-overview-review';fs.mkdirSync(dir,{recursive:true});
 await page.screenshot({path:dir+'/desktop.png',fullPage:true});
 await page.getByRole('button',{name:'Thêm giao dịch',exact:true}).click();
 await page.getByRole('dialog', {name:'Đặt lệnh mô phỏng'}).waitFor();
 await page.keyboard.press('Escape');
 await page.goto(url);
 await page.getByRole('button',{name:'Chỉnh tỷ trọng dài hạn',exact:true}).click();
 await page.getByRole('dialog').waitFor();
 await page.goto(url);
 await page.locator('.recharts-area').waitFor();
 await page.setViewportSize({width:390,height:844});
 await page.screenshot({path:dir+'/mobile.png',fullPage:true});
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'mobile horizontal overflow');
 await page.getByRole('button',{name:/Chuyển sang giao diện tối/}).click();
 await page.waitForFunction(()=>getComputedStyle(document.querySelector('.investment-results h3')).color==='rgb(243, 245, 248)');
 await page.screenshot({path:dir+'/mobile-dark.png',fullPage:true});
 await page.setViewportSize({width:1440,height:1000});
 await page.getByRole('button',{name:/Chuyển sang giao diện sáng/}).click();
 await page.waitForFunction(()=>document.documentElement.dataset.theme==='light');
 rebalanceMode='early'; await page.goto(url);
 const openPlan=()=>page.getByRole('button',{name:'Xem kế hoạch tái cân bằng',exact:true}).click();
 await openPlan();
 let dialog=page.getByRole('dialog',{name:'Xác nhận tái cân bằng mô phỏng'});
 let confirm=dialog.getByRole('button',{name:'Xác nhận mô phỏng',exact:true});
 await dialog.waitFor();
 assert(await confirm.isDisabled(),'early withdrawal requires consent');
 await dialog.getByText('Xem các sổ và lý do tất toán',{exact:true}).click();
 await dialog.getByText(/Sổ Vietcombank kỳ hạn/).waitFor();
 await page.screenshot({path:dir+'/rebalance-desktop.png',fullPage:false});
 await dialog.getByRole('checkbox').check(); assert(await confirm.isEnabled());
 await page.keyboard.press('Escape'); await dialog.waitFor({state:'hidden'});
 await openPlan(); dialog=page.getByRole('dialog'); confirm=dialog.getByRole('button',{name:'Xác nhận mô phỏng',exact:true});
 assert(!(await dialog.getByRole('checkbox').isChecked()),'consent resets after closing');
 assert(await confirm.isDisabled());
 await page.keyboard.press('Tab'); assert(await dialog.evaluate(d=>d.contains(document.activeElement)),'focus stays in dialog');
 await page.keyboard.press('Shift+Tab'); assert(await dialog.evaluate(d=>d.contains(document.activeElement)),'reverse tab stays in dialog');
 await page.setViewportSize({width:390,height:844});
 await page.screenshot({path:dir+'/rebalance-mobile.png',fullPage:false});
 const panel=await dialog.boundingBox();assert(panel.x>=0&&panel.x+panel.width<=390,'modal horizontal overflow');
 await dialog.getByRole('checkbox').check();
 executingDelay=true; await confirm.click();
 await dialog.getByRole('button',{name:'Đang thực hiện…'}).waitFor();
 assert(await dialog.getByRole('button',{name:'Đang thực hiện…'}).isDisabled());
 await dialog.waitFor({state:'hidden'}); assert.equal(executeCalls,1,'one simulation call');
 rebalanceMode='normal'; await page.goto(url); await openPlan();
 dialog=page.getByRole('dialog'); assert.equal(await dialog.getByRole('checkbox').count(),0);
 assert(await dialog.getByRole('button',{name:'Xác nhận mô phỏng',exact:true}).isEnabled());
 await page.keyboard.press('Escape');
 rebalanceMode='tactical'; await page.goto(url);
 await page.locator('.allocation-row').filter({hasText:'Cổ phiếu'}).getByText('35%',{exact:true}).waitFor();
 await page.getByRole('group',{name:'Cổ phiếu: hiện tại 30%, đã đặt 35%, theo thị trường 30%',exact:true}).waitFor();
 rebalanceMode='none';
 empty=true;await page.goto(url);
 await page.getByText('Chưa có tài sản để hiển thị phân bổ.',{exact:true}).waitFor();
 assert.equal(await page.locator('.overview-allocation [role="group"][aria-label*="đã đặt"]').count(),4);
 empty=false;failed=true;await page.goto(url);
 await page.getByRole('button',{name:'Thử lại',exact:true}).waitFor();
 failed=false;await page.getByRole('button',{name:'Thử lại',exact:true}).click();
 await page.locator('.recharts-area').waitFor();
 assert.deepEqual(errors,[]);
 console.log('PASS: four assets, configured vs tactical targets, compact dates, visible results, rebalance consent reset/focus/execution, desktop/mobile/dark, empty/retry, no JS errors');
 await browser.close();
})().catch(error=>{console.error(error);process.exit(1)});

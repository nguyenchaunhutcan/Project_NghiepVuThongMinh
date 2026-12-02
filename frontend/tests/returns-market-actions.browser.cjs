const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
(async()=>{const browser=await chromium.launch({args:['--no-sandbox']});try{
 const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(()=>localStorage.setItem('equifolio_onboarding_dismissed','true'));
 await page.route('**/api/**',async route=>{
  const req=route.request(),path=new URL(req.url()).pathname;assert.equal(req.method(),'GET','No financial writes during UI verification');let data=[];
  if(path.endsWith('/auth/me'))data={id:17,username:'preview',displayName:'Preview',riskScore:50};
  if(path.endsWith('/csrf'))data={token:'fixture',headerName:'X-XSRF-TOKEN'};
  if(path.endsWith('/onboarding'))data={completed:true,steps:15};
  if(path.endsWith('/portfolio-valuation'))data={totalNetWorth:14985090,stockValue:14910000,goldValue:0,savingsValue:0,cashBalance:75090,totalUnrealizedPnL:-14910,totalPnLPercent:-.1,currentAllocations:{STOCK:.995,CASH:.005},holdings:[{ticker:'ACB',assetClass:'STOCK',quantity:700,currentPrice:21300,marketValue:14910000,accountCode:'STOCK_ACB'}]};
  if(path.endsWith('/rebalance-plan'))data={actions:[],mlPredictions:[],saaTargets:{STOCK:.35,GOLD:.35,SAVINGS:.2,CASH:.1}};
  if(path.endsWith('/history'))data={status:'READY',points:[{date:'2026-10-25',nav:15000000,navReturn:0,vniReturn:0},{date:'2026-10-28',nav:14985090,navReturn:-.1,vniReturn:-.69}]};
  if(path.endsWith('/universe'))data=Array.from({length:new URL(req.url()).searchParams.get('group')==='VN30'?30:100},(_,i)=>({ticker:i===0?'ACB':i===1?'XYZ':`T${i}`,as_of:'2026-10-27'}));
  if(path.endsWith('/stock-prices'))data=[{ticker:'ACB',name:'ACB',assetClass:'STOCK',price:21300,tradeDate:'2026-10-27',changeRatio:0,simulationAvailable:true},{ticker:'XYZ',name:'XYZ',assetClass:'STOCK',price:10000,tradeDate:'2026-10-27',simulationAvailable:false}];
  if(path.endsWith('/stock-history'))data=[{date:'2026-10-26',close:21300},{date:'2026-10-27',close:21300}];
  await route.fulfill({json:{data}});
 });
 const base=process.env.RETURNS_MARKET_URL||'http://127.0.0.1:4180';
 await page.goto(base+'/app/tong-quan');await page.getByText('Chưa đủ 1 năm dữ liệu',{exact:true}).waitFor();assert.equal(await page.getByText('Lợi suất quy đổi năm:',{exact:false}).count(),0);assert.equal(await page.getByText(/-11[,.]4/).count(),0);
 const dir='/tmp/vnx-returns-market-review';fs.mkdirSync(dir,{recursive:true});await page.screenshot({path:dir+'/overview.png'});
 await page.getByRole('button',{name:'Thị trường',exact:true}).click();await page.getByRole('button',{name:'Xem ACB',exact:true}).click();
 for(const [label,action] of [['Mua ACB','LỆNH MUA'],['Bán ACB','LỆNH BÁN']]){
  await page.getByRole('button',{name:label,exact:true}).click();const dialog=page.getByRole('dialog');await dialog.waitFor();assert.equal(await dialog.getByLabel('Mã tài sản').inputValue(),'ACB');assert.match(await dialog.getByRole('button',{name:action,exact:true}).getAttribute('class'),/text-white/);await page.getByRole('button',{name:'Đóng đặt lệnh'}).click();
 }
 await page.getByLabel('Chi tiết cổ phiếu',{exact:true}).screenshot({path:dir+'/market-desktop.png'});
 await page.setViewportSize({width:390,height:844});await page.getByRole('button',{name:'Mua ACB',exact:true}).scrollIntoViewIfNeeded();await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth);await page.screenshot({path:dir+'/market-mobile.png'});
 await page.getByRole('button',{name:'Bán ACB',exact:true}).click();await page.getByRole('dialog').waitFor();await page.screenshot({path:dir+'/sell-mobile.png'});await page.getByRole('button',{name:'Đóng đặt lệnh'}).click();assert.deepEqual(errors,[]);
 console.log('PASS: recent loss not annualized; visible buy/sell open correct ticker and action; mobile no overflow; no writes or JS errors (API mocked).');
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1);});

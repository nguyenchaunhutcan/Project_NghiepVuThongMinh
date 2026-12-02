const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright-core');
const assert=require('node:assert/strict');const fs=require('node:fs');
(async()=>{
 const base=process.env.ADMIN_VALIDATION_URL;if(base!=='http://localhost:4180')throw new Error('Validation clone only');
 const tokens=JSON.parse(fs.readFileSync(process.env.ADMIN_TEST_FIXTURES||'/tmp/fixtures.json','utf8'));
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox','--disable-dev-shm-usage']});
 const guest=await browser.newContext();assert.equal((await guest.request.get(base+'/api/v1/admin/stock-forecast?ticker=FPT')).status(),401);await guest.close();
 for(const name of ['alex_nguyen','admin']){
  const context=await browser.newContext({viewport:{width:1440,height:1000}});
  await context.addCookies([{name:'access_token',value:tokens[name],url:base,httpOnly:true,sameSite:'Lax'}]);
  const access=await context.request.get(base+'/api/v1/admin/stock-forecast/access');assert.equal(access.status(),200);assert.equal((await access.json()).data.allowed,name==='admin');
  const endpoint=await context.request.get(base+'/api/v1/admin/stock-forecast?ticker=FPT');
  assert.equal(endpoint.status(),name==='admin'?200:403);
  if(name==='admin'){const f=(await endpoint.json()).data;assert.equal(f.ticker,'FPT');assert.equal(f.horizonSessions,20);assert(Number.isFinite(f.upScore));assert(f.upScore>=0&&f.upScore<=1);}
  const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.addInitScript(()=>localStorage.setItem('equifolio_onboarding_dismissed','true'));
  await page.goto(base);await page.getByRole('button',{name:'Tài khoản '+name,exact:true}).waitFor();
  await page.getByRole('button',{name:'Thị trường',exact:true}).click();
  await page.getByRole('heading',{name:'Bảng giá chứng khoán',exact:true}).waitFor();
  assert.equal(await page.getByRole('columnheader',{name:/ONNX/}).count(),0);
  const toggle=page.getByRole('button',{name:/Dự báo từng mã/});
  if(name!=='admin'){await page.waitForTimeout(600);assert.equal(await toggle.count(),0);}
  else{
   await toggle.click();await page.getByLabel('Mã cần dự báo').fill('FPT');
   await page.getByRole('button',{name:'Xem dự báo',exact:true}).click();await page.getByText('Điểm tăng',{exact:true}).waitFor();
   await page.getByText(/chất lượng còn thấp/).waitFor();
   await page.screenshot({path:'/tmp/admin-stock-forecast-desktop.png'});
   await page.getByLabel('Mã cần dự báo').fill('ZZZZ');assert.equal(await page.getByText('Điểm tăng',{exact:true}).count(),0);
   await page.getByRole('button',{name:'Xem dự báo',exact:true}).click();await page.getByRole('alert').filter({hasText:'chưa nằm trong phạm vi'}).waitFor();
   await page.setViewportSize({width:390,height:844});await page.screenshot({path:'/tmp/admin-stock-forecast-mobile.png'});
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  }
  assert.deepEqual(errors,[]);await context.close();
 }
 await browser.close();console.log('PASS: real API admin/normal/guest permissions, live FPT inference, hidden controls, no fake ONNX column, unsupported ticker, stale result clearing, mobile layout');
})().catch(e=>{console.error(e);process.exit(1);});

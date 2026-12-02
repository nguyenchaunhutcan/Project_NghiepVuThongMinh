/** Requires the isolated validation clone at localhost:4180; never production. */
const { chromium } = require('/tmp/equifolio-ui-tools/node_modules/playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const base = process.env.SECURITY_TEST_BASE || 'http://localhost:4180';
assert.equal(base, 'http://localhost:4180');
(async () => {
 const browser = await chromium.launch({headless:true,args:['--no-sandbox']});
 const checks = [];
 try {
  const context = await browser.newContext(); const page = await context.newPage();
  await page.addInitScript(() => {
   localStorage.setItem('equifolio_onboarding_dismissed','true');
   window.securityViolations=[];
   document.addEventListener('securitypolicyviolation', e=>window.securityViolations.push(e.violatedDirective+':'+e.blockedURI));
  });
  const csrf = async () => (await (await context.request.get(base+'/api/v1/auth/csrf')).json()).data;
  const write = async (path, body, key) => {
   const t=await csrf(); return context.request.post(base+path,{headers:{[t.headerName]:t.token,...(key?{'Idempotency-Key':key}:{})},data:body});
  };
  const username='security_'+Date.now(); const password='Validation-password-20261027';
  const reg=await write('/api/v1/auth/register',{username,email:username+'@example.test',password});
  assert.equal(reg.status(),200,await reg.text()); const data=(await reg.json()).data;
  assert.equal(data.token,undefined); checks.push('registration JSON never exposes JWT');
  const cookie=(await context.cookies()).find(c=>c.name==='access_token');assert(cookie?.httpOnly);
  const stolen=await browser.newContext(); await stolen.addCookies([cookie]);
  assert.equal((await stolen.request.get(base+'/api/v1/auth/me')).status(),200);
  await page.goto(base); await page.getByRole('button',{name:'Thị trường',exact:true}).click();
  await page.getByRole('button',{name:'Xem FPT',exact:true}).click();
  await page.getByRole('button',{name:'Nâng cấp Pro (giả lập)',exact:true}).click();
  await page.getByLabel('Mã cần dự báo').waitFor();
  const access=await (await context.request.get(base+'/api/v1/subscription')).json();
  assert.equal(access.data.plan,'PRO');assert.equal(access.data.role,'USER');
  assert.equal((await context.request.get(base+'/api/v1/admin/users')).status(),403);
  checks.push('one click simulates successful payment and grants Pro without admin rights');
  const key=require('node:crypto').randomUUID();
  const first=await write('/api/v1/subscription/demo/checkout',{success:true},key);
  const replay=await write('/api/v1/subscription/demo/checkout',{success:true},key);
  assert.equal(first.status(),200);assert.equal(replay.status(),200);
  assert.equal((await first.json()).data.paidThrough,(await replay.json()).data.paidThrough);
  checks.push('replayed simulated checkout is idempotent');
  const h=await (await context.request.get(base)).headers();
  assert(h['content-security-policy'].includes("script-src 'self'"));assert(!h['content-security-policy'].includes("script-src 'self' 'unsafe-inline'"));
  assert.equal(h['x-frame-options'],'DENY');assert.equal(h['x-content-type-options'],'nosniff');
  assert.equal(h['strict-transport-security'],undefined);
  assert.deepEqual(await page.evaluate(()=>window.securityViolations),[]);
  await page.setViewportSize({width:390,height:844});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  checks.push('CSP and browser headers work; no CSP violations or mobile overflow');
  const loggedOut=await write('/api/v1/auth/logout');assert.equal(loggedOut.status(),200);
  assert.equal((await stolen.request.get(base+'/api/v1/auth/me')).status(),401);
  assert.equal((await context.request.get(base+'/api/v1/auth/me')).status(),401);
  checks.push('logout invalidates copied cookie and all previous sessions');
  const login=await write('/api/v1/auth/login',{usernameOrEmail:username,password});
  assert.equal(login.status(),200);assert.equal((await login.json()).data.token,undefined);
  assert.equal((await context.request.get(base+'/api/v1/auth/me')).status(),200);
  assert.equal((await (await context.request.get(base+'/api/v1/subscription')).json()).data.plan,'PRO');
  checks.push('fresh login works and preserves Pro');
  const blocked=await context.request.post(base+'/api/v1/auth/logout');assert.equal(blocked.status(),403);
  assert.equal((await blocked.json()).status,'CSRF_INVALID');
  checks.push('CSRF still blocks unprotected writes');
  // Invalid symbols never reach DNSE; this bounded burst tests the nginx rate limit.
  const statuses=await Promise.all(Array.from({length:35},()=>context.request.get(base+'/api/v1/market/quote?ticker=invalid%26from%3D0').then(r=>r.status())));
  assert(statuses.includes(429));assert(statuses.every(s=>s===400||s===429));
  checks.push('invalid ticker blocked and quote burst returns 429');
  console.log(JSON.stringify({success:true,checks},null,2));
  if(process.env.SECURITY_TEST_RESULT)fs.writeFileSync(process.env.SECURITY_TEST_RESULT,JSON.stringify({success:true,checks},null,2));
  await context.close();await stolen.close();
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});

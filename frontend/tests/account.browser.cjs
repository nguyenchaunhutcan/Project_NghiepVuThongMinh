const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const assert = require('node:assert/strict');
(async () => {
 const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || '/usr/bin/chromium', args: ['--no-sandbox', '--disable-dev-shm-usage'] });
 const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
 const errors = [], requests = []; page.on('pageerror', e => errors.push(e.message));
 let authenticated = false;
 const profile = { id: 17, username: 'investor', email: 'investor@example.test', displayName: 'Nguyễn Minh Anh', riskScore: 68, riskAversionLambda: 3.88, riskProfile: 'BALANCED', createdAt: '2026-10-01T00:00:00Z' };
 await page.route('**/api/**', async route => {
  if (new URL(route.request().url()).pathname === '/api/v1/auth/csrf') return route.fulfill({ json: { data: { token: 'browser-test-csrf', headerName: 'X-XSRF-TOKEN' } } });
  const req = route.request(), path = new URL(req.url()).pathname;
  const body = req.postDataJSON(); requests.push({ path, method: req.method(), body });
  if (path === '/api/v1/auth/login') { authenticated = true; return route.fulfill({ json: { data: profile } }); }
  if (path === '/api/v1/auth/register') { authenticated = true; return route.fulfill({ json: { data: profile } }); }
  if (path === '/api/v1/auth/logout') { authenticated = false; return route.fulfill({ json: { data: null } }); }
  if (path === '/api/v1/auth/me' || path === '/api/v1/account/me') return route.fulfill({ status: authenticated ? 200 : 401, json: { data: authenticated ? profile : null } });
  if (path === '/api/v1/account/profile') {
   if (body.currentPassword === 'wrong-password') return route.fulfill({ status: 400, json: { message: 'Mật khẩu hiện tại không chính xác' } });
   Object.assign(profile, { username: body.username, email: body.email, displayName: body.displayName });
   return route.fulfill({ json: { data: profile } });
  }
  if (path === '/api/v1/account/password') return route.fulfill({ json: { data: null } });
  return route.fulfill({ status: 401, json: { message: 'Preview' } });
 });
 await page.addInitScript(() => localStorage.setItem('equifolio_onboarding_dismissed', 'true'));
 for(let i=0;i<60;i++){try{await page.goto(process.env.ACCOUNT_UI_URL || 'http://127.0.0.1:4173/');break;}catch(e){if(i===59)throw e;await new Promise(r=>setTimeout(r,1000));}}
 await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
 let dialog = page.getByRole('dialog');
 assert.equal(await dialog.getByLabel('Tên đăng nhập hoặc email', { exact: true }).inputValue(), '');
 await page.screenshot({ path: `${process.env.SCREENSHOT_DIR || '/tmp'}/account-login-desktop.png` });
 await dialog.getByRole('button', { name: 'Đăng ký ngay' }).click();
 await dialog.getByLabel('Tên đăng nhập', { exact: true }).fill('newuser');
 await dialog.getByLabel('Email', { exact: true }).fill('new@example.test');
 await dialog.getByLabel('Mật khẩu', { exact: true }).fill('123456');
 await dialog.getByLabel('Nhập lại mật khẩu', { exact: true }).fill('123456');
 await dialog.getByRole('button', { name: 'Tạo tài khoản', exact: true }).click();
 await dialog.getByRole('alert').filter({ hasText: '12 ký tự' }).waitFor();
 assert.equal(requests.filter(r=>r.path.endsWith('/register')).length, 0);
 await page.setViewportSize({ width: 390, height: 844 }); await page.waitForTimeout(500);
 await page.screenshot({ path: `${process.env.SCREENSHOT_DIR || '/tmp'}/account-register-mobile.png` });
 assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
 await dialog.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
 await dialog.getByLabel('Tên đăng nhập hoặc email', { exact: true }).fill('investor');
 await dialog.getByLabel('Mật khẩu', { exact: true }).fill('old123');
 await dialog.getByRole('button', { name: 'Hiện mật khẩu', exact: true }).click();
 assert.equal(await dialog.getByLabel('Mật khẩu', { exact: true }).getAttribute('type'), 'text');
 await dialog.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
 await dialog.waitFor({ state: 'hidden' });
 assert.equal(requests.find(r=>r.path.endsWith('/login')).body.password, 'old123');
 await page.setViewportSize({ width: 1440, height: 1000 }); await page.waitForTimeout(600);
 await page.getByRole('button', { name: 'Tài khoản investor', exact: true }).click();
 await page.screenshot({ path: `${process.env.SCREENSHOT_DIR || '/tmp'}/account-menu-desktop.png` });
 await page.getByRole('button', { name: 'Thông tin tài khoản', exact: true }).click();
 dialog = page.getByRole('dialog');
 await dialog.getByLabel('Họ và tên', { exact: true }).waitFor();
 await dialog.getByLabel('Họ và tên', { exact: true }).fill('Tên mới');
 await dialog.getByRole('button', { name: 'Lưu thay đổi', exact: true }).click();
 await dialog.getByRole('status').filter({ hasText: 'Đã lưu' }).waitFor();
 assert.equal(requests.filter(r=>r.path==='/api/v1/account/profile').at(-1).body.currentPassword, undefined);
 await dialog.getByLabel('Email', { exact: true }).fill('new@example.test');
 await dialog.getByLabel('Mật khẩu hiện tại', { exact: true }).fill('wrong-password');
 await dialog.getByRole('button', { name: 'Lưu thay đổi', exact: true }).click();
 await dialog.getByRole('alert').filter({ hasText: 'không chính xác' }).waitFor();
 await dialog.getByLabel('Mật khẩu hiện tại', { exact: true }).fill('old123');
 await dialog.getByRole('button', { name: 'Lưu thay đổi', exact: true }).click();
 await dialog.getByRole('status').filter({ hasText: 'Đã lưu' }).waitFor();
 await page.screenshot({ path: `${process.env.SCREENSHOT_DIR || '/tmp'}/account-profile-desktop.png` });
 await dialog.getByRole('tab', { name: 'Mật khẩu', exact: true }).click();
 await dialog.getByLabel('Mật khẩu hiện tại', { exact: true }).fill('old123');
 await dialog.getByLabel('Mật khẩu mới', { exact: true }).fill('New-password-2026');
 await dialog.getByLabel('Nhập lại mật khẩu mới', { exact: true }).fill('mismatch-password');
 await dialog.getByRole('button', { name: 'Đổi mật khẩu', exact: true }).click();
 await dialog.getByRole('alert').filter({ hasText: 'chưa khớp' }).waitFor();
 assert.equal(requests.filter(r=>r.path==='/api/v1/account/password').length, 0);
 await dialog.getByLabel('Nhập lại mật khẩu mới', { exact: true }).fill('New-password-2026');
 await page.screenshot({ path: `${process.env.SCREENSHOT_DIR || '/tmp'}/account-security-desktop.png` });
 await page.setViewportSize({ width: 390, height: 844 }); await page.waitForTimeout(600);
 await page.screenshot({ path: `${process.env.SCREENSHOT_DIR || '/tmp'}/account-security-mobile.png` });
 assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
 await dialog.getByRole('button', { name: 'Đổi mật khẩu', exact: true }).click();
 await page.getByRole('dialog', { name: 'Đăng nhập', exact: true }).waitFor();
 assert.equal(await page.getByLabel('Mật khẩu', { exact: true }).inputValue(), '');
 assert.equal(requests.filter(r=>r.path==='/api/v1/account/password').length, 1);
 await page.keyboard.press('Escape');
 assert.equal(await page.getByRole('dialog').count(), 0);
 assert.deepEqual(errors, []);
 console.log(JSON.stringify({ success: true, pageErrors: errors, checks: ['empty credentials', 'registration 12 chars', 'legacy login', 'show password', 'profile name', 'identity current-password check', 'save errors', 'password confirmation', 'change password', 'logout and relogin', 'mobile overflow', 'escape close'] }));
 await browser.close();
})().catch(e => { console.error(e); process.exit(1); });

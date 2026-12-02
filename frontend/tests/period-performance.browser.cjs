const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
(async () => {
 const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || '/usr/bin/chromium', args: ['--no-sandbox', '--disable-dev-shm-usage'] });
 const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
 await page.clock.setFixedTime(new Date('2026-10-24T05:00:00Z'));
 const errors = [], requests = []; page.on('pageerror', e => errors.push(e.message));
 const points = rows => rows.map(([date, navReturn]) => ({ date, navReturn, nav: 500000000 + navReturn * 1000000, vniReturn: 0, vnindex: 1000 }));
 await page.route('**/api/**', async route => {
  if (new URL(route.request().url()).pathname === '/api/v1/auth/csrf') return route.fulfill({ json: { data: { token: 'browser-test-csrf', headerName: 'X-XSRF-TOKEN' } } });
  const url = new URL(route.request().url()), apiPath = url.pathname; requests.push(apiPath);
  let data = null;
  if (apiPath.endsWith('/auth/me')) data = { id: 17, username: 'preview', riskScore: 68, riskAversionLambda: 3.88 };
  if (apiPath.endsWith('/ledger/portfolio-valuation')) data = { totalNetWorth: 1000000000, currentAllocations: {}, holdings: [] };
  if (apiPath.endsWith('/optimizer/rebalance-plan')) data = { targetAllocations: {}, saaTargets: {}, currentAllocations: {}, actions: [], mlPredictions: [] };
  if (apiPath.endsWith('/ledger/history')) {
   const tf = url.searchParams.get('timeframe');
   data = { status: 'READY', timeframe: tf, generatedAt: '2026-10-24T05:00:00Z', priceAsOf: '2026-10-23', provisional: true,
    points: tf === '1M' ? points([['2026-09-24', 0], ['2026-10-15', -5], ['2026-10-24', 2]]) : points([['2026-01-01', 0], ['2026-09-24', 10], ['2026-10-15', 8], ['2026-10-24', 12]]) };
  }
  await route.fulfill({ json: { data } });
 });
 await page.addInitScript(() => localStorage.setItem('equifolio_onboarding_dismissed', 'true'));
 await page.goto(process.env.PERIOD_UI_URL || 'http://127.0.0.1:4173/');
 let result = page.getByLabel('Kết quả đầu tư', { exact: true });
 await result.getByText('12,00%', { exact: true }).waitFor();
 assert.equal(await result.locator('dt').count(), 3);
 for (const removed of ['Sharpe lịch sử', 'Biến động quy đổi năm', 'Lợi suất theo thời điểm góp vốn']) assert.equal(await page.getByText(removed, { exact: true }).count(), 0);
 const footer = page.getByTestId('history-range');
 assert.match(await footer.textContent(), /01\/01\/2026.*24\/10\/2026/);
 assert.doesNotMatch(await footer.textContent(), /Chưa chốt/);
 assert.doesNotMatch(await footer.textContent(), /Cập nhật|Tạm tính|Giá tham chiếu|12:00/);
 await page.getByRole('button', { name: '1T', exact: true }).click();
 result = page.getByLabel('Kết quả đầu tư', { exact: true });
 await result.getByText('2,00%', { exact: true }).waitFor();
 await result.getByText('5,00%', { exact: true }).waitFor();
 assert.equal(await result.getByText('12,00%', { exact: true }).count(), 0);
 assert.match(await footer.textContent(), /24\/09\/2026/);
 const dir = process.env.SCREENSHOT_DIR || '/tmp/equifolio-period'; fs.mkdirSync(dir, { recursive: true });
 await page.screenshot({ path: path.join(dir, 'desktop.png'), fullPage: true });
 await page.setViewportSize({ width: 390, height: 844 });
 assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'mobile overflow');
 await result.screenshot({ path: path.join(dir, 'mobile-metrics.png') });
 assert.equal(requests.filter(p => p.endsWith('/research/performance')).length, 0);
 assert.deepEqual(errors, []);
 console.log('PASS: three metrics share selected chart period, footer simplified, no old report request, mobile layout, no JS errors');
 await browser.close();
})().catch(error => { console.error(error); process.exit(1); });

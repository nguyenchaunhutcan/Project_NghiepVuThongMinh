import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { randomBytes, scryptSync, timingSafeEqual } from 'node:crypto';
import type { IncomingMessage, ServerResponse } from 'node:http';
import type { Plugin } from 'vite';
import { livePrediction, trainVNIndex, websiteData } from './live.ts';
import { startTraining, trainingStatus } from './training.ts';

const snapshot = JSON.parse(gunzipSync(readFileSync(new URL('./snapshot.json.gz', import.meta.url))).toString('utf8'));
const account = { id: 1, username: 'nhutcan', email: 'nhutcan@demo.local', displayName: 'Nhựt Cần', role: 'USER', riskScore: 50, riskProfile: 'BALANCED', riskAversionLambda: 5.5 };
const passwordHash = scryptSync('123456', 'local-presentation-demo', 32);
const csrfToken = randomBytes(32).toString('hex');
const sessions = new Map<string, number>();

function reply(response: ServerResponse, status: number, data: unknown, message = '') {
  response.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
  response.end(JSON.stringify({ status: status < 400 ? 'SUCCESS' : 'ERROR', message, data }));
}

function authenticated(request: IncomingMessage) {
  const token = request.headers.cookie?.match(/(?:^|;\s*)vnx_demo_session=([a-f0-9]+)/)?.[1];
  if (!token) return false;
  if ((sessions.get(token) ?? 0) > Date.now()) return true;
  sessions.delete(token);
  return false;
}

async function readBody(request: IncomingMessage) {
  let text = '';
  for await (const chunk of request) {
    text += chunk.toString();
    if (text.length > 4096) throw new Error('Yêu cầu quá dài.');
  }
  return text ? JSON.parse(text) : {};
}

async function handle(request: IncomingMessage, response: ServerResponse) {
  const url = new URL(request.url ?? '/', 'http://localhost');
  const path = url.pathname;
  const method = request.method ?? 'GET';
  if (method !== 'GET' && method !== 'HEAD') {
    if (request.headers.origin && new URL(request.headers.origin).host !== request.headers.host) {
      reply(response, 403, null, 'Nguồn truy cập không hợp lệ.'); return;
    }
    if (request.headers['x-demo-csrf'] !== csrfToken) {
      reply(response, 403, null, 'Vui lòng tải lại trang demo.'); return;
    }
  }
  if (path === '/api/v1/auth/csrf' && method === 'GET') {
    reply(response, 200, { token: csrfToken, headerName: 'X-Demo-Csrf' }); return;
  }
  if (path === '/api/v1/auth/login' && method === 'POST') {
    const payload = await readBody(request);
    const name = String(payload.usernameOrEmail ?? '').trim();
    const candidate = scryptSync(String(payload.password ?? ''), 'local-presentation-demo', 32);
    if (![account.username, account.email].includes(name) || !timingSafeEqual(candidate, passwordHash)) {
      reply(response, 401, null, 'Tên đăng nhập hoặc mật khẩu không chính xác'); return;
    }
    const token = randomBytes(32).toString('hex');
    sessions.set(token, Date.now() + 8 * 60 * 60 * 1000);
    response.setHeader('Set-Cookie', `vnx_demo_session=${token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800`);
    reply(response, 200, { ...account, tokenType: 'cookie' }); return;
  }
  if (path === '/api/v1/auth/logout' && method === 'POST') {
    const token = request.headers.cookie?.match(/(?:^|;\s*)vnx_demo_session=([a-f0-9]+)/)?.[1];
    if (token) sessions.delete(token);
    response.setHeader('Set-Cookie', 'vnx_demo_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0');
    reply(response, 200, null); return;
  }
  if (method === 'GET' && path === '/api/v1/demo/info') {
    const summary = await websiteData('/api/v1/market/vnindex');
    reply(response, 200, { session: summary.latestDate, mode: 'live' }); return;
  }
  if (method === 'GET' && path === '/api/v1/market/vnindex') {
    reply(response, 200, await websiteData(path)); return;
  }
  if (method === 'GET' && path === '/api/v1/market/stock-prices') {
    reply(response, 200, await websiteData(path)); return;
  }
  if (method === 'GET' && path === '/api/v1/market/universe') {
    const group = url.searchParams.get('group') ?? 'VN100';
    if (!['VN100','VN30'].includes(group)) { reply(response,400,null,'Rổ chỉ số không hợp lệ.'); return; }
    reply(response, 200, await websiteData(`${path}?group=${group}`)); return;
  }
  if (method === 'GET' && path === '/api/v1/market/stock-history') {
    const ticker = (url.searchParams.get('ticker') ?? '').toUpperCase();
    if (!/^[A-Z][A-Z0-9]{2,7}$/.test(ticker)) { reply(response,400,null,'Mã không hợp lệ.'); return; }
    reply(response, 200, await websiteData(`${path}?ticker=${ticker}`)); return;
  }
  if (!authenticated(request)) { reply(response, 401, null, 'Vui lòng đăng nhập tài khoản demo.'); return; }
  if (method === 'GET' && path === '/api/v1/auth/me') { reply(response, 200, account); return; }
  if (path === '/api/v1/demo/train-vnindex' && (method === 'GET' || method === 'POST')) {
    const horizon = Number(url.searchParams.get('horizon'));
    if (![20, 60, 120].includes(horizon)) {
      reply(response, 400, null, 'Chọn kỳ hạn 20, 60 hoặc 120 phiên.'); return;
    }
    if (method === 'GET') {
      reply(response, 200, trainingStatus(horizon)); return;
    }
    const started = startTraining(horizon, () => trainVNIndex(horizon));
    reply(response, started ? 202 : 409, trainingStatus(horizon),
      started ? '' : 'Kỳ hạn này đang được huấn luyện.');
    return;
  }
  if (method === 'POST' && path === '/api/v1/research/native-regime/prediction') {
    const horizon = Number(url.searchParams.get('horizon') ?? '20');
    if (![20,60,120].includes(horizon)) { reply(response,400,null,'Chọn kỳ hạn 20, 60 hoặc 120 phiên.'); return; }
    reply(response,200,await livePrediction(horizon)); return;
  }
  if (method === 'GET' && path === '/api/v1/subscription') {
    reply(response, 200, { userId: 1, role: 'USER', plan: 'PRO', canForecast: true, paidThrough: null, autoRenew: false, paymentStatus: 'LOCAL_DEMO', demoEnabled: false, demoCardOk: false }); return;
  }
  if (method === 'GET' && path === '/api/v1/stock-forecasts/models') { reply(response, 200, snapshot.models.map((model: Record<string,unknown>)=>({...model,asOf:null,dataMode:'Dữ liệu theo phiên từ website, suy luận ONNX local'}))); return; }
  if (method === 'GET' && path.startsWith('/api/v1/stock-forecasts/')) {
    const model = path.split('/').pop();
    const ticker = (url.searchParams.get('ticker') ?? '').toUpperCase();
    if (!model || !['logistic','catboost','rbf'].includes(model) || !/^[A-Z][A-Z0-9]{2,7}$/.test(ticker)) { reply(response,400,null,'Model hoặc mã không hợp lệ.'); return; }
    reply(response,200,await livePrediction(20,ticker,model)); return;
  }
  reply(response, 404, null, 'Tính năng này không có trong bản demo thị trường.');
}

export function localDemoApi(): Plugin {
  const middleware = (request: IncomingMessage, response: ServerResponse, next: () => void) => {
    if (!request.url?.startsWith('/api/')) { next(); return; }
    void handle(request, response).catch(error => {
      if (!response.headersSent) reply(response, 503, null, error instanceof Error ? error.message : 'Chưa cập nhật được dữ liệu. Vui lòng thử lại.');
      else response.end();
    });
  };
  return {
    name: 'local-demo-account-and-data',
    configureServer(server) { server.middlewares.use(middleware); },
    configurePreviewServer(server) { server.middlewares.use(middleware); },
  };
}

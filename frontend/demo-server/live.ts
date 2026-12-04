import { spawn, execFile } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { trainedModel, type TrainingInfo } from './training.ts';

const website = 'https://caotuonghung.id.vn';
const cache = new Map<string, { expires: number; data: any }>();
const pending = new Map<string, Promise<any>>();
const execute = promisify(execFile);

export async function websiteData(path: string, fresh = false) {
  const hit = cache.get(path);
  if (!fresh && hit && hit.expires > Date.now()) return hit.data;
  const current = pending.get(path);
  if (current) return current;
  const request = (async () => {
    const response = await fetch(website + path, { headers: { 'User-Agent': 'Mozilla/5.0 VNexCapital-LocalDemo' }, signal: AbortSignal.timeout(30000) });
    if (!response.ok) throw new Error('Chưa tải được dữ liệu hiện tại từ website. Vui lòng thử lại.');
    const result = await response.json() as { data: any };
    if (result.data == null) throw new Error('Website chưa trả dữ liệu hợp lệ.');
    cache.set(path, { expires: Date.now() + 60000, data: result.data });
    return result.data;
  })().finally(() => pending.delete(path));
  pending.set(path, request);
  return request;
}

async function vn30Bars() {
  const hit = cache.get('vn30-feed');
  if (hit && hit.expires > Date.now()) return hit.data;
  const running = pending.get('vn30-feed');
  if (running) return running;
  const request = loadVn30Bars().finally(()=>pending.delete('vn30-feed'));
  pending.set('vn30-feed',request);
  return request;
}

async function loadVn30Bars() {
  const now = Math.floor(Date.now()/1000);
  const url = `https://api.dnse.com.vn/chart-api/v2/ohlcs/index?symbol=VN30&resolution=1D&from=${now-900*86400}&to=${now}`;
  const {stdout} = await execute('curl.exe',['--fail','--silent','--show-error','--max-time','25','--user-agent','Mozilla/5.0',url],{windowsHide:true,maxBuffer:8*1024*1024});
  const payload = JSON.parse(stdout) as {t:number[];c:number[];v:number[]};
  if (!Array.isArray(payload.t)) throw new Error('Dữ liệu VN30 chưa hợp lệ.');
  const data = payload.t.map((time,index) => ({date:new Date((time+7*3600)*1000).toISOString().slice(0,10),close:payload.c[index],volume:payload.v[index]}));
  cache.set('vn30-feed',{expires:Date.now()+60000,data});
  return data;
}

export async function livePrediction(horizon: number, ticker?: string, model?: string) {
  const summary = await websiteData('/api/v1/market/vnindex');
  if (!ticker && trainedModel(horizon)) return runPython('./retrain_vnindex.py', { summary, horizon, train: false });
  const key = `prediction:${summary.latestDate}:${horizon}:${ticker ?? 'VNINDEX'}:${model ?? ''}`;
  const hit = cache.get(key);
  if (hit) return hit.data;
  if (pending.has(key)) return pending.get(key);
  const request = (async () => {
    const payload = ticker
      ? {summary,ticker,model,stock:await websiteData(`/api/v1/market/stock-history?ticker=${ticker}`),vn30:await vn30Bars()}
      : {summary,horizon,etf:await websiteData('/api/v1/market/stock-history?ticker=E1VFVN30')};
    const data = await runPython('./predict_live.py', payload);
    cache.set(key,{expires:Infinity,data});
    return data;
  })().finally(()=>pending.delete(key));
  pending.set(key,request);
  return request;
}

function runPython<T>(entryPoint: string, payload: unknown): Promise<T> {
  return new Promise<T>((resolve,reject) => {
    const python = fileURLToPath(new URL('../../.venv-data/Scripts/python.exe',import.meta.url));
    const child = spawn(python,[fileURLToPath(new URL(entryPoint,import.meta.url))],{windowsHide:true,timeout:90000,env:{...process.env,PYTHONIOENCODING:'utf-8'}});
    let output='';
    child.stdout.on('data',chunk=>{output+=chunk;});
    child.stderr.resume();
    child.on('error',reject);
    child.on('close',()=>{
      try { const result=JSON.parse(output); if(result.error)reject(new Error(result.error));else resolve(result.data); }
      catch { reject(new Error('Chưa chạy được mô hình local. Kiểm tra Python và Java.')); }
    });
    child.stdin.on('error',()=>{});
    child.stdin.end(JSON.stringify(payload));
  });
}

export async function trainVNIndex(horizon: number): Promise<TrainingInfo> {
  const summary = await websiteData('/api/v1/market/vnindex', true);
  return runPython('./retrain_vnindex.py', { summary, horizon, train: true });
}

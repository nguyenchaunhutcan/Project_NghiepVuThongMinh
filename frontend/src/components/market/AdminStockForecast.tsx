import { useEffect, useRef, useState } from 'react';
import { ChevronDown, Loader2, Sparkles, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { apiFetch } from '../../services/http';
import { readAccountResponse } from '../../services/account';
type Forecast = { ticker: string; direction: 'UP' | 'DOWN' | 'UNCLEAR'; upScore: number; asOf: string; trainedThrough: string; modelVersion: string; dataSource: string;
 evaluation: { auc: number; accuracy: number; majority_accuracy: number; test_start: string; test_end: string }; notice: string };
const date = (value: string) => value.split('-').reverse().join('/');
export function AdminStockForecast() {
 const { user } = useAuth();
 const [allowed, setAllowed] = useState(false), [open, setOpen] = useState(false);
 const [ticker, setTicker] = useState('FPT'), [result, setResult] = useState<Forecast | null>(null);
 const [busy, setBusy] = useState(false), [error, setError] = useState('');
 const pending = useRef<AbortController | null>(null);
 useEffect(() => {
  setAllowed(false); setOpen(false); setResult(null); setError(''); pending.current?.abort();
  if (user?.username !== 'admin') return;
  const controller = new AbortController();
  apiFetch('/api/v1/admin/stock-forecast/access', { signal: controller.signal, cache: 'no-store' })
   .then(readAccountResponse<{ allowed: boolean }>).then(data => { if (!controller.signal.aborted) setAllowed(data.allowed); }).catch(() => {});
  return () => { controller.abort(); pending.current?.abort(); };
 }, [user?.id, user?.username]);
 const run = async (event: React.FormEvent) => {
  event.preventDefault(); pending.current?.abort(); const controller = new AbortController(); pending.current = controller;
  setBusy(true); setResult(null); setError('');
  try {
   const response = await apiFetch(`/api/v1/admin/stock-forecast?ticker=${encodeURIComponent(ticker.trim().toUpperCase())}`, { signal: controller.signal, cache: 'no-store' });
   const data = await readAccountResponse<Forecast>(response);
   if (!controller.signal.aborted) setResult(data);
  } catch (reason) { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Chưa thể dự báo.'); }
  finally { if (!controller.signal.aborted) setBusy(false); }
 };
 if (!allowed || user?.username !== 'admin') return null;
 return <section className="mb-5 rounded-xl border border-border-subtle bg-surface-container-low">
  <button type="button" aria-expanded={open} onClick={() => setOpen(value => !value)} className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left text-sm font-semibold">
   <span className="inline-flex items-center gap-2"><Sparkles className="h-4 w-4 text-accent-emerald" />Dự báo từng mã<span className="text-[10px] font-normal text-text-muted">Admin</span></span>
   <ChevronDown className={`h-4 w-4 transition-transform ${open ? 'rotate-180' : ''}`} />
  </button>
  {open && <div className="border-t border-border-subtle p-4">
   <form onSubmit={run} className="flex flex-wrap items-end gap-3">
    <label className="text-xs text-text-secondary">Mã chứng khoán
     <input aria-label="Mã cần dự báo" value={ticker} maxLength={12} pattern="[A-Za-z0-9]{2,12}" required onChange={event => { pending.current?.abort(); setBusy(false); setTicker(event.target.value.toUpperCase()); setResult(null); setError(''); }} placeholder="VD: FPT" className="mt-1 block w-40 rounded-lg border border-border-subtle bg-surface px-3 py-2 text-sm uppercase text-text-primary" />
    </label>
    <span className="pb-2 text-xs text-text-muted">Sau 1 tháng · 20 phiên</span>
    <button disabled={busy || !/^[A-Za-z0-9]{2,12}$/.test(ticker.trim())} className="inline-flex items-center gap-2 rounded-lg bg-accent-emerald px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{busy && <Loader2 className="h-4 w-4 animate-spin" />}Xem dự báo</button>
    <button type="button" aria-label="Đóng dự báo" onClick={() => { pending.current?.abort(); setBusy(false); setOpen(false); }} className="ml-auto rounded-lg p-2 text-text-muted"><X className="h-4 w-4" /></button>
   </form>
   {error && <p role="alert" className="mt-3 text-sm text-accent-rose">{error}</p>}
   {result && <div aria-live="polite" className="mt-4 rounded-lg border border-border-subtle bg-surface p-4">
    <div className="flex flex-wrap items-center justify-between gap-3">
     <div><p className="text-xs text-text-muted">{result.ticker} · Dữ liệu {date(result.asOf)}</p><p className={`mt-1 text-lg font-semibold ${result.direction === 'UP' ? 'text-accent-emerald' : result.direction === 'DOWN' ? 'text-accent-rose' : 'text-text-secondary'}`}>{result.direction === 'UP' ? 'Nghiêng tăng' : result.direction === 'DOWN' ? 'Nghiêng giảm' : 'Chưa rõ xu hướng'}</p></div>
     <div className="text-right"><p className="text-xs text-text-muted">Điểm tăng</p><p className="font-mono-num text-xl font-semibold">{(result.upScore * 100).toFixed(1)}<span className="text-xs font-normal text-text-muted"> / 100</span></p></div>
    </div>
    <p className="mt-3 text-xs text-amber-700">Model hiện có chất lượng còn thấp; chỉ dùng để kiểm tra nội bộ.</p>
    <details className="mt-3 text-xs text-text-secondary"><summary className="cursor-pointer">Kiểm định trên toàn bộ tập mã</summary><p className="mt-2">Giai đoạn {date(result.evaluation.test_start)} – {date(result.evaluation.test_end)} · AUC {result.evaluation.auc.toFixed(3)} · Đúng chiều {(result.evaluation.accuracy * 100).toFixed(1)}% · Đoán theo chiều phổ biến {(result.evaluation.majority_accuracy * 100).toFixed(1)}%.</p><p className="mt-1">{result.dataSource}. Điểm tăng không phải độ tin cậy đã được hiệu chuẩn. Model: {result.modelVersion} · Dữ liệu huấn luyện đến {date(result.trainedThrough)}.</p></details>
   </div>}
   <p className="mt-3 text-[11px] text-text-muted">Dự báo chỉ mang tính tham khảo, không phải khuyến nghị đầu tư.</p>
  </div>}
 </section>;
}

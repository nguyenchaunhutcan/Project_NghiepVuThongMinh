import { DataStamp } from '../guidance/DataStamp';
import { useEffect, useState } from 'react';
import { ArrowDownLeft, ArrowUpRight, Coins, RefreshCw, AlertCircle } from 'lucide-react';
import { TechnicalPriceChart } from '../charts/TechnicalPriceChart';
import { PriceBar } from '../../utils/technicalIndicators';
import { GoldPriceItem } from '../../types';
import { formatVND } from '../../utils/formatters';

type Snapshot = { ticker: string; quotes: GoldPriceItem[]; bars: PriceBar[]; observedAt?: string; source?: string };

export function GoldMarket() {
  const [ticker, setTicker] = useState('GOLD_SJC');
  const [snapshot, setSnapshot] = useState<Snapshot>({ ticker: '', quotes: [], bars: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let active = true, pending = false;
    async function read(path: string) {
      const response = await fetch('/api/v1/market/' + path, { credentials: 'include' });
      if (!response.ok) throw new Error('Chưa tải được dữ liệu vàng. Vui lòng thử lại.');
      return (await response.json()).data;
    }
    const load = async () => {
      if (pending) return;
      pending = true;
      setLoading(true);
      const results = await Promise.allSettled([read('gold-prices'), read('gold-history?ticker=' + ticker), read('gold-status')]);
      if (active) {
        const quotes = results[0].status === 'fulfilled' && Array.isArray(results[0].value) ? results[0].value : null;
        const bars = results[1].status === 'fulfilled' && Array.isArray(results[1].value) ? results[1].value : null;
        const status = results[2].status === 'fulfilled' ? results[2].value : null;
        const series = Array.isArray(status?.series) ? status.series.find((item: { ticker: string }) => item.ticker === ticker) : null;
        setSnapshot(previous => ({
          ticker,
          quotes: quotes ?? (previous.ticker === ticker ? previous.quotes : []),
          bars: bars ?? (previous.ticker === ticker ? previous.bars : []),
          source: series?.source ?? (previous.ticker === ticker ? previous.source : undefined),
          observedAt: series?.observedAt ?? (previous.ticker === ticker ? previous.observedAt : undefined),
        }));
        setError(quotes === null || bars === null ? 'Một phần dữ liệu chưa tải được. Dữ liệu đã lưu vẫn được giữ lại.' : '');
        setLoading(false);
      }
      pending = false;
    };
    void load();
    const timer = window.setInterval(() => { void load(); }, 60_000);
    return () => { active = false; window.clearInterval(timer); };
  }, [ticker, retry]);
  const ready = snapshot.ticker === ticker;
  const quote = ready ? snapshot.quotes.find(item => item.ticker === ticker) : undefined;
  const bars = ready ? snapshot.bars : [];
  const name = ticker === 'GOLD_SJC' ? 'Vàng miếng SJC' : 'Nhẫn SJC 9999';
  const spread = quote ? quote.sellPrice - quote.buyPrice : 0;
  const source = quote?.source ?? snapshot.source;
  return <section aria-label="Thị trường vàng" className="space-y-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="inline-flex flex-wrap gap-1" aria-label="Loại vàng">
        {[['GOLD_SJC', 'Vàng miếng SJC'], ['GOLD_RING_9999', 'Nhẫn SJC 9999']].map(([key, label]) =>
          <button key={key} type="button" aria-pressed={ticker === key} onClick={() => setTicker(key)}
            className={`rounded-md px-4 py-2 text-sm transition-colors ${ticker === key ? 'bg-accent-emerald-light font-semibold text-accent-emerald' : 'text-text-secondary hover:text-text-primary'}`}>{label}</button>)}
      </div>
      <button type="button" disabled={loading} onClick={() => setRetry(n => n + 1)} className="inline-flex items-center gap-2 rounded-lg border border-border-subtle px-3 py-2 text-xs text-text-secondary hover:bg-surface-container disabled:opacity-50">
        <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />Tải lại
      </button>
    </div>
    {error && <p role="alert" className="flex items-start gap-2 rounded-xl border border-amber-500/20 bg-amber-500/5 p-4 text-sm text-text-secondary"><AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />{error}</p>}
    {loading && !ready ? <div role="status" className="bg-surface-container-lowest space-y-4 p-8"><div className="h-8 w-40 animate-pulse rounded-lg bg-surface-container" /><div className="h-48 animate-pulse rounded-xl bg-surface-container-low" /><p className="text-sm text-text-secondary">Đang tải bảng giá vàng…</p></div>
    : !quote && bars.length === 0 ? <div role="status" className="bg-surface-container-lowest flex flex-col items-center px-6 py-12 text-center">
      <span className="mb-4 rounded-2xl bg-accent-gold-light p-4 text-accent-gold"><Coins className="h-7 w-7" /></span>
      <h3 className="text-base font-semibold text-text-primary">Chưa có giá {name.toLowerCase()}</h3>
      <p className="mt-2 max-w-md text-sm leading-6 text-text-secondary">Dữ liệu sẽ xuất hiện sau lần cập nhật từ nguồn. Hệ thống không dùng giá demo thay cho giá thị trường.</p>
      <p className="mt-3 text-xs text-text-muted">Nguồn được kiểm tra tự động mỗi 5 phút.</p>
    </div> : <>
      {quote && <div className="vnx-stat-strip grid gap-y-4 sm:grid-cols-3">
        <div className="vnx-stat px-5 py-1 first:pl-0"><div className="flex items-center justify-between text-xs text-text-secondary"><span>Mua vào · ₫/chỉ</span><ArrowDownLeft className="h-4 w-4 text-accent-emerald" /></div><p className="mt-3 text-2xl font-semibold tabular-nums tracking-tight text-text-primary">{formatVND(quote.buyPrice)}</p><p className="mt-2 text-xs text-text-muted">Giá doanh nghiệp mua lại</p></div>
        <div className="vnx-stat px-5 py-1 first:pl-0"><div className="flex items-center justify-between text-xs text-text-secondary"><span>Bán ra · ₫/chỉ</span><ArrowUpRight className="h-4 w-4 text-accent-gold" /></div><p className="mt-3 text-2xl font-semibold tabular-nums tracking-tight text-text-primary">{formatVND(quote.sellPrice)}</p><p className="mt-2 text-xs text-text-muted">Giá doanh nghiệp bán cho khách</p></div>
        <div className="vnx-stat px-5 py-1 first:pl-0"><span className="text-xs text-text-secondary">Chênh lệch mua – bán</span><p className="mt-3 text-2xl font-semibold tabular-nums tracking-tight text-text-primary">{formatVND(spread)}</p><p className="mt-2 text-xs text-text-muted">{(spread / quote.sellPrice * 100).toLocaleString('vi-VN', { maximumFractionDigits: 2 })}% giá bán ra</p></div>
      </div>}
      <div className="market-chart min-w-0 bg-surface-container-lowest p-5 sm:p-6">
        <div className="mb-5 flex flex-wrap items-start justify-between gap-3"><div><h3 className="font-semibold text-text-primary">Diễn biến giá bán {name.toLowerCase()}</h3><p className="mt-1 text-xs text-text-secondary">Đơn vị đồng/chỉ · Dữ liệu theo ngày</p></div>{quote?.changeValue != null && <span className={`rounded-lg px-3 py-2 text-xs font-medium tabular-nums ${quote.changeValue >= 0 ? 'bg-accent-emerald-light text-accent-emerald' : 'bg-accent-rose-light text-accent-rose'}`}>{quote.changeValue > 0 ? '+' : ''}{formatVND(quote.changeValue)} so với phiên trước</span>}</div>
        {bars.length > 0 ? <TechnicalPriceChart key={ticker} bars={bars} name={name} unit="₫/chỉ" /> : <p role="status" className="py-12 text-center text-sm text-text-secondary">Đã có bảng giá mới nhất. Lịch sử đang chờ được bổ sung từ nguồn.</p>}
        {bars.length === 1 && <p className="mt-3 text-xs text-text-secondary">Mới có một phiên dữ liệu; biểu đồ sẽ nối các điểm khi có thêm phiên.</p>}
        <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-4 text-xs text-text-secondary">
          <span>Nguồn: {source === 'vang.today' ? <a href="https://vang.today/vi/api" target="_blank" rel="noreferrer" className="font-medium text-accent-emerald underline underline-offset-2">SJC qua vang.today</a> : source || 'Dữ liệu đã lưu'} · 1 lượng = 10 chỉ</span>
          <DataStamp session={quote?.tradeDate} observedAt={snapshot.observedAt}/>
        </div>
      </div>
    </>}
  </section>;
}

import { DataStamp } from '../guidance/DataStamp';
import { type ReactNode, useEffect, useMemo, useRef, useState } from 'react';
import { ArrowDownRight, ArrowUpRight, ArrowRight, Search, Star, X, Loader2, ChartNoAxesCombined, ChevronDown } from 'lucide-react';
import { StockPriceChart } from '../charts/StockPriceChart';
import { ProStockForecast } from './ProStockForecast';
import { useAuth } from '../../context/AuthContext';
import { VIETNAMESE_STOCKS_METADATA } from '../../data/stockMetadata';
import { type StockMarketPrice } from '../../services/stockMarket';
import { apiFetch } from '../../services/http';
import { formatVND } from '../../utils/formatters';
import { parseWatchlist, searchStock, watchlistKey } from '../../utils/stockResearch';
import { type StockPriceBar } from '../../utils/candlesticks';

type Props = { marketSummary?: ReactNode; indexView: ReactNode; prices: StockMarketPrice[]; loading: boolean; onRetry: () => void; onTrade: (ticker: string, action: 'BUY' | 'SELL') => void };
type UniverseMember = { universe: string; ticker: string; as_of: string; source_url: string; verification: string; latest_date: string | null };
type Stock = StockMarketPrice & { company: string; sector: string };
const percent = (v?: number) => v == null || !Number.isFinite(v) ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(2)}%`;
const tone = (v?: number) => v == null || v === 0 ? 'text-text-secondary' : v > 0 ? 'text-accent-emerald' : 'text-accent-rose';
const shortDate = (v: string) => /^\d{4}-\d{2}-\d{2}$/.test(v) ? `${v.slice(8, 10)}/${v.slice(5, 7)}/${v.slice(0, 4)}` : 'Chưa rõ phiên';

export function StockResearch(props: Props) {
 const { user } = useAuth();
 const storageKey = watchlistKey(user?.id);
 return <StockResearchPanel key={storageKey} {...props} storageKey={storageKey}/>;
}

function StockResearchPanel({ prices, loading, onRetry, onTrade, storageKey, indexView, marketSummary }: Props & { storageKey: string }) {
 const [query, setQuery] = useState(''), [scope, setScope] = useState<'all' | 'saved'>('all');
 const [basket, setBasket] = useState('VN100');
 const [vn30,setVn30] = useState<UniverseMember[]>([]);
 const [members,setMembers] = useState<UniverseMember[]>([]), [universeError,setUniverseError] = useState('');
 const [sector, setSector] = useState('ALL'), [sort, setSort] = useState('ticker');
 const [selectedTicker, setSelectedTicker] = useState('VNINDEX');
 const isIndex = selectedTicker === 'VNINDEX';
 const [saved, setSaved] = useState<string[]>(() => { try { return parseWatchlist(localStorage.getItem(storageKey)); } catch { return []; } });
 const [storageError, setStorageError] = useState(''), [notice, setNotice] = useState('');
 const [bars, setBars] = useState<StockPriceBar[]>([]), [historyLoading, setHistoryLoading] = useState(false), [historyError, setHistoryError] = useState('');
 const [historyAttempt, setHistoryAttempt] = useState(0);
 const details = useRef<HTMLElement>(null), forecast = useRef<HTMLDivElement>(null);
 const stocks: Stock[] = useMemo(() => prices.filter(p => p.assetClass === 'STOCK' && Number.isFinite(p.price) && p.price > 0).map(p => {
  const meta = VIETNAMESE_STOCKS_METADATA[p.ticker]; return { ...p, company: meta?.name ?? p.name, sector: meta?.sector ?? 'Chưa phân loại' };
 }).sort((a,b) => a.ticker.localeCompare(b.ticker)), [prices]);
 const selected = isIndex ? undefined : stocks.find(p => p.ticker === selectedTicker);
 const ticker = selected?.ticker;
 const sectors = useMemo(() => [...new Set(stocks.map(s => s.sector))].sort(), [stocks]);
 const membership = useMemo(() => new Set(members.map(m=>m.ticker)),[members]);
 const vn30Membership = useMemo(() => new Set(vn30.map(m=>m.ticker)),[vn30]);
 const activeMembers=basket==='VN30'?vn30:members;
 useEffect(()=>{
  const c=new AbortController();let retry:number|undefined;
  const load=async()=>{try{
   const get=async(group:string)=>{const r=await apiFetch(`/api/v1/market/universe?group=${group}`,{signal:c.signal});const j=await r.json();if(!r.ok||!Array.isArray(j.data))throw new Error();return j.data as UniverseMember[];};
   const [large,bluechips]=await Promise.all([get('VN100'),get('VN30')]);
   const largeSet=new Set(large.map(m=>m.ticker)),smallSet=new Set(bluechips.map(m=>m.ticker));
   if(largeSet.size!==100||smallSet.size!==30||!bluechips.every(m=>largeSet.has(m.ticker)))throw new Error();
   if(!c.signal.aborted){setMembers(large);setVn30(bluechips);setUniverseError('');}
  }catch{if(!c.signal.aborted){setUniverseError('Chưa kiểm tra được danh mục VN30/VN100. Đang thử lại.');retry=window.setTimeout(()=>{void load();},15000);}}};
  void load();return()=>{c.abort();window.clearTimeout(retry);};
 },[]);
 const filtered = useMemo(() => stocks.filter(s => (basket==='ALL'||(basket==='VN30'?vn30Membership:membership).has(s.ticker)) && (scope !== 'saved' || saved.includes(s.ticker)) && (sector === 'ALL' || s.sector === sector) && searchStock(`${s.ticker} ${s.company}`).includes(searchStock(query))).sort((a,b) => sort === 'up' ? (b.changeRatio ?? -Infinity) - (a.changeRatio ?? -Infinity) || a.ticker.localeCompare(b.ticker) : sort === 'down' ? (a.changeRatio ?? Infinity) - (b.changeRatio ?? Infinity) || a.ticker.localeCompare(b.ticker) : a.ticker.localeCompare(b.ticker)), [stocks, scope, saved, sector, query, sort, basket, membership, vn30Membership]);
 const movers = useMemo(() => stocks.filter(s => s.changeRatio != null && s.changeRatio !== 0).sort((a,b) => Math.abs(b.changeRatio!) - Math.abs(a.changeRatio!)).slice(0,3), [stocks]);
 const savedStocks = stocks.filter(s => saved.includes(s.ticker));
 const unavailable = saved.filter(s => !stocks.some(p => p.ticker === s));
 useEffect(() => {
  if (!ticker) return;
  const c = new AbortController();setBars([]);setHistoryError('');setHistoryLoading(true);
  apiFetch(`/api/v1/market/stock-history?ticker=${encodeURIComponent(ticker)}`, { signal: c.signal })
   .then(async r => { const payload = await r.json(); if (!r.ok || !Array.isArray(payload.data)) throw new Error('Chưa tải được lịch sử giá.'); return payload.data as StockPriceBar[]; })
   .then(data => { if (!c.signal.aborted) setBars(data); }).catch(e => { if (!c.signal.aborted) setHistoryError(e instanceof Error ? e.message : 'Chưa tải được lịch sử giá.'); }).finally(() => { if (!c.signal.aborted) setHistoryLoading(false); });
  return () => c.abort();
 }, [ticker, historyAttempt]);
 useEffect(() => {
  const sync = (event: StorageEvent) => { if (event.key === storageKey || event.key === null) setSaved(parseWatchlist(event.newValue)); };
  window.addEventListener('storage', sync);return () => window.removeEventListener('storage', sync);
 }, [storageKey]);
 const toggleSave = (symbol: string) => {
  const removing = saved.includes(symbol);
  if (!removing && saved.length >= 50) { setStorageError('Danh sách đã có 50 mã. Bỏ một mã trước khi thêm.');return; }
  const next = removing ? saved.filter(s => s !== symbol) : [...saved, symbol];setSaved(next);setStorageError('');
  try { localStorage.setItem(storageKey, JSON.stringify(next));setNotice(removing ? `Đã bỏ theo dõi ${symbol}.` : `Đã lưu ${symbol} vào danh sách theo dõi.`); }
  catch { setStorageError('Trình duyệt chưa lưu được danh sách. Thay đổi chỉ giữ trong lần mở này.'); }
 };
 const choose = (symbol: string, scroll = false) => { setSelectedTicker(symbol); if (scroll) window.requestAnimationFrame(() => details.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })); };
 return <div className="min-w-0 space-y-5">
  <section aria-label="Nhịp thị trường" className="vnx-stat-strip grid gap-y-4 sm:grid-cols-2 lg:grid-cols-4">
   <div className="vnx-stat py-1 pr-5">{marketSummary}</div>
   {movers.map(s => <button key={s.ticker} type="button" title={`${s.ticker} · ${shortDate(s.tradeDate)}`} onClick={() => choose(s.ticker,true)} className="vnx-stat px-5 py-1 text-left transition-colors hover:bg-surface-container-low">
    <p className="text-xs text-text-secondary">{s.ticker} <span className="ml-1 text-[11px]">· Biến động đáng chú ý</span></p>
    <p className={`mt-2 flex items-center gap-1 text-2xl font-semibold tabular-nums tracking-tight ${tone(s.changeRatio)}`}>{(s.changeRatio ?? 0) > 0 ? <ArrowUpRight size={17}/> : <ArrowDownRight size={17}/>}{percent(s.changeRatio)}</p>
    <p className="mt-2 truncate text-xs text-text-secondary" title={s.company}>{s.company}</p>
    <p className="mt-2 text-[11px] text-text-secondary">Phiên {shortDate(s.tradeDate)}</p>
   </button>)}
  </section>

  <section className="border-b border-border-subtle pb-4" aria-label="Danh sách theo dõi">
   <div className="flex flex-wrap items-center gap-x-3 gap-y-2"><h3 className="flex items-center gap-1.5 text-xs font-semibold"><Star size={14} className="text-accent-gold"/>Mã bạn theo dõi <span className="text-[11px] font-normal text-text-secondary">{saved.length}/50</span></h3>
   {saved.length === 0 ? <p className="text-xs text-text-secondary">Nhấn ngôi sao cạnh mã để ghim vào đây.</p> : <div className="flex flex-wrap gap-1.5">{savedStocks.map(s => <div key={s.ticker} className={`flex items-center rounded-md border ${ticker === s.ticker ? 'border-accent-emerald/40 bg-accent-emerald-light' : 'border-border-subtle bg-surface-container-low'}`}><button type="button" onClick={() => choose(s.ticker,true)} className="flex items-center gap-2 px-2 py-1.5 text-xs"><strong>{s.ticker}</strong><span className={`text-[11px] tabular-nums ${tone(s.changeRatio)}`}>{percent(s.changeRatio)}</span></button><button type="button" aria-label={`Bỏ theo dõi ${s.ticker}`} onClick={() => toggleSave(s.ticker)} className="mr-0.5 rounded p-2 text-text-secondary hover:bg-surface-container sm:p-1.5"><X size={12}/></button></div>)}{unavailable.map(s => <div key={s} className="flex items-center gap-2 rounded-md border border-border-subtle px-2 py-1.5 text-[11px] text-text-secondary">{s} · chưa có giá<button type="button" aria-label={`Bỏ theo dõi ${s}`} onClick={() => toggleSave(s)} className="p-1"><X size={12}/></button></div>)}</div>}
   </div>
   {notice && <p role="status" className="mt-1.5 text-xs text-accent-emerald">{notice}</p>}{storageError && <p role="alert" className="mt-1.5 text-xs text-accent-rose">{storageError}</p>}
  </section>

  <div className="grid min-w-0 items-start gap-6 xl:grid-cols-[280px_minmax(0,1fr)]">
   <section className="market-catalog min-w-0 border-b border-border-subtle pb-4 xl:border-b-0 xl:border-r xl:pb-0 xl:pr-6" aria-label="Tìm cổ phiếu">
    <button type="button" aria-label="Xem chỉ số VNINDEX" aria-current={isIndex ? 'true' : undefined} onClick={() => choose('VNINDEX',window.matchMedia('(max-width: 1279px)').matches)} className={`flex w-full items-center justify-between gap-3 border-b border-border-subtle px-3 py-3 text-left ${isIndex ? 'bg-accent-emerald-light' : 'hover:bg-surface-container-low'}`}><div><p className="flex items-center gap-2 text-sm font-semibold"><ChartNoAxesCombined size={16} className="text-accent-emerald"/>VNINDEX</p><p className="mt-1 text-[11px] text-text-secondary">Chỉ số toàn thị trường</p></div>{isIndex ? <span className="text-[11px] font-semibold text-accent-emerald">Đang xem</span> : <ArrowRight size={15} className="text-text-secondary"/>}</button>
    <div className="space-y-3 border-b border-border-subtle py-4"><div className="flex gap-1 border-b border-border-subtle pb-2">{(['all','saved'] as const).map(s => <button type="button" key={s} aria-pressed={scope===s} onClick={() => setScope(s)} className={`flex-1 rounded-md px-3 py-2 text-xs font-semibold ${scope===s ? 'bg-accent-emerald-light text-accent-emerald' : 'text-text-secondary'}`}>{s==='all' ? 'Tất cả mã' : `Đã theo dõi (${saved.length})`}</button>)}</div>
     <div className="relative"><Search size={16} className="absolute left-3 top-3 text-text-secondary"/><input aria-label="Tìm mã hoặc doanh nghiệp" className="w-full rounded-lg border border-border-subtle bg-surface-container-low py-2.5 pl-9 pr-9 text-sm outline-none focus:border-accent-emerald" placeholder="Tìm mã hoặc doanh nghiệp…" value={query} onChange={e => setQuery(e.target.value)} maxLength={100}/>{query && <button type="button" aria-label="Xóa tìm kiếm" onClick={() => setQuery('')} className="absolute right-2 top-2 rounded p-1 text-text-secondary"><X size={16}/></button>}</div>
     <div className="grid grid-cols-2 gap-2"><select aria-label="Rổ chỉ số" value={basket} disabled={!members.length} onChange={e=>setBasket(e.target.value)} className="min-w-0 w-full rounded-lg border border-border-subtle bg-surface-container-lowest px-2 py-2 text-xs"><option value="VN100">VN100</option><option value="VN30">VN30</option><option value="ALL">Toàn bộ mã</option></select><select aria-label="Lọc ngành" value={sector} onChange={e => setSector(e.target.value)} className="order-3 col-span-2 min-w-0 w-full rounded-lg border border-border-subtle bg-surface-container-lowest px-2 py-2 text-xs"><option value="ALL">Tất cả ngành</option>{sectors.map(s => <option key={s}>{s}</option>)}</select><select aria-label="Sắp xếp mã" value={sort} onChange={e => setSort(e.target.value)} className="min-w-0 w-full rounded-lg border border-border-subtle bg-surface-container-lowest px-2 py-2 text-xs"><option value="ticker">A → Z</option><option value="up">Tăng mạnh</option><option value="down">Giảm mạnh</option></select></div><p className="text-[11px] text-text-secondary">{filtered.length} kết quả · Chọn mã để xem chi tiết</p>
    </div>
    {universeError&&<p role="status" className="px-4 pt-3 text-xs text-text-secondary">{universeError}</p>}
    <div className="max-h-[360px] overflow-y-auto xl:max-h-[680px]">{loading && !stocks.length ? <p role="status" className="flex items-center gap-2 p-5 text-sm text-text-secondary"><Loader2 size={16} className="animate-spin"/>Đang tải bảng giá…</p> : filtered.map(s => <div key={s.ticker} className={`flex items-center gap-1 border-b border-border-subtle last:border-0 ${ticker===s.ticker ? 'bg-accent-emerald-light' : 'hover:bg-surface-container-low'}`}><button type="button" aria-label={`${saved.includes(s.ticker) ? 'Bỏ theo dõi' : 'Theo dõi'} ${s.ticker}`} aria-pressed={saved.includes(s.ticker)} onClick={() => toggleSave(s.ticker)} className="ml-2 shrink-0 rounded-lg p-2 text-text-secondary hover:text-accent-gold"><Star size={16} className={saved.includes(s.ticker) ? 'fill-accent-gold text-accent-gold' : ''}/></button><button type="button" aria-label={`Xem ${s.ticker}`} aria-current={ticker===s.ticker ? 'true' : undefined} onClick={() => choose(s.ticker,window.matchMedia('(max-width: 1279px)').matches)} className="flex min-w-0 flex-1 items-center justify-between gap-3 py-3 pr-4 text-left"><div className="min-w-0"><p className="text-sm font-semibold">{s.ticker}</p><p className="mt-1 truncate text-[11px] text-text-secondary" title={s.company}>{s.company}</p></div><div className="shrink-0 text-right"><p className="text-sm font-semibold tabular-nums">{s.price.toLocaleString('vi-VN')}</p><p className={`mt-1 text-xs tabular-nums ${tone(s.changeRatio)}`}>{percent(s.changeRatio)}</p></div></button></div>)}
     {!loading && !filtered.length && <div className="space-y-3 p-5 text-sm text-text-secondary"><p>{stocks.length ? scope === 'saved' && !saved.length ? 'Bạn chưa theo dõi mã nào.' : 'Không có mã khớp bộ lọc.' : 'Chưa tải được bảng giá. Không hiển thị giá mẫu.'}</p>{stocks.length ? <button type="button" onClick={() => {setQuery('');setSector('ALL');setScope('all');setBasket('ALL');}} className="font-semibold text-accent-emerald">Xem tất cả mã</button> : <button type="button" onClick={onRetry} className="font-semibold text-accent-emerald">Thử tải lại</button>}</div>}
    </div>
   </section>

   <section ref={details} className="min-w-0 scroll-mt-24 space-y-4" aria-label={isIndex ? "Chi tiết VNINDEX" : "Chi tiết cổ phiếu"}>
    {isIndex ? indexView : selected ? <>
     <div className="market-chart min-w-0 bg-surface-container-lowest">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border-subtle p-5 sm:p-6"><div><div className="flex items-center gap-3"><h2 className="text-2xl font-semibold tracking-tight">{ticker}</h2><span className="rounded-md bg-surface-container px-2 py-1 text-[10px] text-text-secondary">{selected.sector}</span></div><p className="mt-2 text-sm text-text-secondary">{selected.company}</p><DataStamp session={selected.tradeDate}/></div><button type="button" onClick={() => toggleSave(selected.ticker)} aria-pressed={saved.includes(selected.ticker)} className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-semibold ${saved.includes(selected.ticker) ? 'border-accent-gold/30 bg-accent-gold-light text-accent-gold' : 'border-border-subtle text-text-secondary hover:bg-surface-container-low'}`}><Star size={15} className={saved.includes(selected.ticker) ? 'fill-current' : ''}/>{saved.includes(selected.ticker) ? 'Đang theo dõi' : 'Theo dõi mã'}</button></div>
      <div className="flex flex-wrap items-center justify-between gap-5 px-5 pt-5 sm:px-6"><div><p className="text-xs text-text-secondary">Giá / cổ phiếu</p><div className="mt-1 flex flex-wrap items-baseline gap-3"><p className="text-3xl font-semibold tracking-tight tabular-nums">{formatVND(selected.price)}</p><span className={`text-sm font-semibold tabular-nums ${tone(selected.changeRatio)}`}>{percent(selected.changeRatio)}</span></div></div>{selected.simulationAvailable!==false && <div className="flex items-center gap-2" aria-label={`Giao dịch ${ticker}`}><button type="button" onClick={() => onTrade(selected.ticker,'BUY')} className="rounded-lg bg-accent-emerald px-5 py-2.5 text-sm font-semibold text-white hover:opacity-90">Mua {ticker}</button><button type="button" onClick={() => onTrade(selected.ticker,'SELL')} className="rounded-lg border border-accent-rose/40 px-5 py-2.5 text-sm font-semibold text-accent-rose hover:bg-accent-rose-light">Bán {ticker}</button></div>}<button type="button" onClick={() => forecast.current?.scrollIntoView({behavior:'smooth',block:'start'})} className="flex items-center gap-2 rounded-lg bg-accent-emerald px-4 py-2.5 text-xs font-semibold text-white">Xem dự báo {ticker}<ArrowRight size={15}/></button></div>
      <div className="p-3 sm:p-6">{historyLoading ? <div role="status" className="flex h-72 items-center justify-center gap-2 text-sm text-text-secondary"><Loader2 size={17} className="animate-spin"/>Đang tải lịch sử {ticker}…</div> : historyError ? <div role="alert" className="space-y-3 py-20 text-center text-sm text-text-secondary"><p>{historyError}</p><button type="button" className="text-accent-emerald" onClick={() => setHistoryAttempt(n=>n+1)}>Thử lại</button></div> : <StockPriceChart key={ticker} bars={bars} name={selected.ticker}/>}
      </div>
      {selected.simulationAvailable===false ? <p className="border-t border-border-subtle px-5 py-4 text-xs text-text-secondary">Mã này hiện hỗ trợ theo dõi và biểu đồ; chưa hỗ trợ giao dịch mô phỏng.</p> : <p className="px-5 pb-4 text-[11px] text-text-secondary sm:px-6">Mua bán trong danh mục mô phỏng.</p>}
     </div>
    </> : <div className="bg-surface-container-lowest p-10 text-center text-sm text-text-secondary">Chọn một mã có dữ liệu để bắt đầu.</div>}
    {!isIndex && <><div ref={forecast} className="scroll-mt-24"><ProStockForecast selectedTicker={ticker}/></div>
    <details className="border-t border-border-subtle py-4 text-xs text-text-secondary"><summary className="flex cursor-pointer list-none items-center justify-between">Cách đọc góc quan sát<ChevronDown size={14}/></summary><p className="mt-3 leading-relaxed">Biến động đáng chú ý được xếp theo độ lớn thay đổi giá, không phải khuyến nghị mua. Theo dõi giúp bạn quay lại các mã quan tâm. Dự báo có sai số và cần được đối chiếu với ngày dữ liệu.</p>{activeMembers[0]&&<p className="mt-2 leading-relaxed">Danh mục {basket==='VN30'?'VN30':'VN100'} được đối chiếu ngày {shortDate(activeMembers[0].as_of)} theo <a className="text-accent-emerald underline" href={activeMembers[0].source_url} target="_blank" rel="noreferrer">nguồn dữ liệu</a>; chưa xác nhận trực tiếp toàn bộ thông báo HOSE. Đây là danh mục hiện tại, không phải thành phần lịch sử.</p>}</details></>}
   </section>
  </div>
 </div>;
}

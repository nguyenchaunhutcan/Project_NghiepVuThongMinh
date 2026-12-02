import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowRight, Check, ChevronDown, Search, X } from 'lucide-react';
import type { PortfolioValuation, RebalancePlan, UserProfile } from '../../types';
import { getAuthHeaders } from '../../services/api';
import { formatVND } from '../../utils/formatters';
import { readEquityRanking, readHistoricalAllocation, type EquityRanking, type HistoricalAllocation } from '../../utils/equityAllocation';

type Props = {
  valuation: PortfolioValuation | null;
  plan: RebalancePlan | null;
  profile: UserProfile | null;
  authenticated: boolean;
  onNavigate: (tab: 'taa' | 'survey') => void;
  onLogin: () => void;
};
const dateLabel = (date: string) => date.split('-').reverse().join('/');
const percent = (value: number) => `${(value * 100).toFixed(1)}%`;
const primaryButton = 'inline-flex items-center justify-center gap-2 rounded-lg bg-accent-emerald px-5 py-3 text-sm font-semibold text-white disabled:opacity-40 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2';

export function EquityAllocationTab({ valuation, plan, profile, authenticated, onNavigate, onLogin }: Props) {
  const [ranking, setRanking] = useState<EquityRanking | null>(null);
  const [rankingError, setRankingError] = useState('');
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<string[]>([]);
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState<'ALL' | 'STOCK' | 'ETF'>('ALL');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<HistoricalAllocation | null>(null);
  const [advanced, setAdvanced] = useState(false);
  const initialized = useRef(false);
  const request = useRef<AbortController | null>(null);
  const requestId = useRef(0);
  useEffect(() => {
    const controller = new AbortController();
    fetch('/data/equity-ranking.json', { cache: 'no-store', signal: controller.signal })
      .then(async response => {
        if (!response.ok || !response.headers.get('content-type')?.includes('application/json')) throw new Error('Chưa tải được bản điểm. Hãy tải lại trang để thử lại.');
        return readEquityRanking(await response.json());
      }).then(setRanking).catch(reason => { if (!controller.signal.aborted) setRankingError(reason.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => { controller.abort(); request.current?.abort(); };
  }, []);
  const owned = useMemo(() => {
    const amounts: Record<string, number> = {};
    if (authenticated) for (const holding of valuation?.holdings ?? []) {
      if (holding.marketValue > 0 && ['STOCK', 'ETF'].includes(holding.assetClass)) {
        amounts[holding.ticker] = (amounts[holding.ticker] ?? 0) + holding.marketValue;
      }
    }
    return amounts;
  }, [valuation, authenticated]);
  const predictions = useMemo(() => [...(ranking?.predictions ?? [])].sort((a, b) => b.ordinal_score - a.ordinal_score || a.ticker.localeCompare(b.ticker)), [ranking]);
  useEffect(() => {
    if (initialized.current || !ranking || !valuation) return;
    initialized.current = true;
    setSelected(Object.keys(owned).filter(t => predictions.some(p => p.ticker === t)).slice(0, 8));
  }, [ranking, valuation, owned, predictions]);
  const target = plan?.targetAllocations?.STOCK;
  const budget = authenticated && valuation && target !== undefined && Number.isFinite(target) && target >= 0 && target <= 1
    ? valuation.totalNetWorth * target : null;
  const risk = profile?.riskAversionLambda;
  const canCalculate = authenticated && selected.length >= 2 && selected.length <= 8
    && budget !== null && budget > 0 && risk !== undefined && Number.isFinite(risk) && risk >= 1 && risk <= 10;
  // Changing inputs or portfolio data invalidates a request/result immediately, including in-flight responses.
  useEffect(() => {
    requestId.current++;
    request.current?.abort();
    setResult(null); setError(''); setBusy(false);
  }, [selected, budget, risk, valuation]);
  const toggle = (ticker: string) => {
    if (!selected.includes(ticker) && selected.length >= 8) { setError('Mỗi lần chọn tối đa 8 mã. Bỏ bớt một mã để chọn mã khác.'); return; }
    setSelected(current => current.includes(ticker) ? current.filter(t => t !== ticker) : [...current, ticker]);
  };
  const calculate = async () => {
    if (!canCalculate || risk === undefined) return;
    request.current?.abort();
    const controller = new AbortController(); request.current = controller;
    const id = ++requestId.current;
    setBusy(true); setError(''); setResult(null);
    try {
      const params = new URLSearchParams({ tickers: selected.join(','), lambda: String(risk) });
      const response = await fetch(`/api/v1/research/optimize?${params}`, { credentials: 'include', headers: getAuthHeaders(), signal: controller.signal });
      const payload = await response.json().catch(() => null);
      if (!response.ok || !payload?.data) throw new Error(response.status === 401 ? 'Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.' : payload?.message || 'Chưa tính được phương án. Kiểm tra dữ liệu giá rồi thử lại.');
      const next = readHistoricalAllocation(payload.data, selected);
      if (id === requestId.current && !controller.signal.aborted) setResult(next);
    } catch (reason) {
      if (id === requestId.current && !controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Chưa tính được phương án.');
    } finally { if (id === requestId.current && !controller.signal.aborted) setBusy(false); }
  };
  const rows = predictions.filter(p => (filter === 'ALL' || p.asset_type === filter) && p.ticker.includes(query.trim().toUpperCase()));
  const unselectedHoldings = Object.keys(owned).filter(t => !selected.includes(t));
  const missingHoldings = Object.keys(owned).filter(t => !predictions.some(p => p.ticker === t));
  const maxWeight = result ? Math.max(...Object.values(result.optimal.weights)) : 0;
  const stale = ranking ? Date.now() - Date.parse(`${ranking.feature_date}T00:00:00+07:00`) > 7 * 86400000 : false;
  return <div className="space-y-7">
    <section className="flex flex-col gap-5 border-b border-border-subtle pb-6 lg:flex-row lg:items-center lg:justify-between">
      <div className="max-w-2xl">
        <p className="text-lg font-semibold text-text-primary">Chia phần vốn cổ phiếu của bạn</p>
      </div>
      <div className="shrink-0 lg:text-right">
        <p className="text-xs text-text-secondary">Phần vốn cổ phiếu theo phân bổ hiện tại</p>
        <p className="mt-1 text-2xl font-semibold tabular-nums text-text-primary">{budget === null ? 'Chưa có dữ liệu' : formatVND(budget)}</p>
        <button type="button" onClick={() => onNavigate('taa')} className="mt-2 inline-flex items-center gap-1 text-sm text-accent-blue">Xem phân bổ tài sản <ArrowRight size={14}/></button>
      </div>
    </section>
    {!authenticated && <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-container-low p-4 text-sm"><p>Đăng nhập để lấy các mã đang giữ và phần vốn của bạn.</p><button type="button" className={primaryButton} onClick={onLogin}>Đăng nhập</button></div>}
    <div className="grid gap-8 xl:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
      <section className="min-w-0">
        <div className="flex items-center justify-between gap-3"><h2 className="font-semibold">1. Chọn mã để so sánh</h2><span className="text-xs text-text-secondary">{selected.length}/8 mã</span></div>
        <p className="mt-2 text-sm text-text-secondary">Chọn từ 2 đến 8 mã. ETF được chọn như một mã riêng.</p>
        <div className="my-4 flex flex-wrap gap-2" aria-label="Các mã đã chọn">
          {selected.map(t => <button type="button" key={t} onClick={() => toggle(t)} aria-label={`Bỏ ${t}`} className="inline-flex items-center gap-2 rounded-full border border-accent-emerald/30 bg-accent-emerald/10 px-3 py-1.5 text-sm font-medium text-accent-emerald">{t}<X size={13}/></button>)}
          {!selected.length && <p className="py-1.5 text-sm text-text-secondary">Chưa chọn mã nào.</p>}
        </div>
        {missingHoldings.length > 0 && <p className="mb-3 text-xs text-text-secondary">Chưa có điểm cho mã đang giữ: {missingHoldings.join(', ')}. Các mã này chưa được đưa vào phương án.</p>}
        <div className="flex flex-wrap items-center gap-3 border-b border-border-subtle pb-3">
          <label className="flex min-w-0 flex-1 items-center gap-2 rounded-lg border border-border-subtle px-3 py-2"><Search size={16} className="shrink-0 text-text-secondary"/><input aria-label="Tìm mã cổ phiếu hoặc ETF" value={query} onChange={e => setQuery(e.target.value)} placeholder="Tìm mã..." className="w-full min-w-0 bg-transparent text-sm outline-none"/></label>
          <select aria-label="Loại tài sản" value={filter} onChange={e => setFilter(e.target.value as typeof filter)} className="rounded-lg border border-border-subtle bg-surface py-2 px-2 text-sm"><option value="ALL">Tất cả</option><option value="STOCK">Cổ phiếu</option><option value="ETF">ETF</option></select>
        </div>
        {loading && <p role="status" className="py-8 text-sm text-text-secondary">Đang tải điểm từng mã...</p>}
        {rankingError && <p role="alert" className="py-5 text-sm text-accent-rose">{rankingError}</p>}
        {ranking && <>
          <div className="my-3 flex flex-wrap justify-between gap-1 text-xs text-text-secondary"><span>Điểm model · {ranking.horizon} phiên</span><span>Dữ liệu {dateLabel(ranking.feature_date)}</span></div>
          <div className="max-h-96 overflow-y-auto overscroll-contain" tabIndex={0} aria-label="Danh sách mã và điểm model">
            {rows.map(p => <label key={p.ticker} className="flex cursor-pointer items-center gap-3 border-b border-border-subtle py-3 pr-2 hover:bg-surface-container-low">
              <input type="checkbox" aria-label={`Chọn ${p.ticker}`} checked={selected.includes(p.ticker)} disabled={!selected.includes(p.ticker) && selected.length >= 8} onChange={() => toggle(p.ticker)} className="h-4 w-4 shrink-0 accent-emerald-600"/>
              <div className="min-w-0 flex-1"><span className="text-sm font-semibold">{p.ticker}</span><span className="ml-2 text-xs text-text-secondary">{p.asset_type === 'ETF' ? 'ETF' : 'Cổ phiếu'}</span>{owned[p.ticker] > 0 && <span className="ml-2 text-xs text-accent-emerald">Đang giữ</span>}</div>
              <span className="text-sm font-mono tabular-nums" aria-label={`Điểm ${p.ticker}`}>{p.ordinal_score.toFixed(4)}</span>
            </label>)}
            {!rows.length && <p className="py-6 text-sm text-text-secondary">Không có mã phù hợp trong bản điểm hiện tại.</p>}
          </div>
          <p className="mt-3 text-xs leading-relaxed text-text-secondary">Điểm cao hơn thể hiện thứ hạng dự báo cao hơn trong rổ. Điểm âm không đồng nghĩa giá sẽ giảm. Đây chưa phải xác suất tăng giá hoặc mức lãi kỳ vọng.</p>
        </>}
      </section>
      <section className="min-w-0 border-t border-border-subtle pt-6 xl:border-t-0 xl:border-l xl:pl-8 xl:pt-0">
        <h2 className="font-semibold">2. Xem phương án chia vốn</h2>
        <p className="mt-2 text-sm leading-relaxed text-text-secondary">Phương án hiện tại cân nhắc lợi suất, biến động và mức độ các mã cùng tăng giảm trong lịch sử, theo khẩu vị đầu tư của bạn.</p>
        {stale && <p className="mt-5 text-sm text-amber-600">Bản điểm đã quá 7 ngày. Chưa có dự báo mới hơn.</p>}
        <dl className="my-5 space-y-3 text-sm">
          <div className="flex justify-between gap-4"><dt className="text-text-secondary">Số mã đã chọn</dt><dd>{selected.length}</dd></div>
          <div className="flex justify-between gap-4"><dt className="text-text-secondary">Khẩu vị đầu tư</dt><dd>{authenticated && profile ? `${profile.riskScore}/100 điểm` : 'Chưa có dữ liệu'}</dd></div>
          <div className="flex justify-between gap-4"><dt className="text-text-secondary">Tỷ trọng cổ phiếu trên tổng tài sản</dt><dd>{authenticated && target !== undefined ? percent(target) : '—'}</dd></div>
        </dl>
        <button type="button" onClick={calculate} disabled={!canCalculate || busy} className={`${primaryButton} w-full`}>{busy ? 'Đang tính phương án...' : 'Xem cách chia vốn'}<ArrowRight size={16}/></button>
        {authenticated && !canCalculate && <p className="mt-3 text-xs leading-relaxed text-text-secondary">{selected.length < 2 ? 'Chọn thêm mã để có ít nhất 2 mã so sánh.' : budget === null || budget <= 0 ? 'Cần có tài sản và phần vốn cổ phiếu lớn hơn 0 tại Phân bổ danh mục.' : 'Cần hoàn tất khảo sát khẩu vị đầu tư.'}</p>}
        <p className="mt-3 text-xs leading-relaxed text-text-secondary">Vốn trên gồm cả cổ phiếu đang giữ, không phải số tiền mặt có thể mua ngay. Xem phương án chưa tạo giao dịch.</p>
        {error && <p role="alert" className="mt-3 text-sm text-accent-rose">{error}</p>}
      </section>
    </div>
    {result && budget !== null && <section className="border-t border-border-subtle pt-6" aria-label="Phương án phân bổ">
      <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="font-semibold">Phương án theo dữ liệu lịch sử</h2><p className="mt-1 text-xs text-text-secondary">{result.observations} khoảng giá chung · {dateLabel(result.from)} – {dateLabel(result.to)}</p></div><span className="inline-flex items-center gap-1 text-xs text-text-secondary"><Check size={14}/> Tổng tỷ trọng 100%</span></div>
      {maxWeight > 0.4 && <p className="mt-4 text-sm text-amber-600">Phương án tập trung trên 40% phần vốn cổ phiếu vào một mã. Bộ tính hiện chưa giới hạn tỷ trọng từng mã.</p>}
      {unselectedHoldings.length > 0 && <p className="mt-3 text-sm text-text-secondary">Mã đang giữ ngoài tập đã chọn: {unselectedHoldings.join(', ')}. Các mã này không được đưa vào kết quả; bảng dưới chỉ là kịch bản chia lại toàn bộ phần vốn cổ phiếu cho các mã đã chọn.</p>}
      <div className="mt-4 overflow-x-auto"><table className="w-full min-w-[580px] text-sm"><thead><tr className="border-b border-border-subtle text-left text-xs text-text-secondary"><th className="py-3 font-medium">Mã</th><th className="p-3 text-right font-medium">Đang giữ</th><th className="p-3 text-right font-medium">Tỷ trọng trong phần cổ phiếu</th><th className="py-3 pl-3 text-right font-medium">Vốn theo phương án</th></tr></thead><tbody>{Object.entries(result.optimal.weights).sort((a, b) => b[1] - a[1]).map(([ticker, weight]) => <tr key={ticker} className="border-b border-border-subtle"><td className="py-4 font-semibold">{ticker}</td><td className="p-3 text-right tabular-nums">{formatVND(owned[ticker] ?? 0)}</td><td className="p-3 text-right tabular-nums">{percent(weight)}</td><td className="py-4 pl-3 text-right tabular-nums font-medium">{formatVND(weight * budget)}</td></tr>)}</tbody></table></div>
      <p className="mt-3 text-xs leading-relaxed text-text-secondary">Số tiền chưa quy đổi thành lô cổ phiếu và chưa trừ phí, thuế. Kết quả lịch sử không bảo đảm lợi nhuận tương lai.</p>
    </section>}
    {ranking && <div className="border-t border-border-subtle pt-4 text-xs text-text-secondary"><button type="button" onClick={() => setAdvanced(!advanced)} aria-expanded={advanced} className="inline-flex items-center gap-1">Nguồn điểm và thời điểm cập nhật <ChevronDown size={14}/></button>{advanced && <div className="mt-3 space-y-2 break-words"><p>Bản điểm được xuất sẵn từ model ONNX riêng cho {ranking.predictions.length} mã, không chạy lại mỗi lần mở trang. Phát hành {new Date(ranking.issued_at).toLocaleString('vi-VN')}.</p><p>Ngày dữ liệu: {dateLabel(ranking.feature_date)}. Chưa có kết quả đánh giá cho giai đoạn dự báo này.</p><p className="break-all">Mã kiểm tra model: {ranking.model_sha256}</p></div>}</div>}
  </div>;
}

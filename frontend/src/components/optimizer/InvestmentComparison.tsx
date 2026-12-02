import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import { CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { NumberInput } from '../ui/NumberInput';
import { formatVND } from '../../utils/formatters';
import { useTheme } from '../../context/ThemeContext';
import { useAuth } from '../../context/AuthContext';
import { COMPARISON_LOOKBACK, historicalEpisodes, STRATEGY_NAMES, validateComparisonData, type ComparisonData, type ComparisonOptions, type ComparisonResult, type StrategyId, type Weights } from '../../utils/investmentComparison';

const field = 'mt-1 w-full rounded-lg border border-border-subtle bg-surface-container-lowest px-3 py-2 text-sm text-text-primary';
const button = 'rounded-lg bg-accent-emerald px-4 py-2 text-sm font-semibold text-white disabled:opacity-50';
const date = (day: string) => day.split('-').reverse().join('/');
const pct = (value: number) => (value * 100).toLocaleString('vi-VN', { maximumFractionDigits: 2 }) + '%';
const color: Record<StrategyId, string> = { bank: '#64748b', market: '#3b82f6', allocation: '#d97706', equal: '#8b5cf6', markowitz: '#059669' };
function loadData() {
  return fetch('/data/investment-comparison-v1.json', { cache: 'no-store' }).then(async response => {
    if (!response.ok) throw new Error('Chưa tải được dữ liệu so sánh.');
    return validateComparisonData(await response.json());
  });
}
const defaults: ComparisonOptions = { principal: 100000000, monthly: 0, annualRate: .06, earlyRate: .002, termMonths: 12, riskScore: 50, start: '', end: '', weights: [.35, .35, .2, .1], fee: .0015, sellTax: .001, slippage: .0005, rebalanceMonths: 3 };
type Props = { currentWeights?: Weights; riskScore?: number };
export function InvestmentComparison({ currentWeights, riskScore }: Props) {
  const { isDark } = useTheme();
  const { user } = useAuth();
  const [data, setData] = useState<ComparisonData | null>(null), [draft, setDraft] = useState<ComparisonOptions>(() => ({ ...defaults, weights: user ? currentWeights ?? defaults.weights : defaults.weights, riskScore: user ? Math.max(0, Math.min(100, riskScore ?? 50)) : 50 }));
  const [result, setResult] = useState<ComparisonResult | null>(null), [busy, setBusy] = useState(true), [error, setError] = useState(''), [attempt, setAttempt] = useState(0);
  const [advanced, setAdvanced] = useState(false), [growth, setGrowth] = useState(false), [period, setPeriod] = useState('ALL');
  const worker = useRef<Worker | null>(null);
  const latestInput = useRef({ draft, period, result });
  latestInput.current = { draft, period, result };
  const compute = (dataset: ComparisonData, options: ComparisonOptions) => {
    worker.current?.terminate(); setBusy(true); setError(''); setResult(null);
    try {
      const task = new Worker(new URL('../../workers/investmentComparison.worker.ts', import.meta.url), { type: 'module' }); worker.current = task;
      task.onmessage = event => { if (worker.current !== task) return; if (event.data.error) setError(event.data.error); else setResult(event.data.result as ComparisonResult); setBusy(false); task.terminate(); worker.current = null; };
      task.onerror = () => { if (worker.current !== task) return; setError('Chưa tính được mô phỏng. Bạn có thể thử lại.'); setBusy(false); task.terminate(); worker.current = null; };
      task.postMessage({ data: dataset, options });
    } catch { setBusy(false); setError('Trình duyệt chưa mở được phần tính mô phỏng. Hãy thử tải lại trang.'); }
  };
  useEffect(() => {
    let active = true, refreshing = false;
    let loaded: ComparisonData | null = null;
    setBusy(true); setError('');
    const refresh = async () => {
      if (!active || refreshing || document.visibilityState === 'hidden') return;
      refreshing = true;
      try {
        const dataset = await loadData();
        if (!active) return;
        if (loaded && (dataset.rows[dataset.rows.length - 1].date < loaded.rows[loaded.rows.length - 1].date
          || JSON.stringify(dataset.rows) === JSON.stringify(loaded.rows))) return;
        const { draft: current, period: selectedPeriod, result: displayed } = latestInput.current;
        const followLatest = !current.end || (selectedPeriod !== 'CUSTOM' && current.end === loaded?.rows[loaded.rows.length - 1].date);
        const options = { ...current, start: current.start || dataset.rows[COMPARISON_LOOKBACK].date, end: followLatest ? dataset.rows[dataset.rows.length - 1].date : current.end };
        if (loaded && displayed && JSON.stringify(current) !== JSON.stringify(displayed.assumptions)) {
          loaded = dataset; setData(dataset); setDraft(options); return;
        }
        loaded = dataset; setData(dataset); setDraft(options); compute(dataset, options);
      } catch (reason) {
        if (active && !loaded) { setError(reason instanceof Error ? reason.message : 'Chưa tải được dữ liệu.'); setBusy(false); }
      } finally { refreshing = false; }
    };
    void refresh();
    const timer = window.setInterval(() => { void refresh(); }, 60_000);
    const resume = () => { void refresh(); };
    window.addEventListener('focus', resume);
    document.addEventListener('visibilitychange', resume);
    return () => { active = false; window.clearInterval(timer); window.removeEventListener('focus', resume); document.removeEventListener('visibilitychange', resume); worker.current?.terminate(); worker.current = null; };
    // Form changes only compute on submit; a new dataset preserves the current form.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attempt]);
  const episodes = useMemo(() => data ? historicalEpisodes(data) : [], [data]);
  const ids: StrategyId[] = advanced ? ['bank', 'market', 'markowitz', 'allocation', 'equal'] : ['bank', 'market', 'markowitz'];
  const dirty = result && JSON.stringify(draft) !== JSON.stringify(result.assumptions);
  const submit = (event: FormEvent) => { event.preventDefault(); if (data) compute(data, draft); };
  const selectPeriod = (id: string) => {
    setPeriod(id); if (!data || id === 'CUSTOM') return;
    const episode = episodes.find(e => e.id === id);
    setDraft(current => ({ ...current, start: episode?.start ?? data.rows[COMPARISON_LOOKBACK].date, end: episode?.end ?? data.rows[data.rows.length - 1].date }));
  };
  const months = result ? Math.max(0, (Number(result.end.slice(0, 4)) - Number(result.start.slice(0, 4))) * 12 + Number(result.end.slice(5, 7)) - Number(result.start.slice(5, 7)) - (Number(result.end.slice(8, 10)) < Number(result.start.slice(8, 10)) ? 1 : 0)) : 0;
  const duration = months >= 12 ? `${Math.floor(months / 12)} năm${months % 12 ? ` ${months % 12} tháng` : ''}` : months ? `${months} tháng` : result ? `${Math.max(1, Math.round((Date.parse(result.end) - Date.parse(result.start)) / 86400000))} ngày` : '';
  const signedMoney = (value: number) => `${value > 0 ? '+' : ''}${formatVND(value)}`;
  return <section aria-label="So sánh các cách đầu tư" className="min-w-0 space-y-6">
    <header className="flex flex-wrap items-start justify-between gap-3">
      <div><h2 className="text-lg font-semibold">So sánh các cách đầu tư</h2><p className="mt-1 text-sm text-text-secondary">Cùng vốn, cùng thời gian. Kết quả từ dữ liệu lịch sử.</p></div>
      {data && <p className="text-xs text-text-secondary">Dữ liệu đến {date(data.asOf)}</p>}
    </header>
    {result && <>
      <div className="flex flex-wrap items-end gap-x-10 gap-y-3 border-b border-border-subtle pb-4" aria-label="Vốn và thời gian so sánh">
        <div><p className="text-xs text-text-secondary">Tổng vốn bỏ vào</p><p className="mt-1 text-xl font-semibold tabular-nums">{formatVND(result.summaries[0].totalContributed)}</p></div>
        <div><p className="text-xs text-text-secondary">Thời gian đầu tư</p><p className="mt-1 text-xl font-semibold">{duration}</p></div>
        <p className="text-xs text-text-secondary">{date(result.start)} – {date(result.end)}{result.assumptions.monthly > 0 && ` · Vốn đầu ${formatVND(result.assumptions.principal)} + ${formatVND(result.assumptions.monthly)}/tháng`}</p>
      </div>
      <div className="vnx-stat-strip grid gap-5 md:grid-cols-3 md:gap-0">{(['bank', 'market', 'markowitz'] as StrategyId[]).map(id => {
        const summary = result.summaries.find(value => value.id === id)!;
        return <article key={id} aria-label={`Kết quả ${summary.name}`} className="vnx-stat px-0 md:px-6 md:first:pl-0">
          <h3 className="flex items-center gap-2 text-sm text-text-secondary"><span aria-hidden="true" className="h-2 w-2 rounded-full" style={{ backgroundColor: color[id] }}/>{summary.name}</h3>
          <p className="mt-3 text-xs text-text-secondary">Nhận về cuối kỳ</p>
          <p className="mt-1 text-xl font-semibold tabular-nums sm:text-2xl">{formatVND(summary.finalValue)}</p>
          <p className={`mt-2 text-sm font-medium ${summary.profit >= 0 ? 'text-accent-emerald' : 'text-accent-rose'}`}>{summary.profit >= 0 ? 'Lãi' : 'Lỗ'} {signedMoney(summary.profit)}</p>
          <div className="mt-3 flex flex-wrap items-baseline justify-between gap-2 border-t border-border-subtle pt-3"><span className="text-xs text-text-secondary">Lợi suất năm hóa</span><strong className={`text-base tabular-nums ${summary.annualGrowth >= 0 ? 'text-accent-emerald' : 'text-accent-rose'}`}>{summary.annualGrowth > 0 ? '+' : ''}{pct(summary.annualGrowth)}<span className="text-xs font-normal">/năm</span></strong></div>
          <p className="mt-2 flex justify-between gap-2 text-xs"><span className="text-text-secondary">Giảm sâu nhất</span><span>{pct(summary.maxDrawdown)}</span></p>
        </article>;
      })}</div>
      <details className="border-t border-border-subtle pt-3 text-xs text-text-secondary"><summary className="cursor-pointer font-medium">Chi tiết lợi suất & rủi ro</summary><div className="mt-3 space-y-2 leading-relaxed">
        <p>Lợi suất năm hóa dùng tăng trưởng TWR, loại ảnh hưởng tiền góp thêm; không phải lãi suất cam kết. Số tiền nhận về đã tính chi phí và giả định bán/rút cuối kỳ.</p>
        <p>Ngân hàng giả định {pct(result.assumptions.annualRate)}/năm, kỳ hạn {result.assumptions.termMonths} tháng; khoản chưa đáo hạn nhận lãi rút sớm {pct(result.assumptions.earlyRate)}/năm. Vì vậy lợi suất thực nhận có thể thấp hơn lãi niêm yết.</p>
        {(['bank', 'market', 'markowitz'] as StrategyId[]).map(id => { const summary = result.summaries.find(value => value.id === id)!; return <p key={id}><strong>{summary.name}:</strong> hồi về đỉnh sau đáy {summary.recoveryDays === 0 ? '— không có đợt giảm' : summary.recoveryDays === null ? '— chưa hồi phục trong kỳ' : `${summary.recoveryDays} ngày`}{id !== 'bank' && ` · ${summary.excessVsBank >= 0 ? 'Hơn' : 'Kém'} ngân hàng ${formatVND(Math.abs(summary.excessVsBank))}`}.</p>; })}
      </div></details>
    </>}
    <div className="grid min-w-0 items-start gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
      <div className="min-w-0 space-y-6 xl:col-start-1 xl:row-start-1">
        <div className="min-w-0 space-y-5 bg-surface-container-lowest p-4 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="text-base font-semibold">Diễn biến đầu tư</h3>{result && <p className="mt-1 text-xs text-text-secondary">{date(result.start)} – {date(result.end)}</p>}</div></div>
          {error && <div role="alert" className="space-y-2 py-8 text-sm text-accent-rose"><p>{error}</p><button type="button" className="font-semibold" onClick={() => { if (data) compute(data, draft); else setAttempt(v => v + 1); }}>Thử lại</button></div>}
          {busy && <p role="status" className="py-20 text-center text-sm text-text-secondary">Đang tính các phương án từ dữ liệu lịch sử…</p>}
          {dirty && <p role="status" className="text-xs text-amber-600 dark:text-amber-300">Thông số đã thay đổi. Bấm So sánh để cập nhật kết quả.</p>}
          {result && <>
      <div className="flex flex-wrap gap-3 text-xs"><label className="flex items-center gap-2 text-text-secondary"><input className="accent-emerald-600" type="checkbox" checked={advanced} onChange={e => setAdvanced(e.target.checked)}/>So thêm phân bổ cố định và chia đều</label><label className="flex items-center gap-2 text-text-secondary"><input className="accent-emerald-600" type="checkbox" checked={growth} onChange={e => setGrowth(e.target.checked)}/>Xem tăng trưởng %</label></div>
      <div aria-label="Biểu đồ so sánh đầu tư" className="h-64 min-w-0 sm:h-[360px]"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={result.points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} accessibilityLayer><CartesianGrid stroke={isDark ? '#334155' : '#e2e8f0'} strokeDasharray="3 3"/><XAxis dataKey="date" minTickGap={55} tickFormatter={value => String(value).slice(0, 7)} tick={{ fontSize: 10, fill: isDark ? '#94a3b8' : '#64748b' }}/><YAxis width={64} tickFormatter={value => growth ? `${Number(value).toFixed(0)}%` : `${(Number(value) / 1e6).toLocaleString('vi-VN', { maximumFractionDigits: 0 })} tr`} tick={{ fontSize: 10, fill: isDark ? '#94a3b8' : '#64748b' }}/><Tooltip labelFormatter={label => date(String(label))} formatter={(value: number, name: string) => [growth ? `${value.toLocaleString('vi-VN', { maximumFractionDigits: 2 })}%` : formatVND(value), name]} contentStyle={{ background: isDark ? '#17212f' : '#fff', borderColor: isDark ? '#334155' : '#e2e8f0', borderRadius: 8, fontSize: 12 }}/>{ids.map(id => <Line key={id} dataKey={growth ? `${id}Growth` : id} name={STRATEGY_NAMES[id]} stroke={color[id]} strokeWidth={id === 'markowitz' ? 2.5 : 1.6} strokeDasharray={id === 'bank' ? '5 4' : undefined} dot={false} isAnimationActive={false} type="linear"/>)}</ComposedChart></ResponsiveContainer></div>
      <div className="flex flex-wrap gap-x-4 gap-y-2 text-xs">{ids.map(id => <span key={id} className="flex items-center gap-1.5"><span className="h-0.5 w-5" style={{ backgroundColor: color[id] }}/>{STRATEGY_NAMES[id]}</span>)}</div>

          </>}
        </div>
        {result && <>
      {advanced && <div className="overflow-x-auto bg-surface-container-lowest p-4 sm:p-6"><table className="w-full min-w-[650px] text-left text-xs"><caption className="mb-2 text-left text-text-secondary">Cùng tài sản và giả định chi phí; kết quả sau phí, thuế giả định, spread vàng và xử lý kỳ hạn.</caption><thead><tr className="border-b border-border-subtle">{['Phương án', 'Cuối kỳ', 'Lãi/lỗ bằng tiền', 'Tăng trưởng năm hoá', 'Giảm sâu nhất', 'Phí & chênh lệch'].map(label => <th key={label} className="px-2 py-3 font-medium">{label}</th>)}</tr></thead><tbody>{result.summaries.map(s => <tr key={s.id} className="border-b border-border-subtle"><td className="px-2 py-3">{s.name}</td><td className="px-2 py-3">{formatVND(s.finalValue)}</td><td className="px-2 py-3">{formatVND(s.profit)}</td><td className="px-2 py-3">{pct(s.annualGrowth)}</td><td className="px-2 py-3">{pct(s.maxDrawdown)}</td><td className="px-2 py-3">{formatVND(s.costs)}</td></tr>)}</tbody></table></div>}
      <p className="text-[11px] leading-relaxed text-text-secondary">Mô phỏng lịch sử · Không đảm bảo lợi nhuận tương lai.</p>
        </>}
      </div>
      <div className="order-first min-w-0 xl:order-none xl:col-start-2 xl:row-start-1">
    <form onSubmit={submit} className="min-w-0 space-y-5 bg-surface-container-lowest p-4 sm:p-6">
      <div className="border-b border-border-subtle pb-4"><h3 className="text-sm font-semibold">Vốn & thời gian</h3></div>
      <div className="grid gap-x-3 gap-y-4 sm:grid-cols-2">
        <label className="text-xs text-text-secondary">Vốn ban đầu (đ)<NumberInput aria-label="Vốn mô phỏng" className={field} value={draft.principal} min={1000000} max={10000000000} required onValueChange={value => setDraft(s => ({ ...s, principal: Number(value) }))}/></label>
        <label className="text-xs text-text-secondary">Góp thêm mỗi tháng (đ)<NumberInput aria-label="Góp thêm mỗi tháng" className={field} value={draft.monthly} min={0} max={100000000} required onValueChange={value => setDraft(s => ({ ...s, monthly: Number(value) }))}/></label>
        <label className="text-xs text-text-secondary">Lãi ngân hàng giả định (%/năm)<input aria-label="Lãi ngân hàng giả định" className={field} type="number" min="0" max="20" step="0.1" required value={Number((draft.annualRate * 100).toFixed(4))} onChange={e => setDraft(s => ({ ...s, annualRate: Number(e.target.value) / 100, earlyRate: Math.min(s.earlyRate, Number(e.target.value) / 100) }))}/></label>
        <label className="text-xs text-text-secondary">Kỳ hạn gửi<select aria-label="Kỳ hạn gửi mô phỏng" className={field} value={draft.termMonths} onChange={e => setDraft(s => ({ ...s, termMonths: Number(e.target.value) }))}>{[1, 3, 6, 12].map(m => <option key={m} value={m}>{m} tháng</option>)}</select></label>
        <label className="text-xs text-text-secondary sm:col-span-2">Chấp nhận biến động: {draft.riskScore}/100<input aria-label="Mức chấp nhận biến động" type="range" min="0" max="100" value={draft.riskScore} onChange={e => setDraft(s => ({ ...s, riskScore: Number(e.target.value) }))} className="mt-4 w-full accent-emerald-600"/></label>
      </div>
      <div className="grid items-end gap-3 sm:grid-cols-2">
        <label className="min-w-0 text-xs text-text-secondary sm:col-span-2">Giai đoạn lịch sử<select aria-label="Giai đoạn so sánh" className={field} disabled={!data} value={period} onChange={e => selectPeriod(e.target.value)}><option value="ALL">Toàn bộ dữ liệu</option>{(['up', 'down', 'sideways'] as const).map(kind => <optgroup key={kind} label={kind === 'up' ? 'Thị trường tăng' : kind === 'down' ? 'Thị trường giảm' : 'Thị trường đi ngang'}>{episodes.filter(e => e.kind === kind).map(e => <option key={e.id} value={e.id}>{date(e.start)}–{date(e.end)} · VNINDEX {pct(e.marketReturn)}</option>)}</optgroup>)}<option value="CUSTOM">Tự chọn ngày</option></select></label>
        <label className="text-xs text-text-secondary">Từ ngày<input aria-label="Ngày bắt đầu so sánh" className={field} type="date" required value={draft.start} min={data?.rows[COMPARISON_LOOKBACK].date} max={draft.end} disabled={!data} onChange={e => { setPeriod('CUSTOM'); setDraft(s => ({ ...s, start: e.target.value })); }}/></label>
        <label className="text-xs text-text-secondary">Đến ngày<input aria-label="Ngày kết thúc so sánh" className={field} type="date" required value={draft.end} min={draft.start} max={data?.rows[data.rows.length - 1].date} disabled={!data} onChange={e => { setPeriod('CUSTOM'); setDraft(s => ({ ...s, end: e.target.value })); }}/></label>
        <button className={`${button} sm:col-span-2`} disabled={!data || busy}>{busy ? 'Đang tính…' : 'So sánh'}</button>
      </div>
      <details className="border-t border-border-subtle pt-4 text-xs text-text-secondary"><summary className="cursor-pointer font-medium">Giả định lãi suất, phí và phân bổ cố định</summary><div className="mt-4 grid gap-3 sm:grid-cols-2">
        <label>Phân bổ lại sau<select aria-label="Chu kỳ phân bổ mô phỏng" className={field} value={draft.rebalanceMonths} onChange={e => setDraft(s => ({ ...s, rebalanceMonths: Number(e.target.value) }))}>{[1, 3, 6, 12].map(m => <option key={m} value={m}>{m} tháng</option>)}</select></label>
        {([['fee', 'Phí ETF mỗi chiều (%)'], ['sellTax', 'Thuế bán giả định (%)'], ['slippage', 'Trượt giá giả định (%)'], ['earlyRate', 'Lãi rút trước hạn (%/năm)']] as const).map(([key, title]) => <label key={key}>{title}<input aria-label={title} type="number" min="0" max={key === 'earlyRate' ? 20 : 3} step="0.01" required className={field} value={Number((draft[key] * 100).toFixed(4))} onChange={e => setDraft(s => ({ ...s, [key]: Number(e.target.value) / 100 }))}/></label>)}
        {['ETF', 'Vàng SJC', 'Tiết kiệm', 'Tiền mặt'].map((name, i) => <label key={name}>{name} trong phân bổ cố định (%)<input aria-label={`Tỷ trọng mô phỏng ${name}`} type="number" min="0" max="100" step="0.1" required className={field} value={Number((draft.weights[i] * 100).toFixed(4))} onChange={e => setDraft(s => { const weights = [...s.weights] as Weights; weights[i] = Number(e.target.value) / 100; return { ...s, weights }; })}/></label>)}
      </div><p className="mt-3">Tổng tỷ trọng cố định: {pct(draft.weights.reduce((a, b) => a + b, 0))}. Markowitz và chia đều được tính riêng để so sánh.</p>{currentWeights && user && <button type="button" className="mt-2 font-semibold text-accent-emerald" onClick={() => setDraft(s => ({ ...s, weights: currentWeights, riskScore: riskScore ?? s.riskScore }))}>Lấy tỷ trọng và mức rủi ro đang dùng</button>}</details>
    </form>
      </div>
    </div>
    <details className="border-t border-border-subtle pt-3 text-xs text-text-secondary"><summary className="cursor-pointer font-medium">Nguồn dữ liệu và cách tính</summary><div className="mt-3 space-y-2 leading-relaxed">
      <p>Dữ liệu đến {data ? date(data.asOf) : '…'}: ETF E1VFVN30 và VNINDEX từ DNSE; vàng SJC mua–bán tham chiếu từ <a href="https://giavanghn.com/lich-su-gia-vang" target="_blank" rel="noreferrer" className="text-accent-emerald underline">GiaVangHN</a>. Nguồn vàng tổng hợp có thể khác giờ niêm yết và giá trong danh mục thực tế. Chỉ dùng báo giá vàng đã có tại ngày đó, tối đa 7 ngày trước; không thay bằng vàng USD. Có {data?.metadata.excludedDates?.length ?? 0} phiên thiếu dữ liệu chung được loại; mức giảm được đo trên các phiên còn lại.</p>
      <p>ETF theo rổ VN30, khác VNINDEX. Các kỳ tăng/giảm/đi ngang là từng nửa năm cố định, phân loại theo biến động VNINDEX vượt +5%, dưới −5%, hoặc ở giữa; hiển thị đúng phần dữ liệu có sẵn. Đây là phân loại sau khi sự việc xảy ra, không dùng để ra quyết định Markowitz.</p>
      <p>Markowitz dùng 126 phiên giá trước ngày phân bổ, ước lượng lợi suất/hiệp phương sai từ ETF và vàng, cùng lãi gửi giả định và tiền mặt. Tỷ trọng ETF tối đa theo mức chấp nhận biến động, vàng tối đa 60%; không vay hoặc bán khống. Các mục tiêu phân bổ cố định và chia đều chỉ là phương án đối chiếu, không tái hiện dự báo TAA hoặc giao dịch trong tài khoản.</p>
      <p>Lãi ngân hàng là giả định cố định, tính actual/365, nhập lãi khi hết kỳ; rút cuối kỳ trước đáo hạn dùng lãi rút sớm. Danh mục giữ khoản gửi đến đáo hạn, vốn đáo hạn chờ lần chia vốn tiếp theo; riêng phương án toàn tiết kiệm tự tái tục. Góp thêm vào phiên đầu mỗi tháng từ tháng sau ngày bắt đầu, mua theo tỷ trọng gần nhất và không ép bán các khoản đang giữ ngoài kỳ phân bổ.</p>
      <p>Giao dịch theo giá đóng cửa, cho phép đơn vị lẻ; chưa tính lô tối thiểu, cổ tức trả riêng hoặc lạm phát. Phí/thuế/trượt giá là tham số mô phỏng, không phải biểu phí hay mức thuế được xác nhận hiện hành. Vàng dùng đúng giá bán của nguồn khi mua, giá mua của nguồn khi bán. Chỉ giao dịch phần chênh lệch tỷ trọng, không giả bán rồi mua lại toàn bộ ở mỗi lần chia vốn.</p>
      <p>Giảm sâu nhất tính trên tăng trưởng đã loại dòng tiền, kể cả chi phí khởi đầu. Thời gian hồi phục tính từ đáy của đợt giảm sâu nhất đến khi trở lại đỉnh trước đó; có thể chưa hồi phục trong phạm vi được chọn. Năm hoá dùng tăng trưởng TWR và số ngày thực tế, không phải lãi suất cam kết.</p>
      {result && <p>Phần lãi hợp đồng chưa được hưởng do giả định rút trước hạn ở ngày cuối: ngân hàng {formatVND(result.summaries[0].forgoneInterest)}; Markowitz {formatVND(result.summaries.find(s => s.id === 'markowitz')!.forgoneInterest)}.</p>}
    </div></details>
  </section>;
}

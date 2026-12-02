/** Historical, cash-flow-aware simulation. Inputs/outputs are independent of the account ledger. */
export const COMPARISON_LOOKBACK = 126;
export type ComparisonRow = { date: string; index: number; stock: number; goldBuy: number; goldSell: number; goldDate: string };
export type ComparisonData = { schema: number; asOf: string; metadata: { fromDate: string; toDate: string; carriedPastGoldQuotes: number; excludedDates: string[]; sources: Record<string, { url?: string; source?: string; sha256: string }>; limitations: string[] }; rows: ComparisonRow[] };
export type Weights = [number, number, number, number]; // ETF, domestic gold, term deposit, cash
export type ComparisonOptions = { principal: number; monthly: number; annualRate: number; earlyRate: number; termMonths: number; riskScore: number; start: string; end: string; weights: Weights; fee: number; sellTax: number; slippage: number; rebalanceMonths: number };
export type StrategyId = 'bank' | 'market' | 'allocation' | 'equal' | 'markowitz';
export const STRATEGY_NAMES: Record<StrategyId, string> = { bank: 'Gửi ngân hàng', market: 'ETF E1VFVN30', allocation: 'Phân bổ đã chọn', equal: 'Chia đều bốn phần', markowitz: 'Markowitz theo lịch sử' };
export type ComparisonPoint = { date: string; contributed: number } & Record<StrategyId, number> & Record<`${StrategyId}Growth`, number>;
export type ComparisonSummary = { id: StrategyId; name: string; finalValue: number; totalContributed: number; profit: number; excessVsBank: number; growth: number; annualGrowth: number; maxDrawdown: number; peakDate: string; troughDate: string; recoveryDate: string | null; recoveryDays: number | null; costs: number; forgoneInterest: number };
export type AllocationAudit = { date: string; learnedThrough: string | null; target: Weights; lockedSavings: number };
export type ComparisonResult = { start: string; end: string; points: ComparisonPoint[]; summaries: ComparisonSummary[]; markowitzAudit: AllocationAudit[]; assumptions: ComparisonOptions; goldCarryDays: number };
export type Episode = { id: string; start: string; end: string; kind: 'up' | 'down' | 'sideways'; marketReturn: number };
const DAY = 86400000;
const timestamp = (date: string) => Date.parse(date + 'T00:00:00Z');
const days = (a: string, b: string) => (timestamp(b) - timestamp(a)) / DAY;
export function addCalendarMonths(date: string, months: number): string {
  const [y, m, d] = date.split('-').map(Number);
  const last = new Date(Date.UTC(y, m - 1 + months + 1, 0)).getUTCDate();
  return new Date(Date.UTC(y, m - 1 + months, Math.min(d, last))).toISOString().slice(0, 10);
}
export function validateComparisonData(value: unknown): ComparisonData {
  const data = value as ComparisonData;
  if (!data || data.schema !== 1 || !Array.isArray(data.rows) || data.rows.length < COMPARISON_LOOKBACK + 2 || data.rows.length > 10000 || !data.metadata?.sources || !/^\d{4}-\d{2}-\d{2}$/.test(data.asOf)) throw new Error('Bộ dữ liệu mô phỏng chưa hợp lệ.');
  let last = '';
  for (const row of data.rows) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(row.date) || (!Number.isFinite(timestamp(row.date)) || new Date(timestamp(row.date)).toISOString().slice(0, 10) !== row.date) || row.date <= last || row.date > data.asOf || ![row.index, row.stock, row.goldBuy, row.goldSell].every(x => Number.isFinite(x) && x > 0) || row.goldBuy > row.goldSell || !Number.isFinite(timestamp(row.goldDate)) || row.goldDate > row.date || days(row.goldDate, row.date) > 7) throw new Error('Dữ liệu có phiên thiếu, sai giá hoặc dùng ngày tương lai.');
    last = row.date;
  }
  return data;
}
export function historicalEpisodes(data: ComparisonData): Episode[] {
  const groups = new Map<string, ComparisonRow[]>();
  for (const row of data.rows.slice(COMPARISON_LOOKBACK)) {
    const key = row.date.slice(0, 4) + (Number(row.date.slice(5, 7)) <= 6 ? '-H1' : '-H2');
    const group = groups.get(key) ?? []; group.push(row); groups.set(key, group);
  }
  return [...groups].map(([id, rows]) => {
    const first = data.rows.findIndex(row => row.date === rows[0].date);
    const marketReturn = rows[rows.length - 1].index / data.rows[first - 1].index - 1;
    return { id, start: rows[0].date, end: rows[rows.length - 1].date, kind: marketReturn > .05 ? 'up' : marketReturn < -.05 ? 'down' : 'sideways', marketReturn };
  });
}
function validateOptions(o: ComparisonOptions, data: ComparisonData): void {
  const bounded = (v: number, a: number, b: number) => Number.isFinite(v) && v >= a && v <= b;
  if (!bounded(o.principal, 1000000, 10000000000) || !bounded(o.monthly, 0, 100000000) || !bounded(o.annualRate, 0, .2) || !bounded(o.earlyRate, 0, o.annualRate) || ![1, 3, 6, 12].includes(o.termMonths) || ![1, 3, 6, 12].includes(o.rebalanceMonths) || !bounded(o.riskScore, 0, 100) || !bounded(o.fee, 0, .03) || !bounded(o.sellTax, 0, .03) || !bounded(o.slippage, 0, .03) || !Array.isArray(o.weights) || o.weights.length !== 4 || !o.weights.every(w => bounded(w, 0, 1)) || Math.abs(o.weights.reduce((a, b) => a + b, 0) - 1) > 1e-8) throw new Error('Kiểm tra vốn, lãi suất, chi phí và tổng tỷ trọng phải bằng 100%.');
  if (!/^\d{4}-\d{2}-\d{2}$/.test(o.start) || !/^\d{4}-\d{2}-\d{2}$/.test(o.end) || o.start >= o.end || o.start < data.rows[COMPARISON_LOOKBACK].date || o.end > data.rows[data.rows.length - 1].date) throw new Error('Chọn kỳ hợp lệ trong phạm vi có dữ liệu và đủ 126 phiên quá khứ.');
}
function projectCapped(z: number[], caps: number[]): Weights {
  let low = Math.min(...z) - 2, high = Math.max(...z) + 2;
  for (let i = 0; i < 70; i++) { const mid = (low + high) / 2; const sum = z.reduce((s, v, k) => s + Math.min(caps[k], Math.max(0, v - mid)), 0); if (sum > 1) low = mid; else high = mid; }
  return z.map((v, k) => Math.min(caps[k], Math.max(0, v - (low + high) / 2))) as Weights;
}
export function historicalMarkowitz(rows: ComparisonRow[], executionIndex: number, annualRate: number, riskScore: number): Weights {
  // The execution close and every subsequent observation are excluded from estimation.
  if (executionIndex < COMPARISON_LOOKBACK) throw new Error('Chưa đủ lịch sử cho Markowitz.');
  const sample = rows.slice(executionIndex - COMPARISON_LOOKBACK, executionIndex);
  const returns = sample.slice(1).map((r, i) => [r.stock / sample[i].stock - 1, (r.goldBuy + r.goldSell) / (sample[i].goldBuy + sample[i].goldSell) - 1]);
  const mu: number[] = [0, 0, annualRate, 0], cov = Array.from({ length: 4 }, () => [0, 0, 0, 0]);
  for (let j = 0; j < 2; j++) mu[j] = returns.reduce((s, r) => s + r[j], 0) / returns.length * 252;
  for (let j = 0; j < 2; j++) for (let k = 0; k < 2; k++) { cov[j][k] = returns.reduce((s, r) => s + (r[j] - mu[j] / 252) * (r[k] - mu[k] / 252), 0) / (returns.length - 1) * 252; if (j !== k) cov[j][k] *= .9; else cov[j][k] += 1e-6; }
  const lambda = 1 + 9 * (1 - riskScore / 100), caps = [.15 + .75 * riskScore / 100, .6, 1, 1];
  const bound = Math.max(...cov.map(row => row.reduce((s, x) => s + Math.abs(x), 0)));
  const step = 1 / Math.max(1, lambda * bound); let w = projectCapped([.25, .25, .25, .25], caps);
  for (let iteration = 0; iteration < 1500; iteration++) {
    const next = projectCapped(w.map((v, j) => v + step * (mu[j] - lambda * cov[j].reduce((s, c, k) => s + c * w[k], 0))), caps);
    const difference = next.reduce((s, v, j) => s + Math.abs(v - w[j]), 0); w = next; if (difference < 1e-8) break;
  }
  return w;
}
type Deposit = { principal: number; opened: string; maturity: string };
type Position = { cash: number; stock: number; gold: number; deposits: Deposit[]; target: Weights; costs: number };
function depositValue(lot: Deposit, date: string, options: ComparisonOptions, full = false): number {
  const duration = Math.max(0, days(lot.opened, date));
  const rate = full || date >= lot.maturity ? options.annualRate : options.earlyRate;
  return lot.principal * (1 + rate * duration / 365);
}
function mature(position: Position, date: string, options: ComparisonOptions): void {
  const keep: Deposit[] = [];
  for (let lot of position.deposits) {
    while (lot.maturity <= date) {
      const principal = depositValue(lot, lot.maturity, options);
      if (position.target[2] >= 1 - 1e-9) lot = { principal, opened: lot.maturity, maturity: addCalendarMonths(lot.maturity, options.termMonths) };
      else { position.cash += principal; break; }
    }
    if (lot.maturity > date) keep.push(lot);
  }
  position.deposits = keep;
}
function netValue(position: Position, row: ComparisonRow, options: ComparisonOptions): number {
  return position.cash + position.stock * row.stock * (1 - options.fee - options.sellTax - options.slippage) + position.gold * row.goldBuy * (1 - options.slippage) + position.deposits.reduce((s, d) => s + depositValue(d, row.date, options), 0);
}
function rebalance(position: Position, row: ComparisonRow, target: Weights, options: ComparisonOptions): void {
  position.target = target;
  const locked = position.deposits.reduce((s, d) => s + depositValue(d, row.date, options), 0), nav = netValue(position, row, options), free = Math.max(0, nav - locked);
  const desired = [nav * target[0], nav * target[1], Math.max(0, nav * target[2] - locked), nav * target[3]];
  const sum = desired.reduce((s, d) => s + d, 0), scale = sum > 0 ? free / sum : 0;
  const dollars = desired.map(v => v * scale);
  const sellPrices = [row.stock * (1 - options.fee - options.sellTax - options.slippage), row.goldBuy * (1 - options.slippage)];
  const buyPrices = [row.stock * (1 + options.fee + options.slippage), row.goldSell * (1 + options.slippage)];
  for (let k = 0; k < 2; k++) {
    const units = k === 0 ? position.stock : position.gold;
    const sold = Math.min(units, Math.max(0, units * sellPrices[k] - dollars[k]) / sellPrices[k]);
    position.cash += sold * sellPrices[k];
    position.costs += sold * (k === 0 ? row.stock * (options.fee + options.sellTax + options.slippage) : row.goldBuy * options.slippage);
    if (k === 0) position.stock -= sold; else position.gold -= sold;
  }
  const quantities = [Math.max(0, dollars[0] - position.stock * sellPrices[0]) / sellPrices[0], Math.max(0, dollars[1] - position.gold * sellPrices[1]) / sellPrices[1]];
  const required = quantities[0] * buyPrices[0] + quantities[1] * buyPrices[1] + dollars[2];
  const affordable = required > 0 ? Math.min(1, Math.max(0, position.cash - dollars[3]) / required) : 0;
  for (let k = 0; k < 2; k++) {
    const bought = quantities[k] * affordable; position.cash -= bought * buyPrices[k];
    position.costs += bought * (k === 0 ? row.stock * (options.fee + options.slippage) : row.goldSell - row.goldBuy + row.goldSell * options.slippage);
    if (k === 0) position.stock += bought; else position.gold += bought;
  }
  const savings = Math.min(position.cash, dollars[2] * affordable);
  if (savings > 1e-6) { position.cash -= savings; position.deposits.push({ principal: savings, opened: row.date, maturity: addCalendarMonths(row.date, options.termMonths) }); }
  if (position.cash < -1e-5 || !Number.isFinite(position.cash)) throw new Error('Không cân đối được dòng tiền mô phỏng.');
  position.cash = Math.max(0, position.cash);
}
function investContribution(position: Position, row: ComparisonRow, amount: number, options: ComparisonOptions): void {
  const target = position.target;
  const stockBudget = amount * target[0], goldBudget = amount * target[1], depositBudget = amount * target[2];
  const stockUnits = stockBudget / (row.stock * (1 + options.fee + options.slippage));
  const goldUnits = goldBudget / (row.goldSell * (1 + options.slippage));
  position.stock += stockUnits; position.gold += goldUnits;
  position.costs += stockUnits * row.stock * (options.fee + options.slippage) + goldUnits * (row.goldSell - row.goldBuy + row.goldSell * options.slippage);
  position.cash -= stockBudget + goldBudget + depositBudget;
  if (depositBudget > 0) position.deposits.push({ principal: depositBudget, opened: row.date, maturity: addCalendarMonths(row.date, options.termMonths) });
}
export function simulateInvestments(data: ComparisonData, options: ComparisonOptions): ComparisonResult {
  validateComparisonData(data); validateOptions(options, data);
  const selected = data.rows.map((row, index) => ({ row, index })).filter(({ row }) => row.date >= options.start && row.date <= options.end);
  if (selected.length < 2) throw new Error('Kỳ so sánh cần ít nhất hai phiên có dữ liệu.');
  const ids: StrategyId[] = ['bank', 'market', 'allocation', 'equal', 'markowitz'];
  const points = selected.map(({ row }) => ({ date: row.date, contributed: options.principal } as ComparisonPoint));
  const summaries: ComparisonSummary[] = [], markowitzAudit: AllocationAudit[] = [];
  const start = selected[0].row.date, end = selected[selected.length - 1].row.date;
  for (const id of ids) {
    let target: Weights = id === 'bank' ? [0, 0, 1, 0] : id === 'market' ? [1, 0, 0, 0] : id === 'equal' ? [.25, .25, .25, .25] : options.weights;
    const position: Position = { cash: options.principal, stock: 0, gold: 0, deposits: [], target, costs: 0 };
    let contributed = options.principal, previous = options.principal, twr = 1, peak = 1, peakDate = start, maxDrawdown = 0, worstPeak = start, troughDate = start, recoveryDate: string | null = null, worstPeakLevel = 1;
    let nextRebalance = start, month = start.slice(0, 7);
    for (let i = 0; i < selected.length; i++) {
      const { row, index } = selected[i]; mature(position, row.date, options);
      const beforeFlow = netValue(position, row, options), flow = row.date.slice(0, 7) !== month ? options.monthly : 0;
      month = row.date.slice(0, 7); contributed += flow; position.cash += flow;
      const scheduled = row.date >= nextRebalance;
      if (scheduled) {
        if (id === 'markowitz') { target = historicalMarkowitz(data.rows, index, options.annualRate, options.riskScore); markowitzAudit.push({ date: row.date, learnedThrough: data.rows[index - 1].date, target, lockedSavings: position.deposits.reduce((s, lot) => s + lot.principal, 0) }); }
        do { nextRebalance = addCalendarMonths(nextRebalance, options.rebalanceMonths); } while (nextRebalance <= row.date);
      }
      if (scheduled || (id === 'bank' && position.cash > .01)) rebalance(position, row, target, options);
      else if (flow > 0) investContribution(position, row, flow, options);
      const value = netValue(position, row, options);
      // External contributions occur after today's market return, before today's trades.
      twr *= beforeFlow / previous * value / (beforeFlow + flow);
      if (!Number.isFinite(value) || value < 0 || !Number.isFinite(twr)) throw new Error('Kết quả mô phỏng chưa hợp lệ.');
      const drawdown = twr / peak - 1;
      if (drawdown < maxDrawdown) { maxDrawdown = drawdown; worstPeak = peakDate; troughDate = row.date; worstPeakLevel = peak; recoveryDate = null; }
      if (maxDrawdown < 0 && recoveryDate === null && row.date > troughDate && twr >= worstPeakLevel - 1e-10) recoveryDate = row.date;
      if (twr > peak) { peak = twr; peakDate = row.date; }
      points[i][id] = value; points[i][`${id}Growth`] = (twr - 1) * 100; points[i].contributed = contributed; previous = value;
    }
    const row = selected[selected.length - 1].row, pendingCosts = position.stock * row.stock * (options.fee + options.sellTax + options.slippage) + position.gold * row.goldBuy * options.slippage;
    summaries.push({ id, name: STRATEGY_NAMES[id], finalValue: previous, totalContributed: contributed, profit: previous - contributed, excessVsBank: 0, growth: twr - 1, annualGrowth: Math.pow(twr, 365 / Math.max(1, days(start, end))) - 1, maxDrawdown: Math.max(0, -maxDrawdown), peakDate: worstPeak, troughDate, recoveryDate, recoveryDays: maxDrawdown === 0 ? 0 : recoveryDate ? days(troughDate, recoveryDate) : null, costs: position.costs + pendingCosts, forgoneInterest: position.deposits.reduce((s, lot) => s + Math.max(0, depositValue(lot, end, options, true) - depositValue(lot, end, options)), 0) });
  }
  const bank = summaries[0].finalValue; for (const result of summaries) result.excessVsBank = result.finalValue - bank;
  return { start, end, points, summaries, markowitzAudit, assumptions: options, goldCarryDays: selected.filter(({ row }) => row.goldDate !== row.date).length };
}

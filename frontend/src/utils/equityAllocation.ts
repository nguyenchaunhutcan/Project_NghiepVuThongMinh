export type EquityPrediction = { ticker: string; ordinal_score: number; asset_type: 'STOCK' | 'ETF' };
export type EquityRanking = {
  schema_version: number; status: string; feature_date: string; issued_at: string;
  horizon: number; model_sha256: string; production_eligible: false;
  order_creation_allowed: false; predictions: EquityPrediction[];
};
export type HistoricalAllocation = {
  observations: number; from: string; to: string;
  optimal: { weights: Record<string, number>; annualReturn: number; annualVolatility: number };
};

export function readEquityRanking(value: unknown): EquityRanking {
  const data = value as EquityRanking | null;
  if (!data || data.schema_version !== 1 || data.status !== 'PAPER_RESEARCH_NOT_APPROVED'
    || data.production_eligible !== false || data.order_creation_allowed !== false
    || !/^\d{4}-\d{2}-\d{2}$/.test(data.feature_date) || !Number.isFinite(Date.parse(data.issued_at))
    || !Number.isInteger(data.horizon) || data.horizon <= 0 || !/^[a-f0-9]{64}$/.test(data.model_sha256)
    || !Array.isArray(data.predictions) || !data.predictions.length
    || data.predictions.some(p => !p || !/^[A-Z0-9]{2,15}$/.test(p.ticker)
      || !Number.isFinite(p.ordinal_score) || !['STOCK', 'ETF'].includes(p.asset_type))
    || new Set(data.predictions.map(p => p.ticker)).size !== data.predictions.length) {
    throw new Error('Bản điểm chưa hợp lệ. Chưa thể hiển thị xếp hạng.');
  }
  return data;
}

export function readHistoricalAllocation(value: unknown, tickers: string[]): HistoricalAllocation {
  const data = value as HistoricalAllocation | null;
  const weights = data?.optimal?.weights;
  if (!weights || Object.keys(weights).length !== tickers.length
    || tickers.some(ticker => !Number.isFinite(weights[ticker]) || weights[ticker] < 0 || weights[ticker] > 1)
    || Math.abs(Object.values(weights).reduce((sum, w) => sum + w, 0) - 1) > 0.00001
    || !data || !Number.isInteger(data.observations) || data.observations < 60
    || !/^\d{4}-\d{2}-\d{2}$/.test(data.from) || !/^\d{4}-\d{2}-\d{2}$/.test(data.to)) {
    throw new Error('Phương án trả về chưa hợp lệ. Hãy tính lại.');
  }
  return data;
}

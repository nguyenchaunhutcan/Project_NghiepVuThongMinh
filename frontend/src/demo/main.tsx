import React, { useEffect, useState } from 'react';
import ReactDOM from 'react-dom/client';
import { Moon, RefreshCw, Sun } from 'lucide-react';
import { AuthProvider, useAuth } from '../context/AuthContext';
import { ThemeProvider, useTheme } from '../context/ThemeContext';
import { AuthModal } from '../components/auth/AuthModal';
import { StockResearch } from '../components/market/StockResearch';
import { StockPriceChart } from '../components/charts/StockPriceChart';
import type { StockPriceBar } from '../utils/candlesticks';
import { RegimeIndicator } from '../components/market/RegimeIndicator';
import { VNIndexTraining } from '../components/market/VNIndexTraining';
import { useVNIndex } from '../services/vnindexStore';
import { getStockMarketPrices, type StockMarketPrice } from '../services/stockMarket';
import { apiFetch } from '../services/http';
import { forecastHorizonLabel } from '../utils/regimeDisplay';
import { formatSessionDate } from '../utils/dataFreshness';
import type { MlPredictionInfo } from '../types';
import '../index.css';
import '../jade.css';

type NativeForecast = NonNullable<MlPredictionInfo['nativeForecast']>;

function MarketDemo() {
  const { user, isAuthenticated } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const { summary, refresh } = useVNIndex();
  const [loginOpen, setLoginOpen] = useState(false);
  const [prices, setPrices] = useState<StockMarketPrice[]>([]);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [horizon, setHorizon] = useState(20);
  const [prediction, setPrediction] = useState<MlPredictionInfo>();
  const [forecastLoading, setForecastLoading] = useState(false);
  const [forecastError, setForecastError] = useState('');

  useEffect(() => {
    let active = true;
    const load = async () => {
      const data = await getStockMarketPrices();
      if (active) {
        setPrices(current => data.length ? data.map(stock => ({ ...stock, simulationAvailable: false })) : current);
        setLoading(false);
      }
    };
    setLoading(true);
    void load();
    const timer = window.setInterval(() => { void load(); }, 60_000);
    return () => { active = false; window.clearInterval(timer); };
  }, [attempt]);

  useEffect(() => {
    const controller = new AbortController();
    setPrediction(undefined);
    setForecastError('');
    if (!isAuthenticated) return;
    setForecastLoading(true);
    const load = async () => {
      try {
        const response = await apiFetch(`/api/v1/research/native-regime/prediction?horizon=${horizon}`, {
          method: 'POST', signal: controller.signal,
        });
        const payload = await response.json();
        if (!response.ok) throw new Error(response.status === 401
          ? 'Vui lòng đăng nhập lại để xem dự báo.'
          : payload.message || 'Chưa tải được dự báo. Vui lòng thử lại.');
        const native = payload.data as NativeForecast;
        if (!native || !Array.isArray(native.classScores) || (native.available &&
            (native.classScores.length !== 3 || !native.classScores.every(Number.isFinite)))) {
          throw new Error('Phản hồi dự báo chưa hợp lệ.');
        }
        const best = native.classScores.reduce((winner, score, index, scores) => score > scores[winner] ? index : winner, 0);
        if (!controller.signal.aborted) setPrediction({
          horizonSessions: horizon, assetClass: 'STOCK', modelName: native.modelId,
          signal: native.available ? best - 1 : 0, confidence: 0,
          regimeName: native.available ? ['NATIVE_BEARISH', 'NATIVE_SIDEWAY', 'NATIVE_BULLISH'][best] : `UNAVAILABLE_${native.status}`,
          deltaWeight: 0, nativeForecast: native,
        });
      } catch (error) {
        if (!controller.signal.aborted) setForecastError(error instanceof Error ? error.message : 'Chưa tải được dự báo.');
      } finally {
        if (!controller.signal.aborted) setForecastLoading(false);
      }
    };
    void load();
    return () => controller.abort();
  }, [isAuthenticated, user?.id, horizon, attempt]);

  const reload = () => { setAttempt(value => value + 1); void refresh(); };
  return <div className="min-h-screen bg-surface text-text-primary">
    <header className="border-b border-border-subtle bg-surface-container-lowest px-4 py-4 sm:px-8">
      <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-4">
          <a href="/" className="text-xl font-semibold tracking-tight text-accent-emerald">VNexCapital</a>
          <h1 className="border-l border-border-subtle pl-4 text-sm font-semibold">Thị trường & dự báo chứng khoán</h1>
        </div>
        <div className="flex items-center gap-4 text-sm">
          <button type="button" onClick={reload} className="flex items-center gap-2 text-text-secondary"><RefreshCw size={16}/>Làm mới</button>
          <button type="button" onClick={toggleTheme} aria-label={isDark ? 'Chuyển giao diện sáng' : 'Chuyển giao diện tối'} className="p-2 text-text-secondary">{isDark ? <Sun size={17}/> : <Moon size={17}/>}</button>
          {isAuthenticated ? <span>{user?.displayName || user?.username}</span> : <button type="button" onClick={() => setLoginOpen(true)} className="rounded-lg bg-accent-emerald px-4 py-2 font-semibold text-white">Đăng nhập</button>}
        </div>
      </div>
    </header>
    <main className="mx-auto max-w-[1600px] px-4 py-6 sm:px-8">
      <p className="mb-5 rounded-lg border border-border-subtle bg-surface-container-low px-4 py-3 text-sm text-text-secondary">Dữ liệu cập nhật theo phiên từ website. Phiên VNINDEX {formatSessionDate(summary?.latestDate)}. Dự báo chạy bằng mô hình tại máy local.</p>
      <StockResearch prices={prices} loading={loading} onRetry={reload} onTrade={() => {}}
        marketSummary={<><p className="text-xs text-text-secondary">VN-Index</p><p className="mt-2 text-2xl font-semibold">{summary?.currentPoints.toLocaleString('vi-VN') ?? '—'} <span className="text-xs font-normal">điểm</span></p><p className="mt-2 text-xs text-text-secondary">Phiên {formatSessionDate(summary?.latestDate)}</p></>}
        indexView={<section className="market-chart min-w-0 bg-surface-container-lowest p-4 sm:p-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3"><h2 className="text-base font-semibold">VN-Index</h2><p className="text-sm">{summary?.currentPoints.toLocaleString('vi-VN')} điểm · Phiên {formatSessionDate(summary?.latestDate)}</p></div>
          {summary ? <StockPriceChart bars={(summary.history ?? []).map(bar=>({...bar,volume:(bar as StockPriceBar).volume ?? bar.volumeM*1e6}))} name="VN-Index" unit="điểm"/> : <p role="status">Đang tải VN-Index…</p>}
          <div className="mt-5 space-y-4 border-t border-border-subtle pt-5">
            <div className="flex flex-wrap items-center justify-between gap-4"><h2 className="text-base font-semibold">Dự báo xu hướng VNINDEX</h2>
              <label className="flex items-center gap-3 text-sm">Dự báo sau<select aria-label="Kỳ hạn dự báo" value={horizon} onChange={event => setHorizon(Number(event.target.value))} className="rounded-lg border border-border-subtle bg-surface-container-lowest px-3 py-2">{[20,60,120].map(value => <option key={value} value={value}>{forecastHorizonLabel(value)}</option>)}</select></label>
            </div>
            {isAuthenticated && <VNIndexTraining key={horizon} horizon={horizon} forecasting={forecastLoading} onForecast={reload} />}
            {!isAuthenticated ? <p className="text-sm text-text-secondary"><button type="button" onClick={() => setLoginOpen(true)} className="font-semibold text-accent-emerald">Đăng nhập</button> để xem dự báo từ mô hình.</p>
              : forecastLoading ? <p role="status" className="text-sm text-text-secondary">Đang tải dự báo {forecastHorizonLabel(horizon)}…</p>
              : forecastError ? <div role="alert" className="space-y-2 text-sm text-accent-rose"><p>{forecastError}</p><button type="button" onClick={reload} className="underline">Thử lại</button></div>
              : <><RegimeIndicator prediction={prediction}/><p className="text-xs text-text-secondary">{prediction?.nativeForecast?.available ? `Dữ liệu phiên ${formatSessionDate(prediction.nativeForecast.session ?? undefined)} · ${prediction.nativeForecast.modelId.startsWith('local_logistic_') ? 'Logistic huấn luyện tại máy' : 'ONNX có sẵn'}. Điểm dự báo chỉ để tham khảo.` : `Trạng thái mô hình ${prediction?.nativeForecast?.status ?? 'Chưa có dữ liệu'}.`}</p></>}
          </div>
        </section>}/>
    </main>
    <AuthModal isOpen={loginOpen} onClose={() => setLoginOpen(false)}/>
  </div>;
}

try { localStorage.removeItem('gemini_api_key'); } catch { /* Storage may be unavailable. */ }

ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(
  <React.StrictMode><ThemeProvider><AuthProvider><MarketDemo/></AuthProvider></ThemeProvider></React.StrictMode>,
);

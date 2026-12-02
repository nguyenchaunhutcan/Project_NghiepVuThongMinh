import { formatSessionDate } from '../../utils/dataFreshness';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowUpRight, TrendingUp, TrendingDown } from 'lucide-react';
import { RegimeIndicator } from '../market/RegimeIndicator';
import { GoldMarket } from '../market/GoldMarket';
import { StockResearch } from '../market/StockResearch';
import { FeatureNewsImpactPanel } from '../market/FeatureNewsImpactPanel';
import { VNIndexChart } from '../charts/VNIndexChart';
import { TradingDrawer } from '../trading/TradingDrawer';
import { type PortfolioValuation, type RebalancePlan } from '../../types';
import { getStockMarketPrices, type StockMarketPrice } from '../../services/stockMarket';
import { useVNIndex } from '../../services/vnindexStore';
import { forecastHorizonLabel } from '../../utils/regimeDisplay';

interface MarketTabProps {
 plan?: RebalancePlan | null;
 valuation?: PortfolioValuation | null;
 onTradeSuccess?: () => Promise<void> | void;
 onNavigateTab?: (tab: string) => void;
}
export function MarketTab({ plan=null, valuation=null, onTradeSuccess=()=>{}, onNavigateTab }: MarketTabProps) {
 const { summary: indexData, error: indexError } = useVNIndex();
 const [market,setMarket] = useState<'stocks'|'gold'|'research'>('stocks');
 const [prices,setPrices] = useState<StockMarketPrice[]>([]), [loading,setLoading] = useState(true);
 const mounted = useRef(false), fetching = useRef(false);
 const fetchPrices = useCallback(async () => {
  if (fetching.current) return;
  fetching.current = true;
  try { const data=await getStockMarketPrices();if(mounted.current) setPrices(current=>data.length ? data : current); }
  finally { fetching.current=false;if(mounted.current)setLoading(false); }
 }, []);
 useEffect(() => {mounted.current=true;void fetchPrices();const timer=window.setInterval(()=>{void fetchPrices();},60000);return()=>{mounted.current=false;window.clearInterval(timer);};},[fetchPrices]);
 const [tradeDrawerOpen,setTradeDrawerOpen]=useState(false),[activeTradeTicker,setActiveTradeTicker]=useState('HPG'),[activeTradeAction,setActiveTradeAction]=useState<'BUY'|'SELL'>('BUY');
 const openTrade=(ticker:string,action:'BUY'|'SELL')=>{setActiveTradeTicker(ticker);setActiveTradeAction(action);setTradeDrawerOpen(true);};
 const prediction=plan?.mlPredictions?.find(p=>p.assetClass==='STOCK');
 return <div className="market-page min-w-0 space-y-5">
  <div className="page-actions flex flex-wrap items-center justify-between gap-3 border-b border-border-subtle pb-3"><nav aria-label="Chọn thị trường" className="flex flex-wrap gap-1">{([['stocks','Cổ phiếu'],['gold','Vàng'],['research','Đặc trưng & Tin tức']] as const).map(([key,label])=><button key={key} type="button" aria-pressed={market===key} onClick={()=>setMarket(key)} className={`rounded-md px-4 py-2 text-sm ${market===key?'bg-accent-emerald-light font-semibold text-accent-emerald':'text-text-secondary hover:bg-surface-container'}`}>{label}</button>)}</nav>{market==='gold'&&<button type="button" onClick={()=>openTrade('GOLD_SJC','BUY')} className="flex items-center gap-2 rounded-lg bg-accent-emerald px-4 py-2.5 text-xs font-semibold text-white"><ArrowUpRight size={15}/>Đặt lệnh mô phỏng</button>}</div>
  {market==='gold'?<GoldMarket/>:market==='research'?<FeatureNewsImpactPanel/>:<>
   <StockResearch prices={prices} loading={loading} onRetry={()=>{setLoading(true);void fetchPrices();}} onTrade={openTrade} marketSummary={
    <>
     <p className="text-xs text-text-secondary">VN-Index</p>
     <p className="mt-2 text-2xl font-semibold tabular-nums tracking-tight">{indexData?indexData.currentPoints.toLocaleString('vi-VN',{minimumFractionDigits:2,maximumFractionDigits:2}):'—'} <span className="text-xs font-normal text-text-secondary">điểm</span></p>
     {indexData&&<p className={`mt-2 flex items-center gap-1 text-xs tabular-nums ${indexData.changePercent>=0?'text-accent-emerald':'text-accent-rose'}`}>{indexData.changePercent>=0?<TrendingUp size={13}/>:<TrendingDown size={13}/>} {indexData.changePercent>0?'+':''}{indexData.changePercent.toFixed(2)}% <span className="ml-1 text-text-secondary">so với phiên trước</span></p>}
     <p className="mt-2 text-[11px] text-text-secondary">Phiên <time dateTime={formatSessionDate(indexData?.latestDate) === 'Chưa rõ' ? undefined : indexData?.latestDate?.slice(0,10)}>{formatSessionDate(indexData?.latestDate)}</time></p>{indexError&&<p role="status" className="mt-1 text-xs text-accent-rose">{indexError}</p>}
    </>
   } indexView={
    <div className="market-chart min-w-0 bg-surface-container-lowest p-4 sm:p-6">
     <VNIndexChart/>
     <div className="mt-5 space-y-3 border-t border-border-subtle pt-5"><p className="text-xs font-medium text-text-secondary">Dự báo VNINDEX · {forecastHorizonLabel(plan?.horizonSessions??20)}</p><RegimeIndicator prediction={prediction}/><p className="text-xs text-text-secondary">{prediction?.nativeForecast?.session?`Dữ liệu phiên ${prediction.nativeForecast.session}. Điểm dự báo chỉ để tham khảo.`:'Xem trạng thái dữ liệu và mô hình trong mục Phân bổ danh mục.'}</p>{onNavigateTab&&<button type="button" onClick={()=>onNavigateTab('taa')} className="text-xs font-semibold text-accent-emerald">Xem phân bổ danh mục →</button>}</div>
    </div>
   }/>

  </>}
  <TradingDrawer isOpen={tradeDrawerOpen} onClose={()=>setTradeDrawerOpen(false)} valuation={valuation} initialTicker={activeTradeTicker} initialAction={activeTradeAction} onTradeSuccess={async()=>{await onTradeSuccess();}}/>
 </div>;
}

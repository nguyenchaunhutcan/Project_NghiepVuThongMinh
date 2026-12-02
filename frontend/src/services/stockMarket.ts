import { apiFetch } from './http';
import { type MarketPriceItem } from './api';
export type StockMarketPrice = MarketPriceItem & { simulationAvailable?: boolean };
/** Observational stock symbols are distinct from financial assets (notably VND cash). */
export async function getStockMarketPrices(): Promise<StockMarketPrice[]> {
 try { const r=await apiFetch('/api/v1/market/stock-prices');if(r.ok){const j=await r.json();if(Array.isArray(j.data))return j.data;} } catch { /* Preserve last verified observations on the calling screen. */ }
 return [];
}

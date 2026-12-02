import { type PriceBar } from './technicalIndicators';
export type StockPriceBar = PriceBar & { open?: number | null; high?: number | null; low?: number | null; volume?: number | null; source?: string };
export function hasOHLC(bar: StockPriceBar): bar is StockPriceBar & { open: number; high: number; low: number } {
 const {open,high,low,close}=bar;
 return typeof open==='number'&&typeof high==='number'&&typeof low==='number'&&[open,high,low,close].every(n=>Number.isFinite(n)&&n>0)&&high>=Math.max(open,close,low)&&low<=Math.min(open,close,high);
}
export function candleGeometry(bar: StockPriceBar, rect: { x:number; y:number; width:number; height:number }) {
 if (!hasOHLC(bar)||!Object.values(rect).every(Number.isFinite)||rect.width<=0) return null;
 const height=Math.abs(rect.height),spread=bar.high-bar.low;
 const bodyTop=spread ? rect.y+(bar.high-Math.max(bar.open,bar.close))/spread*height : rect.y;
 const bodyHeight=spread ? Math.abs(bar.open-bar.close)/spread*height : 0;
 const width=Math.min(12,Math.max(1,rect.width*.78));
 return {center:rect.x+rect.width/2,wickTop:rect.y,wickBottom:rect.y+height,bodyX:rect.x+(rect.width-width)/2,bodyY:bodyTop,bodyWidth:width,bodyHeight:Math.max(1,bodyHeight),direction:bar.close>bar.open?'up':bar.close<bar.open?'down':'flat'};
}

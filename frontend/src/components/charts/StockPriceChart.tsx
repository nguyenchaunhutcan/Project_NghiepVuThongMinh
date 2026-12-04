import { formatSessionDate } from '../../utils/dataFreshness';
import { useMemo, useState } from 'react';
import { Bar, Brush, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useTheme } from '../../context/ThemeContext';
import { candleGeometry, hasOHLC, type StockPriceBar } from '../../utils/candlesticks';
import { technicalIndicators } from '../../utils/technicalIndicators';

type Point = StockPriceBar & { ma20: number|null; ma50: number|null; ma200: number|null; rsi:number|null; wick:[number,number]|null };
const number=(n:number|null|undefined)=>n==null||!Number.isFinite(n)?'—':n.toLocaleString('vi-VN',{maximumFractionDigits:2});
function CandleShape({x=0,y=0,width=0,height=0,payload,up,down}:{x?:number;y?:number;width?:number;height?:number;payload?:Point;up:string;down:string}){
 const g=payload&&candleGeometry(payload,{x,y,width,height});if(!g)return null;
 const color=g.direction==='up'?up:g.direction==='down'?down:'#94a3b8';
 return <g data-candle={payload!.date} data-direction={g.direction}><line x1={g.center} x2={g.center} y1={g.wickTop} y2={g.wickBottom} stroke={color} strokeWidth={1.2}/><rect x={g.bodyX} y={g.bodyY} width={g.bodyWidth} height={g.bodyHeight} fill={color}/></g>;
}
function CandleTooltip({active,payload,unit='đồng'}:{active?:boolean;payload?:ReadonlyArray<{payload?:Point}>;unit?:string}){
 const p=payload?.[0]?.payload;if(!active||!p)return null;
 return <div className="rounded-lg border border-border-subtle bg-surface-container-lowest p-3 text-xs shadow-lg"><p className="mb-2 font-semibold">Phiên {p.date}</p><dl className="grid grid-cols-2 gap-x-4 gap-y-1"><dt>Mở cửa</dt><dd className="text-right tabular-nums">{number(p.open)}</dd><dt>Cao nhất</dt><dd className="text-right tabular-nums">{number(p.high)}</dd><dt>Thấp nhất</dt><dd className="text-right tabular-nums">{number(p.low)}</dd><dt>Đóng cửa</dt><dd className="text-right font-semibold tabular-nums">{number(p.close)} {unit}</dd><dt>Khối lượng</dt><dd className="text-right tabular-nums">{number(p.volume)} CP</dd></dl>{!hasOHLC(p)&&<p className="mt-2 text-text-secondary">Phiên này chỉ có giá đóng cửa.</p>}</div>;
}
export function StockPriceChart({bars,name,unit='đồng'}:{bars:StockPriceBar[];name:string;unit?:string}){
 const{isDark}=useTheme();const[mode,setMode]=useState<'candles'|'line'>('candles'),[range,setRange]=useState('3M');
 const[indicators,setIndicators]=useState(['ma20','ma50','volume']);
 const[window,setWindow]=useState<{startIndex:number;endIndex:number}|null>(null);
 const full=useMemo(()=>{const originals=new Map(bars.map(b=>[b.date,b]));return technicalIndicators(bars).map(p=>{const b=originals.get(p.date)!;return{...p,...b,volumeM:b.volume==null?undefined:b.volume/1e6,wick:hasOHLC(b)?[b.low,b.high] as [number,number]:null} as Point;});},[bars]);
 const data=useMemo(()=>{if(range==='ALL'||!full.length)return full;const end=new Date(full[full.length-1].date+'T00:00:00Z');end.setUTCMonth(end.getUTCMonth()-({ '1M':1,'3M':3,'6M':6,'1Y':12 } as Record<string,number>)[range]);return full.filter(b=>b.date>=end.toISOString().slice(0,10));},[full,range]);
 const hasCandles=full.some(hasOHLC),effectiveMode=hasCandles?mode:'line';
 const start=Math.min(window?.startIndex??0,Math.max(0,data.length-1)),end=Math.min(window?.endIndex??data.length-1,data.length-1);
 const visible=data.slice(start,end+1),latest=visible[visible.length-1];
 const missing=visible.filter(p=>!hasOHLC(p)).length;
 const up=isDark?'#00c087':'#059669',down=isDark?'#ff4359':'#e11d48',grid=isDark?'#303342':'#edf1f5';
 const colors={ma20:'#b7791f',ma50:'#818cf8',ma200:'#e87935'};
 const toggle=(key:string)=>setIndicators(old=>old.includes(key)?old.filter(v=>v!==key):[...old,key]);
 const tick=(date:string)=>date.slice(8,10)+'/'+date.slice(5,7);
 const button=(selected:boolean)=>`rounded-md px-2.5 py-2 text-xs ${selected?'bg-accent-emerald-light font-semibold text-accent-emerald':'text-text-secondary hover:bg-surface-container'}`;
 if(!full.length)return <p role="status" className="py-12 text-center text-sm text-text-secondary">Chưa có lịch sử giá {name}.</p>;
 return <div className="min-w-0 space-y-3">
  <div className="flex flex-wrap items-center justify-between gap-3"><div className="flex rounded-lg border border-border-subtle p-0.5" aria-label="Kiểu biểu đồ"><button type="button" aria-pressed={effectiveMode==='candles'} disabled={!hasCandles} onClick={()=>setMode('candles')} className={button(effectiveMode==='candles')+' disabled:cursor-not-allowed disabled:opacity-40'}>Nến Nhật</button><button type="button" aria-pressed={effectiveMode==='line'} onClick={()=>setMode('line')} className={button(effectiveMode==='line')}>Đường giá</button></div><div className="flex flex-wrap gap-0.5" aria-label="Khoảng thời gian biểu đồ">{['1M','3M','6M','1Y','ALL'].map(r=><button type="button" key={r} aria-pressed={range===r} onClick={()=>{setRange(r);setWindow(null);}} className={button(range===r)}>{r==='ALL'?'Toàn bộ':r}</button>)}</div></div>
  <div className="flex flex-wrap gap-1" aria-label="Chỉ báo kỹ thuật">{['ma20','ma50','ma200','volume','rsi'].map(key=><button type="button" key={key} aria-pressed={indicators.includes(key)} onClick={()=>toggle(key)} className={`rounded-md px-2 py-1.5 text-[11px] ${indicators.includes(key)?'bg-surface-container-high font-semibold text-text-primary':'text-text-secondary hover:bg-surface-container'}`}>{key==='volume'?'Khối lượng':key==='rsi'?'RSI (14)':key.toUpperCase()}</button>)}</div>
  <p className="text-[11px] text-text-secondary">{effectiveMode==='candles'?'Nến ngày · Giá mở, cao, thấp, đóng cửa':'Giá đóng cửa'} · {formatSessionDate(latest?.date)} · Đơn vị: {unit}{effectiveMode==='candles'&&<span className="ml-2"><span style={{color:up}}>Tăng</span> / <span style={{color:down}}>Giảm</span> so với mở cửa</span>}</p>
  {(!hasCandles||effectiveMode==='candles'&&missing>0)&&<p role="status" className="text-xs text-text-secondary">{!hasCandles?'Chưa có đủ OHLC để vẽ nến. Đang hiển thị đường giá đóng cửa.':`${missing} phiên trong vùng xem chưa đủ OHLC; chuyển Đường giá để xem giá đóng cửa của các phiên đó.`}</p>}
  <div style={{height:360}} aria-label={`Biểu đồ giá ${name}`} data-chart-mode={effectiveMode}>
   <ResponsiveContainer width="100%" height="100%"><ComposedChart accessibilityLayer data={data} syncId={`stock-${name}`} barGap="-100%" margin={{top:8,right:8,left:0,bottom:0}}>
    <CartesianGrid vertical={false} stroke={grid} strokeDasharray="3 3"/><XAxis dataKey="date" tickFormatter={tick} minTickGap={35} fontSize={10} tickLine={false} stroke="#94a3b8"/><YAxis yAxisId="price" domain={['auto','auto']} width={52} tickFormatter={v=>Math.abs(v)>=1000?number(v/1000)+'k':number(v)} fontSize={10} tickLine={false} stroke="#94a3b8"/><YAxis yAxisId="volume" hide domain={[0,(max:number)=>max*5]}/>
    <Tooltip content={<CandleTooltip unit={unit}/>} cursor={{stroke:'#94a3b8',strokeDasharray:'3 3'}}/>
    {indicators.includes('volume')&&<Bar yAxisId="volume" dataKey="volume" name="Khối lượng" fill="#94a3b8" opacity={.16} maxBarSize={12} isAnimationActive={false}/>}
    {effectiveMode==='candles'?<Bar yAxisId="price" dataKey="wick" name="OHLC" shape={<CandleShape up={up} down={down}/>} activeBar={false} maxBarSize={12} isAnimationActive={false}/>:<Line yAxisId="price" dataKey="close" name={name} stroke={up} strokeWidth={2} dot={data.length===1?{r:4}:false} isAnimationActive={false}/>}
    {(['ma20','ma50','ma200'] as const).filter(k=>indicators.includes(k)).map(k=><Line key={k} yAxisId="price" dataKey={k} name={k.toUpperCase()} stroke={colors[k]} strokeWidth={1.3} dot={false} connectNulls={false} isAnimationActive={false}/>)}
    <Brush dataKey="date" height={23} stroke={isDark?'#94a3b8':'#64748b'} fill={isDark?'#18181b':'#f8fafc'} travellerWidth={9} tickFormatter={tick} startIndex={start} endIndex={end} onChange={w=>{if(w.startIndex!=null&&w.endIndex!=null)setWindow({startIndex:w.startIndex,endIndex:w.endIndex});}}/>
   </ComposedChart></ResponsiveContainer>
  </div>
  <div className="flex flex-wrap gap-x-4 gap-y-2 text-[11px] text-text-secondary">{(['ma20','ma50','ma200'] as const).filter(k=>indicators.includes(k)).map(k=><span key={k} className="flex items-center gap-1.5"><span className="h-0.5 w-3" style={{backgroundColor:colors[k]}}/>{k.toUpperCase()}: {number(latest?.[k])}</span>)}</div>
  {indicators.includes('rsi')&&<div className="border-t border-border-subtle pt-3" aria-label="Chỉ số RSI"><p className="mb-2 text-xs text-text-secondary">RSI (14): {number(latest?.rsi)}</p><div className="h-28"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={visible} syncId={`stock-rsi-${name}`}><XAxis dataKey="date" tickFormatter={tick} minTickGap={35} fontSize={10} tickLine={false}/><YAxis domain={[0,100]} ticks={[0,30,70,100]} width={52} fontSize={10} tickLine={false}/><ReferenceLine y={30} stroke="#94a3b8" strokeDasharray="3 3"/><ReferenceLine y={70} stroke="#94a3b8" strokeDasharray="3 3"/><Line dataKey="rsi" stroke="#818cf8" dot={false} isAnimationActive={false} connectNulls={false}/></ComposedChart></ResponsiveContainer></div></div>}
 </div>;
}

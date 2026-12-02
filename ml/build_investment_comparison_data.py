"""Freeze small, attributed observational data for the browser-only comparison tool.
No writes to financial tables. No mixing domestic gold with USD futures.
"""
import argparse,csv,gzip,hashlib,io,json,math,os,tempfile,urllib.request
from pathlib import Path
from datetime import date,datetime,timezone,timedelta
ROOT=Path(__file__).resolve().parents[1]
ZONE=timezone(timedelta(hours=7))
def sha(raw):return hashlib.sha256(raw).hexdigest()
def request(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'VNxCapital-research/1.0'}),timeout=25) as response:
  raw=response.read(2_000_001)
 if len(raw)>2_000_000:raise ValueError('Source response too large')
 return raw
def atomic_write(path,raw):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 temporary=None
 try:
  with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.'+path.name+'.',delete=False) as stream:
   temporary=Path(stream.name);stream.write(raw);stream.flush();os.fsync(stream.fileno());os.fchmod(stream.fileno(),0o644)
  os.replace(temporary,path)
 finally:
  if temporary is not None:temporary.unlink(missing_ok=True)
def run(output,archive,as_of,cached=None):
 output=Path(output);archive=Path(archive);archive.mkdir(parents=True,exist_ok=True)
 manifest_raw=(ROOT/'ml/data/vn100/current/manifest.json').read_bytes();manifest=json.loads(manifest_raw);index_path=ROOT/'ml/data/vn100/current/symbols/VNINDEX/dnse.csv.gz';index_raw=index_path.read_bytes()
 if sha(index_raw)!=manifest['symbols']['VNINDEX']['sha256']['dnse.csv.gz']:raise ValueError('Changed index archive')
 start=int(datetime(2019,1,1,tzinfo=ZONE).timestamp());end=int(datetime.combine(as_of+timedelta(days=1),datetime.min.time(),ZONE).timestamp())-1
 urls={'stock':f'https://services.entrade.com.vn/chart-api/v2/ohlcs/stock?symbol=E1VFVN30&resolution=1D&from={start}&to={end}','gold':'https://giavanghn.com/api/v1/sjc-chart?period=all'}
 sources={};raw_sources={}
 for kind,url in urls.items():
  path=archive/(kind+'.json.gz')
  if cached:raw=Path(cached[kind]).read_bytes()
  else:raw=request(url)
  raw_sources[kind]=raw;sources[kind]=dict(url=url,sha256=sha(raw));sources[kind]['payload']=json.loads(raw)
 stock=sources['stock']['payload'];n=len(stock['t'])
 if any(len(stock[k])!=n for k in ['o','h','l','c','v']):raise ValueError('Stock array mismatch')
 stock_map={}
 for t,c,v in zip(stock['t'],stock['c'],stock['v']):
  d=datetime.fromtimestamp(t,ZONE).date()
  if d>as_of or d.weekday()>4:continue
  if d in stock_map or not math.isfinite(c) or c<=0 or v<=0:raise ValueError('Invalid/duplicate ETF data')
  stock_map[d.isoformat()]=round(c*1000,4)
 gold={}
 for row in sources['gold']['payload']:
  d=date.fromisoformat(row['date']);buy=float(row['buy'])*100000;sell=float(row['sell'])*100000
  if d>as_of:continue
  if d.isoformat() in gold or not all(math.isfinite(x) for x in [buy,sell]) or not 0<buy<=sell:raise ValueError('Invalid/duplicate gold quote')
  gold[d.isoformat()]=(round(buy,4),round(sell,4))
 gold_dates=sorted(gold);cursor=0;rows=[];excluded=[];carried=0
 with io.StringIO(gzip.decompress(index_raw).decode()) as stream:
  for row in csv.DictReader(stream):
   d=date.fromisoformat(row['Date']);key=d.isoformat()
   if not date(2020,1,1)<=d<=as_of or d.weekday()>4 or float(row['Volume'])<=0:continue
   while cursor+1<len(gold_dates) and gold_dates[cursor+1]<=key:cursor+=1
   gd=gold_dates[cursor]
   if gd>key or (d-date.fromisoformat(gd)).days>7 or key not in stock_map:excluded.append(key);continue
   buy,sell=gold[gd];index=float(row['Close'])
   if not math.isfinite(index) or index<=0:raise ValueError('Invalid index')
   rows.append(dict(date=key,index=index,stock=stock_map[key],goldBuy=buy,goldSell=sell,goldDate=gd));carried+=gd!=key
 if len(rows)<500 or any(a['date']>=b['date'] for a,b in zip(rows,rows[1:])):raise ValueError('Insufficient or unordered comparison data')
 for source in sources.values():del source['payload']
 latest=rows[-1]['date']
 if output.exists():
  previous=json.loads(output.read_bytes())
  if previous.get('rows') and previous['rows'][-1]['date']>latest:raise ValueError('Refusing to replace newer comparison data with an older session')
 receipt=dict(schema=1,asOf=latest,requestedAsOf=as_of.isoformat(),generatedAt=datetime.now(timezone.utc).isoformat(),sources={**sources,'index':dict(source='Local verified DNSE archive',sha256=sha(index_raw),manifest_sha256=sha(manifest_raw))},rows=len(rows),fromDate=rows[0]['date'],toDate=rows[-1]['date'],excludedDates=excluded,carriedPastGoldQuotes=carried,policy='Same-source domestic SJC bid/ask in VND/chi; latest observed gold quote at or before each ETF/index session, max 7 calendar days. No future fill. No cross-source stitching.',limitations=['Gold is a third-party aggregated SJC reference, not an official certified SJC archive.','Different aggregation times/product quotes can differ from the app live-gold source.','ETF closes omit separately distributed dividends; fund operating costs are already reflected in traded prices.','Bank rates are explicit scenario assumptions, not historical quotes.'])
 dataset=dict(schema=1,asOf=receipt['asOf'],metadata=receipt,rows=rows)
 raw=(json.dumps(dataset,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()
 receipt['public_dataset_sha256']=sha(raw)
 for kind,source_raw in raw_sources.items():atomic_write(archive/(kind+'.json.gz'),gzip.compress(source_raw,mtime=0))
 atomic_write(archive/'receipt.json',(json.dumps(receipt,indent=2,ensure_ascii=False)+'\n').encode())
 atomic_write(output,raw)
 print(json.dumps({k:receipt[k] for k in ['rows','fromDate','toDate','carriedPastGoldQuotes','public_dataset_sha256']}))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',default=str(ROOT/'frontend/public/data/investment-comparison-v1.json'));p.add_argument('--archive');p.add_argument('--as-of',type=date.fromisoformat,default=datetime.now(ZONE).date());p.add_argument('--cached-stock');p.add_argument('--cached-gold');a=p.parse_args();cached={'stock':a.cached_stock,'gold':a.cached_gold} if a.cached_stock and a.cached_gold else None;run(a.output,a.archive or ROOT/'ml/data/research'/f'investment_comparison_{a.as_of:%Y%m%d}',a.as_of,cached)

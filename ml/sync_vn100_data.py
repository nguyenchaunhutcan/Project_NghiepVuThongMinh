"""Bounded, resumable VN100 OHLCV archive + optional DNSE-only market import.
Stdlib only. Never trains, publishes models, fabricates pre-listing bars or mixes price sources.
"""
import argparse, csv, fcntl, gzip, hashlib, io, json, math, os, re, shutil, subprocess, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time as day_time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
CATALOGUE=ROOT/'backend/src/main/resources/market-universe/vn100-20261026.json'
ZONE=ZoneInfo('Asia/Ho_Chi_Minh')
FIELDS=['Date','Open','High','Low','Close','Volume']
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def atomic(path,raw):
 path=Path(path);tmp=path.with_name(path.name+'.tmp');tmp.write_bytes(raw);os.replace(tmp,path)
def save(path,value):atomic(path,(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())
def read_json(path):return json.loads(Path(path).read_text())
def download(url):
 for attempt in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 EquifolioResearch/1.0','Accept':'application/json'}),timeout=20) as r:
    raw=r.read(8*1024*1024+1)
   if len(raw)>8*1024*1024:raise ValueError('Provider response exceeds 8 MiB')
   json.loads(raw);return raw
  except Exception:
   if attempt==2:raise
   time.sleep(1+attempt*2)

def normalize(payload,symbol,start,end,provider):
 """Conflicting dates are quarantined in full; no inferred or forward-filled sessions."""
 if provider=='nmquan':
  if payload.get('sym')!=symbol or bool(payload.get('index'))!=(symbol in ['VNINDEX','VN30']):raise ValueError('Wrong symbol or stock/index identity')
  candidates=payload.get('bars')
 else:
  keys=['t','o','h','l','c','v']
  if not all(isinstance(payload.get(k),list) for k in keys) or len({len(payload[k]) for k in keys})!=1:raise ValueError('Invalid OHLCV arrays')
  factor=1 if symbol in ['VNINDEX','VN30'] else 1000
  candidates=[]
  for t,o,h,l,c,v in zip(*(payload[k] for k in keys)):
   candidates.append([datetime.fromtimestamp(t,timezone.utc).astimezone(ZONE).date().isoformat(),*(float(n)*factor for n in [o,h,l,c]),v])
 if not isinstance(candidates,list):raise ValueError('Missing bars')
 by_date={};bad=[];duplicates=0;raw_rows=0
 for row in candidates:
  try:
   if not isinstance(row,list) or len(row)!=6:raise ValueError('Expected date + OHLCV')
   d=date.fromisoformat(str(row[0]));values=[float(x) for x in row[1:]]
   if not start<=d.isoformat()<=end:continue
   raw_rows+=1
   if d.weekday()>4 or not all(math.isfinite(x) for x in values) or min(values[:4])<=0 or values[4]<0:raise ValueError('Invalid date or nonpositive/nonfinite price/negative volume')
   o,h,l,c,v=values
   if h<max(o,l,c) or l>min(o,h,c):raise ValueError('Invalid OHLC bounds')
   canonical=[d.isoformat(),*values]
   old=by_date.setdefault(d.isoformat(),[])
   if canonical in old:duplicates+=1
   else:old.append(canonical)
  except (ValueError,TypeError,OverflowError) as e:bad.append({'row':repr(row),'reason':str(e)})
 rows=[];conflicts=[]
 for d,items in sorted(by_date.items()):
  if len(items)>1:conflicts.append(d);bad.extend({'row':r,'reason':'Conflicting duplicate date'} for r in items)
  else:rows.append(items[0])
 if not rows:raise ValueError('No valid observations')
 jumps=[r[0] for p,r in zip(rows,rows[1:]) if abs(r[4]/p[4]-1)>.2]
 return rows,bad,dict(raw_rows=raw_rows,valid_rows=len(rows),first=rows[0][0],last=rows[-1][0],exact_duplicates=duplicates,conflicting_dates=conflicts,quarantined=len(bad),zero_volume_rows=sum(r[5]==0 for r in rows),jump_dates=jumps)

def write_csv(path,rows):
 buf=io.StringIO();w=csv.writer(buf,lineterminator='\n');w.writerow(FIELDS);w.writerows(rows);atomic(path,gzip.compress(buf.getvalue().encode(),mtime=0))
def read_csv(path):
 with gzip.open(path,'rt') as f:return [[r[0],*map(float,r[1:])] for r in list(csv.reader(f))[1:]]
def crosscheck(primary,secondary):
 p={r[0]:(previous[0],r[4]/previous[4]-1) for previous,r in zip(primary,primary[1:])};s={r[0]:(previous[0],r[4]/previous[4]-1) for previous,r in zip(secondary,secondary[1:])}
 overlap=[d for d in p.keys()&s.keys() if p[d][0]==s[d][0]]
 conflicts=sorted(d for d in overlap if abs(p[d][1]-s[d][1])>.005)
 return dict(comparable_return_days=len(overlap),return_conflict_dates=conflicts,tolerance=.005)

def collect_symbol(symbol,output,start,end,old,refresh):
 folder=output/'symbols'/symbol;folder.mkdir(parents=True,exist_ok=True)
 paths=['nmquan.json.gz','dnse.json.gz','ohlcv.csv.gz','dnse.csv.gz','audit.json','quarantine.json.gz']
 if not refresh and old and old.get('requested_end')==end and all((folder/p).exists() and digest(folder/p)==old.get('sha256',{}).get(p) for p in paths):return old
 if shutil.disk_usage(output).free<512*1024*1024:raise RuntimeError('Less than 512 MiB free; stop collection')
 primary_url=f'https://nmquan.vn/data/api/nen/{symbol}.json'
 raw=download(primary_url);primary,bad,audit=normalize(json.loads(raw),symbol,start,end,'nmquan')
 kind='index' if symbol in ['VNINDEX','VN30'] else 'stock'
 params={'symbol':symbol,'resolution':'1D','from':int(datetime.combine(date.fromisoformat(start),day_time.min,tzinfo=ZONE).timestamp()),'to':int(datetime.combine(date.fromisoformat(end)+timedelta(days=1),day_time.min,tzinfo=ZONE).timestamp())-1}
 secondary_url='https://services.entrade.com.vn/chart-api/v2/ohlcs/'+kind+'?'+urllib.parse.urlencode(params)
 secondary_raw=download(secondary_url);secondary,secondary_bad,secondary_audit=normalize(json.loads(secondary_raw),symbol,start,end,'dnse')
 atomic(folder/'nmquan.json.gz',gzip.compress(raw,mtime=0));atomic(folder/'dnse.json.gz',gzip.compress(secondary_raw,mtime=0));write_csv(folder/'ohlcv.csv.gz',primary);write_csv(folder/'dnse.csv.gz',secondary)
 checks=crosscheck(primary,secondary)
 save(folder/'audit.json',dict(primary=audit,secondary=secondary_audit,crosscheck=checks))
 atomic(folder/'quarantine.json.gz',gzip.compress(json.dumps({'nmquan':bad,'dnse':secondary_bad},ensure_ascii=False,allow_nan=False,default=str).encode(),mtime=0))
 return dict(requested_start=start,requested_end=end,fetched_at=datetime.now(timezone.utc).isoformat(),primary_url=primary_url,secondary_url=secondary_url,price_unit='VND' if kind=='stock' else 'index points',adjustments='UNVERIFIED',rows=audit['valid_rows'],first=audit['first'],last=audit['last'],dnse_rows=secondary_audit['valid_rows'],dnse_first=secondary_audit['first'],dnse_last=secondary_audit['last'],cross_source_conflicts=len(checks['return_conflict_dates']),sha256={p:digest(folder/p) for p in paths})

def import_market(output,members,container,database):
 # Only explicit local container/database identifiers; no shell, credentials or public write API.
 if not re.fullmatch(r'[A-Za-z0-9_.-]+',container) or not re.fullmatch(r'[A-Za-z0-9_]+',database):raise ValueError('Invalid container/database identifier')
 buf=io.StringIO();w=csv.writer(buf,lineterminator='\n')
 for symbol in members:
  for d,o,h,l,c,v in read_csv(output/'symbols'/symbol/'dnse.csv.gz')[-800:]:w.writerow([symbol,d,*(format(n,'.4f') for n in [o,h,l,c,v])])
 sql=r"""\set ON_ERROR_STOP on
BEGIN;
CREATE TEMP TABLE vn100_import(ticker TEXT,trade_date DATE,open_price NUMERIC(19,4),high_price NUMERIC(19,4),low_price NUMERIC(19,4),price NUMERIC(19,4),volume NUMERIC(24,4)) ON COMMIT DROP;
COPY vn100_import(ticker,trade_date,open_price,high_price,low_price,price,volume) FROM STDIN WITH (FORMAT csv);
"""+buf.getvalue()+"\\.\n"+"""
INSERT INTO market_stock_daily_bars(ticker,trade_date,open_price,high_price,low_price,close_price,volume,provider,updated_at)
 SELECT ticker,trade_date,open_price,high_price,low_price,price,volume,'DNSE',now() FROM vn100_import
 ON CONFLICT(ticker,trade_date) DO UPDATE SET open_price=excluded.open_price,high_price=excluded.high_price,low_price=excluded.low_price,close_price=excluded.close_price,volume=excluded.volume,updated_at=excluded.updated_at
 WHERE (market_stock_daily_bars.open_price,market_stock_daily_bars.high_price,market_stock_daily_bars.low_price,market_stock_daily_bars.close_price,market_stock_daily_bars.volume)
  IS DISTINCT FROM (excluded.open_price,excluded.high_price,excluded.low_price,excluded.close_price,excluded.volume);
INSERT INTO market_prices(ticker,trade_date,price,updated_at)
 SELECT i.ticker,i.trade_date,i.price,now() FROM vn100_import i JOIN assets a ON a.ticker=i.ticker AND a.asset_class='STOCK'
 WHERE i.price>0 ON CONFLICT(ticker,trade_date) DO NOTHING;
INSERT INTO market_stock_observations(ticker,trade_date,price,provider,updated_at)
 SELECT i.ticker,i.trade_date,i.price,'DNSE',now() FROM vn100_import i
 LEFT JOIN assets a ON a.ticker=i.ticker
 WHERE i.price>0 AND (a.asset_class IS NULL OR a.asset_class<>'STOCK')
 AND EXISTS(SELECT 1 FROM market_universe_members u WHERE u.ticker=i.ticker AND u.universe='VN100' AND u.as_of=(SELECT max(as_of) FROM market_universe_members WHERE universe='VN100'))
 ON CONFLICT(ticker,trade_date) DO UPDATE SET price=excluded.price,updated_at=excluded.updated_at
 WHERE market_stock_observations.price IS DISTINCT FROM excluded.price;
COMMIT;
"""
 r=subprocess.run(['docker','exec','-i',container,'psql','-X','-U','postgres','-d',database],input=sql,text=True,capture_output=True,check=True)
 return r.stdout.strip()

def run(output,start,end,refresh=False,container=None,database='equifolio',only=None):
 output=Path(output);output.mkdir(parents=True,exist_ok=True)
 date.fromisoformat(start);date.fromisoformat(end)
 if start>end or end>datetime.now(ZONE).date().isoformat():raise ValueError('Invalid or future date range')
 catalogue=read_json(CATALOGUE);members=[m['ticker'] for m in catalogue['members']]
 if len(members)!=100 or len(set(members))!=100:raise ValueError('Expected exactly 100 distinct VN100 members')
 if only and not set(only)<=set(members+['VNINDEX','VN30']):raise ValueError('Unknown symbol')
 with (output/'.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  manifest_path=output/'manifest.json';old=read_json(manifest_path) if manifest_path.exists() else {}
  if old and (old.get('requested_start')!=start or old.get('catalogue_sha256')!=digest(CATALOGUE)):raise ValueError('Use a separate directory for a different start or membership snapshot')
  manifest=dict(schema_version=1,state='COLLECTING',requested_start=start,requested_end=end,catalogue_sha256=digest(CATALOGUE),membership=catalogue,symbols=old.get('symbols',{}),errors={},updated_at=datetime.now(timezone.utc).isoformat(),limitations=['Current members only, not point-in-time constituents','Survivorship bias; not certified production training data','Primary adjustment methodology unverified','DNSE coverage may be truncated; no stitching or filling missing bars','Current archive is updated in place; freeze/copy and hash the manifest for reproducible training'])
  save(manifest_path,manifest)
  selected=only or members+['VNINDEX','VN30']
  with ThreadPoolExecutor(max_workers=2) as pool:
   jobs={s:pool.submit(collect_symbol,s,output,start,end,manifest['symbols'].get(s),refresh) for s in selected}
   for s,job in jobs.items():
    try:
     result=job.result();manifest['symbols'][s]=result;print(s,result['rows'],result['first'],result['last'],flush=True)
    except Exception as e:manifest['errors'][s]=type(e).__name__+': '+str(e);print(s,'FAILED',manifest['errors'][s],flush=True)
    save(manifest_path,manifest)
  complete=all(manifest['symbols'].get(s,{}).get('requested_end')==end for s in members+['VNINDEX','VN30']) and not manifest['errors']
  manifest['state']='COMPLETE' if complete else 'INCOMPLETE';manifest['updated_at']=datetime.now(timezone.utc).isoformat()
  if container:
   if not complete:raise RuntimeError('Incomplete archive: refuse market import')
   manifest['last_market_import']=dict(at=manifest['updated_at'],provider='DNSE only',result=import_market(output,members,container,database))
  save(manifest_path,manifest)
  if manifest['errors']:raise RuntimeError('Collection has errors; rerun to resume: '+','.join(manifest['errors']))
  return manifest
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',default=str(ROOT/'ml/data/vn100/current'));p.add_argument('--start',default='2006-01-01');p.add_argument('--end',default=datetime.now(ZONE).date().isoformat());p.add_argument('--refresh',action='store_true');p.add_argument('--only',nargs='+');p.add_argument('--import-market-container');p.add_argument('--database',default='equifolio');a=p.parse_args();run(a.output,a.start,a.end,a.refresh,a.import_market_container,a.database,a.only)

"""Immutable long-history DNSE snapshot with explicit truncation and quarantine audit."""
import argparse,json,hashlib,urllib.request,urllib.parse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import pandas as pd
import numpy as np
from equity_data import UNIVERSE,digest,save_json

def collect(output,start,end):
 output=Path(output);output.mkdir(parents=True,exist_ok=False);(output/'sources').mkdir()
 manifest=dict(schema_version=1,start=start,end=end,created_at=datetime.now(timezone.utc).isoformat(),
  explicit_primary_provider='dnse',csv_sha256={},sources={},audits={},errors={},production_eligible=False,
  limitations=['Requested start is not guaranteed coverage','No inferred listing dates','Fixed current universe excludes delisted stocks','Provider adjustment methodology unverified','No cross-source stitching or fabricated pre-listing bars'])
 def fetch(ticker):
  kind='index' if ticker=='VNINDEX' else 'stock';base='https://services.entrade.com.vn/chart-api/v2/ohlcs/'+kind
  params=dict(symbol=ticker,resolution='1D',**{'from':int(pd.Timestamp(start).tz_localize('Asia/Ho_Chi_Minh').timestamp()),'to':int((pd.Timestamp(end)+pd.Timedelta(days=1)).tz_localize('Asia/Ho_Chi_Minh').timestamp())-1})
  url=base+'?'+urllib.parse.urlencode(params);raw=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read()
  path=output/'sources'/f'dnse_{ticker}.json';path.write_bytes(raw);x=json.loads(raw)
  if not all(k in x for k in ['t','o','h','l','c','v']):raise ValueError('Missing OHLCV arrays')
  f=pd.DataFrame({b:x[a] for a,b in zip(['t','o','h','l','c','v'],['Date','Open','High','Low','Close','Volume'])})
  f.Date=pd.to_datetime(f.Date,unit='s',utc=True).dt.tz_convert('Asia/Ho_Chi_Minh').dt.tz_localize(None).dt.normalize()
  f=f.loc[f.Date.between(start,end)].sort_values('Date');factor=1 if ticker=='VNINDEX' else 1000
  for col in ['Open','High','Low','Close']:f[col]=pd.to_numeric(f[col])*factor
  f.Volume=pd.to_numeric(f.Volume);raw_rows=len(f)
  f=f.drop_duplicates();conflict=f.Date.duplicated(keep=False);conflict_dates=sorted(f.loc[conflict,'Date'].dt.strftime('%Y-%m-%d').unique().tolist());f=f.loc[~conflict].copy()
  numeric=f[['Open','High','Low','Close','Volume']];bad=(~np.isfinite(numeric)).any(axis=1)|(numeric.iloc[:,:4]<=0).any(axis=1)|(f.Volume<0)|(f.Date.dt.day_of_week>=5)
  bounds=(f.High<f[['Open','Low','Close']].max(axis=1))|(f.Low>f[['Open','High','Close']].min(axis=1));bad|=bounds
  bad_dates=f.loc[bad,'Date'].dt.strftime('%Y-%m-%d').tolist();f=f.loc[~bad]
  if f.empty:raise ValueError('No valid rows')
  f.to_csv(output/f'{ticker}.csv',index=False)
  meta=dict(provider='dnse',url=base,params=params,response_sha256=digest(path),price_multiplier=factor,rows=len(f),start=str(f.Date.min().date()),end=str(f.Date.max().date()))
  audit=dict(raw_rows=raw_rows,valid_rows=len(f),conflicting_duplicate_dates=conflict_dates,quarantined_dates=bad_dates,zero_volume_rows=int((f.Volume==0).sum()),jumps_over_20pct=f.loc[f.Close.pct_change(fill_method=None).abs()>.2,'Date'].dt.strftime('%Y-%m-%d').tolist(),coverage_start=meta['start'],coverage_end=meta['end'])
  return ticker,meta,audit
 with ThreadPoolExecutor(max_workers=3) as pool:
  jobs={t:pool.submit(fetch,t) for t in UNIVERSE+['VNINDEX']}
  for ticker,job in jobs.items():
   try:
    _,meta,audit=job.result();manifest['sources'][ticker]=meta;manifest['audits'][ticker]=audit;manifest['csv_sha256'][ticker]=digest(output/f'{ticker}.csv');print(ticker,meta['rows'],meta['start'],meta['end'],flush=True)
   except Exception as ex:manifest['errors'][ticker]=f'{type(ex).__name__}: {ex}';print(ticker,manifest['errors'][ticker],flush=True)
   save_json(output/'manifest.json',manifest)
 if 'VNINDEX' not in manifest['csv_sha256']:raise ValueError('Missing market calendar')
 pd.DataFrame([dict(ticker=t,**a) for t,a in manifest['audits'].items()]).to_csv(output/'coverage.csv',index=False)
 return manifest
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--start',default='2006-01-01');p.add_argument('--end',required=True);a=p.parse_args();collect(a.output,a.start,a.end)

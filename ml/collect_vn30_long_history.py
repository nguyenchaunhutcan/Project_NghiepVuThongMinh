"""Archive the current HOSE VN30 basket + VN30/VNINDEX. Never train or modify live models."""
import argparse,json,urllib.request,hashlib,time,shutil
from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd

STOCKS='ACB BID BSR CTG FPT GAS GVR HDB HPG LPB MBB MCH MSN MWG SAB SHB SSB SSI STB TCB TCX VCB VHM VIB VIC VJC VNM VPB VPL VRE'.split()
INDEXES=['VN30','VNINDEX']
MEMBERS_URL='https://staticfile.hsx.vn/Uploads/UploadDocuments/2479382/15072026%20CBTT%20-%20Danh%20muc%20thanh%20phan%20HOSE-Index%20thang%207.2026.pdf'
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,value):Path(path).write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def normalize(payload,symbol,start,end):
 if payload.get('sym')!=symbol or not isinstance(payload.get('bars'),list):raise ValueError('Wrong symbol or missing bars')
 if bool(payload.get('index')) != (symbol in INDEXES):raise ValueError('Stock/index identity mismatch')
 f=pd.DataFrame(payload['bars'],columns=['Date','Open','High','Low','Close','Volume'])
 f.Date=pd.to_datetime(f.Date,errors='raise');f=f.loc[f.Date.between(start,end)].sort_values('Date')
 if f.empty:raise ValueError('Empty requested range')
 for col in ['Open','High','Low','Close','Volume']:f[col]=pd.to_numeric(f[col],errors='coerce')
 raw_count=len(f);f=f.drop_duplicates();exact_duplicates=raw_count-len(f)
 conflict=f.Date.duplicated(keep=False);conflict_dates=sorted(f.loc[conflict,'Date'].dt.strftime('%Y-%m-%d').unique().tolist());f=f.loc[~conflict].copy()
 numeric=f[['Open','High','Low','Close','Volume']]
 invalid=(~np.isfinite(numeric)).any(axis=1)|(numeric.iloc[:,:4]<=0).any(axis=1)|(f.Volume<0)|(f.Date.dt.day_of_week>=5)
 bounds=(f.High<f[['Open','Low','Close']].max(axis=1))|(f.Low>f[['Open','High','Close']].min(axis=1));invalid|=bounds
 quarantine=f.loc[invalid].copy();f=f.loc[~invalid].copy()
 if f.empty:raise ValueError('No valid rows after quality checks')
 gaps=f.Date.diff().dt.days
 audit=dict(raw_rows=raw_count,valid_rows=len(f),exact_duplicate_rows=exact_duplicates,conflicting_dates=conflict_dates,
  quarantined_rows=len(quarantine),quarantined_dates=quarantine.Date.dt.strftime('%Y-%m-%d').tolist(),zero_volume_rows=int((f.Volume==0).sum()),
  first_observed_session=str(f.Date.min().date()),last_observed_session=str(f.Date.max().date()),
  gaps_over_30_calendar_days=[dict(previous=str(f.Date.shift().loc[i].date()),next=str(f.loc[i,'Date'].date()),days=int(gaps.loc[i])) for i in f.index[gaps>30]],
  jumps_over_20pct=f.loc[f.Close.pct_change(fill_method=None).abs()>.2,'Date'].dt.strftime('%Y-%m-%d').tolist())
 return f,quarantine,audit

def collect(output,start,end):
 output=Path(output);output.mkdir(parents=True,exist_ok=False)
 for folder in ['sources','quarantine','evidence']:(output/folder).mkdir()
 manifest=dict(schema_version=1,created_at=datetime.now(timezone.utc).isoformat(),requested_start=start,requested_end=end,
  stocks=STOCKS,indexes=INDEXES,basket_as_of='2026-10-25',basket_review='2026-07',basket_effective='2026-08-03',basket_source=MEMBERS_URL,
  explicit_primary_provider='nmquan.vn public daily bars',sources={},audits={},errors={},csv_sha256={},production_eligible=False,
  notes=['Current 30-stock basket, not historical point-in-time constituents','First observed session is not automatically an IPO date','No fabricated bars before listing or on missing sessions','Provider corporate-action adjustments have not been independently certified','Original provider responses are retained unchanged','No training or live-model replacement in this operation'])
 def fetch(symbol):
  url=f'https://nmquan.vn/data/api/nen/{symbol}.json';raw=None
  for attempt in range(3):
   try:
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as response:raw=response.read()
    break
   except Exception:
    if attempt==2:raise
    time.sleep(attempt+1)
  p=output/'sources'/f'nmquan_{symbol}.json';p.write_bytes(raw)
  frame,quarantine,audit=normalize(json.loads(raw),symbol,start,end)
  frame.to_csv(output/f'{symbol}.csv',index=False)
  if len(quarantine):quarantine.to_csv(output/'quarantine'/f'{symbol}.csv',index=False)
  return symbol,dict(provider='nmquan.vn',url=url,response_sha256=sha(p),downloaded_at=datetime.now(timezone.utc).isoformat(),price_unit='index points' if symbol in INDEXES else 'VND as reported',price_basis='provider historical bar series; adjustment methodology unverified'),audit
 with ThreadPoolExecutor(max_workers=3) as pool:
  jobs={s:pool.submit(fetch,s) for s in STOCKS+INDEXES}
  for symbol,job in jobs.items():
   try:
    _,meta,audit=job.result();manifest['sources'][symbol]=meta;manifest['audits'][symbol]=audit;manifest['csv_sha256'][symbol]=sha(output/f'{symbol}.csv');print(symbol,audit['valid_rows'],audit['first_observed_session'],audit['last_observed_session'],flush=True)
   except Exception as ex:manifest['errors'][symbol]=f'{type(ex).__name__}: {ex}';print(symbol,manifest['errors'][symbol],flush=True)
   save(output/'manifest.json',manifest)
 pd.DataFrame([dict(ticker=s,**a) for s,a in manifest['audits'].items()]).to_csv(output/'coverage.csv',index=False)
 combined=[]
 for symbol in STOCKS+INDEXES:
  if symbol in manifest['csv_sha256']:
   f=pd.read_csv(output/f'{symbol}.csv');f.insert(0,'Ticker',symbol);f.insert(1,'AssetType','INDEX' if symbol in INDEXES else 'STOCK');combined.append(f)
 if combined:pd.concat(combined,ignore_index=True).sort_values(['Date','Ticker']).to_csv(output/'all_prices.csv',index=False)
 save(output/'manifest.json',manifest)
 if manifest['errors']:raise RuntimeError(f'{len(manifest["errors"])} missing instruments; inspect manifest')
 return manifest
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--start',default='2006-01-01');p.add_argument('--end',required=True);a=p.parse_args();collect(a.output,a.start,a.end)

"""Independent DNSE overlap check. No source blending, rescaling fits, training or publishing."""
import argparse,json,urllib.request,urllib.parse,shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime,timezone
import pandas as pd
import numpy as np
from collect_vn30_long_history import sha,save

def audit(folder,reuse):
 folder=Path(folder);manifest=json.loads((folder/'manifest.json').read_text());reuse=Path(reuse)
 def one(symbol):
  target=folder/'sources'/f'dnse_{symbol}.json';old=reuse/'sources'/f'dnse_{symbol}.json'
  if old.exists():
   shutil.copy2(old,target)
   receipt=json.loads((reuse/'manifest.json').read_text())['sources'][symbol]
   url=receipt['url']+'?'+urllib.parse.urlencode(receipt['params'])
  else:
   kind='index' if symbol in manifest['indexes'] else 'stock';base='https://services.entrade.com.vn/chart-api/v2/ohlcs/'+kind
   params=dict(symbol=symbol,resolution='1D',**{'from':int(pd.Timestamp(manifest['requested_start']).tz_localize('Asia/Ho_Chi_Minh').timestamp()),'to':int((pd.Timestamp(manifest['requested_end'])+pd.Timedelta(days=1)).tz_localize('Asia/Ho_Chi_Minh').timestamp())-1})
   url=base+'?'+urllib.parse.urlencode(params)
   target.write_bytes(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read())
  x=json.loads(target.read_text());f=pd.DataFrame(dict(Date=pd.to_datetime(x['t'],unit='s',utc=True).tz_convert('Asia/Ho_Chi_Minh').tz_localize(None).normalize(),Close=np.asarray(x['c'],dtype=float)*(1 if symbol in manifest['indexes'] else 1000)))
  f=f.drop_duplicates();bad=f.Date.duplicated(keep=False);conflicts=f.loc[bad,'Date'].dt.strftime('%Y-%m-%d').unique().tolist();f=f.loc[~bad]
  p=pd.read_csv(folder/f'{symbol}.csv',parse_dates=['Date']);j=p[['Date','Close']].merge(f,on='Date',suffixes=('_primary','_dnse'))
  difference=(j.Close_primary/j.Close_dnse-1).abs();v=dict(ticker=symbol,overlap=len(j),within_03pct=int((difference<=.003).sum()),over_1pct=int((difference>.01).sum()),
   primary_only_sessions=int((~p.Date.isin(f.Date)).sum()),dnse_first=str(f.Date.min().date()),dnse_last=str(f.Date.max().date()),conflicting_dnse_dates=conflicts,
   max_relative_close_difference=float(difference.max()) if len(j) else None,response_sha256=sha(target),request=url)
  if len(j):
   j['absolute_relative_difference']=difference;j.loc[difference>.01].to_csv(folder/'quarantine'/f'{symbol}_cross_source_conflicts.csv',index=False)
  return v
 result=dict(created_at=datetime.now(timezone.utc).isoformat(),comparison='Primary bars vs DNSE Close, fixed x1000 conversion for stocks; no source stitching',per_ticker={},errors={},production_approved=False)
 with ThreadPoolExecutor(max_workers=3) as pool:
  jobs={s:pool.submit(one,s) for s in manifest['stocks']+manifest['indexes']}
  for symbol,job in jobs.items():
   try:
    v=job.result();result['per_ticker'][symbol]=v;print(symbol,'overlap',v['overlap'],'conflicts>1%',v['over_1pct'],flush=True)
   except Exception as ex:result['errors'][symbol]=f'{type(ex).__name__}: {ex}';print(symbol,result['errors'][symbol],flush=True)
   save(folder/'crosscheck.json',result)
 pd.DataFrame(result['per_ticker'].values()).to_csv(folder/'crosscheck.csv',index=False)
 manifest['crosscheck_sha256']=sha(folder/'crosscheck.json');manifest['coverage_sha256']=sha(folder/'coverage.csv');manifest['all_prices_sha256']=sha(folder/'all_prices.csv');save(folder/'manifest.json',manifest)
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--folder',required=True);p.add_argument('--reuse',required=True);a=p.parse_args();audit(a.folder,a.reuse)

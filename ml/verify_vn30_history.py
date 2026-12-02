"""Verify an archived 30-stock + 2-index snapshot without altering prices."""
import argparse,json
from pathlib import Path
from datetime import datetime,timezone
import pandas as pd
import numpy as np
from collect_vn30_long_history import STOCKS,INDEXES,sha,save

def verify(folder):
 p=Path(folder);m=json.loads((p/'manifest.json').read_text());expected=set(STOCKS+INDEXES)
 assert len(STOCKS)==30 and len(expected)==32
 assert set(m['csv_sha256'])==expected and not m['errors']
 total=0
 for symbol in sorted(expected):
  f=pd.read_csv(p/f'{symbol}.csv',parse_dates=['Date'])
  assert sha(p/f'{symbol}.csv')==m['csv_sha256'][symbol],symbol
  assert f.Date.is_monotonic_increasing and not f.Date.duplicated().any(),symbol
  assert f.Date.between(m['requested_start'],m['requested_end']).all(),symbol
  assert (f.Date.dt.day_of_week<5).all(),symbol
  v=f[['Open','High','Low','Close','Volume']];assert np.isfinite(v).all().all(),symbol
  assert (v.iloc[:,:4]>0).all().all() and (f.Volume>=0).all(),symbol
  assert (f.High>=f[['Open','Low','Close']].max(axis=1)).all() and (f.Low<=f[['Open','High','Close']].min(axis=1)).all(),symbol
  total+=len(f)
  assert sha(p/'sources'/f'nmquan_{symbol}.json')==m['sources'][symbol]['response_sha256'],symbol
 c=pd.read_csv(p/'all_prices.csv');assert len(c)==total and set(c.Ticker)==expected and not c.duplicated(['Ticker','Date']).any()
 assert sha(p/'all_prices.csv')==m['all_prices_sha256']
 cross=json.loads((p/'crosscheck.json').read_text());assert set(cross['per_ticker'])==expected and not cross['errors']
 for symbol,data in cross['per_ticker'].items():assert sha(p/'sources'/f'dnse_{symbol}.json')==data['response_sha256'],symbol
 assert sha(p/'crosscheck.json')==m['crosscheck_sha256']
 result=dict(verified_at=datetime.now(timezone.utc).isoformat(),instruments=32,stocks=30,indexes=2,rows=total,
  primary_response_hashes_valid=32,csv_hashes_valid=32,independent_response_hashes_valid=32,
  duplicate_ticker_dates=0,invalid_ohlc_rows=0,weekend_rows=0,pipeline_inserted_rows=0,
  overlaps=sum(v['overlap'] for v in cross['per_ticker'].values()),cross_source_closes_over_1pct=sum(v['over_1pct'] for v in cross['per_ticker'].values()),
  production_approved=False,note='Structural and checksum verification only; unresolved source-price differences remain')
 save(p/'verification.json',result);print(json.dumps(result,ensure_ascii=False))
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--folder',required=True);a=p.parse_args();verify(a.folder)

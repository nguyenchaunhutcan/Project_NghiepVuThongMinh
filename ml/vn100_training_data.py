"""Load the collected VN100 archive with integrity checks and conservative exclusion masks.
The existing 32-feature T+20 pipeline accepts this explicit universe; no deployed model changes.
"""
import argparse,fcntl,json
from pathlib import Path
import numpy as np
import pandas as pd
from sync_vn100_data import digest,CATALOGUE,ROOT
from train_stock_direction_v2 import panel_from,FEATURES

def load_frames(folder):
 folder=Path(folder)
 with (folder/'.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_SH)
  manifest=json.loads((folder/'manifest.json').read_text())
  if manifest['state']!='COMPLETE' or manifest.get('errors'):raise ValueError('Dataset is incomplete')
  if digest(CATALOGUE)!=manifest['catalogue_sha256']:raise ValueError('Membership snapshot has changed')
  tickers=[s['ticker'] for s in manifest['membership']['members']];frames={};audits={}
  if len(tickers)!=100 or len(set(tickers))!=100:raise ValueError('Expected 100 unique symbols')
  for symbol in tickers+['VNINDEX','VN30']:
   source=folder/'symbols'/symbol;meta=manifest['symbols'][symbol]
   for file in ['ohlcv.csv.gz','audit.json']:
    if digest(source/file)!=meta['sha256'][file]:raise ValueError('Changed archive '+symbol+'/'+file)
   f=pd.read_csv(source/'ohlcv.csv.gz',parse_dates=['Date']).set_index('Date').sort_index()
   audit=json.loads((source/'audit.json').read_text());exclude=set(audit['primary']['jump_dates'])|set(audit['crosscheck']['return_conflict_dates'])
   f['valid']=(f.Volume>0)&np.isfinite(f.Close)&(f.Close>0)&~f.index.strftime('%Y-%m-%d').isin(exclude)
   frames[symbol]=f;audits[symbol]=dict(rows=len(f),excluded=int((~f.valid).sum()),first=str(f.index.min().date()),last=str(f.index.max().date()))
  receipt=dict(manifest_sha256=digest(folder/'manifest.json'),membership_as_of=manifest['membership']['as_of'],membership_verification=manifest['membership']['verification'],tickers=tickers,audits=audits,limitations=manifest['limitations'])
 return frames,receipt

def build(folder):
 frames,receipt=load_frames(folder);panel,calendar=panel_from(frames,tickers=receipt['tickers']);return panel,calendar,receipt
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--data',default=str(ROOT/'ml/data/vn100/current'));p.add_argument('--output',help='Optional .csv.gz panel; omitting it validates in memory');a=p.parse_args();panel,calendar,receipt=build(a.data)
 receipt.update(panel_rows=len(panel),labeled_rows=int(panel.target.notna().sum()),feature_count=len(FEATURES),calendar_start=str(calendar.min().date()),calendar_end=str(calendar.max().date()))
 if a.output:
  output=Path(a.output)
  if not str(output).endswith('.csv.gz') or output.exists():raise ValueError('Use a new .csv.gz output path')
  output.parent.mkdir(parents=True,exist_ok=True);panel.to_csv(output,index=False,compression='gzip');output.with_suffix('.receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
 print(json.dumps(receipt,indent=2))

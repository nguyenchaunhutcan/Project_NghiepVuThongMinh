"""Audit saved sweep predictions and checkpoints, summarize without test-based reselection."""
import json,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from experiment_google_rnn_sweep_20261026 import SweepRNN,prob,SNAP
from experiment_google_rnn_local_20261026 import build
from train_stock_direction_v2 import load,metrics

P=Path('ml/reports/google_rnn_sweep_20261026')

def run():
 torch.set_num_threads(1);results=json.loads((P/'results.json').read_text());assert set(results)=={'5','10','20'}
 frames,_,_=load(SNAP);summary={}
 for h,record in results.items():
  chosen=record['winner'];cfg=chosen['config']
  assert cfg['norm']=='channel','Extend parity reconstruction if another normalization wins'
  paths={k:P/f't{h}'/'test'/k for k in record['primary_test']}
  selected_key=next(k for k,v in record['validation_selected'].items() if v['config']==cfg and v['metrics']==chosen['metrics'])
  directory=paths[selected_key];df=pd.read_csv(directory/'predictions.csv');reference=df[['date','ticker','target']]
  for path in list(paths.values())+[P/f't{h}'/'seeds'/str(s) for s in [7,123]]:
   other=pd.read_csv(path/'predictions.csv');assert reference.equals(other[['date','ticker','target']])
   audit=json.loads((path/'audit.json').read_text());assert audit['last_label']<'2023-01-01'
   for item in audit['individual'].values():
    if not item['fallback']:assert item['last_label']<'2023-01-01'
  by_ticker=[]
  for ticker,g in df.groupby('ticker'):
   by_ticker.append(dict(ticker=ticker,**metrics(g.target,g.score),baseline_accuracy=float(np.mean((g.prior>=.5)==g.target)),fallback_rows=int(g.fallback.sum())))
  pd.DataFrame(by_ticker).to_csv(P/f't{h}'/'winner_per_ticker.csv',index=False)
  pd.DataFrame([dict(year=str(y),**metrics(g.target,g.score),always_up=float(g.target.mean())) for y,g in df.groupby(df.date.str[:4])]).to_csv(P/f't{h}'/'winner_per_year.csv',index=False)
  # Paired moving date-block bootstrap; stocks from a sampled date stay together.
  daily=[]
  for day,g in df.groupby('date',sort=True):
   correct=((g.score>=.5)==g.target).to_numpy();up=(g.target==1).to_numpy();daily.append([len(g),float(np.sum(correct-up.astype(float)))])
  daily=np.asarray(daily);rng=np.random.default_rng(42);diff=[];block=max(20,int(h))
  for _ in range(500):
   starts=rng.integers(0,max(1,len(daily)-block+1),size=int(np.ceil(len(daily)/block)))
   ix=np.concatenate([np.arange(s,min(s+block,len(daily))) for s in starts])[:len(daily)];sample=daily[ix];diff.append(float(sample[:,1].sum()/sample[:,0].sum()))
  panel,x=build(frames,int(h));first=df.head(32);actual=np.zeros(len(first));maximum=0
  for name,group in first.groupby(first.apply(lambda row: 'pooled' if cfg['scope']=='pooled' or row.fallback else row.ticker,axis=1)):
   net=SweepRNN(cfg);net.load_state_dict(torch.load(directory/f'{name}.pt',weights_only=True,map_location='cpu'));pp=prob(net,x[group.sequence_id.to_numpy(int)]);np.testing.assert_allclose(pp,group.score.to_numpy(),atol=1e-6,rtol=1e-6);maximum=max(maximum,float(np.max(abs(pp-group.score.to_numpy()))))
  primary=record['primary_test'][selected_key];seed_records=[primary]+record['additional_seeds'];values=[v['metrics']['accuracy'] for v in seed_records]
  summary[h]=dict(config=cfg,selected_key=selected_key,primary=primary['metrics'],always_up_accuracy=primary['always_up_accuracy'],train_majority=primary['baseline']['accuracy'],fallback_rows=primary['fallback_rows'],individual_models=primary['actual_individual_models'],seed_accuracy=values,seed_accuracy_mean=float(np.mean(values)),seed_accuracy_min=float(min(values)),seed_accuracy_max=float(max(values)),accuracy_minus_always_up_ci95=np.quantile(diff,[.025,.975]).tolist(),bootstrap='500 paired 20-session date-block draws; diagnostic, not multiple-comparison adjusted',checkpoint_parity_max_abs_error=maximum)
 (P/'summary.json').write_text(json.dumps(summary,indent=2))
 (P/'checksums.json').write_text(json.dumps({str(f.relative_to(P)):hashlib.sha256(f.read_bytes()).hexdigest() for f in P.rglob('*') if f.is_file() and f.name!='checksums.json'},indent=2))
 print(json.dumps(summary,indent=2))
if __name__=='__main__':run()

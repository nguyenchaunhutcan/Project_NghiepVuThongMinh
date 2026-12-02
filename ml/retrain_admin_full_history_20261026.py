"""Expanding-window retraining using all supplied history from 2006; no rolling truncation."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from train_stock_direction_v2 import load,panel_from,fit,predict,metrics,export_onnx,training_slice
from equity_data import digest

OUT=Path('ml/reports/admin_full_history_20261026')
SNAP=Path('ml/data/research/vn30_2006_20261023')

def walk(panel,config,start,end):
 parts=[];audit=[]
 for boundary in pd.date_range(start,end,freq='QS'):
  tr=training_slice(panel,boundary,0)
  te=panel.loc[panel.date.between(boundary,min(boundary+pd.offsets.QuarterEnd(),pd.Timestamp(end)))].copy()
  if te.empty:continue
  model,names=fit(tr,config);te['score']=predict(model,names,te);te['prior']=float(tr.target.mean())
  parts.append(te[['date','ticker','label_end','target','score','prior']])
  audit.append(dict(boundary=str(boundary.date()),train_first=str(tr.date.min().date()),last_train_label=str(tr.label_end.max().date()),train_rows=len(tr),test_rows=len(te)))
 return pd.concat(parts,ignore_index=True),audit

def run():
 OUT.mkdir(parents=True,exist_ok=False)
 configs=[dict(family=f,years=0) for f in ['old_logistic','rich_logistic','lgbm7','lgbm15','catboost4']]
 protocol=dict(source_sha256=digest(__file__),snapshot_sha256=digest(SNAP/'manifest.json'),configs=configs,history='All valid history from supplied 2006 snapshot; expanding, never a rolling window',validation='2019–2022, label_end <= 2022-12-31',evaluation='2023 onwards, historical years previously inspected',selection='Validation balanced accuracy, then AUC, then lower Brier',purge='Training label_end strictly before each quarter',label='Close(t+20)>Close(t)',production_eligible=False)
 (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2))
 frames,events,audits=load(SNAP);panel,calendar=panel_from(frames);panel=panel.dropna(subset=['target','label_end'])
 (OUT/'data_audit.json').write_text(json.dumps(audits,indent=2));pd.DataFrame(events).to_csv(OUT/'quarantined_sessions.csv',index=False)
 panel.groupby('ticker').agg(rows=('date','size'),first=('date','min'),last=('date','max')).to_csv(OUT/'coverage.csv')
 print('PANEL',len(panel),panel.date.min(),panel.date.max(),flush=True)
 validation=[]
 for cfg in configs:
  v,a=walk(panel,cfg,'2019-01-01','2022-12-31');v=v.loc[v.label_end<=pd.Timestamp('2022-12-31')]
  entry=dict(config=cfg,metrics=metrics(v.target,v.score));validation.append(entry)
  (OUT/('validation_boundaries_'+cfg['family']+'.json')).write_text(json.dumps(a,indent=2));print('VALIDATION',entry,flush=True)
 winner=max(validation,key=lambda r:(r['metrics']['balanced_accuracy'],r['metrics']['auc'],-r['metrics']['brier']))
 (OUT/'locked_before_evaluation.json').write_text(json.dumps(dict(winner=winner,validation=validation),indent=2))
 test,a=walk(panel,winner['config'],'2023-01-01','2026-12-31');test.to_csv(OUT/'predictions.csv',index=False)
 (OUT/'train_boundaries.json').write_text(json.dumps(a,indent=2))
 old,_=walk(panel,configs[0],'2023-01-01','2026-12-31');assert test[['date','ticker','target']].equals(old[['date','ticker','target']])
 result=dict(selected=winner,model=metrics(test.target,test.score),old_algorithm=metrics(old.target,old.score),train_prior=metrics(test.target,test.prior),always_up_accuracy=float(test.target.mean()),per_year={str(y):metrics(g.target,g.score) for y,g in test.groupby(test.date.dt.year)},per_ticker={t:metrics(g.target,g.score) for t,g in test.groupby('ticker')},production_eligible=False)
 model,names=fit(panel,winner['config']);result['onnx_max_abs_error']=export_onnx(model,names,OUT/'candidate.onnx',panel.tail(1000))
 result['final_training']=dict(rows=len(panel),first_feature=str(panel.date.min().date()),last_feature=str(panel.date.max().date()),last_label=str(panel.label_end.max().date()),features=names)
 (OUT/'results.json').write_text(json.dumps(result,indent=2));print('RESULT',json.dumps(result),flush=True)
if __name__=='__main__':run()

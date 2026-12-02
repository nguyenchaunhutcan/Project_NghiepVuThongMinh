"""Leaf capacity and approximate-kernel comparison on all supplied history from 2006."""
import json,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.kernel_approximation import Nystroem
from sklearn.linear_model import LogisticRegression
from lightgbm import LGBMClassifier
from train_stock_direction_v2 import load,panel_from,FEATURES,metrics,sample_weights,training_slice,fit as original_fit,predict
from equity_data import digest

OUT=Path('ml/reports/admin_kernels_20261026')
SNAP=Path('ml/data/research/vn30_2006_20261023')

def fit(data,cfg):
 x=data[FEATURES].to_numpy(np.float32);y=data.target.astype(int);w=sample_weights(data)
 if cfg['family']=='leaves':
  model=LGBMClassifier(n_estimators=180,num_leaves=cfg['leaves'],learning_rate=.03,min_child_samples=150,reg_lambda=20,class_weight='balanced',n_jobs=2,verbosity=-1,random_state=42,deterministic=True,force_col_wise=True)
  model.fit(x,y,sample_weight=w)
 elif cfg['family']=='catboost':
  return original_fit(data,dict(family='catboost4',years=0))[0]
 else:
  stages=[StandardScaler()]
  if cfg['kernel']!='linear':stages.append(Nystroem(kernel=cfg['kernel'],gamma=cfg.get('gamma',.01),degree=cfg.get('degree',3),coef0=1 if cfg['kernel']=='poly' else 0,n_components=128,random_state=42,n_jobs=2))
  stages.append(LogisticRegression(C=.1,class_weight='balanced',max_iter=1500,random_state=42))
  model=make_pipeline(*stages);model.fit(x,y,logisticregression__sample_weight=w)
 return model

def walk(panel,cfg,start,end):
 parts=[];audit=[]
 for boundary in pd.date_range(start,end,freq='QS'):
  tr=training_slice(panel,boundary,0);te=panel.loc[panel.date.between(boundary,min(boundary+pd.offsets.QuarterEnd(),pd.Timestamp(end)))].copy()
  if te.empty:continue
  model=fit(tr,cfg);te['score']=model.predict_proba(te[FEATURES].to_numpy(np.float32))[:,1];te['prior']=tr.target.mean()
  parts.append(te[['date','ticker','label_end','target','score','prior']]);audit.append(dict(boundary=str(boundary.date()),first=str(tr.date.min().date()),last_label=str(tr.label_end.max().date()),rows=len(tr)))
 return pd.concat(parts,ignore_index=True),audit

def run():
 OUT.mkdir(parents=True,exist_ok=False)
 configs=[dict(family='leaves',leaves=n) for n in [3,7,15,31]]+[dict(family='kernel',kernel='linear')]+[dict(family='kernel',kernel='rbf',gamma=g) for g in [.01,.1]]+[dict(family='kernel',kernel='poly',degree=d,gamma=.01) for d in [2,3]]+[dict(family='kernel',kernel='sigmoid',gamma=.01)]+[dict(family='catboost',depth=4)]
 protocol=dict(configs=configs,history='Expanding all available history from 2006',validation='2019–2022; only labels mature by 2022-12-31',test='2023–2026 retrospective; previously inspected',selection='Validation balanced accuracy then AUC then lower Brier',kernel_method='StandardScaler + Nystroem 128 landmarks + balanced LogisticRegression; linear skips Nystroem. Approximate kernel logistic, NOT exact kernel SVM.',sigmoid_caveat='Sigmoid kernel need not be positive semidefinite; Nystroem singular-value approximation is experimental, not an exact RKHS feature map.',snapshot_sha256=digest(SNAP/'manifest.json'),source_sha256=digest(__file__),production_eligible=False)
 (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2))
 frames,events,audits=load(SNAP);panel,_=panel_from(frames);panel=panel.dropna(subset=['target','label_end']);print('PANEL',len(panel),panel.date.min(),flush=True)
 (OUT/'data_audit.json').write_text(json.dumps(audits,indent=2));panel.groupby('ticker').agg(rows=('date','size'),first=('date','min'),last=('date','max')).to_csv(OUT/'coverage.csv')
 trials=[]
 for i,cfg in enumerate(configs):
  v,a=walk(panel,cfg,'2019-01-01','2022-12-31');v=v.loc[v.label_end<=pd.Timestamp('2022-12-31')]
  entry=dict(id=i,config=cfg,metrics=metrics(v.target,v.score));trials.append(entry)
  (OUT/'validation.json').write_text(json.dumps(trials,indent=2));(OUT/f'validation_boundaries_{i}.json').write_text(json.dumps(a,indent=2));print('VALIDATION',entry,flush=True)
 # Lock one leaf model, one kernel model and the previous CatBoost for fair family comparison.
 selected={family:max([r for r in trials if r['config']['family']==family],key=lambda r:(r['metrics']['balanced_accuracy'],r['metrics']['auc'],-r['metrics']['brier'])) for family in ['leaves','kernel','catboost']}
 (OUT/'locked_before_evaluation.json').write_text(json.dumps(selected,indent=2))
 results={}
 for family,entry in selected.items():
  te,a=walk(panel,entry['config'],'2023-01-01','2026-12-31');te.to_csv(OUT/f'predictions_{family}.csv',index=False)
  (OUT/f'test_boundaries_{family}.json').write_text(json.dumps(a,indent=2))
  results[family]=dict(selected=entry,metrics=metrics(te.target,te.score),prior=metrics(te.target,te.prior),always_up_accuracy=float(te.target.mean()),per_year={str(y):metrics(g.target,g.score) for y,g in te.groupby(te.date.dt.year)})
  print('TEST',family,results[family]['metrics'],flush=True)
 (OUT/'results.json').write_text(json.dumps(dict(families=results,production_eligible=False),indent=2))
 print('DONE',flush=True)
if __name__=='__main__':run()

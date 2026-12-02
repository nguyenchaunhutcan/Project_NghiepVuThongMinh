"""Eight-feature admin model retraining, isolated from production artifacts."""
import json
from pathlib import Path
import pandas as pd
import numpy as np
import experiment_stock_dnse_walkforward as research
from train_admin_stock_direction import FEATURES
from train_stock_direction_v2 import metrics, export_onnx, sample_weights
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from lightgbm import LGBMClassifier
from equity_data import digest

out=Path('ml/reports/admin_retrain_20261026')
out.mkdir(parents=True,exist_ok=False)
snapshot=Path('ml/data/research/vn30_2006_20261023')
configs=[dict(family=f,years=y,volume=False) for f in ['logistic','lgbm'] for y in [2,5,10]]
research.save(out/'protocol.json',dict(features=FEATURES,configs=configs,source_sha256=digest(__file__),validation='2019–2022; labels mature by 2022-12-31',evaluation='2023–2026 retrospective, previously inspected years',selection='Validation balanced accuracy then AUC',refit='Quarterly, label_end strictly before boundary',limitations=['Unverified corporate actions','Current basket survivorship','Correlated stocks and overlapping labels']))
panel,calendar=research.prepare(snapshot,out)
# Reuse audited source preparation and purged quarterly evaluation with the exact Java feature order.
research.FEATURES=FEATURES
trials=[]
for cfg in configs:
 rows,audit=research.walk(panel,cfg,'2019-01-01','2022-12-31')
 rows=rows.loc[rows.label_end<=pd.Timestamp('2022-12-31')]
 entry=dict(config=cfg,metrics=metrics(rows.target,rows.score));trials.append(entry)
 print('VALIDATION',entry,flush=True)
winner=max(trials,key=lambda r:(r['metrics']['balanced_accuracy'],r['metrics']['auc']))
research.save(out/'locked_before_evaluation.json',dict(winner=winner,trials=trials))
rows,audit=research.walk(panel,winner['config'],'2023-01-01','2026-12-31')
rows.to_csv(out/'predictions.csv',index=False);research.save(out/'train_boundaries.json',audit)
# Retrain original 8-feature unbalanced logistic algorithm at each identical boundary.
old=[]
for item in audit:
 boundary=item['boundary'];tr=panel.loc[panel.label_end<boundary]
 te=panel.loc[panel.date.between(boundary,boundary+pd.offsets.QuarterEnd())].copy()
 model=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1000,random_state=42))
 model.fit(tr[FEATURES].to_numpy(np.float32),tr.target.astype(int),logisticregression__sample_weight=sample_weights(tr))
 te['score']=model.predict_proba(te[FEATURES].to_numpy(np.float32))[:,1];old.append(te)
old=pd.concat(old);assert len(old)==len(rows)
result=dict(selected=winner,model=metrics(rows.target,rows.score),old_algorithm=metrics(old.target,old.score),train_prior=metrics(rows.target,rows.train_prior),always_up_accuracy=float(rows.target.mean()),per_year={str(y):metrics(g.target,g.score) for y,g in rows.groupby(rows.date.dt.year)},per_ticker={t:metrics(g.target,g.score) for t,g in rows.groupby('ticker')},production_eligible=False)
cfg=winner['config'];tr=panel.loc[panel.date>=panel.date.max()-pd.DateOffset(years=cfg['years'])]
if cfg['family']=='logistic':
 final=make_pipeline(StandardScaler(),LogisticRegression(C=.1,class_weight='balanced',max_iter=1200,random_state=42));kw={'logisticregression__sample_weight':sample_weights(tr)}
else:
 final=LGBMClassifier(n_estimators=100,num_leaves=7,learning_rate=.035,min_child_samples=150,reg_lambda=20,class_weight='balanced',n_jobs=2,verbosity=-1,random_state=42,deterministic=True,force_col_wise=True);kw={'sample_weight':sample_weights(tr)}
final.fit(tr[FEATURES].to_numpy(np.float32),tr.target.astype(int),**kw)
result['onnx_max_abs_error']=export_onnx(final,FEATURES,out/'candidate.onnx',panel.tail(1000))
research.save(out/'results.json',result)
print('RESULT',json.dumps(result),flush=True)

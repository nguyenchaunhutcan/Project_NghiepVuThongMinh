"""Isolated 20-session close-direction classifier. Does not touch market-regime models."""
import argparse,json,hashlib
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score,accuracy_score,brier_score_loss
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType
import onnxruntime as ort
from equity_data import load_snapshot,digest
FEATURES=['ret5','ret20','ret60','vol20','drawdown60','market20','relative20','ma20']
def features(c,m):
 r=c.pct_change(fill_method=None)
 return pd.DataFrame(dict(ret5=c/c.shift(5)-1,ret20=c/c.shift(20)-1,ret60=c/c.shift(60)-1,
  vol20=r.rolling(20).std(),drawdown60=c/c.rolling(60).max()-1,market20=m/m.shift(20)-1,
  relative20=(c/c.shift(20)-1)-(m/m.shift(20)-1),ma20=c/c.rolling(20).mean()-1))
def train(snapshot,output):
 output=Path(output);output.mkdir(parents=True,exist_ok=False)
 frames,manifest=load_snapshot(snapshot)
 market=frames['VNINDEX'];market=market.loc[(market.index.day_of_week<5)&(market.Close>0)&(market.Volume>0)]
 rows=[]
 for ticker,f in frames.items():
  if ticker=='VNINDEX':continue
  c=f.Close.reindex(market.index).where(lambda s:s>0)
  jumps=c.pct_change(fill_method=None).abs()>.2
  c=c.where(~jumps)
  x=features(c,market.Close);x['ticker']=ticker;x['date']=x.index
  x['label_end']=pd.Series(x.index,index=x.index).shift(-20)
  future=c.shift(-20)/c-1
  complete=c.notna().iloc[::-1].rolling(21,min_periods=21).sum().iloc[::-1].eq(21)
  x['target']=(future>0).astype(float).where(future.notna()&complete)
  rows.append(x.loc[np.isfinite(x[FEATURES]).all(axis=1)])
 panel=pd.concat(rows).sort_values(['date','ticker']);labeled=panel.dropna(subset=['target'])
 boundary=pd.Timestamp('2025-01-01')
 tr=labeled.loc[(labeled.date<boundary)&(labeled.label_end<boundary)]
 te=labeled.loc[labeled.date>=boundary]
 assert tr.label_end.max()<te.date.min()
 def fit(data):
  model=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1000,random_state=42))
  # Each session has equal total weight regardless of the number of available securities.
  w=1/data.groupby('date').date.transform('size').to_numpy();w*=len(w)/w.sum()
  return model.fit(data[FEATURES].to_numpy(dtype=np.float32),data.target.astype(int),logisticregression__sample_weight=w)
 model=fit(tr);p=model.predict_proba(te[FEATURES].to_numpy(dtype=np.float32))[:,1];y=te.target.to_numpy()
 baseline=float(tr.target.mean());metrics=dict(auc=float(roc_auc_score(y,p)),accuracy=float(accuracy_score(y,p>=.5)),
  majority_accuracy=float(accuracy_score(y,np.full(len(y),baseline>=.5))),brier=float(brier_score_loss(y,p)),
  constant_brier=float(brier_score_loss(y,np.full(len(y),baseline))),test_rows=len(te),train_rows=len(tr),
  test_start=str(te.date.min().date()),test_end=str(te.date.max().date()),last_train_label=str(tr.label_end.max().date()))
 model=fit(labeled)
 onnx=convert_sklearn(model,initial_types=[('features',FloatTensorType([None,len(FEATURES)]))],options={id(model.steps[-1][1]):{'zipmap':False}},target_opset=15)
 raw=onnx.SerializeToString();(output/'direction.onnx').write_bytes(raw)
 session=ort.InferenceSession(raw,providers=['CPUExecutionProvider']);sample=panel[FEATURES].tail(100).to_numpy(dtype=np.float32)
 expected=model.predict_proba(sample)[:,1];actual=session.run(None,{'features':sample})[1][:,1]
 parity=float(np.max(np.abs(expected-actual)));assert parity<1e-5
 contract=dict(schema_version=1,model_version='admin-close-direction-v1',horizon_sessions=20,features=FEATURES,
  label='Close(t+20) > Close(t), without fees; not a trading recommendation',trained_at=datetime.now(timezone.utc).isoformat(),
  data_through=str(panel.date.max().date()),last_training_label=str(labeled.label_end.max().date()),
  model_sha256=hashlib.sha256(raw).hexdigest(),snapshot_sha256=digest(Path(snapshot)/'manifest.json'),
  tickers=sorted(panel.ticker.unique().tolist()),metrics=metrics,onnx_max_abs_error=parity,
  limitations=['Unverified provider price adjustments','Fixed current universe survivorship bias','Overlapping 20-session labels; row count is not independent sample size','Historical test is not a blind forward test','Uncalibrated model score is not confidence or guaranteed probability'])
 dates=market.index[-61:]
 seed=dict(dates=[str(d.date()) for d in dates],market_closes=market.Close.reindex(dates).to_list(),
  closes={t:[float(v) if np.isfinite(v) else None for v in frames[t].Close.reindex(dates)] for t in contract['tickers']})
 (output/'close-history.json').write_text(json.dumps(seed,allow_nan=False)+'\n')
 contract['seed_sha256']=digest(output/'close-history.json')
 (output/'contract.json').write_text(json.dumps(contract,indent=2)+'\n')
 latest=panel.loc[panel.date.eq(panel.date.max())].iloc[0]
 (output/'parity.json').write_text(json.dumps(dict(closes=frames[latest.ticker].Close.reindex(market.index).tail(61).to_list(),market_closes=market.Close.tail(61).to_list(),features=latest[FEATURES].to_list(),up_score=float(model.predict_proba(latest[FEATURES].to_numpy(dtype=np.float32).reshape(1,-1))[0,1])))+'\n')
 print(json.dumps(metrics));print('ONNX parity max error:',parity)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--snapshot',required=True);p.add_argument('--output',required=True);a=p.parse_args();train(a.snapshot,a.output)

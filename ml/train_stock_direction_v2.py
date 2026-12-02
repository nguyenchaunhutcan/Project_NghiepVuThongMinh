"""Chronological pooled VN30 direction research; never publishes into the running app."""
import argparse,json,hashlib,time,platform
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score,balanced_accuracy_score,roc_auc_score,brier_score_loss,log_loss,f1_score,confusion_matrix
from lightgbm import LGBMClassifier
from catboost import CatBoostClassifier
from collect_vn30_long_history import STOCKS,INDEXES,sha,save
BASE=['ret5','ret20','ret60','vol20','drawdown60','market20','relative20','ma20']
FEATURES=BASE+['ret1','ret10','ret120','ret250','ma60','ma200','vol5','vol60','vol_ratio','rsi14','drawdown20','market60','market120','marketvol20','relative60','relative120','vn30ret20','vn30ret60','vn30vol20','relative_vn30','has120','has250','has200','vn30_available']
CONFIGS=[dict(family=f,years=y) for y in [0,10,5] for f in ['old_logistic','rich_logistic','lgbm7','lgbm15','catboost4']]
FOLDS=[('2019-01-01','2020-12-31'),('2021-01-01','2022-12-31')]

def load(folder):
 p=Path(folder);m=json.loads((p/'manifest.json').read_text());frames={};events=[];audits={}
 for ticker in STOCKS+INDEXES:
  file=p/f'{ticker}.csv'
  if sha(file)!=m['csv_sha256'][ticker]:raise ValueError('Changed snapshot '+ticker)
  f=pd.read_csv(file,parse_dates=['Date']).set_index('Date').sort_index()
  raw=p/'sources'/f'dnse_{ticker}.json';cross=json.loads((p/'crosscheck.json').read_text())['per_ticker'][ticker]
  if sha(raw)!=cross['response_sha256']:raise ValueError('Changed second source')
  x=json.loads(raw.read_text());s=pd.DataFrame({'Date':pd.to_datetime(x['t'],unit='s',utc=True).tz_convert('Asia/Ho_Chi_Minh').tz_localize(None).normalize(),'Close':np.asarray(x['c'])*(1 if ticker in INDEXES else 1000)}).drop_duplicates()
  s=s.loc[~s.Date.duplicated(keep=False)].set_index('Date').sort_index()
  j=pd.DataFrame(dict(primary=f.Close.pct_change(fill_method=None),secondary=s.Close.pct_change(fill_method=None),prev_primary=pd.Series(f.index,index=f.index).shift(),prev_secondary=pd.Series(s.index,index=s.index).shift())).dropna()
  j=j.loc[j.prev_primary.eq(j.prev_secondary)];bad=j.index[(j.primary-j.secondary).abs()>.005]
  jumps=f.index[f.Close.pct_change(fill_method=None).abs()>.2]
  invalid=f.index[(f.Volume<=0)|~np.isfinite(f.Close)|(f.Close<=0)]
  excluded=bad.union(jumps).union(invalid)
  for day in excluded:events.append(dict(ticker=ticker,date=str(day.date()),cross_source_return_conflict=bool(day in bad),jump_over_20pct=bool(day in jumps),nontraded_or_invalid=bool(day in invalid)))
  f['valid']=~f.index.isin(excluded);frames[ticker]=f
  audits[ticker]=dict(raw_rows=len(f),first=str(f.index.min().date()),last=str(f.index.max().date()),return_conflict_days=len(bad),jump_days=len(jumps),invalid_or_zero_volume=len(invalid),quarantined_days=len(excluded))
 return frames,events,audits

def optional(value,ready):return value.where(ready,0.).fillna(0.)
def panel_from(frames,tickers=None):
 market=frames['VNINDEX'];calendar=market.index # never remove a session to compress the 20-session horizon
 m=market.Close.where(market.valid);mr=m.pct_change(fill_method=None);v=frames['VN30'].reindex(calendar);vclose=v.Close.where(v.valid.fillna(False));vr=vclose.pct_change(fill_method=None)
 rows=[]
 for ticker in (STOCKS if tickers is None else tickers):
  f=frames[ticker].reindex(calendar);valid=f.valid.fillna(False)&f.Close.notna();c=f.Close.where(valid);r=c.pct_change(fill_method=None)
  short=valid.rolling(61,min_periods=61).sum().eq(61)
  market_short=market.valid.rolling(61,min_periods=61).sum().eq(61)
  h120=valid.rolling(121,min_periods=121).sum().eq(121);h250=valid.rolling(251,min_periods=251).sum().eq(251);h200=valid.rolling(200,min_periods=200).sum().eq(200)
  mh120=market.valid.rolling(121,min_periods=121).sum().eq(121);vready=v.valid.fillna(False).rolling(61,min_periods=61).sum().eq(61)
  a=pd.DataFrame(index=calendar)
  for lag in [1,5,10,20,60]:a[f'ret{lag}']=c/c.shift(lag)-1
  a['ret120']=optional(c/c.shift(120)-1,h120);a['ret250']=optional(c/c.shift(250)-1,h250)
  for w in [20,60]:a[f'ma{w}']=c/c.rolling(w).mean()-1
  a['ma200']=optional(c/c.rolling(200).mean()-1,h200)
  for w in [5,20,60]:a[f'vol{w}']=r.rolling(w).std()
  a['vol_ratio']=a.vol5/a.vol60.clip(lower=1e-5)
  gains=r.clip(lower=0).rolling(14).mean();loss=(-r.clip(upper=0)).rolling(14).mean();a['rsi14']=gains/(gains+loss).clip(lower=1e-10)
  for w in [20,60]:a[f'drawdown{w}']=c/c.rolling(w).max()-1
  for w in [20,60]:a[f'market{w}']=m/m.shift(w)-1
  a['market120']=optional(m/m.shift(120)-1,mh120);a['marketvol20']=mr.rolling(20).std()
  for w in [20,60]:a[f'relative{w}']=a[f'ret{w}']-a[f'market{w}']
  a['relative120']=optional(a.ret120-a.market120,h120&mh120)
  for w in [20,60]:a[f'vn30ret{w}']=optional(vclose/vclose.shift(w)-1,vready)
  a['vn30vol20']=optional(vr.rolling(20).std(),vready);a['relative_vn30']=optional(a.ret20-a.vn30ret20,vready)
  a['has120']=h120.astype(float);a['has250']=h250.astype(float);a['has200']=h200.astype(float);a['vn30_available']=vready.astype(float)
  future=c.shift(-20)/c-1;path=valid.iloc[::-1].rolling(21,min_periods=21).sum().iloc[::-1].eq(21)
  a['target']=(future>0).astype(float).where(path&future.notna());a['future_return']=future.where(path)
  a['date']=calendar;a['label_end']=pd.Series(calendar,index=calendar).shift(-20);a['ticker']=ticker
  ready=short&market_short&np.isfinite(a[FEATURES]).all(axis=1)
  rows.append(a.loc[ready].copy())
 p=pd.concat(rows,ignore_index=True).sort_values(['date','ticker']).reset_index(drop=True)
 assert not p.duplicated(['date','ticker']).any()
 return p,calendar

def sample_weights(data):
 w=1/data.groupby('date').date.transform('size').to_numpy();return w*len(w)/w.sum()
def fit(data,config):
 names=BASE if config['family']=='old_logistic' else FEATURES;x=data[names].to_numpy(dtype=np.float32);y=data.target.astype(int);w=sample_weights(data)
 family=config['family']
 if 'logistic' in family:
  model=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1500,random_state=42,class_weight=None if family=='old_logistic' else 'balanced'))
  model.fit(x,y,logisticregression__sample_weight=w)
 elif family.startswith('lgbm'):
  model=LGBMClassifier(n_estimators=180,learning_rate=.03,num_leaves=7 if family=='lgbm7' else 15,min_child_samples=150,reg_lambda=20.,random_state=42,n_jobs=2,verbosity=-1,deterministic=True,force_col_wise=True,class_weight='balanced')
  model.fit(x,y,sample_weight=w)
 else:
  model=CatBoostClassifier(iterations=220,depth=4,learning_rate=.04,l2_leaf_reg=20,loss_function='Logloss',random_seed=42,thread_count=2,verbose=False,allow_writing_files=False,auto_class_weights='Balanced')
  model.fit(x,y,sample_weight=w)
 return model,names

def training_slice(panel,boundary,years):
 boundary=pd.Timestamp(boundary);tr=panel.loc[(panel.date<boundary)&(panel.label_end<boundary)&panel.target.notna()].copy()
 if years:tr=tr.loc[tr.date>=boundary-pd.DateOffset(years=years)]
 if len(tr)<500 or tr.target.nunique()<2:raise ValueError('Insufficient training data')
 assert tr.label_end.max()<boundary
 return tr

def metrics(y,p):
 y=np.asarray(y).astype(int);p=np.clip(np.asarray(p,dtype=float),1e-7,1-1e-7);pred=(p>=.5).astype(int);cm=confusion_matrix(y,pred,labels=[0,1]);tn,fp,fn,tp=cm.ravel();n=len(y)
 return dict(rows=n,accuracy=float(accuracy_score(y,pred)),balanced_accuracy=float(balanced_accuracy_score(y,pred)),macro_f1=float(f1_score(y,pred,average='macro',labels=[0,1],zero_division=0)),auc=float(roc_auc_score(y,p)) if len(np.unique(y))==2 else None,brier=float(brier_score_loss(y,p)),log_loss=float(log_loss(y,p,labels=[0,1])),actual_up_rate=float(y.mean()),predicted_up_rate=float(pred.mean()),down_recall=float(tn/max(1,tn+fp)),up_recall=float(tp/max(1,tp+fn)),confusion_matrix=cm.tolist(),unclear_rate_45_55=float(((p>.45)&(p<.55)).mean()),directional_predictions_evaluated=n)

def predict(model,names,data):return model.predict_proba(data[names].to_numpy(dtype=np.float32))[:,1]
def key(config):return config['family']+'_'+('all' if not config['years'] else str(config['years'])+'y')
def calibrate_fit(oof):
 # Fit only on past out-of-fold validation predictions; never on holdout labels.
 x=np.log(np.clip(oof.score.to_numpy(),1e-5,1-1e-5)/np.clip(1-oof.score.to_numpy(),1e-5,1-1e-5)).reshape(-1,1)
 model=LogisticRegression(C=1.,max_iter=1000);model.fit(x,oof.target.astype(int),sample_weight=sample_weights(oof));return model

def calibrated(model,p):
 p=np.clip(p,1e-5,1-1e-5);return model.predict_proba(np.log(p/(1-p)).reshape(-1,1))[:,1]

def export_onnx(model,names,output,probe):
 if isinstance(model,LGBMClassifier):
  import onnxmltools
  from onnxmltools.convert.common.data_types import FloatTensorType
  graph=onnxmltools.convert_lightgbm(model,initial_types=[('features',FloatTensorType([None,len(names)]))],target_opset=15,zipmap=False)
 elif isinstance(model,CatBoostClassifier):
  model.save_model(str(output),format='onnx');graph=None
 else:
  from skl2onnx import convert_sklearn
  from skl2onnx.common.data_types import FloatTensorType
  graph=convert_sklearn(model,initial_types=[('features',FloatTensorType([None,len(names)]))],options={id(model.steps[-1][1]):{'zipmap':False}},target_opset=15)
 if graph is not None:output.write_bytes(graph.SerializeToString())
 import onnxruntime as ort
 options=ort.SessionOptions();options.intra_op_num_threads=1;options.inter_op_num_threads=1
 session=ort.InferenceSession(str(output),sess_options=options,providers=['CPUExecutionProvider']);x=probe[names].to_numpy(dtype=np.float32);raw=session.run(None,{session.get_inputs()[0].name:x})[1]
 if isinstance(raw,list):actual=np.array([r[1] for r in raw])
 else:actual=raw[:,1]
 expected=model.predict_proba(x)[:,1];delta=float(np.max(np.abs(expected-actual)));assert delta<1e-4
 return delta

def run(snapshot,output):
 output=Path(output);output.mkdir(parents=True,exist_ok=True)
 if (output/'protocol.json').exists():raise ValueError('Refuse overwriting a registered experiment')
 protocol=dict(registered_at=datetime.now(timezone.utc).isoformat(),source_sha256=sha(__file__),snapshot_sha256=sha(Path(snapshot)/'manifest.json'),stocks=STOCKS,indexes_context_only=INDEXES,
 label='Close(t+20)>Close(t); unchanged is class 0; no fees',features=FEATURES,base_features=BASE,candidates=CONFIGS,validation_folds=FOLDS,
 training_end='2018-12-31 initially, expanding for later validation blocks',holdout_start='2023-01-01',holdout_end='latest mature label',
 selection='Mean validation balanced accuracy, then AUC, then lower Brier; no holdout-based selection',
 cleaning='Keep primary source unchanged; quarantine daily return disagreements >0.005 on matching date pairs, >20% jumps, nontraded/invalid bars. Require 61 valid past sessions and 21 valid label-path sessions. Optional long/VN30 features zero+availability flag, never invented prices.',
 evaluation='All rows get binary direction at .5. Unclear .45-.55 is a separate diagnostic and never increases accuracy. Report pooled/per-code/per-year and every 20th session.',
 calibration='Platt map from winner validation OOF only; raw and calibrated scores both reported',
 limitations=['Current basket survivorship','Unverified adjustment conventions, only conservative cross-source disagreement exclusion','Pre-2012 source-only history','Test years already inspected in earlier research; historical holdout is not a blind forward test','Overlapping labels and correlated stocks'])
 save(output/'protocol.json',protocol);frames,events,audits=load(snapshot);pd.DataFrame(events).to_csv(output/'quarantined_sessions.csv',index=False);save(output/'data_audit.json',audits)
 panel,calendar=panel_from(frames);panel=panel.loc[panel.target.notna()].copy()
 panel.groupby('ticker').agg(rows=('date','size'),first=('date','min'),last=('date','max')).to_csv(output/'sample_coverage.csv')
 save(output/'panel_summary.json',dict(rows=len(panel),dates=int(panel.date.nunique()),first=str(panel.date.min().date()),last=str(panel.date.max().date()),stocks=int(panel.ticker.nunique()),quarantined_events=len(events)))
 print('PANEL',len(panel),'rows',panel.date.min(),panel.date.max(),panel.ticker.nunique(),'stocks',flush=True)
 leaderboard=[];oofs={}
 for config in CONFIGS:
  parts=[];folds=[];started=time.time()
  for start,end in FOLDS:
   tr=training_slice(panel,start,config['years']);te=panel.loc[panel.date.between(start,end)].copy();model,names=fit(tr,config);score=predict(model,names,te)
   frame=te[['date','ticker','target']].copy();frame['score']=score;parts.append(frame)
   folds.append(dict(start=start,end=end,train_rows=len(tr),train_first=str(tr.date.min().date()),last_train_label=str(tr.label_end.max().date()),**metrics(te.target,score)))
  oof=pd.concat(parts);oofs[key(config)]=oof
  record=dict(key=key(config),config=config,folds=folds,mean_balanced_accuracy=float(np.mean([f['balanced_accuracy'] for f in folds])),mean_auc=float(np.mean([f['auc'] for f in folds])),mean_brier=float(np.mean([f['brier'] for f in folds])),seconds=time.time()-started)
  leaderboard.append(record);save(output/'validation.json',leaderboard)
  print('VALIDATION',record['key'],'balanced',round(record['mean_balanced_accuracy'],4),'AUC',round(record['mean_auc'],4),'sec',round(record['seconds'],1),flush=True)
 leaderboard.sort(key=lambda a:(a['mean_balanced_accuracy'],a['mean_auc'],-a['mean_brier']),reverse=True);winner=leaderboard[0];save(output/'selected_before_holdout.json',winner)
 config=winner['config'];tr=training_slice(panel,'2023-01-01',config['years']);te=panel.loc[panel.date>=pd.Timestamp('2023-01-01')].copy()
 model,names=fit(tr,config);raw=predict(model,names,te);calibrator=calibrate_fit(oofs[winner['key']]);score=calibrated(calibrator,raw)
 te['raw_score']=raw;te['score']=score
 global_rate=float(tr.target.mean());per_rates=tr.groupby('ticker').target.mean();base_per=te.ticker.map(per_rates).fillna(global_rate).to_numpy();momentum=(te.ret20>=0).astype(float).to_numpy()
 te['global_baseline']=global_rate;te['ticker_baseline']=base_per;te['momentum_baseline']=momentum
 result=dict(selected=winner,holdout=metrics(te.target,score),holdout_raw=metrics(te.target,raw),global_majority=metrics(te.target,np.full(len(te),global_rate)),ticker_majority=metrics(te.target,base_per),momentum20=metrics(te.target,momentum),always_up=metrics(te.target,np.ones(len(te))*.999),always_down=metrics(te.target,np.ones(len(te))*.001),train_rows=len(tr),train_first=str(tr.date.min().date()),last_train_label=str(tr.label_end.max().date()),test_first=str(te.date.min().date()),test_last=str(te.date.max().date()),per_year={},per_ticker={})
 # Retrain the original 8-feature algorithm on the same long history with identical purge.
 baseline_tr=training_slice(panel,'2023-01-01',0);old,old_names=fit(baseline_tr,dict(family='old_logistic',years=0));result['old_algorithm_long_history']=metrics(te.target,predict(old,old_names,te))
 for year,g in te.groupby(te.date.dt.year):result['per_year'][str(year)]=dict(model=metrics(g.target,g.score),baseline=metrics(g.target,g.ticker_baseline))
 for ticker,g in te.groupby('ticker'):result['per_ticker'][ticker]=dict(model=metrics(g.target,g.score),baseline=metrics(g.target,g.ticker_baseline),first=str(g.date.min().date()),last=str(g.date.max().date()))
 # Compare the validation-selected candidate from each history length, without choosing again on holdout.
 result['history_comparison']={}
 for years in [0,10,5]:
  entry=next(r for r in leaderboard if r['config']['years']==years);cfg=entry['config'];tm,fn=fit(training_slice(panel,'2023-01-01',years),cfg);rs=predict(tm,fn,te);ca=calibrate_fit(oofs[entry['key']]);result['history_comparison'][str(years)]=dict(selected_on_validation=entry['key'],metrics=metrics(te.target,calibrated(ca,rs)))
 chosen_dates=set(sorted(te.date.unique())[::20]);nonoverlap=te.loc[te.date.isin(chosen_dates)];result['nonoverlap_20_sessions']=metrics(nonoverlap.target,nonoverlap.score)
 # Dates remain grouped when drawing 20-session blocks; not row-wise iid bootstrap.
 rng=np.random.default_rng(42);days=sorted(te.date.unique());groups={d:g for d,g in te.groupby('date')};bootstrap=[]
 for _ in range(100):
  sampled=[]
  for j in range((len(days)+19)//20):
   offset=int(rng.integers(0,max(1,len(days)-19)));sampled.extend(days[offset:offset+20])
  b=pd.concat([groups[d] for d in sampled]);bootstrap.append(balanced_accuracy_score(b.target,(b.score>=.5).astype(int)))
 result['balanced_accuracy_block_bootstrap_95pct']=[float(v) for v in np.quantile(bootstrap,[.025,.975])]
 h=result['holdout'];baseline=max(result['global_majority']['accuracy'],result['ticker_majority']['accuracy'])
 checks=dict(auc_at_least_055=h['auc']>=.55,balanced_accuracy_at_least_052=h['balanced_accuracy']>=.52,accuracy_beats_majorities=h['accuracy']>baseline,brier_beats_constant=h['brier']<result['global_majority']['brier'],both_class_recalls_at_least_045=min(h['up_recall'],h['down_recall'])>=.45,bootstrap_lower_above_half=result['balanced_accuracy_block_bootstrap_95pct'][0]>.5)
 result['quality_gate']=dict(checks=checks,passed=all(checks.values()),production_approved=False,reason='Offline research; source-adjustment and survivorship limitations remain even if statistical checks pass')
 te[['date','ticker','target','label_end','future_return','raw_score','score','global_baseline','ticker_baseline','momentum_baseline']].to_csv(output/'holdout_predictions.csv',index=False)
 pd.DataFrame([dict(ticker=t,**v['model']) for t,v in result['per_ticker'].items()]).to_csv(output/'per_ticker.csv',index=False)
 save(output/'results.json',result);print('HOLDOUT',json.dumps(h),flush=True);print('QUALITY',checks,flush=True)
 # Fit a final research artifact on observed mature labels, never copy it into backend resources.
 final_data=training_slice(panel,panel.label_end.max()+pd.Timedelta(days=1),config['years']);final,fn=fit(final_data,config)
 parity=export_onnx(final,fn,output/'candidate.onnx',te.tail(256))
 contract=dict(mode='OFFLINE_RESEARCH_ONLY',model_sha256=sha(output/'candidate.onnx'),snapshot_sha256=protocol['snapshot_sha256'],features=fn,horizon_sessions=20,config=config,trained_feature_end=str(final_data.date.max().date()),trained_label_end=str(final_data.label_end.max().date()),
  platt_coefficient=float(calibrator.coef_[0,0]),platt_intercept=float(calibrator.intercept_[0]),onnx_max_abs_error=parity,quality_gate=result['quality_gate'],production_eligible=False,requires_new_serving_feature_contract=True)
 save(output/'contract.json',contract);print('EXPORTED',parity,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--snapshot',required=True);p.add_argument('--output',required=True);a=p.parse_args();run(a.snapshot,a.output)

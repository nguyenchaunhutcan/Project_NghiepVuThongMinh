"""Offline pairwise cross-sectional ranking experiment. Never deploys models."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
import pandas as pd
from lightgbm import LGBMRanker,LGBMRegressor
from stock_regime_transfer_features import FULL_NAMES,load_verified_frames,assemble_panel
from train_stock_direction_v2 import sample_weights

ARMS=['lambdarank','rank_regression','excess_regression']
PARAMS=dict(n_estimators=100,num_leaves=7,max_depth=3,min_child_samples=100,learning_rate=.035,reg_lambda=20,colsample_bytree=.8,random_state=42,n_jobs=1,verbosity=-1,deterministic=True,force_col_wise=True)

def save(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,default=str)+'\n')
def summarize(daily):
 return dict(dates=len(daily),rank_ic=float(daily.ic.mean()),top5_excess=float(daily.top_excess.mean()),top5_absolute=float(daily.top_return.mean()),top_minus_bottom=float(daily.spread.mean()),top_beats_universe_rate=float((daily.top_excess>0).mean()),top_positive_rate=float((daily.top_return>0).mean()))
def daily_metrics(rows):
 result=[]
 for day,g in rows.groupby('date',sort=True):
  g=g.sort_values(['score','ticker'],ascending=[False,True]);top=g.head(5);bottom=g.tail(5)
  a=g.score.rank().to_numpy();b=g.future_return.rank().to_numpy();ic=float(np.corrcoef(a,b)[0,1]) if np.std(a)>0 and np.std(b)>0 else 0.
  result.append(dict(date=day,n=len(g),ic=ic,top_return=top.future_return.mean(),top_excess=top.future_return.mean()-g.future_return.mean(),spread=top.future_return.mean()-bottom.future_return.mean()))
 return pd.DataFrame(result)
def intervals(daily):
 result={}
 for block in [20,60]:
  rng=np.random.default_rng(42+block);values=[];a=daily[['ic','top_excess','spread']].to_numpy();n=len(a)
  for _ in range(1000):
   starts=rng.integers(n,size=int(np.ceil(n/block)));ix=np.concatenate([(s+np.arange(block))%n for s in starts])[:n];values.append(a[ix].mean(axis=0))
  qs=np.quantile(values,[.025,.975],axis=0);result[str(block)]={k:qs[:,i].tolist() for i,k in enumerate(['ic','top_excess','spread'])}
 return result

def run(snapshot,out):
 out.mkdir(parents=True,exist_ok=False);root=Path(__file__).resolve().parent
 deps=[Path(__file__),root/'stock_regime_transfer_features.py',root/'train_stock_direction_v2.py',root/'stock_volume_features.py',root/'collect_vn30_long_history.py',snapshot/'crosscheck.json']
 sources={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in deps}
 save(out/'protocol.json',dict(date='2026-10-26',question='Rank same-day stocks by next20-session relative performance, not probability of positive return',prior='equity_v3 already tried rank regression; new test is direct LambdaRank on verified long OHLCV71 features with fixed same-day cohorts and date-block uncertainty',sources=sources,features=FULL_NAMES,params=PARAMS,arms=ARMS,rank_labels='within-date future-return percentile converted to relevance0..4; targets only, no future rank feature',train='past3calendar years, label_end<boundary, six-month refit',selection='2019-2022 mean daily rank IC; lock before2023-2026; no reselect',baselines=['relative20 momentum','negative relative5 reversal','lower vol20'],min_stocks_per_date=10,top_k=5,fees='Not an executable backtest: overlapping20-session forward cohort returns before costs; no compounded NAV claim',limits=['Repeatedly inspected historical evaluation','Current30 survivorship','Unverified adjusted-price basis','Future-valid-label eligibility biases same-day candidate set; not issuance-time portfolio','No deposit rate/fundamental inputs','Selection targets relative strength, not absolute market direction'],production_eligible=False))
 frames,audit=load_verified_frames(snapshot);save(out/'source_audit.json',audit);panel,calendar=assemble_panel(frames)
 panel=panel.loc[panel.groupby('date').ticker.transform('size')>=10].copy()
 panel['rank_target']=panel.groupby('date').future_return.rank(pct=True,method='average');panel['relevance']=np.minimum((panel.rank_target*5).astype(int),4)
 panel['excess_target']=panel.future_return-panel.groupby('date').future_return.transform('mean')
 save(out/'coverage.json',dict(rows=len(panel),tickers=panel.ticker.nunique(),first=panel.date.min(),last=panel.date.max()))
 validation={};evaluation={};outputs={}
 for phase,start,end in [('validation','2019-01-01','2022-12-31'),('evaluation','2023-01-01','2026-12-31')]:
  phase_rows={}
  for arm in ARMS:
   parts=[];boundaries=[]
   for boundary in pd.date_range(start,end,freq='2QS-JAN'):
    test=panel.loc[panel.date.between(boundary,min(boundary+pd.DateOffset(months=6)-pd.Timedelta(days=1),pd.Timestamp(end)))].copy()
    if phase=='validation':test=test.loc[test.label_end<=pd.Timestamp(end)]
    if test.empty:continue
    train=panel.loc[(panel.date<boundary)&(panel.label_end<boundary)&(panel.date>=boundary-pd.DateOffset(years=3))].copy().sort_values(['date','ticker'])
    # Retain complete same-date training groups; never split one day across train/test.
    assert len(train)>800 and train.label_end.max()<boundary
    x=train[FULL_NAMES].to_numpy(np.float32);v=test[FULL_NAMES].to_numpy(np.float32)
    if arm=='lambdarank':
     model=LGBMRanker(objective='lambdarank',label_gain=[0,1,2,3,4],lambdarank_truncation_level=10,**PARAMS)
     model.fit(x,train.relevance,group=train.groupby('date',sort=True).size().to_numpy())
    else:
     model=LGBMRegressor(objective='regression',**PARAMS);target=train.rank_target if arm=='rank_regression' else train.excess_target
     model.fit(x,target,sample_weight=sample_weights(train))
    rows=test[['date','ticker','label_end','future_return','relative20','ret5','vol20']].copy();rows['score']=model.predict(v);parts.append(rows)
    model.booster_.save_model(str(out/f'{phase}_{arm}_{boundary.date()}.txt'))
    boundaries.append(dict(boundary=boundary,max_train_label_end=train.label_end.max(),train_rows=len(train),test_rows=len(test)))
    print(phase,arm,boundary.date(),'complete',flush=True)
   rows=pd.concat(parts,ignore_index=True);rows.to_csv(out/f'{phase}_{arm}_predictions.csv',index=False);save(out/f'{phase}_{arm}_boundaries.json',boundaries)
   phase_rows[arm]=rows;daily=daily_metrics(rows);daily.to_csv(out/f'{phase}_{arm}_daily.csv',index=False)
   stats=dict(overall=summarize(daily),by_year={str(y):summarize(g) for y,g in daily.groupby(daily.date.dt.year)})
   (validation if phase=='validation' else evaluation)[arm]=stats
  ref=phase_rows[ARMS[0]]
  for rows in phase_rows.values():assert rows[['date','ticker','label_end']].equals(ref[['date','ticker','label_end']])
  for arm,column,sign in [('momentum','relative20',1),('reversal','ret5',-1),('low_volatility','vol20',-1)]:
   rows=ref.copy();rows['score']=sign*rows[column];daily=daily_metrics(rows);daily.to_csv(out/f'{phase}_{arm}_daily.csv',index=False)
   stats=dict(overall=summarize(daily),by_year={str(y):summarize(g) for y,g in daily.groupby(daily.date.dt.year)})
   (validation if phase=='validation' else evaluation)[arm]=stats
  outputs[phase]=phase_rows
  if phase=='validation':
   champion=max(ARMS,key=lambda arm:validation[arm]['overall']['rank_ic']);save(out/'locked_before_evaluation.json',dict(champion=champion,validation=validation))
 daily=daily_metrics(outputs['evaluation'][champion]);ci=intervals(daily)
 # Paired daily improvement over the best validation-selected simple baseline.
 base=max(['momentum','reversal','low_volatility'],key=lambda a:validation[a]['overall']['rank_ic'])
 bd=pd.read_csv(out/f'evaluation_{base}_daily.csv',parse_dates=['date']);assert np.array_equal(daily.date.to_numpy(),bd.date.to_numpy())
 delta=daily.copy();delta[['ic','top_excess','spread']]=daily[['ic','top_excess','spread']].to_numpy()-bd[['ic','top_excess','spread']].to_numpy();paired=intervals(delta)
 gates=dict(positive_ic_both_ci=all(v['ic'][0]>0 for v in ci.values()),positive_top_excess_both_ci=all(v['top_excess'][0]>0 for v in ci.values()),beats_locked_baseline_paired_ic=all(v['ic'][0]>0 for v in paired.values()))
 save(out/'report.json',dict(validation=validation,evaluation=evaluation,locked_champion=champion,locked_baseline=base,ci95=ci,paired_ci95_vs_locked_baseline=paired,quality_gates=gates,production_eligible=False))
 assert all(hashlib.sha256(p.read_bytes()).hexdigest()==sources[str(p)] for p in deps)
 save(out/'checksums.json',{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()})
 print('FINISHED',champion,gates,flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--snapshot',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.snapshot,a.output)

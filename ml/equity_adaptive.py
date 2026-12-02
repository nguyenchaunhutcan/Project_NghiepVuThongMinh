"""Pre-registered bounded adaptive ranking comparison. No market-regime writes."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from equity_data import load_snapshot,save_json,digest,ETFS
from equity_v2 import panel_v2
from equity_research import VALIDATION,DEVELOPMENT,purged_train,prediction_metrics
from equity_execution import daily_screen

FEATURES=['rank_'+n for n in ['ret1','ret5','ret10','ret20','ret60','ret120','vol20','volume20','relative20']]+['is_etf']
CONFIGS=[dict(window=w,alpha=a,label=label) for w in [252,504] for a in [10.,100.] for label in ['rank','risk_scaled']]


def prepare(frames):
    p,c,a=panel_v2(frames)
    for n in ['ret1','ret10']:p['rank_'+n]=p.groupby('date')[n].rank(pct=True)
    return p,c,a


def predict(panel,calendar,start,end,config):
    start,end=pd.Timestamp(start),pd.Timestamp(end)
    dates=calendar[(calendar>=start)&(calendar<=end)];parts=[];audits=[]
    for block in range(0,len(dates),20):
        boundary=dates[block];last=dates[min(block+19,len(dates)-1)]
        train=purged_train(panel,boundary);td=sorted(train.date.unique());train=train.loc[train.date>=td[max(0,len(td)-config['window'])]]
        test=panel.loc[panel.date.between(boundary,last)].copy()
        if test.empty:continue
        x=train[FEATURES].to_numpy();model=make_pipeline(StandardScaler(),Ridge(alpha=config['alpha']))
        weights=1/train.groupby('date').date.transform('size').to_numpy();weights*=len(weights)/weights.sum()
        if config['label']=='rank':y=train.groupby('date').target.rank(pct=True).to_numpy()-.5
        else:y=np.clip(train.target.to_numpy()/np.maximum(train.vol20.to_numpy()*np.sqrt(20),.02),-3,3)
        model.fit(x,y,ridge__sample_weight=weights);test['prediction']=model.predict(test[FEATURES].to_numpy());test['split_start']=str(start.date());parts.append(test)
        audits.append(dict(forecast_start=str(boundary.date()),forecast_end=str(last.date()),max_train_label_end=str(train.label_end.max().date()),train_rows=len(train)))
    return pd.concat(parts),audits


def metrics(rows):
    result=prediction_metrics(rows);result.pop('mae',None);result['score_semantics']='ordinal signal, not expected return';return result


def run(snapshot,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    protocol=dict(mode='DEVELOPMENT_ONLY_ADAPTIVE',configs=CONFIGS,validation=VALIDATION,development=DEVELOPMENT,
      script_sha256=digest(__file__),snapshot_sha256=digest(Path(snapshot)/'manifest.json'),refit_sessions=20,
      label_purge='Every training label ends strictly before each forecast block',
      validation_purge='Every selection label matures by validation block end',
      selection='Validation daily rank IC then validation net-cost blend',policy_candidates=[0.,.25,.5,.75],
      source_eligibility='No financial/data certification claimed',market_regime_changed=False)
    save_json(output/'protocol.json',protocol);(output/'source.py').write_bytes(Path(__file__).read_bytes())
    frames,_=load_snapshot(snapshot);p,c,audit=prepare(frames);save_json(output/'coverage.json',audit)
    trials=[];saved={}
    for i,conf in enumerate(CONFIGS):
        rows=[];folds=[];splits=[]
        for start,end in VALIDATION:
            r,a=predict(p,c,start,end,conf);r=r.loc[r.label_end<=pd.Timestamp(end)];rows.append(r);folds.append(metrics(r));splits+=a
        score=float(np.mean([x['rank_ic'] or 0 for x in folds]));trials.append(dict(id=i,config=conf,validation=folds,rank_ic=score));saved[i]=pd.concat(rows)
        save_json(output/'trials.json',trials);save_json(output/f'train_boundaries_{i}.json',splits)
        print('validation',i,conf,round(score,5),flush=True)
    best=max(trials,key=lambda x:x['rank_ic']);save_json(output/'locked_model.json',best)
    policies=[]
    for blend in [0.,.25,.5,.75]:
        s=daily_screen(saved[best['id']],frames,c,blend=blend);policies.append(dict(blend=blend,advantage=s['metrics']['model']['total_return']-s['metrics']['historical']['total_return']))
    policy=max(policies,key=lambda p:p['advantage']);save_json(output/'locked_policy.json',dict(selected=policy,candidates=policies))
    rows=[];folds=[];boundaries=[]
    for start,end in DEVELOPMENT:
        r,b=predict(p,c,start,end,best['config']);rows.append(r);boundaries+=b
        fold=dict(start=start,all=metrics(r),stocks=metrics(r.loc[r.is_etf==0]),etfs=metrics(r.loc[r.is_etf==1]));folds.append(fold);print('development',start,fold['all']['rank_ic'],flush=True)
    r=pd.concat(rows);r.to_csv(output/'predictions.csv',index=False);save_json(output/'training_boundaries.json',boundaries)
    portfolios=[]
    for name,subset in [('full',None),('user_example',['FPT','HPG','TCB','MBB','VNM','E1VFVN30']),('etfs',ETFS)]:
        s=daily_screen(r,frames,c,blend=policy['blend'],subset=subset)
        pd.DataFrame(s.pop('curve')).to_csv(output/f'{name}_nav.csv',index=False);pd.DataFrame(s.pop('trades')).to_csv(output/f'{name}_trades.csv',index=False)
        portfolios.append(dict(scope=name,**s))
    report=dict(status='NOT_APPROVED',production_eligible=False,selected=best,policy=policy,development=folds,portfolio=portfolios,
      failed_gates=['No untouched prospective 20-session labels','Corporate-action and executable price basis unverified'],market_regime_changed=False)
    if policy['blend']==0:report['failed_gates'].append('Validation selected historical policy with zero ML tilt')
    save_json(output/'report.json',report);print('Report',output/'report.json',flush=True)


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--snapshot',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
 a=p.parse_args();run(a.snapshot,a.output)

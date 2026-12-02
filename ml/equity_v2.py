"""Independent v2 per-security research; market-regime assets are read-only/unmodified."""
import argparse
import importlib.metadata
from pathlib import Path
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor,LGBMRanker
from equity_data import UNIVERSE,ETFS,digest,load_snapshot,save_json
from equity_research import VALIDATION,DEVELOPMENT,prediction_metrics,purged_train,block_interval
from equity_execution import daily_screen

BASE_FEATURES=['ret1','ret2','ret5','ret10','ret20','ret60','ret120','ma5','ma20','ma60','ma200',
 'vol5','vol20','vol60','downside20','drawdown20','drawdown120','volume5','volume20','volume60',
 'relative5','relative20','relative60','market5','market20','market60','beta60','corr60','coverage60','quote_age','is_etf']
FEATURES=BASE_FEATURES+['rank_'+n for n in ['ret5','ret20','ret60','ret120','vol20','volume20','relative20']]
CONFIGS=[dict(family='ranker',leaves=leaves,window=window,separate=separate) for leaves in [7,15] for window in [504,1008] for separate in [False,True]]+[
 dict(family='huber',leaves=leaves,window=window,separate=False) for leaves in [7,15] for window in [504,1008]]


def panel_v2(frames):
    market=frames['VNINDEX'];market=market.loc[(market.index.day_of_week<5)&(market.Volume>0)&(market.Close>0)]
    calendar=market.index;mc=market.Close;mr=mc.pct_change(fill_method=None);rows=[];audit={}
    for t in UNIVERSE:
        if t not in frames:
            audit[t]=dict(status='MISSING_FROM_SNAPSHOT')
            continue
        f=frames[t].reindex(calendar); observed=f.Close.gt(0)&f.High.ge(f[['Open','Low','Close']].max(axis=1))&f.Low.le(f[['Open','High','Close']].min(axis=1))
        jumps=f.Close.pct_change(fill_method=None).abs().gt(.20);observed &= ~jumps
        # Explicit as-of-price feature, at most five past sessions. Never a trade price.
        c=f.Close.where(observed).ffill(limit=5);r=c.pct_change(fill_method=None)
        seen=pd.Series(np.arange(len(calendar)),index=calendar).where(observed).ffill()
        age=pd.Series(np.arange(len(calendar)),index=calendar)-seen
        x=pd.DataFrame(index=calendar)
        for n in [1,2,5,10,20,60,120]:x[f'ret{n}']=c/c.shift(n)-1
        for n in [5,20,60,200]:x[f'ma{n}']=c/c.rolling(n,min_periods=max(3,int(n*.95))).mean()-1
        for n in [5,20,60]:x[f'vol{n}']=r.rolling(n,min_periods=max(3,int(n*.95))).std()
        x['downside20']=r.clip(upper=0).pow(2).rolling(20).mean().pow(.5)
        for n in [20,120]:x[f'drawdown{n}']=c/c.rolling(n,min_periods=int(n*.95)).max()-1
        for n in [5,20,60]:x[f'volume{n}']=f.Volume.fillna(0).rolling(n).mean()/f.Volume.fillna(0).rolling(120,min_periods=100).mean()
        for n in [5,20,60]:x[f'market{n}']=mc/mc.shift(n)-1;x[f'relative{n}']=x[f'ret{n}']-x[f'market{n}']
        x['beta60']=r.rolling(60,min_periods=55).cov(mr)/mr.rolling(60,min_periods=55).var()
        x['corr60']=r.rolling(60,min_periods=55).corr(mr)
        x['coverage60']=observed.astype(float).rolling(60).mean();x['quote_age']=age;x['is_etf']=float(t in ETFS)
        # Price labels require genuinely traded entry and exit; no requirement to transact on intermediate days.
        traded=f.Volume.gt(0)&f.Open.gt(0)&observed
        op=f.Open.where(traded)
        x['realized']=op.shift(-21)/op.shift(-1)-1
        x['target']=x.realized-(market.Open.shift(-21)/market.Open.shift(-1)-1)
        x['label_end']=pd.Series(calendar,index=calendar).shift(-21)
        x['entry_date']=pd.Series(calendar,index=calendar).shift(-1)
        x['ticker']=t;x['date']=calendar
        ready=x[BASE_FEATURES].replace([np.inf,-np.inf],np.nan).notna().all(axis=1)&traded&x.coverage60.ge(.95)
        rows.append(x.loc[ready]);audit[t]=dict(feature_rows=int(ready.sum()),labels=int((ready&x.target.notna()).sum()),asof_quote_rows=int((age>0).sum()))
    panel=pd.concat(rows,ignore_index=True).sort_values(['date','ticker']).reset_index(drop=True)
    for n in ['ret5','ret20','ret60','ret120','vol20','volume20','relative20']:
        panel['rank_'+n]=panel.groupby('date')[n].rank(pct=True)
    return panel,calendar,audit


def estimator(config,seed=42):
    common=dict(n_estimators=250,learning_rate=.025,num_leaves=config['leaves'],min_child_samples=120,
      reg_lambda=20,random_state=seed,n_jobs=2,verbosity=-1,deterministic=True,force_col_wise=True)
    return LGBMRanker(**common,label_gain=[0,1,3,7,15]) if config['family']=='ranker' else LGBMRegressor(**common,objective='huber',alpha=.9)


def fit_fold(panel,start,end,config,seed=42):
    tr=purged_train(panel,start);dates=sorted(tr.date.unique());boundary=dates[max(0,len(dates)-config['window'])];tr=tr.loc[tr.date>=boundary]
    te=panel.loc[panel.date.between(pd.Timestamp(start),pd.Timestamp(end))].copy();parts=[]
    for group in ([0.,1.] if config['separate'] else [None]):
        a=tr if group is None else tr.loc[tr.is_etf==group];b=te if group is None else te.loc[te.is_etf==group]
        if b.empty:continue
        if len(a)<100:raise ValueError('Insufficient training data')
        y=a.target.to_numpy();model=estimator(config,seed);weights=1/a.groupby('date').date.transform('size').to_numpy();weights*=len(weights)/weights.sum()
        kw=dict(sample_weight=weights)
        if config['family']=='ranker':
            y=np.minimum(4,np.floor(a.groupby('date').target.rank(pct=True).to_numpy()*5)).astype(int)
            kw['group']=a.groupby('date',sort=True).size().to_numpy()
        else:
            # Train-only robust clipping/scale. A ranking signal, not a calibrated return promise.
            scale=np.maximum(a.vol20.to_numpy()*np.sqrt(20),.02);y=np.clip(y/scale,-3,3)
        model.fit(a[FEATURES].to_numpy(),y,**kw);b=b.copy();b['prediction']=model.predict(b[FEATURES].to_numpy());b['split_start']=start;parts.append(b)
    return pd.concat(parts).sort_values(['date','ticker'])


def run(snapshot,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    frames,manifest=load_snapshot(snapshot)
    protocol=dict(mode='DEVELOPMENT_ONLY_V2',snapshot_sha256=digest(Path(snapshot)/'manifest.json'),script_sha256=digest(__file__),
      features=FEATURES,configs=CONFIGS,validation=VALIDATION,development=DEVELOPMENT,horizon=20,
      changes=['Causal as-of feature marks, never filled execution prices','Same-day cross-sectional ranks','Rolling training windows',
       'Raw ranking output preserved, not forced to zero by return calibration','Daily cash/share settlement ledger'],
      policy_candidates=[0.,.25,.5,.75],selection='Mean date-balanced validation rank IC, then validation after-cost advantage for blend',
      validation_labels='Must mature by each validation end; no selection labels extend into development',
      prior_exposure='All old periods are development; no new independent test claim',production_eligible=False)
    save_json(output/'protocol.json',protocol);(output/'source.py').write_bytes(Path(__file__).read_bytes())
    panel,calendar,audit=panel_v2(frames);save_json(output/'coverage.json',audit)
    trials=[];validation_predictions={}
    for index,config in enumerate(CONFIGS):
        rows=[]
        for start,end in VALIDATION:
            part=fit_fold(panel,start,end,config)
            # Selection may only use outcomes known by this validation block's end.
            rows.append(part.loc[part.label_end<=pd.Timestamp(end)].copy())
        metrics=[prediction_metrics(r) for r in rows];score=float(np.mean([m['rank_ic'] or 0 for m in metrics]))
        trials.append(dict(id=index,config=config,validation=metrics,rank_ic=score));validation_predictions[index]=pd.concat(rows)
        save_json(output/'trials.json',trials);print('validation',index,config,round(score,5),flush=True)
    selected=max(trials,key=lambda r:r['rank_ic']);save_json(output/'locked_model.json',selected)
    policies=[]
    for blend in protocol['policy_candidates']:
        screen=daily_screen(validation_predictions[selected['id']],frames,calendar,blend=blend)
        policies.append(dict(blend=blend,model=screen['metrics']['model'],historical=screen['metrics']['historical'],
          advantage=screen['metrics']['model']['total_return']-screen['metrics']['historical']['total_return']))
    best=max(policies,key=lambda p:p['advantage']);save_json(output/'locked_policy.json',dict(selected=best,candidates=policies))
    rows=[];folds=[]
    for start,end in DEVELOPMENT:
        p=fit_fold(panel,start,end,selected['config']);rows.append(p)
        fold=dict(start=start,all=prediction_metrics(p),stocks=prediction_metrics(p.loc[p.is_etf==0]),etfs=prediction_metrics(p.loc[p.is_etf==1]));folds.append(fold)
        print('development',start,fold['all']['rank_ic'],flush=True)
    p=pd.concat(rows);p.to_csv(output/'predictions.csv',index=False)
    results=[]
    for label,subset in [('full',None),('user_example',['FPT','HPG','TCB','MBB','VNM','E1VFVN30']),('etf_only',ETFS)]:
        for cost in ([1.,1.5,2.] if subset is None else [1.]):
            screen=daily_screen(p,frames,calendar,blend=best['blend'],cost_multiplier=cost,subset=subset)
            pd.DataFrame(screen.pop('curve')).to_csv(output/f'{label}_cost{cost}_nav.csv',index=False)
            pd.DataFrame(screen.pop('trades')).to_csv(output/f'{label}_cost{cost}_trades.csv',index=False)
            results.append(dict(scope=label,cost=cost,**screen))
    sensitivity=[]
    for seed in [7,99]:
        checks=[prediction_metrics(fit_fold(panel,start,end,selected['config'],seed)) for start,end in DEVELOPMENT]
        sensitivity.append(dict(seed=seed,metrics=checks))
    report=dict(status='RESEARCH_NOT_APPROVED',production_eligible=False,selected=selected,policy=best,development=folds,
      portfolio=results,seed_sensitivity=sensitivity,
      gates=['No untouched forward 20-session test','Corporate actions and unadjusted executable prices not certified',
             'Settlement/cost assumptions are a simulation, not exchange execution certification'],
      market_regime_changed=False)
    if best['blend']==0:report['gates'].append('Validation selected no ML tilt: baseline retained')
    save_json(output/'report.json',report)
    export(panel,selected['config'],output)
    print('Report',output/'report.json',flush=True)


def export(panel,config,output):
    import onnxruntime as ort
    import onnxmltools
    from onnxmltools.convert.common.data_types import FloatTensorType
    end=panel.date.max();train=purged_train(panel,end+pd.Timedelta(days=1));dates=sorted(train.date.unique());train=train.loc[train.date>=dates[max(0,len(dates)-config['window'])]]
    artifacts=output/'candidate';artifacts.mkdir();models=[]
    for group in ([0.,1.] if config['separate'] else [None]):
        a=train if group is None else train.loc[train.is_etf==group];model=estimator(config);kwargs={};y=a.target.to_numpy()
        if config['family']=='ranker':y=np.minimum(4,np.floor(a.groupby('date').target.rank(pct=True).to_numpy()*5)).astype(int);kwargs['group']=a.groupby('date').size().to_numpy()
        else:y=np.clip(y/np.maximum(a.vol20.to_numpy()*np.sqrt(20),.02),-3,3)
        weights=1/a.groupby('date').date.transform('size').to_numpy();weights*=len(weights)/weights.sum()
        model.fit(a[FEATURES].to_numpy(),y,sample_weight=weights,**kwargs)
        name='pooled' if group is None else ('stocks' if group==0 else 'etf');path=artifacts/f'{name}.onnx'
        graph=onnxmltools.convert_lightgbm(model,initial_types=[('features',FloatTensorType([None,len(FEATURES)]))],target_opset=15);path.write_bytes(graph.SerializeToString())
        session=ort.InferenceSession(str(path),providers=['CPUExecutionProvider']);sample=a.tail(300).copy();x=sample[FEATURES].to_numpy(dtype=np.float32)
        expected=model.predict(x);actual=np.asarray(session.run(None,{'features':x})[0]).reshape(-1);np.testing.assert_allclose(actual,expected,atol=1e-5,rtol=1e-4)
        fixture=sample[['date','ticker']+FEATURES].copy();fixture['expected_python']=expected;fixture['actual_onnx']=actual;fixture.to_csv(artifacts/f'{name}_parity.csv',index=False)
        models.append(dict(group=name,sha256=digest(path),input_name='features',max_absolute_error=float(np.max(abs(actual-expected)))))
    save_json(artifacts/'contract.json',dict(mode='RESEARCH_ONLY',production_eligible=False,features=FEATURES,models=models,horizon=20,
      score_semantics='ordinal ranking signal; not probability or calibrated return',requires_same_day_universe=True,feature_date=str(end.date()),
      train_label_end=str(train.label_end.max().date()),market_regime_changed=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--snapshot',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();run(a.snapshot,a.output)

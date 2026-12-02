"""Bounded retrospective rolling experiment; isolated from application models."""
import json,hashlib,argparse
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from lightgbm import LGBMClassifier
from train_stock_direction_v2 import load,panel_from,FEATURES,metrics,sample_weights
from stock_volume_features import volume_features,VOLUME_FEATURES
from collect_vn30_long_history import STOCKS

CONFIGS=[dict(family=f,years=y,volume=v) for f in ['logistic','lgbm'] for y in [3,5] for v in [False,True]]


def save(path,value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,default=str))


def prepare(snapshot,out):
    frames,events,audit=load(snapshot); volume_audits=[]; parts=[]
    for ticker in STOCKS:
        f=frames[ticker];raw=json.loads((snapshot/'sources'/f'dnse_{ticker}.json').read_text())
        secondary=pd.Series(raw['v'],index=pd.to_datetime(raw['t'],unit='s',utc=True).tz_convert('Asia/Ho_Chi_Minh').tz_localize(None).normalize())
        secondary=secondary.loc[~secondary.index.duplicated(keep=False)]
        aligned=secondary.reindex(f.index);overlap=(aligned>0)&(f.Volume>0)
        # Do not normalize provider scales to force agreement. Missing secondary
        # is not proof of a bad primary; report coverage instead.
        ratio=f.Volume/aligned
        conflict=overlap & ((ratio-1).abs()>.05)
        positive=np.isfinite(f.Volume)&(f.Volume>0)
        invalid=~positive | conflict
        clean=f.copy();clean['valid']=f.valid & ~invalid
        features=volume_features(clean.reindex(frames['VNINDEX'].index))
        features['date']=features.index;features['ticker']=ticker;parts.append(features)
        volume_audits.append(dict(ticker=ticker,rows=len(f),overlap=int(overlap.sum()),conflicts_over5pct=int(conflict.sum()),invalid=int((~positive).sum()),ratio_median=float(ratio.loc[overlap].median()),ready=int(features.volume_ready.sum())))
    panel,calendar=panel_from(frames)
    panel=panel.merge(pd.concat(parts,ignore_index=True),on=['date','ticker'],validate='one_to_one')
    old_rows=len(panel);panel=panel.loc[panel.volume_ready & panel.target.notna()].copy()
    save(out/'data_audit.json',dict(price_audit=audit,volume_audit=volume_audits,rows_before_volume=old_rows,rows_after_volume=len(panel),same_rows_for_ablation=True,source_price_basis_unverified=True))
    pd.DataFrame(events).to_csv(out/'price_quarantine.csv',index=False)
    panel.groupby('ticker').agg(rows=('date','size'),first=('date','min'),last=('date','max')).to_csv(out/'coverage.csv')
    return panel,calendar


def walk(panel,config,start,end):
    names=FEATURES+(VOLUME_FEATURES if config['volume'] else [])
    pieces=[];audit=[]
    for boundary in pd.date_range(start,end,freq='QS'):
        last=min(boundary+pd.offsets.QuarterEnd(),pd.Timestamp(end))
        train=panel.loc[(panel.date<boundary)&(panel.label_end<boundary)&(panel.date>=boundary-pd.DateOffset(years=config['years']))]
        test=panel.loc[panel.date.between(boundary,last)].copy()
        if test.empty:continue
        if len(train)<500 or train.target.nunique()<2:raise ValueError('Insufficient train data')
        assert train.label_end.max()<boundary
        x=train[names].to_numpy(dtype=np.float32);y=train.target.astype(int);weights=sample_weights(train)
        if config['family']=='logistic':
            model=make_pipeline(StandardScaler(),LogisticRegression(C=.1,class_weight='balanced',max_iter=1200,random_state=42))
            model.fit(x,y,logisticregression__sample_weight=weights)
        else:
            model=LGBMClassifier(n_estimators=100,num_leaves=7,learning_rate=.035,min_child_samples=150,reg_lambda=20,class_weight='balanced',n_jobs=2,verbosity=-1,random_state=42,deterministic=True,force_col_wise=True)
            model.fit(x,y,sample_weight=weights)
        test['score']=model.predict_proba(test[names].to_numpy(dtype=np.float32))[:,1]
        test['train_prior']=y.mean()
        prior=train.groupby('ticker').target.mean();test['ticker_prior']=test.ticker.map(prior).fillna(y.mean())
        pieces.append(test[['date','ticker','target','label_end','score','train_prior','ticker_prior']])
        audit.append(dict(boundary=boundary,train_rows=len(train),max_label_end=train.label_end.max(),test_rows=len(test)))
    return pd.concat(pieces,ignore_index=True),audit


def run(snapshot,out):
    out.mkdir(parents=True,exist_ok=False)
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(__file__).with_name('stock_volume_features.py'),Path(__file__).with_name('train_stock_direction_v2.py'),snapshot/'manifest.json']}
    save(out/'protocol.json',dict(source_hashes=hashes,configs=CONFIGS,selection='2019-2022 balanced accuracy, then AUC',evaluation='2023-2026 previously inspected retrospective, not untouched',retrain='quarterly; label_end strictly before boundary',calibration='none; fixed 0.5 decision threshold',volume_audit='exclude known overlapping source volume differences >5%; require positive finite primary; do not repair',interest='not used: no verified point-in-time 6m/12m history',production_eligible=False))
    panel,calendar=prepare(snapshot,out); trials=[]
    for i,config in enumerate(CONFIGS):
        rows,audit=walk(panel,config,'2019-01-01','2022-12-31')
        # Selection cannot see labels maturing after development boundary.
        rows=rows.loc[rows.label_end<=pd.Timestamp('2022-12-31')]
        score=metrics(rows.target,rows.score)
        trials.append(dict(id=i,config=config,metrics=score))
        save(out/f'validation_boundaries_{i}.json',audit);save(out/'validation.json',trials)
        print('validation',i,config,score['balanced_accuracy'],flush=True)
    # Lock each arm independently using development data, before retrospective test.
    winners={str(v):max([x for x in trials if x['config']['volume']==v],key=lambda x:(x['metrics']['balanced_accuracy'],x['metrics']['auc'])) for v in [False,True]}
    save(out/'locked_before_evaluation.json',winners)
    report={}
    for arm,winner in winners.items():
        rows,audit=walk(panel,winner['config'],'2023-01-01','2026-12-31')
        rows.to_csv(out/f'predictions_volume_{arm}.csv',index=False);save(out/f'train_boundaries_{arm}.json',audit)
        overall=metrics(rows.target,rows.score)
        baselines={k:metrics(rows.target,p) for k,p in {'always_up':np.ones(len(rows))*.999,'train_prior':rows.train_prior,'ticker_prior':rows.ticker_prior}.items()}
        by_year={str(y):metrics(g.target,g.score) for y,g in rows.groupby(rows.date.dt.year)}
        by_ticker={t:metrics(g.target,g.score) for t,g in rows.groupby('ticker')}
        report[arm]=dict(selected=winner,overall=overall,baselines=baselines,by_year=by_year,by_ticker=by_ticker)
        print('evaluation',arm,overall,flush=True)
    a=pd.read_csv(out/'predictions_volume_False.csv');b=pd.read_csv(out/'predictions_volume_True.csv')
    assert a[['date','ticker','target']].equals(b[['date','ticker','target']])
    # Paired moving-block bootstrap; keep stocks together within each sampled day.
    rng=np.random.default_rng(42);dates=a.date.unique();diff=[]
    arrays=[a.index[a.date.eq(d)].to_numpy() for d in dates]
    for _ in range(300):
        starts=rng.integers(0,len(dates),size=int(np.ceil(len(dates)/20)))
        sampled=np.concatenate([np.arange(s,min(s+20,len(dates))) for s in starts])[:len(dates)]
        ix=np.concatenate([arrays[j] for j in sampled])
        diff.append(metrics(b.target.iloc[ix],b.score.iloc[ix])['balanced_accuracy']-metrics(a.target.iloc[ix],a.score.iloc[ix])['balanced_accuracy'])
    save(out/'report.json',dict(arms=report,volume_balanced_accuracy_delta_ci95=np.quantile(diff,[.025,.975]).tolist(),production_eligible=False,reason='Retrospective development, source adjustment basis unresolved; interest unavailable',market_model_unchanged=True))
    save(out/'checksums.json',{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--snapshot',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.snapshot,a.output)

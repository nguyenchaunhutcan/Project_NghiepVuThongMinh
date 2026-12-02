"""Adaptive long-horizon experiment. Never writes to T20 or previous runs.

Same labels as v1. New retrospective development: stable inputs, diverse models,
120-session refits, selection on the preceding three years of mature OOF scores.
"""
from __future__ import annotations
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
import argparse
import hashlib
import json
from pathlib import Path
import time
import warnings
import joblib
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.spatial.distance import cdist
from lightgbm import LGBMClassifier,LGBMRegressor
from xgboost import XGBClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.utils.class_weight import compute_sample_weight
from sklearn.metrics import classification_report,confusion_matrix
from export_vnindex_ultra_v3_onnx import compute_preprocess_stats
from train_vnindex_long_horizons import horizon_targets

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'reports/long_horizon_v2_20261111'
DROP=['stocks_observed_count','stocks_return_count','stocks_cap_return_count',
      'stocks_index_cap_coverage_lag1','stocks_top1_subset_share',
      'stocks_top5_subset_share','stocks_cap_count']


def json_safe(value):
    if isinstance(value,dict):
        return {k:json_safe(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value,(float,np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value,np.integer):
        return int(value)
    return value


def write(path,value):
    path.write_text(json.dumps(json_safe(value),indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score(y,p):
    yp=p.argmax(1) if p.ndim==2 else p
    cm=np.bincount(3*y+yp,minlength=9).reshape(3,3)
    den=cm.sum(0)+cm.sum(1)
    return float(np.divide(2*np.diag(cm),den,out=np.zeros(3),where=den>0).mean())


def norm(p):
    return p/p.sum(1,keepdims=True)


def prepare():
    base=pd.read_parquet(ROOT/'data/super_vnindex_2006_2026/super_dataset.parquet')
    prices=pd.read_csv(ROOT/'data/team_vnindex_2006_20261029/prices/VNINDEX.csv',parse_dates=['Date']).set_index('Date').sort_index()
    close=prices.Close.reindex(base.index)
    groups=json.loads((ROOT/'data/super_vnindex_2006_2026/feature_groups.json').read_text())
    groups['D2_stable']=[c for c in groups['D2'] if c not in DROP]
    groups['D5_stable']=[c for c in groups['D5_curated'] if c not in DROP]
    extra=[]
    ret=np.log(close/close.shift(1))
    for n in [60,120,240]:
        values={f'long_logret{n}':np.log(close/close.shift(n)),
                f'long_vol{n}':ret.rolling(n).std(ddof=1),
                f'long_dist_ma{n}':close/close.rolling(n).mean()-1,
                f'long_drawdown{n}':close/close.rolling(n).max()-1,
                f'long_up_share{n}':ret.gt(0).where(ret.notna()).rolling(n).mean(),
                f'long_downside{n}':np.sqrt(ret.clip(upper=0).pow(2).rolling(n).mean()),
                f'long_trend_z{n}':np.log(close/close.shift(n))/(ret.rolling(n).std(ddof=1)*np.sqrt(n)),
                f'long_vol_ratio20_{n}':ret.rolling(20).std(ddof=1)/ret.rolling(n).std(ddof=1)}
        for name,value in values.items():
            base[name]=value.replace([np.inf,-np.inf],np.nan)
            extra.append(name)
    groups['H']=list(dict.fromkeys(groups['D1']+extra))
    groups['analog']=[c for c in ['idx_ret20','idx_ret60','idx_dist_ma200','idx_rsi14','idx_drawdown120','stocks_above_ma20','stocks_above_ma50','ext_vix_log_level','ext_us10y_level','ext_sp500_ret20'] if c in base]
    return base,close,groups,extra


def catalog():
    items=[]
    for group in ['D0','D1','D2_stable','D5_stable','H']:
        items.append(dict(name=f'lgb_bal_{group}',family='lgb',group=group,balanced=True,window=None))
    for group in ['D0','D2_stable','D5_stable']:
        items.append(dict(name=f'lgb_natural_{group}',family='lgb',group=group,balanced=False,window=None))
    items.append(dict(name='lgb_bal_D2_raw_ablation',family='lgb',group='D2',balanced=True,window=None))
    for group in ['D1','D5_stable']:
        items.append(dict(name=f'lgb_recent4y_{group}',family='lgb',group=group,balanced=True,window=4))
    for group in ['D0','D1','D5_stable','H']:
        items.append(dict(name=f'xgb_bal_{group}',family='xgb',group=group,balanced=True,window=None))
    items.append(dict(name='rf_bal_D0',family='rf',group='D0',balanced=True,window=None))
    for group in ['D0','H']:
        items.append(dict(name=f'logistic_bal_{group}',family='logistic',group=group,balanced=True,window=None))
    items.append(dict(name='ridge_z_H',family='ridge',group='H',balanced=False,window=None))
    items.append(dict(name='lgb_z_H',family='lgb_reg',group='H',balanced=False,window=None))
    items.append(dict(name='analog_compact',family='analog',group='analog',balanced=False,window=None))
    items.append(dict(name='train_prior',family='prior',group='D0',balanced=False,window=None))
    return items


def train_ids(frame,boundary,window=None):
    mask=frame.label.notna() & (frame.index<boundary) & (frame.label_end_date<boundary) & (np.arange(len(frame))>=59)
    if window:
        mask &= frame.index>=boundary-pd.DateOffset(years=window)
    ids=np.flatnonzero(mask)
    assert len(ids)>100 and frame.iloc[ids].label_end_date.max()<boundary
    return ids


def transform(rows,prep):
    raw=rows[prep['cols']].to_numpy(float)
    assert not np.isinf(raw).any()
    imp=np.where(np.isnan(raw),prep['median'],raw)
    return np.clip((imp-prep['mean'])/prep['std'],-20,20).astype(np.float32)


def fit_member(frame,groups,boundary,config):
    ids=train_ids(frame,boundary,config['window'])
    train=frame.iloc[ids]
    y=train.label.to_numpy(int)
    prior=np.bincount(y,minlength=3).astype(float)/len(y)
    raw=train[groups[config['group']]].to_numpy(float)
    prep=compute_preprocess_stats(raw,add_missing_mask=False)
    prep['cols']=groups[config['group']]
    x=prep.pop('scaled')
    family=config['family']
    z=np.clip(train.future_log_return.to_numpy()/train.horizon_sigma.to_numpy(),-4.5,4.5)
    cw='balanced' if config['balanced'] else None
    params=dict(n_estimators=160,num_leaves=7,max_depth=3,learning_rate=.03,min_child_samples=80,reg_lambda=30.,reg_alpha=1.,colsample_bytree=.8,subsample=.8,subsample_freq=1,random_state=42,n_jobs=1,verbosity=-1)
    if family=='lgb':
        model=LGBMClassifier(objective='multiclass',num_class=3,class_weight=cw,**params).fit(x,y)
    elif family=='lgb_reg':
        model=LGBMRegressor(**params).fit(x,z)
    elif family=='xgb':
        model=XGBClassifier(n_estimators=160,max_depth=3,learning_rate=.03,min_child_weight=30,reg_lambda=30.,reg_alpha=1.,subsample=.8,colsample_bytree=.8,random_state=42,n_jobs=1,tree_method='hist',objective='multi:softprob',num_class=3).fit(x,y,sample_weight=compute_sample_weight('balanced',y))
    elif family=='rf':
        model=RandomForestClassifier(n_estimators=180,max_depth=6,min_samples_leaf=25,max_features='sqrt',class_weight='balanced',random_state=42,n_jobs=1).fit(x,y)
    elif family=='logistic':
        model=LogisticRegression(C=.03,max_iter=600,class_weight='balanced',solver='lbfgs',random_state=42).fit(x,y)
    elif family=='ridge':
        model=Ridge(alpha=1000.).fit(x,z)
    else:
        model=None
    result=dict(config=config,prep=prep,model=model,prior=prior,train_rows=len(ids),last_train_origin=str(train.index[-1].date()),last_train_label_end=str(train.label_end_date.max().date()),boundary=str(boundary.date()))
    if family=='analog':
        median=np.nanmedian(raw,axis=0);median=np.where(np.isfinite(median),median,0.)
        imp=np.where(np.isnan(raw),median,raw)
        lo,hi=np.quantile(imp,[.25,.75],axis=0)
        scale=np.where(hi-lo>1e-8,hi-lo,1.)
        result['analog']=dict(cols=groups[config['group']],median=median,scale=scale,scaled_population=np.clip((imp-median)/scale,-10,10),raw_returns=train.future_log_return.to_numpy(),norm_returns=train.future_log_return.to_numpy()/train.horizon_sigma.to_numpy(),neighbors=min(110,len(train)))
    return result


def predict_member(member,rows):
    family=member['config']['family']
    if family=='prior':
        return np.tile(member['prior'],(len(rows),1))
    if family=='analog':
        a=member['analog'];raw=rows[a['cols']].to_numpy(float)
        x=np.clip((np.where(np.isnan(raw),a['median'],raw)-a['median'])/a['scale'],-10,10)
        distance=cdist(x,a['scaled_population'])
        ids=np.argsort(distance,axis=1,kind='stable')[:,:a['neighbors']]
        nearest=np.take_along_axis(distance,ids,axis=1)
        bw=np.median(nearest,axis=1,keepdims=True);bw=np.where(bw==0,1.,bw)
        w=norm(np.exp(-.5*(nearest/bw)**2))
        probabilities=[]
        for key,bound in [('raw_returns',rows.horizon_sigma.to_numpy()[:,None]),('norm_returns',1.)]:
            atoms=a[key][ids];bear=atoms < -bound;bull=atoms > bound
            mass=np.column_stack([(w*bear).sum(1),(w*~(bear|bull)).sum(1),(w*bull).sum(1)])
            probabilities.append(norm(np.maximum(mass,1e-8)/member['prior']))
        return np.mean(probabilities,axis=0)
    x=transform(rows,member['prep'])
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore',message='X does not have valid feature names')
        if family in ['ridge','lgb_reg']:
            z=member['model'].predict(x)
            b=expit(1.62*(-1-z));u=1-expit(1.62*(1-z))
            return norm(np.maximum(np.column_stack([b,1-b-u,u]),1e-8)/np.sqrt(member['prior']))
        return member['model'].predict_proba(x).astype(float)


def streams(frame,groups,configs,horizon,manifest):
    folder=OUT/f'T{horizon}'
    folder.mkdir(exist_ok=True)
    chunks=[];ps=[];receipts=[]
    for year in range(2019,2027):
        dates=frame.index[(frame.index.year==year)&frame.label.notna()]
        for start in range(0,len(dates),120):
            block=dates[start:start+120]
            path=folder/f'block_{year}_{start:03d}.npz'
            receipt_path=path.with_suffix('.json')
            if path.exists() and receipt_path.exists():
                data=np.load(path)
                assert data['manifest'].item()==manifest
                np.testing.assert_array_equal(data['dates'],block.strftime('%Y-%m-%d').to_numpy(dtype='U10'))
                probabilities=data['probabilities']
                receipt=json.loads(receipt_path.read_text())
                print(f'T{horizon} {year}/{start}: cached',flush=True)
            else:
                tic=time.time();parts=[];receipt=[]
                for config in configs:
                    member=fit_member(frame,groups,block[0],config)
                    parts.append(predict_member(member,frame.loc[block]))
                    receipt.append({k:member[k] for k in ['config','train_rows','last_train_origin','last_train_label_end','boundary']})
                probabilities=np.asarray(parts)
                assert np.isfinite(probabilities).all()
                np.testing.assert_allclose(probabilities.sum(2),1.,atol=1e-6)
                np.savez_compressed(path,manifest=manifest,dates=block.strftime('%Y-%m-%d').to_numpy(dtype='U10'),probabilities=probabilities)
                write(receipt_path,receipt)
                print(f'T{horizon} {year}/{start}: {len(configs)} candidates, {len(block)} origins, {time.time()-tic:.1f}s',flush=True)
            chunks.extend(block)
            ps.append(probabilities)
            receipts.extend(receipt)
    return pd.DatetimeIndex(chunks),np.concatenate(ps,axis=1),receipts


def smooth(raw,span,years):
    if span==1:
        return raw.copy()
    out=np.empty_like(raw)
    alpha=2/(span+1)
    for i,p in enumerate(raw):
        out[i]=p if i==0 or years[i]!=years[i-1] else alpha*p+(1-alpha)*out[i-1]
    return .15*raw+.85*out


def objective(y,p,years):
    annual=[score(y[years==yr],p[years==yr]) for yr in np.unique(years)]
    return .65*np.mean(annual)+.35*score(y,p),annual


def tune_blend(parts,y,years,configs):
    """All choices use only historically mature OOF labels."""
    def best_post(raw):
        best=None
        for span in [1,6,12,30]:
            filtered=smooth(raw,span,years)
            for bear in [.5,1.,1.5]:
                for side in [.75,1.,1.5]:
                    tilt=[bear,side,1.]
                    prob=norm(filtered*np.asarray(tilt))
                    value,annual=objective(y,prob,years)
                    candidate=dict(objective=float(value),ema_span=span,ema_blend=0. if span==1 else .85,tilt=tilt,mean_macro_f1=float(np.mean(annual)),pooled_macro_f1=score(y,prob))
                    if best is None or value>best['objective']:
                        best=candidate
        return best
    ranked=[]
    for i,config in enumerate(configs):
        result=best_post(parts[i]);result.update(index=i,name=config['name'])
        ranked.append(result)
    ranked.sort(key=lambda x:x['objective'],reverse=True)
    weights=np.zeros(len(configs));weights[ranked[0]['index']]=1.
    raw=parts[ranked[0]['index']].copy()
    best=dict(ranked[0])
    history=[dict(best)]
    for _ in range(3):
        winner=None
        for candidate in ranked[:8]:
            i=candidate['index']
            for amount in [.25,.5,.75]:
                mixed=(1-amount)*raw+amount*parts[i]
                tested=best_post(mixed)
                if tested['objective']>best['objective']+1e-8 and (winner is None or tested['objective']>winner[0]['objective']):
                    winner=(tested,i,amount,mixed)
        if winner is None:
            break
        best,i,amount,raw=winner
        weights*=1-amount;weights[i]+=amount
        history.append(dict(best,added=configs[i]['name'],amount=amount))
    return dict(weights=weights.tolist(),ema_span=best['ema_span'],ema_blend=best['ema_blend'],tilt=best['tilt'],gates=False,validation_objective=best['objective']),dict(candidate_ranking=ranked,greedy_history=history,selected_members=[configs[i]['name'] for i,w in enumerate(weights) if w>0])


def evaluate_horizon(base,close,groups,configs,horizon,manifest):
    folder=OUT/f'T{horizon}';folder.mkdir(exist_ok=True)
    frame=horizon_targets(base,close,horizon)
    dates,parts,receipts=streams(frame,groups,configs,horizon,manifest)
    write(folder/'training_receipts.json',receipts)
    y=frame.loc[dates,'label'].to_numpy(int)
    end=frame.loc[dates,'label_end_date']
    folds=json.loads((ROOT/'reports/team_trend_all_history_20261106/folds.json').read_text())
    outputs=[];annual=[]
    for fold in folds:
        year=fold['year'];boundary=pd.Timestamp(fold['evaluation_dates'][0])
        validation=(dates.year>=year-3)&(dates.year<year)&(end.to_numpy()<np.datetime64(boundary))
        test=dates.isin(pd.DatetimeIndex(fold['evaluation_dates']))
        assert validation.any() and test.any()
        cfg,selection=tune_blend(parts[:,validation],y[validation],dates.year[validation],configs)
        selection.update(validation_start=str(dates[validation][0].date()),validation_end=str(dates[validation][-1].date()),latest_validation_label_end=str(end.iloc[np.flatnonzero(validation)].max().date()),validation_rows=int(validation.sum()),config=cfg)
        assert pd.Timestamp(selection['latest_validation_label_end'])<boundary
        raw=np.einsum('k,knc->nc',cfg['weights'],parts[:,test])
        probability=norm(smooth(raw,cfg['ema_span'],dates.year[test])*np.asarray(cfg['tilt']))
        pred=probability.argmax(1)
        baseline=parts[configs.index(next(c for c in configs if c['family']=='prior')),test].argmax(1)
        old=pd.read_csv(ROOT/f'reports/multihorizon_ensemble_20261111/T{horizon}/oos_predictions.csv',parse_dates=['Date']).set_index('Date').loc[dates[test]]
        np.testing.assert_array_equal(old.label,y[test])
        output=pd.DataFrame({'Date':dates[test],'year':year,'label':y[test],'prediction':pred,'old_prediction':old.prediction.to_numpy(),'baseline':baseline,'bear':probability[:,0],'sideway':probability[:,1],'bull':probability[:,2]})
        outputs.append(output)
        record=dict(year=year,test_rows=int(test.sum()),test_start=str(dates[test][0].date()),test_end=str(dates[test][-1].date()),macro_f1=score(y[test],pred),previous_macro_f1=score(y[test],old.prediction.to_numpy()),baseline_macro_f1=score(y[test],baseline),class_counts=np.bincount(y[test],minlength=3).tolist(),confusion_matrix=confusion_matrix(y[test],pred,labels=[0,1,2]).tolist(),selection=selection)
        annual.append(record)
        write(folder/f'selection_{year}.json',record)
        print(f'T{horizon} {year}: V2={record["macro_f1"]:.2%} old={record["previous_macro_f1"]:.2%} selected={selection["selected_members"]}',flush=True)
    predictions=pd.concat(outputs,ignore_index=True)
    predictions.to_csv(folder/'oos_predictions.csv',index=False)
    summary=dict(horizon_sessions=horizon,mean_macro_f1=float(np.mean([r['macro_f1'] for r in annual])),pooled_macro_f1=score(predictions.label.to_numpy(),predictions.prediction.to_numpy()),previous_mean_macro_f1=float(np.mean([r['previous_macro_f1'] for r in annual])),previous_pooled_macro_f1=score(predictions.label.to_numpy(),predictions.old_prediction.to_numpy()),baseline_pooled_macro_f1=score(predictions.label.to_numpy(),predictions.baseline.to_numpy()),test_rows=len(predictions),annual_results=annual,classification_report=classification_report(predictions.label,predictions.prediction,labels=[0,1,2],output_dict=True,zero_division=0),status='retrospective_development_not_untouched_holdout')
    write(folder/'summary.json',summary)
    # Controlled feature ablation with otherwise identical LGB parameters/refit dates.
    testmask=dates.isin(predictions.Date)
    raw_index=next(i for i,c in enumerate(configs) if c['name']=='lgb_bal_D2_raw_ablation')
    stable_index=next(i for i,c in enumerate(configs) if c['name']=='lgb_bal_D2_stable')
    write(folder/'feature_ablation.json',dict(raw_D2_macro_f1=score(y[testmask],parts[raw_index,testmask]),stable_D2_macro_f1=score(y[testmask],parts[stable_index,testmask]),removed_columns=DROP,controlled='same LightGBM parameters, refit dates, labels and train eligibility; no smoothing/tilt'))
    boundary=frame.index[-1]+pd.Timedelta(days=1)
    validation=(dates.year>=2024)&(end.to_numpy()<np.datetime64(boundary))
    cfg,selection=tune_blend(parts[:,validation],y[validation],dates.year[validation],configs)
    selected=[fit_member(frame,groups,boundary,c) for c,w in zip(configs,cfg['weights']) if w>0]
    weights=[w for w in cfg['weights'] if w>0]
    spec=dict(horizon=horizon,asof_date=str(frame.index[-1].date()),members=selected,weights=weights,config=cfg,union_features=list(dict.fromkeys(c for member in selected for c in member['prep']['cols'])),selection=selection)
    joblib.dump(spec,folder/'final_spec.joblib',compress=3)
    write(folder/'final_parameters.json',dict(horizon_sessions=horizon,weights=weights,configuration=cfg,selected=[dict(config=m['config'],train_rows=m['train_rows'],last_train_origin=m['last_train_origin'],last_train_label_end=m['last_train_label_end'],parameters=m['model'].get_params() if m['model'] is not None else None) for m in selected],epochs='No neural network; n_estimators are boosting rounds or RF tree counts.'))
    print(f'T{horizon} DONE: mean={summary["mean_macro_f1"]:.2%}, pooled={summary["pooled_macro_f1"]:.2%}',flush=True)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--horizons',type=int,nargs='+',default=[60,120],choices=[60,120]);args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    base,close,groups,extra=prepare();configs=catalog()
    t20=ROOT/'artifacts/vnindex_ultra_v3_onnx_20261108_deploy/model.onnx'
    plan=dict(trainer_sha256=sha(Path(__file__)),dataset_sha256=sha(ROOT/'data/super_vnindex_2006_2026/super_dataset.parquet'),prices_sha256=sha(ROOT/'data/team_vnindex_2006_20261029/prices/VNINDEX.csv'),t20_original_sha256=sha(t20),candidates=configs,feature_groups=groups,new_causal_features=extra,dropped_from_stable_groups=DROP,refit_sessions=120,validation='Previous three calendar years of OOF predictions; only labels ending before outer year boundary',selection='0.65 mean annual + 0.35 pooled Macro-F1; single-candidate screen then at most 3 greedy blends of top 8; EMA and tilt selected on validation',evaluation='2022-2026 same dates/labels as v1; retrospective development because old test results and 2024 diagnosis have already been inspected',label_definition='unchanged from v1; daily std20 ddof1 times sqrt(H)',warmup_sessions=59)
    manifest=hashlib.sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest()
    path=OUT/'plan.json'
    if path.exists():
        assert json.loads(path.read_text())==plan,'Plan/code/data changed; choose a new output directory'
    else:
        write(path,plan)
    for horizon in args.horizons:
        evaluate_horizon(base,close,groups,configs,horizon,manifest)
    assert sha(t20)==plan['t20_original_sha256'],'T20 changed externally'
    print('ALL DONE; ORIGINAL T20 UNCHANGED',flush=True)


if __name__=='__main__':
    main()

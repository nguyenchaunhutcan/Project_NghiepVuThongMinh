"""Fixed six-family blend using v2's causal refits; retrospective development.

The weight rule was designed after seeing v2 selection fail on T60. Report this
fact explicitly: causal candidate predictions do not undo development reuse.
T20 and previous experiment files are read-only inputs.
"""
import argparse
import json
from pathlib import Path
import shutil
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import classification_report,confusion_matrix,f1_score
from train_vnindex_long_horizons_v2 import (
    ROOT,OUT as SOURCE,prepare,horizon_targets,fit_member,write,sha,
)

OUT=ROOT/'reports/long_horizon_robust_20261111'
BUNDLE=ROOT/'deployment/vnindex_multihorizon_robust_20261111'


def run_horizon(base,close,groups,plan,horizon):
    directory=OUT/f'T{horizon}';directory.mkdir(exist_ok=True)
    configs=plan['candidates'];families={}
    for i,c in enumerate(configs):
        if c['family']=='prior' or c['group']=='D2':
            continue
        family='return_regression' if c['family'] in ['ridge','lgb_reg'] else c['family']
        families.setdefault(family,[]).append(i)
    weights=np.zeros(len(configs))
    for ids in families.values():
        weights[ids]=1/(len(families)*len(ids))
    assert len(families)==6 and abs(weights.sum()-1)<1e-12
    frame=horizon_targets(base,close,horizon)
    dates=[];parts=[]
    for path in sorted((SOURCE/f'T{horizon}').glob('block_*.npz')):
        archive=np.load(path);dates.extend(archive['dates']);parts.append(archive['probabilities'])
    dates=pd.DatetimeIndex(dates);parts=np.concatenate(parts,axis=1)
    expected=frame.index[(frame.index.year>=2019)&frame.label.notna()]
    assert dates.equals(expected),'Shared candidate run is not complete'
    probabilities=np.einsum('k,knc->nc',weights,parts)
    probabilities/=probabilities.sum(1,keepdims=True)
    previous=pd.read_csv(ROOT/f'reports/multihorizon_ensemble_20261111/T{horizon}/oos_predictions.csv',parse_dates=['Date'])
    ids=dates.get_indexer(previous.Date);assert (ids>=0).all()
    y=frame.loc[previous.Date,'label'].to_numpy(int)
    np.testing.assert_array_equal(y,previous.label)
    probability=probabilities[ids]
    prior_index=next(i for i,c in enumerate(configs) if c['family']=='prior')
    pred=probability.argmax(1);baseline=parts[prior_index,ids].argmax(1)
    predictions=pd.DataFrame(dict(Date=previous.Date,year=previous.year,label=y,prediction=pred,old_prediction=previous.prediction,baseline=baseline,bear=probability[:,0],sideway=probability[:,1],bull=probability[:,2]))
    predictions.to_csv(directory/'oos_predictions.csv',index=False)
    annual=[]
    for year,test in predictions.groupby('year'):
        metric=float(f1_score(test.label,test.prediction,average='macro',labels=[0,1,2],zero_division=0))
        old=float(f1_score(test.label,test.old_prediction,average='macro',labels=[0,1,2],zero_division=0))
        annual.append(dict(year=int(year),test_rows=len(test),macro_f1=metric,previous_macro_f1=old,confusion_matrix=confusion_matrix(test.label,test.prediction,labels=[0,1,2]).tolist(),class_counts=np.bincount(test.label,minlength=3).tolist()))
    summary=dict(horizon_sessions=horizon,test_rows=len(y),mean_macro_f1=float(np.mean([a['macro_f1'] for a in annual])),pooled_macro_f1=float(f1_score(y,pred,average='macro',labels=[0,1,2],zero_division=0)),previous_mean_macro_f1=float(np.mean([a['previous_macro_f1'] for a in annual])),previous_pooled_macro_f1=float(f1_score(y,previous.prediction,average='macro',labels=[0,1,2],zero_division=0)),baseline_pooled_macro_f1=float(f1_score(y,baseline,average='macro',labels=[0,1,2],zero_division=0)),annual_results=annual,classification_report=classification_report(y,pred,labels=[0,1,2],output_dict=True,zero_division=0),weighting='Each family receives 1/6; equal member weights within family; no EMA or tilt',evaluation_status='retrospective development; rule designed after viewing T60 v2 results; not untouched test evidence')
    write(directory/'summary.json',summary)
    write(directory/'family_weights.json',dict(families={name:dict(weight=1/6,members=[dict(name=configs[i]['name'],weight=float(weights[i])) for i in ids]) for name,ids in families.items()},all_candidate_weights=weights.tolist()))
    shutil.copy2(SOURCE/f'T{horizon}'/'feature_ablation.json',directory/'feature_ablation.json')
    config=dict(weights=weights.tolist(),weight_recipe='fixed_equal_six_families',ema_span=1,ema_blend=0.,tilt=[1.,1.,1.],gates=False,supervised_weight_fitting=False)
    boundary=frame.index[-1]+pd.Timedelta(days=1)
    members=[fit_member(frame,groups,boundary,c) for c,w in zip(configs,weights) if w>0]
    selected_weights=[float(w) for w in weights if w>0]
    spec=dict(horizon=horizon,asof_date=str(frame.index[-1].date()),members=members,weights=selected_weights,config=config,union_features=list(dict.fromkeys(c for m in members for c in m['prep']['cols'])),selection=dict(method='fixed unsupervised family weights',families=list(families)))
    joblib.dump(spec,directory/'final_spec.joblib',compress=3)
    parameters=[]
    for m,w in zip(members,selected_weights):
        model=m['model'];family=m['config']['family']
        actual=None
        if family in ['lgb','lgb_reg']:
            actual=model.n_iter_
        elif family=='xgb':
            actual=model.get_booster().num_boosted_rounds()
        elif family=='rf':
            actual=len(model.estimators_)
        elif family=='logistic':
            actual=model.n_iter_.tolist()
        parameters.append(dict(config=m['config'],weight=w,train_rows=m['train_rows'],last_train_origin=m['last_train_origin'],last_train_label_end=m['last_train_label_end'],parameters=model.get_params() if model is not None else None,actual_iterations_or_tree_count=actual))
    write(directory/'final_parameters.json',dict(horizon_sessions=horizon,weights=selected_weights,configuration=config,selected=parameters,input_columns=spec['union_features'],epochs='No neural-network epochs; see model family and actual iterations/tree count'))
    print(f'T{horizon} ROBUST: mean={summary["mean_macro_f1"]:.2%}, pooled={summary["pooled_macro_f1"]:.2%}, {len(members)} members, {len(spec["union_features"])} inputs',flush=True)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--horizons',type=int,nargs='+',default=[60,120],choices=[60,120]);args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True);base,close,groups,_=prepare()
    plan=json.loads((SOURCE/'plan.json').read_text())
    derived=dict(plan,variant='fixed_equal_six_families',robust_trainer_sha256=sha(Path(__file__)),shared_candidate_run=str(SOURCE.relative_to(ROOT)),rule_design_disclosure='Designed after viewing v2 T60 selection results. Equal 1/6 across lgb,xgb,rf,logistic,return_regression,analog; equal weights within family. Exclude only raw D2 ablation and prior baseline. No weight search, no EMA/tilt.',previous_v2_results_retained=True)
    write(OUT/'plan.json',derived)
    for horizon in args.horizons:
        run_horizon(base,close,groups,plan,horizon)
    assert sha(ROOT/'artifacts/vnindex_ultra_v3_onnx_20261108_deploy/model.onnx')==plan['t20_original_sha256']


if __name__=='__main__':
    main()

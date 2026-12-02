"""Registered stock regime transfer experiment; research only, no deployment."""
import argparse,json,hashlib,time,warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier,RandomForestRegressor
from sklearn.metrics import accuracy_score,balanced_accuracy_score,f1_score,matthews_corrcoef,confusion_matrix,mean_pinball_loss
from lightgbm import LGBMRegressor
from stock_regime_transfer_features import BASE_NAMES,FULL_NAMES,EXTRA_NAMES,load_verified_frames,assemble_panel
from train_stock_direction_v2 import sample_weights

CANDIDATES=['B1_base_classifier','B2_regime_classifier','D1_leaf_distribution','D2_quantiles']
SCORE_COLS=['score_bear','score_side','score_bull']
RF=dict(n_estimators=48,max_depth=6,min_samples_leaf=80,max_features=.5,n_jobs=2,random_state=42)
QUANTILES=[.1,.25,.5,.75,.9]
ATOM_WEIGHTS=np.array([.175,.2,.25,.2,.175])


def save(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,default=str))


def mature_train(panel,boundary):
    boundary=pd.Timestamp(boundary)
    train=panel.loc[(panel.date<boundary)&(panel.label_end<boundary)&(panel.date>=boundary-pd.DateOffset(years=3))].copy()
    if len(train)<500 or set(train.label.unique())!={0,1,2}:raise ValueError('Insufficient mature three-class cohort')
    assert train.label_end.max()<boundary
    return train


def decision_scores(mass,prior):
    mass=np.asarray(mass,float);prior=np.asarray(prior,float)
    if mass.ndim!=2 or mass.shape[1]!=3 or prior.shape!=(3,) or (prior<=0).any() or not np.isfinite(mass).all() or (mass<0).any():raise ValueError('Invalid class mass/prior')
    score=mass/prior
    if (score.sum(axis=1)<=0).any():raise ValueError('Empty class mass')
    return score/score.sum(axis=1,keepdims=True)


def empirical_mass(train_leaves,test_leaves,targets,low,high):
    """Original recipe: all mature in-leaf rows equally weighted, equal trees."""
    targets=np.asarray(targets,float);low=np.asarray(low,float);high=np.asarray(high,float)
    if train_leaves.ndim!=2 or test_leaves.ndim!=2 or train_leaves.shape[1]!=test_leaves.shape[1] or len(targets)!=len(train_leaves) or len(low)!=len(test_leaves) or not np.isfinite(targets).all() or not np.isfinite(low).all() or not np.isfinite(high).all() or (low>high).any():raise ValueError('Invalid empirical distribution')
    mass=np.zeros((len(test_leaves),3));means=np.zeros(len(test_leaves))
    for tree in range(train_leaves.shape[1]):
        for leaf in np.unique(test_leaves[:,tree]):
            ids=np.flatnonzero(test_leaves[:,tree]==leaf)
            observed=np.sort(targets[train_leaves[:,tree]==leaf])
            if not len(observed):raise ValueError('Unobserved leaf')
            bear=np.searchsorted(observed,low[ids],side='left')/len(observed)
            bull=1-np.searchsorted(observed,high[ids],side='right')/len(observed)
            mass[ids]+=np.column_stack([bear,1-bear-bull,bull]);means[ids]+=observed.mean()
    return np.maximum(mass/train_leaves.shape[1],0),means/train_leaves.shape[1]


def quantile_mass(points):
    points=np.asarray(points,float)
    if points.ndim!=2 or points.shape[1]!=5 or not np.isfinite(points).all() or (np.diff(points,axis=1)<0).any():raise ValueError('Invalid quantile atoms')
    bear=points < -1;bull=points > 1
    return np.column_stack([bear@ATOM_WEIGHTS,(~(bear|bull))@ATOM_WEIGHTS,bull@ATOM_WEIGHTS])


def fit_predict(train,test,candidate):
    names=BASE_NAMES if candidate=='B1_base_classifier' else FULL_NAMES
    x=train[names].to_numpy(np.float32);v=test[names].to_numpy(np.float32)
    y=train.label.to_numpy(int);weights=sample_weights(train);prior=np.bincount(y,minlength=3)/len(y)
    extra={}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        if candidate.startswith('B'):
            totals=np.bincount(y,weights=weights,minlength=3)
            balanced=weights * (weights.sum()/(3*totals[y]))
            model=RandomForestClassifier(**RF).fit(x,y,sample_weight=balanced)
            scores=model.predict_proba(v)
        elif candidate.startswith('D1'):
            masses=[];predicted=[]
            for normalized in [False,True]:
                target=train.future_log_return.to_numpy()
                if normalized:target=target/train.horizon_sigma.to_numpy()
                model=RandomForestRegressor(**RF).fit(x,target,sample_weight=weights)
                sigma=np.ones(len(test)) if normalized else test.horizon_sigma.to_numpy()
                mass,mean=empirical_mass(model.apply(x),model.apply(v),target,-sigma,sigma)
                masses.append(mass);predicted.append(mean*test.horizon_sigma.to_numpy() if normalized else mean)
            scores=decision_scores(np.mean(masses,axis=0),prior)
            extra['predicted_log_return']=np.mean(predicted,axis=0)
        else:
            raw=[]
            for alpha in QUANTILES:
                model=LGBMRegressor(objective='quantile',alpha=alpha,n_estimators=100,learning_rate=.035,num_leaves=7,min_child_samples=150,reg_lambda=20,n_jobs=2,verbosity=-1,random_state=42,deterministic=True,force_col_wise=True)
                model.fit(x,train.target_z.to_numpy(),sample_weight=weights);raw.append(model.predict(v))
            raw=np.column_stack(raw);ordered=np.sort(raw,axis=1)
            scores=decision_scores(quantile_mass(ordered),prior)
            extra['quantile_crossed']=(np.diff(raw,axis=1)<0).any(axis=1).astype(int)
            train_quantiles=np.quantile(train.target_z.to_numpy(),QUANTILES)
            for i,q in enumerate(QUANTILES):
                extra[f'z_raw_q{round(q*100)}']=raw[:,i];extra[f'z_q{round(q*100)}']=ordered[:,i]
                extra[f'baseline_z_q{round(q*100)}']=np.full(len(test),train_quantiles[i])
            extra['predicted_log_return']=ordered[:,2]*test.horizon_sigma.to_numpy()
    if not np.isfinite(scores).all():raise ValueError('Nonfinite predictions')
    np.testing.assert_allclose(scores.sum(axis=1),1,atol=1e-8)
    return scores,extra,[str(w.message) for w in caught]


def summary(rows):
    y=rows.label.to_numpy(int);p=rows[SCORE_COLS].to_numpy(float);pred=p.argmax(axis=1)
    cm=confusion_matrix(y,pred,labels=[0,1,2]);recall=np.divide(np.diag(cm),cm.sum(axis=1),out=np.zeros(3),where=cm.sum(axis=1)>0)
    result=dict(rows=len(rows),accuracy=float(accuracy_score(y,pred)),balanced_accuracy=float(recall.mean()),macro_f1=float(f1_score(y,pred,labels=[0,1,2],average='macro',zero_division=0)),mcc=float(matthews_corrcoef(y,pred)),recall=recall.tolist(),confusion_matrix=cm.tolist(),actual_counts=np.bincount(y,minlength=3).tolist(),predicted_counts=np.bincount(pred,minlength=3).tolist(),neutral_prediction_rate=float((pred==1).mean()),scores_are_calibrated_probabilities=False)
    if 'predicted_log_return' in rows:
        estimate=rows.predicted_log_return.to_numpy();true=rows.future_log_return.to_numpy()
        result['return_prediction']=dict(sign_accuracy=float(((estimate>0)==(true>0)).mean()),mean_absolute_log_error=float(np.mean(np.abs(estimate-true))),rows=len(rows),constant_always_up_accuracy=float((true>0).mean()))
    if 'z_q10' in rows:
        target=rows.target_z.to_numpy()
        result['quantiles']=dict(crossing_fraction=float(rows.quantile_crossed.mean()),raw_pinball={str(q):float(mean_pinball_loss(target,rows[f'z_raw_q{round(q*100)}'],alpha=q)) for q in QUANTILES},ordered_pinball={str(q):float(mean_pinball_loss(target,rows[f'z_q{round(q*100)}'],alpha=q)) for q in QUANTILES},q10_q90_coverage=float(((target>=rows.z_q10)&(target<=rows.z_q90)).mean()),nominal_coverage=.8,median_width_in_z=float((rows.z_q90-rows.z_q10).median()))
        result['quantiles']['past_constant_pinball']={str(q):float(mean_pinball_loss(target,rows[f'baseline_z_q{round(q*100)}'],alpha=q)) for q in QUANTILES}
    return result


def detail(rows):
    return dict(overall=summary(rows),by_year={str(y):summary(g) for y,g in rows.groupby(rows.date.dt.year)},by_ticker={ticker:summary(g) for ticker,g in rows.groupby('ticker')})


def walk(panel,candidate,start,end,out,phase):
    pieces=[];audits=[]
    for boundary in pd.date_range(start,end,freq='QS'):
        last=min(boundary+pd.offsets.QuarterEnd(),pd.Timestamp(end))
        test=panel.loc[panel.date.between(boundary,last)].copy()
        if test.empty:continue
        train=mature_train(panel,boundary);started=time.monotonic()
        scores,extras,fit_warnings=fit_predict(train,test,candidate)
        keep=['date','ticker','label','label_end','future_return','future_log_return','horizon_sigma','target_z','momentum_z20']
        rows=test[keep].copy()
        rows[SCORE_COLS]=scores
        prior=np.bincount(train.label,minlength=3)/len(train)
        rows['baseline_global']=int(prior.argmax())
        counts=pd.crosstab(train.ticker,train.label).reindex(columns=[0,1,2],fill_value=0)
        rows['baseline_ticker']=rows.ticker.map(counts.idxmax(axis=1)).fillna(prior.argmax()).astype(int)
        for key,value in extras.items():rows[key]=value
        pieces.append(rows)
        audits.append(dict(boundary=boundary,max_train_label_end=train.label_end.max(),train_start=train.date.min(),train_rows=len(train),test_rows=len(test),class_prior=prior.tolist(),seconds=time.monotonic()-started,warnings=fit_warnings))
        save(out/f'{phase}_{candidate}_boundaries.json',audits)
        print(phase,candidate,str(boundary.date()),'complete',round(audits[-1]['seconds'],1),'sec',flush=True)
    result=pd.concat(pieces,ignore_index=True)
    if phase=='validation':result=result.loc[result.label_end<=pd.Timestamp(end)].reset_index(drop=True)
    result.to_csv(out/f'{phase}_{candidate}_predictions.csv',index=False)
    return result


def same_cohort(members):
    base=members[0][['date','ticker','label','label_end']]
    for member in members[1:]:
        if not base.equals(member[['date','ticker','label','label_end']]):raise ValueError('Ablation cohort mismatch')


def ensemble(members):
    same_cohort(members);out=members[0].copy()
    out[SCORE_COLS]=np.mean([r[SCORE_COLS].to_numpy() for r in members],axis=0)
    # A classifier has no point-return forecast. Do not manufacture one from
    # balanced decision scores or silently retain a component regression value.
    return out.drop(columns=[c for c in out if c.startswith('z_') or c in ['predicted_log_return','quantile_crossed']],errors='ignore')


def smooth_by_ticker(rows,calendar):
    result=rows.copy();result[SCORE_COLS]=result[SCORE_COLS].astype(float)
    predecessor={calendar[i]:calendar[i-1] for i in range(1,len(calendar))}
    for ticker,group in result.groupby('ticker',sort=False):
        previous=None;ema=None
        for i,row in group.iterrows():
            raw=row[SCORE_COLS].to_numpy(float)
            contiguous=previous is not None and predecessor.get(row.date)==previous
            ema=raw.copy() if not contiguous else raw/3+(2/3)*ema
            result.loc[i,SCORE_COLS]=.5*raw+.5*ema
            previous=row.date
    return result


def baselines(reference):
    output={}
    for name,labels in [('B0_global',reference.baseline_global.to_numpy(int)),('B0_ticker',reference.baseline_ticker.to_numpy(int)),('B0_momentum',np.where(reference.momentum_z20 < -1,0,np.where(reference.momentum_z20>1,2,1)))]:
        r=reference.copy();r[SCORE_COLS]=np.eye(3)[labels];r=r.drop(columns=[c for c in r if c.startswith('z_') or c in ['predicted_log_return','quantile_crossed']],errors='ignore');output[name]=detail(r)
    return output


def ranking(result):
    m=result['overall'];return m['macro_f1'],m['balanced_accuracy'],m['mcc']


def component_passes(candidate,control):
    a,b=candidate['overall'],control['overall']
    wins=sum(candidate['by_year'][year]['macro_f1']>control['by_year'][year]['macro_f1'] for year in control['by_year'])
    return bool(a['macro_f1']>=b['macro_f1']+.005 and a['balanced_accuracy']>=b['balanced_accuracy'] and wins>=3 and a['recall'][0]>=b['recall'][0]-.02 and a['recall'][2]>=b['recall'][2]-.02)


def paired_bootstrap(chosen,control,block):
    same_cohort([chosen,control]);dates=chosen.date.unique();counts=[]
    for frame in [chosen,control]:
        matrices=[]
        for day,g in frame.groupby('date',sort=True):matrices.append(confusion_matrix(g.label,g[SCORE_COLS].to_numpy().argmax(axis=1),labels=[0,1,2]))
        counts.append(np.asarray(matrices))
    def scores(cm):
        tp=np.diag(cm);den=cm.sum(axis=0)+cm.sum(axis=1)
        return np.divide(2*tp,den,out=np.zeros(3),where=den>0).mean()
    rng=np.random.default_rng(42+block);delta=[]
    for _ in range(1000):
        starts=rng.integers(0,len(dates),int(np.ceil(len(dates)/block)))
        ids=np.concatenate([(s+np.arange(block))%len(dates) for s in starts])[:len(dates)]
        delta.append(scores(counts[0][ids].sum(axis=0))-scores(counts[1][ids].sum(axis=0)))
    return np.quantile(delta,[.025,.975]).tolist()


def run(snapshot,out):
    out.mkdir(parents=True,exist_ok=False)
    root=Path(__file__).resolve().parent
    deps=[Path(__file__),root/'stock_regime_transfer_features.py',root/'train_stock_direction_v2.py',root/'stock_volume_features.py',root/'collect_vn30_long_history.py',root/'experiment_regime_labels.py',root/'experiment_regime_directional.py',root/'experiment_regime_ohlcv.py',root/'experiment_regime_empirical_forest.py',root/'regime_shock_score_runtime.py',snapshot/'manifest.json',snapshot/'crosscheck.json',root.parent/'backend/src/main/resources/models/shock/contract.json']
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in deps}
    save(out/'protocol.json',dict(created_date='2026-10-26',source_hashes=hashes,window_years=3,refit='quarterly; label_end strictly before boundary',label='log(P[t+20]/P[t]) vs +/-std(last20 daily log returns, ddof1)*sqrt20; equality neutral; no future sigma',base_features=BASE_NAMES,extra_features=EXTRA_NAMES,rf_parameters=RF,quantile_parameters=dict(levels=QUANTILES,weights=ATOM_WEIGHTS.tolist(),n_estimators=100,num_leaves=7),candidates=CANDIDATES,selection='validation2019-2022 macroF1, balanced accuracy, MCC; labels mature by2022-12-31; lock before2023-2026 retrospective evaluation',component_gate='vs better of B1/B2: F1+.005, balanced >=control, >=3 yearly F1 wins, bear/bull recall >=control-.02; only passing D1/D2 enter equal-weight ensemble',ema='optional only when component gate passes; .5raw+.5EMA5; separate ticker states; reset missing exchange predecessor; cold start each split',five_year_window=False,models_not_copied='No original VNINDEX weights or ETF substitution; mapped stock-specific features; bounded RF48 vs source300 trees, documented ablation not identical bundle replica',missing='known data never interpolated; added Drawdown120/252 missing =>0 with readiness flags; other required missing rows removed symmetrically in all ablations',gate=dict(macro_f1_margin_vs_baselines=.01,recall_each_min=.25,mean_years_to_win=3,paired_f1_lower_min=0),production_eligible=False,limits=['Repeatedly inspected historical evaluation','Current constituents survivorship','Corporate-action basis unverified','No verified interest/fundamental history','No execution backtest','No prospective labels yet']))
    frames,audit=load_verified_frames(snapshot);save(out/'source_audit.json',audit)
    quarantine=[dict(ticker=ticker,date=str(day.date()),reason='invalid_OHLC_or_volume_or_daily_jump_over20pct') for ticker,frame in frames.items() for day in frame.index[~frame.valid]]
    pd.DataFrame(quarantine,columns=['ticker','date','reason']).to_csv(out/'quarantined_sessions.csv',index=False)
    panel,calendar=assemble_panel(frames)
    if panel.empty:raise ValueError('No usable feature/label rows')
    save(out/'panel_summary.json',dict(rows=len(panel),first=panel.date.min(),last=panel.date.max(),tickers=int(panel.ticker.nunique()),classes=np.bincount(panel.label,minlength=3).tolist(),features=len(FULL_NAMES)))
    panel.groupby('ticker').agg(rows=('date','size'),first=('date','min'),last=('date','max')).to_csv(out/'coverage.csv')
    panel.groupby([panel.date.dt.year.rename('year'),'ticker','label']).size().rename('rows').to_csv(out/'class_counts_by_year_ticker.csv')
    save(out/'feature_mapping.json',dict(original='VNINDEX shock45',base=BASE_NAMES,transferred=EXTRA_NAMES,not_copied=['ETF-specific correlation/spread context; existing VNINDEX/VN30 relative context retained','Original calibrated anchor temperatures/weights','Original300-tree counts and expanding windows'],differences=['Own-stock causal sigma, OHLCV, shocks; same formulas for directional16 and candle6 except flat-range neutral0.5','MACD finite120-session EMA; signal EMA over last40 MACD values, versioned adaptation not Java feature parity','No extra RSI feature: existing RSI14 retained','Long drawdown optional flags; all candidate rows common']))
    print('PANEL',len(panel),'rows',panel.ticker.nunique(),'tickers',len(FULL_NAMES),'features',flush=True)
    validation={};valid_rows={}
    for candidate in CANDIDATES:
        rows=walk(panel,candidate,'2019-01-01','2022-12-31',out,'validation');valid_rows[candidate]=rows;validation[candidate]=detail(rows)
        save(out/'validation.json',validation);print('VALIDATION',candidate,validation[candidate]['overall'],flush=True)
    same_cohort(list(valid_rows.values()));control=max(['B1_base_classifier','B2_regime_classifier'],key=lambda n:ranking(validation[n]))
    passed=[n for n in ['D1_leaf_distribution','D2_quantiles'] if component_passes(validation[n],validation[control])]
    members=['B2_regime_classifier']+passed
    if passed:
        valid_rows['E1_equal_ensemble']=ensemble([valid_rows[n] for n in members]);valid_rows['E2_ema_ensemble']=smooth_by_ticker(valid_rows['E1_equal_ensemble'],calendar)
        for name in ['E1_equal_ensemble','E2_ema_ensemble']:
            validation[name]=detail(valid_rows[name]);valid_rows[name].to_csv(out/f'validation_{name}_predictions.csv',index=False)
    champion=max(validation,key=lambda n:ranking(validation[n]))
    save(out/'validation.json',validation);save(out/'locked_before_evaluation.json',dict(champion=champion,control=control,passing_density_components=passed,ensemble_members=members if passed else [],ensemble_skipped_reason=None if passed else 'Neither density passed predeclared validation gate',validation_baselines=baselines(valid_rows[control])))
    evaluation={};test_rows={}
    for candidate in CANDIDATES:
        rows=walk(panel,candidate,'2023-01-01','2026-12-31',out,'evaluation');test_rows[candidate]=rows;evaluation[candidate]=detail(rows);save(out/'evaluation_progress.json',evaluation)
        print('EVALUATION',candidate,evaluation[candidate]['overall'],flush=True)
    same_cohort(list(test_rows.values()))
    if passed:
        test_rows['E1_equal_ensemble']=ensemble([test_rows[n] for n in members]);test_rows['E2_ema_ensemble']=smooth_by_ticker(test_rows['E1_equal_ensemble'],calendar)
        for name in ['E1_equal_ensemble','E2_ema_ensemble']:
            test_rows[name].to_csv(out/f'evaluation_{name}_predictions.csv',index=False);evaluation[name]=detail(test_rows[name])
    baseline=baselines(test_rows[control]);cm=evaluation[champion]['overall']
    cis={str(block):paired_bootstrap(test_rows[champion],test_rows['B2_regime_classifier'],block) for block in [20,60]}
    best_base=max(b['overall']['macro_f1'] for b in baseline.values())
    gates=dict(f1_beats_all_baselines_by001=cm['macro_f1']>=best_base+.01,recall_each_at_least025=min(cm['recall'])>=.25,paired_f1_lower_positive_both_blocks=all(ci[0]>0 for ci in cis.values()),wins_at_least3_years=sum(evaluation[champion]['by_year'][year]['macro_f1']>evaluation['B2_regime_classifier']['by_year'][year]['macro_f1'] for year in evaluation[champion]['by_year'])>=3)
    save(out/'report.json',dict(validation=validation,evaluation=evaluation,baselines=baseline,locked_champion=champion,control=control,passing_density_components=passed,paired_macro_f1_delta_ci95_vs_B2=cis,quality_gates=gates,production_eligible=False,reasons=['Retrospective development only; no independent forward evidence','Source corporate-action basis not certified','No trading execution validation'],market_model_changed=False))
    assert all(hashlib.sha256(p.read_bytes()).hexdigest()==hashes[str(p)] for p in deps)
    save(out/'checksums.json',{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()})
    print('FINISHED champion',champion,'gates',gates,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--snapshot',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();run(args.snapshot,args.output)

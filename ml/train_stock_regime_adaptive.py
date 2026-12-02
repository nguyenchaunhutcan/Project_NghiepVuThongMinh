"""Targeted class-decision/architecture/asset-identity ablation; offline only."""
import argparse,hashlib,json,time,warnings
from pathlib import Path
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from stock_regime_transfer_features import FULL_NAMES,load_verified_frames,assemble_panel
from stock_regime_adaptive_decisions import WEIGHTS,adjust_scores
from train_stock_regime_transfer import SCORE_COLS,detail,mature_train,save,ranking,same_cohort,baselines,paired_bootstrap
from train_stock_direction_v2 import sample_weights

FAMILIES=['hierarchical_lgbm','ordinal_lgbm','catboost_shared','catboost_asset']
LEGACY=['B1_base_classifier','B2_regime_classifier']
LGB=dict(n_estimators=120,max_depth=3,num_leaves=7,learning_rate=.035,min_child_samples=80,colsample_bytree=.8,reg_lambda=10.,random_state=42,n_jobs=2,verbosity=-1,deterministic=True,force_col_wise=True)
CAT=dict(iterations=180,depth=4,learning_rate=.04,l2_leaf_reg=20,thread_count=2,verbose=False,random_seed=42,allow_writing_files=False,one_hot_max_size=40,max_ctr_complexity=1,has_time=True)


def ordered_scores(at_least_side,at_least_bull):
    q1=np.asarray(at_least_side,float).copy();q2=np.asarray(at_least_bull,float).copy()
    crossed=q2>q1;mean=(q1+q2)/2;q1[crossed]=mean[crossed];q2[crossed]=mean[crossed]
    scores=np.column_stack([1-q1,q1-q2,q2]);return scores,float(crossed.mean())


def fit_family(train,test,family):
    x=train[FULL_NAMES].to_numpy(np.float32);v=test[FULL_NAMES].to_numpy(np.float32);y=train.label.to_numpy(int);weights=sample_weights(train)
    extras={}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        if family=='hierarchical_lgbm':
            moving=y!=1
            move=LGBMClassifier(**LGB).fit(x,moving.astype(int),sample_weight=weights)
            direction=LGBMClassifier(**LGB).fit(x[moving],(y[moving]==2).astype(int),sample_weight=weights[moving])
            p_move=move.predict_proba(v)[:,1];p_bull=direction.predict_proba(v)[:,1]
            scores=np.column_stack([p_move*(1-p_bull),1-p_move,p_move*p_bull])
        elif family=='ordinal_lgbm':
            lower=LGBMClassifier(**LGB).fit(x,(y>=1).astype(int),sample_weight=weights)
            upper=LGBMClassifier(**LGB).fit(x,(y>=2).astype(int),sample_weight=weights)
            scores,crossing=ordered_scores(lower.predict_proba(v)[:,1],upper.predict_proba(v)[:,1]);extras['ordinal_crossing_fraction']=crossing
        else:
            model=CatBoostClassifier(**CAT)
            if family=='catboost_asset':
                x=train[FULL_NAMES].astype(np.float32).copy();v=test[FULL_NAMES].astype(np.float32).copy()
                x['asset_id']=train.ticker.astype(str).to_numpy();v['asset_id']=test.ticker.astype(str).to_numpy()
                model.fit(x,y,sample_weight=weights,cat_features=['asset_id'])
            else:model.fit(x,y,sample_weight=weights)
            scores=model.predict_proba(v)
    if not np.isfinite(scores).all() or (scores<0).any():raise ValueError('Invalid model scores')
    np.testing.assert_allclose(scores.sum(axis=1),1,atol=1e-8)
    return scores,extras,[str(w.message) for w in caught]


def walk_family(panel,family,start,end,out,phase):
    pieces=[];audits=[]
    for boundary in pd.date_range(start,end,freq='QS'):
        test=panel.loc[panel.date.between(boundary,min(boundary+pd.offsets.QuarterEnd(),pd.Timestamp(end)))].copy()
        if test.empty:continue
        train=mature_train(panel,boundary);started=time.monotonic();scores,extra,fit_warnings=fit_family(train,test,family)
        rows=test[['date','ticker','label','label_end','future_return','future_log_return','horizon_sigma','target_z','momentum_z20']].copy();rows[SCORE_COLS]=scores
        counts=pd.crosstab(train.ticker,train.label).reindex(columns=[0,1,2],fill_value=0)
        rows['baseline_global']=int(train.label.value_counts().idxmax());rows['baseline_ticker']=rows.ticker.map(counts.idxmax(axis=1)).fillna(rows.baseline_global.iloc[0]).astype(int)
        pieces.append(rows);audits.append(dict(boundary=boundary,max_train_label_end=train.label_end.max(),train_rows=len(train),test_rows=len(test),seconds=time.monotonic()-started,warnings=fit_warnings,extras=extra))
        save(out/f'{phase}_{family}_boundaries.json',audits)
        print(phase,family,str(boundary.date()),'complete',round(audits[-1]['seconds'],1),'sec',flush=True)
    result=pd.concat(pieces,ignore_index=True);result.to_csv(out/f'{phase}_{family}_raw_oos.csv',index=False)
    return result


def load_legacy(parent,family,phase):
    file=parent/f'{phase}_{family}_predictions.csv';expected=json.loads((parent/'checksums.json').read_text())[file.name]
    if hashlib.sha256(file.read_bytes()).hexdigest()!=expected:raise ValueError('Changed legacy OOS predictions')
    return pd.read_csv(file,parse_dates=['date','label_end'])


def record_arm(name,raw,history,out,phase):
    scored=raw.loc[raw.label_end<=pd.Timestamp('2022-12-31')].reset_index(drop=True) if phase=='validation' else raw.reset_index(drop=True)
    adjusted,audits=adjust_scores(scored,history)
    save(out/f'{phase}_{name}_decision_boundaries.json',audits)
    scored.to_csv(out/f'{phase}_{name}_raw_predictions.csv',index=False);adjusted.to_csv(out/f'{phase}_{name}_adjusted_predictions.csv',index=False)
    return {name+'_raw':detail(scored),name+'_adjusted':detail(adjusted)},{name+'_raw':scored,name+'_adjusted':adjusted}


def run(snapshot,parent,out):
    out.mkdir(parents=True,exist_ok=False);root=Path(__file__).resolve().parent
    deps=[Path(__file__),root/'stock_regime_adaptive_decisions.py',root/'stock_regime_transfer_features.py',root/'train_stock_regime_transfer.py',root/'train_stock_direction_v2.py',root/'stock_volume_features.py',root/'collect_vn30_long_history.py',parent/'checksums.json',parent/'protocol.json']
    deps += [parent/f'{phase}_{family}_predictions.csv' for phase in ['validation','evaluation'] for family in LEGACY]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in deps}
    save(out/'protocol.json',dict(created_date='2026-10-26',hypotheses=['Balanced loss overcalls moves relative to observed neutral fraction','Hierarchical/ordinal losses may match ordered regimes','Asset identity may reduce pooled heterogeneity'],source_hashes=hashes,families=FAMILIES,legacy_frozen_oos=LEGACY,feature_names=FULL_NAMES,window_years=3,rf_not_retrained='Reuse pinned B1/B2 OOS forecasts only',lgb_parameters=LGB,cat_parameters=CAT,asset_identity='One-hot categorical with max40 >30 known tickers; no target CTR or financial data; unknown IPO falls back to shared tree structure',decision_rule=dict(grid=WEIGHTS,history='last1calendar year of own OOS forecasts; date<boundary AND label_end<boundary',minimum_rows=500,minimum_rows_per_class=30,objective='macroF1 minus .001*sum(abs(log(weights))); require raw macroF1+.005 else identity',frozen_for='whole forecast quarter',not_probability_calibration=True),selection='Validation2019-2022 macroF1 then balanced then MCC, labels mature by2022-12-31; lock before2023-2026 retrospective; no reselect',evaluation='2023-2026 already inspected repeatedly; decision rule may learn from past evaluation labels only after maturation, as online operation',pairs='same sample/window/parameters; RF raw vs adjusted and CatBoost shared vs asset; all scores retained',prohibit=['No label threshold edits','No neutral abstention exclusion','No blind-holdout claim','No interest/fundamental data invention','No market model or web update'],production_eligible=False,gates=dict(macro_f1_margin_over_best_simple_baseline=.01,recall_each_min=.25,paired_blocks=[20,60],require_positive_ci_lower=True,require_at_least3_year_wins=True)))
    frames,audit=load_verified_frames(snapshot);save(out/'source_audit.json',audit);panel,calendar=assemble_panel(frames)
    panel.groupby('ticker').agg(rows=('date','size'),first=('date','min'),last=('date','max')).to_csv(out/'coverage.csv')
    save(out/'panel_summary.json',dict(rows=len(panel),first=panel.date.min(),last=panel.date.max(),tickers=panel.ticker.nunique(),features=len(FULL_NAMES)))
    validation={};vrows={};raw_val={}
    for family in LEGACY:
        raw=load_legacy(parent,family,'validation');raw_val[family]=raw
        scores,rows=record_arm(family,raw,raw,out,'validation');validation.update(scores);vrows.update(rows)
    for family in FAMILIES:
        raw=walk_family(panel,family,'2019-01-01','2022-12-31',out,'validation');raw_val[family]=raw
        scores,rows=record_arm(family,raw,raw,out,'validation');validation.update(scores);vrows.update(rows)
        save(out/'validation.json',validation);print('VALIDATION',family,{k:v['overall']['macro_f1'] for k,v in scores.items()},flush=True)
    same_cohort(list(vrows.values()))
    champion=max(validation,key=lambda name:ranking(validation[name]));base=baselines(vrows['B1_base_classifier_raw'])
    save(out/'locked_before_evaluation.json',dict(champion=champion,validation=validation,baselines=base,rule='No change of winner after evaluation'))
    evaluation={};erows={}
    for family in LEGACY+FAMILIES:
        raw=load_legacy(parent,family,'evaluation') if family in LEGACY else walk_family(panel,family,'2023-01-01','2026-12-31',out,'evaluation')
        history=pd.concat([raw_val[family],raw],ignore_index=True)
        scores,rows=record_arm(family,raw,history,out,'evaluation');evaluation.update(scores);erows.update(rows)
        save(out/'evaluation_progress.json',evaluation);print('EVALUATION',family,{k:v['overall']['macro_f1'] for k,v in scores.items()},flush=True)
    same_cohort(list(erows.values()));baseline=baselines(erows['B1_base_classifier_raw'])
    chosen=evaluation[champion];old=evaluation['B1_base_classifier_raw']
    cis={str(block):paired_bootstrap(erows[champion],erows['B1_base_classifier_raw'],block) for block in [20,60]}
    cm=chosen['overall'];gates=dict(f1_over_best_simple_baseline_by001=cm['macro_f1']>=max(v['overall']['macro_f1'] for v in baseline.values())+.01,both_paired_ci_lower_positive=all(ci[0]>0 for ci in cis.values()),each_recall_at_least025=min(cm['recall'])>=.25,wins_at_least3_years=sum(chosen['by_year'][year]['macro_f1']>old['by_year'][year]['macro_f1'] for year in chosen['by_year'])>=3)
    save(out/'report.json',dict(validation=validation,evaluation=evaluation,baselines=baseline,locked_champion=champion,paired_delta_macro_f1_ci95_vs_B1=cis,quality_gates=gates,production_eligible=False,remaining=['Unverified adjusted-price basis','Survivorship of current30 constituents','Repeated retrospective selection','Need forward matured20-session forecasts and trading validation'],market_model_changed=False))
    assert all(hashlib.sha256(p.read_bytes()).hexdigest()==hashes[str(p)] for p in deps)
    save(out/'checksums.json',{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()})
    print('FINISHED',champion,'gates',gates,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--snapshot',type=Path,required=True);parser.add_argument('--parent',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();run(args.snapshot,args.parent,args.output)

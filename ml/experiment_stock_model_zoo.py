"""Predeclared chronological model-family comparison; no application writes."""
import argparse,hashlib,json,time,warnings,platform
from pathlib import Path
import numpy as np
import pandas as pd
import sklearn
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier,ExtraTreesClassifier,HistGradientBoostingClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from lightgbm import LGBMClassifier
from catboost import CatBoostClassifier
from experiment_stock_dnse_walkforward import prepare,save
from train_stock_direction_v2 import FEATURES,metrics,sample_weights
from stock_volume_features import VOLUME_FEATURES

NAMES=FEATURES+VOLUME_FEATURES
FAMILIES=['logistic','lightgbm','catboost','random_forest','extra_trees','hist_gradient','mlp','gaussian_nb','shrinkage_lda']
CONFIGS=[dict(family=f,years=y) for f in FAMILIES for y in [3,5]]


def train_before(panel,boundary,years):
    boundary=pd.Timestamp(boundary)
    train=panel.loc[(panel.date<boundary)&(panel.label_end<boundary)&(panel.date>=boundary-pd.DateOffset(years=years))].copy()
    if len(train)<500 or train.target.nunique()<2:raise ValueError('Insufficient past data')
    assert train.label_end.max()<boundary
    return train


def fit_classifier(train,config):
    x=train[NAMES].to_numpy(dtype=np.float64);y=train.target.to_numpy(dtype=int)
    weights=sample_weights(train)
    # Balance classes using date-weighted class totals; every supported learner
    # receives these weights. LDA cannot accept sample weights: report separately.
    totals=np.bincount(y,weights=weights,minlength=2)
    weights=weights * (weights.sum()/(2*totals[y]))
    family=config['family'];scaler=None
    if family in ['logistic','mlp','gaussian_nb','shrinkage_lda']:
        scaler=StandardScaler().fit(x,sample_weight=weights);x=scaler.transform(x)
    if family=='logistic':model=LogisticRegression(C=.1,max_iter=1200,random_state=42)
    elif family=='lightgbm':model=LGBMClassifier(n_estimators=100,num_leaves=7,learning_rate=.035,min_child_samples=150,reg_lambda=20,n_jobs=2,verbosity=-1,random_state=42,deterministic=True,force_col_wise=True)
    elif family=='catboost':model=CatBoostClassifier(iterations=160,depth=4,learning_rate=.04,l2_leaf_reg=20,thread_count=2,verbose=False,random_seed=42,allow_writing_files=False)
    elif family in ['random_forest','extra_trees']:
        cls=RandomForestClassifier if family=='random_forest' else ExtraTreesClassifier
        model=cls(n_estimators=64,max_depth=7,min_samples_leaf=80,max_features=.7,n_jobs=2,random_state=42)
    elif family=='hist_gradient':model=HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=7,min_samples_leaf=150,l2_regularization=20,learning_rate=.04,early_stopping=False,random_state=42)
    elif family=='mlp':model=MLPClassifier(hidden_layer_sizes=(32,16),activation='relu',alpha=1.,batch_size=512,learning_rate_init=.001,max_iter=80,early_stopping=False,shuffle=False,random_state=42)
    elif family=='gaussian_nb':model=GaussianNB(var_smoothing=1e-3)
    else:model=LinearDiscriminantAnalysis(solver='lsqr',shrinkage='auto',priors=[.5,.5])
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        if family=='shrinkage_lda':model.fit(x,y)
        else:model.fit(x,y,sample_weight=weights)
    return model,scaler,[str(w.message) for w in caught]


def walk_family(panel,config,start,end):
    parts=[];audits=[]
    for boundary in pd.date_range(start,end,freq='QS'):
        end_quarter=min(boundary+pd.offsets.QuarterEnd(),pd.Timestamp(end))
        test=panel.loc[panel.date.between(boundary,end_quarter)].copy()
        if test.empty:continue
        train=train_before(panel,boundary,config['years']);started=time.monotonic()
        model,scaler,fit_warnings=fit_classifier(train,config)
        x=test[NAMES].to_numpy(dtype=np.float64)
        if scaler is not None:x=scaler.transform(x)
        test['score']=model.predict_proba(x)[:,1]
        test['train_prior']=train.target.mean()
        prior=train.groupby('ticker').target.mean();test['ticker_prior']=test.ticker.map(prior).fillna(train.target.mean())
        parts.append(test[['date','ticker','target','label_end','score','train_prior','ticker_prior']])
        audits.append(dict(boundary=boundary,max_train_label_end=train.label_end.max(),train_rows=len(train),test_rows=len(test),seconds=time.monotonic()-started,warnings=fit_warnings))
    return pd.concat(parts,ignore_index=True),audits


def order(result):
    return result['metrics']['balanced_accuracy'],result['metrics']['auc']


def combine(rows):
    reference=rows[0]
    for other in rows[1:]:
        assert reference[['date','ticker','target']].equals(other[['date','ticker','target']])
    combined=reference.copy();combined['score']=np.mean([r.score.to_numpy() for r in rows],axis=0)
    return combined


def run(snapshot,out):
    out.mkdir(parents=True,exist_ok=False)
    deps=[Path(__file__),Path(__file__).with_name('experiment_stock_dnse_walkforward.py'),Path(__file__).with_name('train_stock_direction_v2.py'),Path(__file__).with_name('stock_volume_features.py'),Path(__file__).with_name('collect_vn30_long_history.py'),snapshot/'manifest.json']
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in deps}
    save(out/'protocol.json',dict(configs=CONFIGS,features=NAMES,hashes=hashes,python=platform.python_version(),sklearn=sklearn.__version__,validation='2019-2022; labels mature by 2022-12-31',evaluation='2023-2026 previously inspected research history, not pristine test',selection='within each family 3y/5y by validation balanced accuracy then AUC; overall champion locked before evaluation; never reselect on evaluation',ensemble='equal mean of top3 family winners selected only on validation; ensemble competes with individuals on validation',refit='quarterly, strict label_end < quarter start',threshold=.5,mlp='no random early-stopping validation; shuffle=False; max80 iterations; report convergence warnings',class_weighting='date-weighted balanced loss, except LDA unweighted fit with equal priors; weighted scaling',interest='excluded: no verified release-dated deposit-rate history',production_eligible=False))
    panel,calendar=prepare(snapshot,out)
    trials=[];saved={}
    for i,config in enumerate(CONFIGS):
        print('start',i,config,flush=True)
        rows,audit=walk_family(panel,config,'2019-01-01','2022-12-31')
        rows=rows.loc[rows.label_end<=pd.Timestamp('2022-12-31')].reset_index(drop=True)
        score=metrics(rows.target,rows.score);saved[i]=rows
        trial=dict(id=i,config=config,metrics=score);trials.append(trial)
        save(out/'validation.json',trials);save(out/f'validation_boundaries_{i}.json',audit)
        print('validation',i,'balanced',round(score['balanced_accuracy'],5),'auc',round(score['auc'],5),flush=True)
    family_winners=[max([t for t in trials if t['config']['family']==family],key=order) for family in FAMILIES]
    top3=sorted(family_winners,key=order,reverse=True)[:3]
    ensemble_validation=combine([saved[t['id']] for t in top3]);ensemble=dict(id='ensemble',config=dict(family='ensemble',member_ids=[t['id'] for t in top3]),metrics=metrics(ensemble_validation.target,ensemble_validation.score))
    champion=max(family_winners+[ensemble],key=order)
    save(out/'locked_before_evaluation.json',dict(family_winners=family_winners,ensemble=ensemble,champion=champion))
    evaluation={};predictions={}
    for winner in family_winners:
        name=winner['config']['family'];rows,audit=walk_family(panel,winner['config'],'2023-01-01','2026-12-31')
        predictions[winner['id']]=rows;rows.to_csv(out/f'predictions_{name}.csv',index=False);save(out/f'evaluation_boundaries_{name}.json',audit)
        evaluation[name]=dict(selected=winner,metrics=metrics(rows.target,rows.score),by_year={str(y):metrics(g.target,g.score) for y,g in rows.groupby(rows.date.dt.year)},by_ticker={t:metrics(g.target,g.score) for t,g in rows.groupby('ticker')})
        save(out/'evaluation_progress.json',evaluation)
        print('evaluation',name,evaluation[name]['metrics'],flush=True)
    ensemble_rows=combine([predictions[t['id']] for t in top3]);ensemble_rows.to_csv(out/'predictions_ensemble.csv',index=False)
    evaluation['ensemble']=dict(selected=ensemble,metrics=metrics(ensemble_rows.target,ensemble_rows.score),by_year={str(y):metrics(g.target,g.score) for y,g in ensemble_rows.groupby(ensemble_rows.date.dt.year)},by_ticker={t:metrics(g.target,g.score) for t,g in ensemble_rows.groupby('ticker')})
    rows=ensemble_rows
    baselines={k:metrics(rows.target,v) for k,v in {'always_up':np.full(len(rows),.999),'train_prior':rows.train_prior,'ticker_prior':rows.ticker_prior}.items()}
    champion_name=champion['config']['family'];chosen=ensemble_rows if champion_name=='ensemble' else predictions[champion['id']]
    # Aggregate confusion counts per date to bootstrap blocks without breaking
    # cross-stock dependence; metric is balanced accuracy, not trading returns.
    daily=[]
    for day,g in chosen.groupby('date'):
        y=g.target.to_numpy(dtype=int);p=g.score.to_numpy()>=.5
        daily.append([((y==0)&(~p)).sum(),((y==0)&p).sum(),((y==1)&(~p)).sum(),((y==1)&p).sum()])
    counts=np.asarray(daily);rng=np.random.default_rng(42);bootstrap=[]
    for _ in range(1000):
        starts=rng.integers(0,len(counts),int(np.ceil(len(counts)/20)))
        ix=np.concatenate([(s+np.arange(20))%len(counts) for s in starts])[:len(counts)]
        tn,fp,fn,tp=counts[ix].sum(axis=0);bootstrap.append(.5*(tn/max(tn+fp,1)+tp/max(tp+fn,1)))
    cm=evaluation[champion_name]['metrics'];ci=np.quantile(bootstrap,[.025,.975]).tolist()
    gates=dict(auc_at_least_055=cm['auc']>=.55,balanced_at_least_052=cm['balanced_accuracy']>=.52,both_recalls_at_least_045=min(cm['up_recall'],cm['down_recall'])>=.45,accuracy_beats_baselines=cm['accuracy']>max(b['accuracy'] for b in baselines.values()),brier_beats_train_prior=cm['brier']<baselines['train_prior']['brier'],bootstrap_lower_above_05=ci[0]>.5)
    save(out/'report.json',dict(evaluation=evaluation,baselines=baselines,locked_champion=champion_name,champion_balanced_accuracy_ci95=ci,champion_quality_gates=gates,production_eligible=False,limitations=['Evaluation years already inspected; multiple comparisons','Unresolved price/volume corporate-action basis','Current VN30 constituents have survivorship bias','Deposit-rate history unavailable','No fee-aware execution backtest or prospective evaluation'],market_model_unchanged=True))
    assert all(hashlib.sha256(p.read_bytes()).hexdigest()==hashes[p.name] for p in deps)
    save(out/'checksums.json',{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()})
    print('FINISHED champion',champion_name,'gates',gates,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--snapshot',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();run(args.snapshot,args.output)

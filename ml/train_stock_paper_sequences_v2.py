"""Transparent adaptation inspired by IJSR SR26108235429; not exact replication."""
import argparse,hashlib,json,time,random,copy
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error,mean_squared_error,accuracy_score,balanced_accuracy_score,confusion_matrix,f1_score
from xgboost import XGBRegressor,Booster,DMatrix
import torch
from torch import nn
from torch.utils.data import TensorDataset,DataLoader
from stock_regime_transfer_features import load_verified_frames,assemble_panel,class_labels
from stock_paper_sequences import build_sequences,INPUT_NAMES,SEQUENCE_LENGTH
from train_stock_regime_transfer import save,same_cohort
from train_stock_direction_v2 import sample_weights

FAMILIES=['ridge','xgboost','lstm','gru']
NN_CONFIG=dict(hidden_size=16,layers=1,max_epochs=25,patience=4,min_delta=.001,batch_size=512,learning_rate=.001,weight_decay=.001,clip_norm=1.)
XGB_CONFIG=dict(n_estimators=120,max_depth=3,learning_rate=.035,min_child_weight=50,reg_alpha=.1,reg_lambda=20,colsample_bytree=.7,subsample=1.,n_jobs=2,tree_method='hist',objective='reg:squarederror',random_state=42)


class ReturnRNN(nn.Module):
    def __init__(self,family,inputs=len(INPUT_NAMES)):
        super().__init__();layer=nn.LSTM if family=='lstm' else nn.GRU
        self.recurrent=layer(inputs,NN_CONFIG['hidden_size'],batch_first=True)
        self.head=nn.Linear(NN_CONFIG['hidden_size'],1)
    def forward(self,x):
        sequence,_=self.recurrent(x)
        return self.head(sequence[:,-1]).squeeze(-1)


def seed_all(seed):
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)


def fit_scaler(x):
    scaler=MinMaxScaler(clip=False);scaler.fit(x.reshape(-1,x.shape[-1]));return scaler


def scale_sequences(scaler,x):
    return scaler.transform(x.reshape(-1,x.shape[-1])).reshape(x.shape).astype(np.float32)


def infer(net,x):
    net.eval();parts=[]
    with torch.no_grad():
        for start in range(0,len(x),512):parts.append(net(torch.from_numpy(x[start:start+512])).numpy())
    return np.concatenate(parts)


def optimize(net,x,y,weights,epochs,validation=None):
    dataset=TensorDataset(torch.from_numpy(x),torch.tensor(y,dtype=torch.float32),torch.tensor(weights,dtype=torch.float32))
    generator=torch.Generator().manual_seed(42)
    loader=DataLoader(dataset,batch_size=NN_CONFIG['batch_size'],shuffle=True,generator=generator,num_workers=0)
    optimizer=torch.optim.AdamW(net.parameters(),lr=NN_CONFIG['learning_rate'],weight_decay=NN_CONFIG['weight_decay'])
    best=float('inf');best_epoch=1;stale=0;history=[]
    for epoch in range(1,epochs+1):
        net.train();total=0.;count=0
        for xb,yb,wb in loader:
            optimizer.zero_grad();estimate=net(xb);loss=((estimate-yb).square()*wb).mean()
            if not torch.isfinite(loss):raise ValueError('Nonfinite neural loss')
            loss.backward();nn.utils.clip_grad_norm_(net.parameters(),NN_CONFIG['clip_norm']);optimizer.step()
            total+=float(loss.detach())*len(xb);count+=len(xb)
        entry=dict(epoch=epoch,training_mse=total/count)
        if validation is not None:
            vx,vy,vw=validation;pred=infer(net,vx);score=float(np.average((pred-vy)**2,weights=vw));entry['inner_mse']=score
            if score<best-NN_CONFIG['min_delta']:best=score;best_epoch=epoch;stale=0
            else:stale+=1
        history.append(entry)
        if validation is not None and stale>=NN_CONFIG['patience']:break
    return best_epoch,history


def fit_predict(train,test,x,family,boundary,calendar,out,phase):
    ids=train.sequence_id.to_numpy(int);testids=test.sequence_id.to_numpy(int)
    train_x=x[ids];test_x=x[testids];target=train.target_z.to_numpy(np.float32);weights=sample_weights(train)
    audit={};modeldir=out/'models';modeldir.mkdir(exist_ok=True)
    stamp=f'{phase}_{family}_{boundary.date()}'
    if family in ['lstm','gru']:
        position=calendar.searchsorted(train.date.max(), side="right")
        inner_boundary=calendar[max(0,position-126)]
        core=train.loc[train.label_end<inner_boundary];valid=train.loc[train.date>=inner_boundary]
        if len(core)<500 or len(valid)<200:raise ValueError('Insufficient chronological early-stopping cohort')
        assert core.label_end.max()<inner_boundary
        core_x=x[core.sequence_id.to_numpy(int)];scaler=fit_scaler(core_x)
        sx=scale_sequences(scaler,core_x);vx=scale_sequences(scaler,x[valid.sequence_id.to_numpy(int)])
        seed_all(42);net=ReturnRNN(family)
        chosen,history=optimize(net,sx,core.target_z.to_numpy(np.float32),sample_weights(core),NN_CONFIG['max_epochs'],validation=(vx,valid.target_z.to_numpy(np.float32),sample_weights(valid)))
        audit=dict(inner_boundary=inner_boundary,inner_train_max_label_end=core.label_end.max(),inner_validation_max_label_end=valid.label_end.max(),inner_train_rows=len(core),inner_validation_rows=len(valid),selected_epochs=chosen,early_stopping_history=history)
        # Refit a fresh model on all mature outer training rows with the
        # epoch count chosen above. No model/scale ever sees test labels.
        scaler=fit_scaler(train_x);sx=scale_sequences(scaler,train_x);vx=scale_sequences(scaler,test_x)
        seed_all(42);net=ReturnRNN(family);_,final_history=optimize(net,sx,target,weights,chosen)
        prediction=infer(net,vx);torch.save(net.state_dict(),modeldir/f'{stamp}.pt')
        audit['refit_history']=final_history
        # Validate the saved research checkpoint using weights-only restore.
        restored=ReturnRNN(family);restored.load_state_dict(torch.load(modeldir/f'{stamp}.pt',weights_only=True,map_location='cpu'))
        np.testing.assert_allclose(infer(restored,vx[:16]),prediction[:16],atol=1e-6,rtol=1e-6)
    else:
        scaler=fit_scaler(train_x);sx=scale_sequences(scaler,train_x).reshape(len(train),-1);vx=scale_sequences(scaler,test_x).reshape(len(test),-1)
        if family=='ridge':
            model=Ridge(alpha=100.);model.fit(sx,target,sample_weight=weights);prediction=model.predict(vx)
            save(modeldir/f'{stamp}.json',dict(coefficients=model.coef_.tolist(),intercept=float(model.intercept_)))
        else:
            model=XGBRegressor(**XGB_CONFIG);model.fit(sx,target,sample_weight=weights);prediction=model.predict(vx)
            model.get_booster().save_model(modeldir/f'{stamp}.json')
            restored=Booster();restored.load_model(modeldir/f'{stamp}.json')
            np.testing.assert_allclose(restored.predict(DMatrix(vx[:16])),prediction[:16],atol=1e-6,rtol=1e-6)
    save(modeldir/f'{stamp}_scaler.json',dict(min=scaler.min_.tolist(),scale=scaler.scale_.tolist(),data_min=scaler.data_min_.tolist(),data_max=scaler.data_max_.tolist(),feature_names=INPUT_NAMES,sequence_length=SEQUENCE_LENGTH))
    if not np.isfinite(prediction).all():raise ValueError('Nonfinite regression output')
    return prediction,audit


def assess(rows):
    true_z=rows.target_z.to_numpy();pred_z=rows.predicted_z.to_numpy();actual=rows.future_log_return.to_numpy();pred=pred_z*rows.horizon_sigma.to_numpy()
    y=rows.label.to_numpy(int);labels=class_labels(pred,rows.horizon_sigma)
    cm=confusion_matrix(y,labels,labels=[0,1,2]);recall=np.divide(np.diag(cm),cm.sum(axis=1),out=np.zeros(3),where=cm.sum(axis=1)>0)
    price_true=rows.anchor_close.to_numpy()*np.exp(actual);price_pred=rows.anchor_close.to_numpy()*np.exp(pred)
    if not np.isfinite(price_pred).all():raise ValueError('Nonfinite reconstructed prices')
    return dict(rows=len(rows),mae_z=float(mean_absolute_error(true_z,pred_z)),rmse_z=float(np.sqrt(mean_squared_error(true_z,pred_z))),mae_log_return=float(mean_absolute_error(actual,pred)),rmse_log_return=float(np.sqrt(mean_squared_error(actual,pred))),price_mae_vnd=float(mean_absolute_error(price_true,price_pred)),price_rmse_vnd=float(np.sqrt(mean_squared_error(price_true,price_pred))),price_mape_percent=float(np.mean(np.abs(np.expm1(pred-actual)))*100),direction_accuracy=float(accuracy_score(actual>0,pred>0)),binary_balanced_accuracy=float(balanced_accuracy_score(actual>0,pred>0)),predicted_up_rate=float((pred>0).mean()),actual_up_rate=float((actual>0).mean()),macro_f1=float(f1_score(y,labels,labels=[0,1,2],average='macro',zero_division=0)),balanced_three_class=float(recall.mean()),three_class_accuracy=float(accuracy_score(y,labels)),recall_three_class=recall.tolist(),predicted_class_counts=np.bincount(labels,minlength=3).tolist(),confusion_matrix=cm.tolist(),price_reconstruction='P(t)*exp(predicted_z*sigma(t)); normalized inputs, not raw absolute-price learning')


def detailed(rows):
    return dict(overall=assess(rows),by_year={str(y):assess(g) for y,g in rows.groupby(rows.date.dt.year)},by_ticker={t:assess(g) for t,g in rows.groupby('ticker')})


def walk(panel,x,calendar,family,start,end,out,phase):
    parts=[];audits=[]
    for boundary in pd.date_range(start,end,freq='2QS-JAN'):
        last=min(boundary+pd.DateOffset(months=6)-pd.Timedelta(days=1),pd.Timestamp(end))
        test=panel.loc[panel.date.between(boundary,last)].copy()
        if test.empty:continue
        train=panel.loc[(panel.date<boundary)&(panel.label_end<boundary)&(panel.date>=boundary-pd.DateOffset(years=3))]
        if len(train)<800:raise ValueError('Insufficient mature sequence training')
        assert train.label_end.max()<boundary
        started=time.monotonic();prediction,audit=fit_predict(train,test,x,family,boundary,calendar,out,phase)
        result=test[['date','ticker','label','label_end','future_log_return','horizon_sigma','target_z','anchor_close']].copy();result['predicted_z']=prediction;result['past_mean_z']=float(train.target_z.mean());parts.append(result)
        audits.append(dict(boundary=boundary,train_rows=len(train),test_rows=len(test),max_train_label_end=train.label_end.max(),seconds=time.monotonic()-started,**audit));save(out/f'{phase}_{family}_boundaries.json',audits)
        print(phase,family,str(boundary.date()),'complete',round(audits[-1]['seconds'],1),'sec','epochs',audit.get('selected_epochs'),flush=True)
    result=pd.concat(parts,ignore_index=True)
    result.to_csv(out/f'{phase}_{family}_all_oos.csv',index=False)
    return result


def blend(members):
    same_cohort(members);result=members[0].copy();result['predicted_z']=np.mean([m.predicted_z.to_numpy() for m in members],axis=0);return result


def base_rows(reference):
    zero=reference.copy();zero['predicted_z']=0.
    mean=reference.copy();mean['predicted_z']=reference.past_mean_z
    return dict(last_price=zero,past_mean_return=mean)


def uncertainty(rows):
    daily=[]
    for day,g in rows.groupby('date',sort=True):
        y=g.future_log_return.to_numpy()>0;p=g.predicted_z.to_numpy()>0
        error=(g.predicted_z.to_numpy()*g.horizon_sigma.to_numpy()-g.future_log_return.to_numpy())**2
        baseline=g.future_log_return.to_numpy()**2
        daily.append([((~y)&(~p)).sum(),((~y)&p).sum(),(y&(~p)).sum(),(y&p).sum(),error.sum(),baseline.sum(),len(g)])
    daily=np.asarray(daily,float);result={}
    for block in [20,60]:
        rng=np.random.default_rng(42+block);balanced=[];gains=[]
        for _ in range(1000):
            starts=rng.integers(0,len(daily),int(np.ceil(len(daily)/block)))
            ix=np.concatenate([(start+np.arange(block))%len(daily) for start in starts])[:len(daily)]
            tn,fp,fn,tp,se,bse,n=daily[ix].sum(axis=0)
            balanced.append(.5*(tn/max(tn+fp,1)+tp/max(tp+fn,1)))
            gains.append(np.sqrt(bse/n)-np.sqrt(se/n))
        result[str(block)]=dict(balanced_direction_ci95=np.quantile(balanced,[.025,.975]).tolist(),return_rmse_gain_vs_last_price_ci95=np.quantile(gains,[.025,.975]).tolist())
    return result


def run(snapshot,out,paper):
    out.mkdir(parents=True,exist_ok=False);root=Path(__file__).resolve().parent
    deps=[Path(__file__),root/'stock_paper_sequences.py',root/'stock_regime_transfer_features.py',root/'train_stock_regime_transfer.py',root/'train_stock_direction_v2.py',root/'stock_volume_features.py',root/'collect_vn30_long_history.py',snapshot/'crosscheck.json',paper]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in deps}
    save(out/'protocol.json',dict(created_date='2026-10-26',revision='v2: inner window anchored at latest available mature training date, not outer boundary across data gaps; v1 failure preserved',paper_doi='10.21275/SR26108235429',paper_pdf_sha256=hashes[str(paper)],replication='Inspired adaptation only: source omits dataset list/dates, code, exact networks, sequence length and tuned hyperparameters; no96.41% reproduction claim',sources=hashes,features=INPUT_NAMES,length=SEQUENCE_LENGTH,target='20-session log return normalized by past20-session sigma; price reconstructed only for metrics',raw_price_input=False,refit='every6calendar months for all models to bound CPU; train3years; label_end<boundary',validation='2019-2022 labels mature by2022-12-31',evaluation='2023-2026 repeatedly inspected retrospective',nn_parameters=NN_CONFIG,xgb_parameters=XGB_CONFIG,ridge_alpha=100.,uncertainty='1000 circular blocks20/60 exchange dates, all same-day stocks kept together; locked champion only',scaler='MinMax fit on training sequences only; no clipping/fit on future; inner scaler core-only, final scaler mature-outer-train-only',early_stopping='last126 exchange sessions ending at latest available mature training date; not anchored to outer boundary over source gaps; inner core label_end<inner start; inner labels mature before outer boundary; select epoch count then fresh refit all mature past',minibatch_shuffle='Training sequences shuffled only after chronological split; states reset per sample; no random train/test split',families=FAMILIES,hybrids='equal predicted-z mean XGB+LSTM and LSTM+GRU; no in-sample stacking',selection='validation direction balanced accuracy, then lower log-return RMSE; fixed before retrospective evaluation',known_limits=['Current30 survivorship','Source adjusted-price basis unverified','Future-invalid-path filtering may bias evaluation coverage','Already inspected test years','No interest/fundamental data','No actual paper benchmark reproduction'],production_eligible=False))
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    frames,audit=load_verified_frames(snapshot);save(out/'source_audit.json',audit);panel,calendar=assemble_panel(frames);panel,x=build_sequences(frames,panel,calendar)
    save(out/'panel_summary.json',dict(rows=len(panel),tickers=panel.ticker.nunique(),first=panel.date.min(),last=panel.date.max(),shape=list(x.shape),no_compressed_calendar=True))
    panel.groupby('ticker').agg(rows=('date','size'),first=('date','min'),last=('date','max')).to_csv(out/'coverage.csv')
    print('PANEL',x.shape,flush=True);validation={};vr={}
    for family in FAMILIES:
        rows=walk(panel,x,calendar,family,'2019-01-01','2022-12-31',out,'validation');rows=rows.loc[rows.label_end<=pd.Timestamp('2022-12-31')].reset_index(drop=True);vr[family]=rows;validation[family]=detailed(rows);save(out/'validation.json',validation)
    same_cohort(list(vr.values()))
    vr['xgb_lstm_blend']=blend([vr['xgboost'],vr['lstm']]);vr['lstm_gru_blend']=blend([vr['lstm'],vr['gru']])
    for name in ['xgb_lstm_blend','lstm_gru_blend']:validation[name]=detailed(vr[name]);vr[name].to_csv(out/f'validation_{name}_predictions.csv',index=False)
    champion=max(validation,key=lambda name:(validation[name]['overall']['binary_balanced_accuracy'],-validation[name]['overall']['rmse_log_return']))
    save(out/'locked_before_evaluation.json',dict(champion=champion,validation=validation,baselines={n:detailed(r) for n,r in base_rows(vr['ridge']).items()}))
    evaluation={};er={}
    for family in FAMILIES:
        rows=walk(panel,x,calendar,family,'2023-01-01','2026-12-31',out,'evaluation');er[family]=rows;evaluation[family]=detailed(rows);save(out/'evaluation_progress.json',evaluation)
    same_cohort(list(er.values()));er['xgb_lstm_blend']=blend([er['xgboost'],er['lstm']]);er['lstm_gru_blend']=blend([er['lstm'],er['gru']])
    for name in ['xgb_lstm_blend','lstm_gru_blend']:evaluation[name]=detailed(er[name]);er[name].to_csv(out/f'evaluation_{name}_predictions.csv',index=False)
    baseline={n:detailed(r) for n,r in base_rows(er['ridge']).items()}
    chosen=evaluation[champion]['overall'];intervals=uncertainty(er[champion])
    gates=dict(direction_beats_always_up=chosen['direction_accuracy']>chosen['actual_up_rate'],direction_balanced_at_least052=chosen['binary_balanced_accuracy']>=.52,return_rmse_beats_both_baselines=chosen['rmse_log_return']<min(r['overall']['rmse_log_return'] for r in baseline.values()),direction_ci_lower_above05_both_blocks=all(ci['balanced_direction_ci95'][0]>.5 for ci in intervals.values()))
    save(out/'report.json',dict(validation=validation,evaluation=evaluation,baselines=baseline,locked_champion=champion,quality_gates=gates,block_bootstrap_champion=intervals,production_eligible=False,market_model_changed=False,reason='Retrospective unverified-source research; no forward or execution evidence'))
    assert all(hashlib.sha256(p.read_bytes()).hexdigest()==hashes[str(p)] for p in deps)
    save(out/'checksums.json',{str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file()})
    print('FINISHED',champion,gates,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--snapshot',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--paper',type=Path,required=True);args=parser.parse_args();run(args.snapshot,args.output,args.paper)

"""Google-2017-inspired binary sequence experiment on supplied Vietnamese history."""
import copy,json,time,random
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import DataLoader,TensorDataset
from train_stock_direction_v2 import load,STOCKS,metrics,sample_weights
from equity_data import digest

OUT=Path('ml/reports/google_rnn_local_20261026')
SNAP=Path('ml/data/research/vn30_2006_20261023')
OHLCV=['Open','High','Low','Close','Volume']
CONFIG=dict(length=30,hidden=16,layers=2,batch=1024,max_epochs=100,patience=8,min_delta=.0005,lr=.001,seed=42)

class DirectionSequence(nn.Module):
 def __init__(self,family):
  super().__init__();layer=nn.LSTM if family=='lstm' else nn.GRU
  self.recurrent=layer(5,CONFIG['hidden'],num_layers=CONFIG['layers'],batch_first=True)
  self.head=nn.Linear(CONFIG['hidden'],1)
 def forward(self,x):
  seq,_=self.recurrent(x);return self.head(seq[:,-1]).squeeze(-1)

def seed():
 random.seed(42);np.random.seed(42);torch.manual_seed(42)

def normalize_window(window):
 lo=window.min(axis=0);span=window.max(axis=0)-lo
 return np.where(span>0,2*(window-lo)/np.where(span>0,span,1)-1,0).astype(np.float32)

def build(frames,horizon):
 calendar=frames['VNINDEX'].index;market_valid=frames['VNINDEX'].valid.reindex(calendar).fillna(False).to_numpy(bool)
 rows=[];arrays=[]
 for ticker in STOCKS:
  f=frames[ticker].reindex(calendar);valid=f.valid.fillna(False).to_numpy(bool).copy()
  raw=f[OHLCV].to_numpy(float);valid &= np.isfinite(raw).all(axis=1)&(raw>0).all(axis=1)&(raw[:,1]>=raw[:,[0,2,3]].max(axis=1))&(raw[:,2]<=raw[:,[0,1,3]].min(axis=1))
  for pos in range(29,len(calendar)-horizon):
   if not valid[pos-29:pos+horizon+1].all() or not market_valid[pos:pos+horizon+1].all():continue
   arrays.append(normalize_window(raw[pos-29:pos+1]))
   rows.append(dict(date=calendar[pos],ticker=ticker,label_end=calendar[pos+horizon],target=int(raw[pos+horizon,3]>raw[pos,3])))
 panel=pd.DataFrame(rows);order=panel.sort_values(['date','ticker']).index.to_numpy();x=np.asarray(arrays,np.float32)[order];panel=panel.iloc[order].reset_index(drop=True);panel['sequence_id']=np.arange(len(panel))
 assert not panel.duplicated(['date','ticker']).any();assert np.isfinite(x).all()
 return panel,x

def infer(net,x):
 net.eval();parts=[]
 with torch.no_grad():
  for start in range(0,len(x),2048):parts.append(torch.sigmoid(net(torch.from_numpy(x[start:start+2048]))).numpy())
 return np.concatenate(parts)

def train(family,panel,x,epochs,validation=None,stamp='fit'):
 seed();net=DirectionSequence(family);optim=torch.optim.Adam(net.parameters(),lr=CONFIG['lr'])
 ids=panel.sequence_id.to_numpy(int);w=sample_weights(panel).astype(np.float32)
 data=TensorDataset(torch.from_numpy(x[ids]),torch.tensor(panel.target.to_numpy(),dtype=torch.float32),torch.from_numpy(w))
 loader=DataLoader(data,batch_size=CONFIG['batch'],shuffle=True,generator=torch.Generator().manual_seed(42),num_workers=0)
 best=-float('inf');best_epoch=1;best_state=None;stale=0;history=[]
 for epoch in range(1,epochs+1):
  net.train();total=0
  for xb,yb,wb in loader:
   optim.zero_grad();loss=(nn.functional.binary_cross_entropy_with_logits(net(xb),yb,reduction='none')*wb).mean()
   if not torch.isfinite(loss):raise ValueError('Nonfinite loss')
   loss.backward();nn.utils.clip_grad_norm_(net.parameters(),1.);optim.step();total+=float(loss.detach())*len(xb)
  record=dict(epoch=epoch,train_loss=total/len(panel))
  if validation is not None:
   p=infer(net,x[validation.sequence_id.to_numpy(int)]);m=metrics(validation.target,p);record['validation']=m
   score=m['balanced_accuracy']
   if score>best+CONFIG['min_delta']:
    best=score;best_epoch=epoch;best_state=copy.deepcopy(net.state_dict());stale=0
   else:stale+=1
  history.append(record)
  if epoch==1 or epoch%5==0:print(stamp,'epoch',epoch,'loss',round(record['train_loss'],4),'validation',round(record.get('validation',{}).get('balanced_accuracy',0),4),flush=True)
  if validation is not None and stale>=CONFIG['patience']:break
 if validation is not None:net.load_state_dict(best_state)
 return net,best_epoch if validation is not None else epochs,history

def run():
 torch.set_num_threads(2)
 OUT.mkdir(parents=True,exist_ok=False)
 protocol=dict(reference='Di Persio & Honchar 2017; Google OHLCV 30-day sequence',adaptation='Pooled Vietnamese stocks; all supplied history from 2006; two layers of 16 hidden units, PyTorch default recurrent initialization/gates; these are chosen settings, not exact paper replication',config=CONFIG,horizons=[5,10,20],normalization='Per-channel min-max [-1,1] within each past 30-session window only; constant channel maps to zero',label='Close(t+h)>Close(t)',validation='Train labels mature before 2019-01-01; validation dates 2019–2022 and labels mature by 2022-12-31; choose epoch/family by balanced accuracy then AUC',evaluation='Refit validation-selected architecture/epoch on all labels mature before 2023-01-01; fixed-weight test 2023 onwards; no test-based selection',history='Expanding all valid supplied data; no rolling history truncation',snapshot_sha256=digest(SNAP/'manifest.json'),source_sha256=digest(__file__),limitations=['Previously inspected test years; historical comparison not blind forward test','Current basket survivorship and unverified provider corporate actions','Overlapping labels/correlated stocks','Samples differ across horizons and from tabular experiments'],production_eligible=False)
 (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2))
 frames,events,audits=load(SNAP);(OUT/'data_audit.json').write_text(json.dumps(audits,indent=2));pd.DataFrame(events).to_csv(OUT/'quarantined_sessions.csv',index=False)
 results={}
 for horizon in [5,10,20]:
  hdir=OUT/f't{horizon}';hdir.mkdir();panel,x=build(frames,horizon)
  panel.groupby('ticker').agg(rows=('date','size'),first=('date','min'),last=('date','max')).to_csv(hdir/'coverage.csv')
  tr=panel.loc[panel.label_end<pd.Timestamp('2019-01-01')];v=panel.loc[panel.date.between('2019-01-01','2022-12-31')&(panel.label_end<=pd.Timestamp('2022-12-31'))]
  te=panel.loc[panel.date>=pd.Timestamp('2023-01-01')];refit=panel.loc[panel.label_end<pd.Timestamp('2023-01-01')]
  assert tr.label_end.max()<v.date.min();assert refit.label_end.max()<te.date.min();assert tr.date.min().year==2006
  boundary=dict(train_rows=len(tr),train_first=str(tr.date.min().date()),last_train_label=str(tr.label_end.max().date()),validation_rows=len(v),validation_last_label=str(v.label_end.max().date()),refit_rows=len(refit),last_refit_label=str(refit.label_end.max().date()),test_rows=len(te))
  (hdir/'boundaries.json').write_text(json.dumps(boundary,indent=2));print('HORIZON',horizon,boundary,flush=True)
  trials=[]
  for family in ['lstm','gru']:
   net,epoch,history=train(family,tr,x,100,validation=v,stamp=f'T{horizon}-{family}-validation');score=infer(net,x[v.sequence_id.to_numpy(int)])
   torch.save(net.state_dict(),hdir/f'validation_{family}.pt');(hdir/f'history_{family}.json').write_text(json.dumps(history,indent=2))
   trials.append(dict(family=family,epochs=epoch,metrics=metrics(v.target,score)));print('VALIDATION_RESULT',horizon,trials[-1],flush=True)
  winner=max(trials,key=lambda a:(a['metrics']['balanced_accuracy'],a['metrics']['auc']))
  (hdir/'locked_before_test.json').write_text(json.dumps(dict(winner=winner,trials=trials),indent=2))
  net,_,history=train(winner['family'],refit,x,winner['epochs'],stamp=f'T{horizon}-test-refit');score=infer(net,x[te.sequence_id.to_numpy(int)])
  torch.save(net.state_dict(),hdir/'evaluated_model.pt');restored=DirectionSequence(winner['family']);restored.load_state_dict(torch.load(hdir/'evaluated_model.pt',weights_only=True));np.testing.assert_allclose(infer(restored,x[te.sequence_id.to_numpy(int)[:32]]),score[:32],atol=1e-7)
  pred=te[['date','ticker','label_end','target']].copy();pred['score']=score;pred.to_csv(hdir/'predictions.csv',index=False)
  prior=float(refit.target.mean());result=dict(selected=winner,model=metrics(te.target,score),majority=metrics(te.target,np.full(len(te),prior)),always_up_accuracy=float(te.target.mean()),per_year={str(y):metrics(g.target,g.score) for y,g in pred.groupby(pred.date.dt.year)},per_ticker={t:metrics(g.target,g.score) for t,g in pred.groupby('ticker')},boundaries=boundary,production_eligible=False)
  results[str(horizon)]=result;(hdir/'results.json').write_text(json.dumps(result,indent=2));(OUT/'results.json').write_text(json.dumps(results,indent=2));print('TEST_RESULT',horizon,result['model'],flush=True)
  # Save a fresh final research candidate trained on every mature label, using validation-only settings.
  final,_,_=train(winner['family'],panel,x,winner['epochs'],stamp=f'T{horizon}-full-history');torch.save(final.state_dict(),hdir/'candidate_full_history.pt')
  (hdir/'candidate_contract.json').write_text(json.dumps(dict(family=winner['family'],config=CONFIG,epochs=winner['epochs'],features=OHLCV,horizon=horizon,normalization=protocol['normalization'],rows=len(panel),first=str(panel.date.min().date()),last_feature=str(panel.date.max().date()),last_label=str(panel.label_end.max().date()),sha256=digest(hdir/'candidate_full_history.pt'),production_eligible=False),indent=2))
 print('DONE',flush=True)
if __name__=='__main__':run()

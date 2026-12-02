"""Registered staged sweep: history, pooling, architecture, dropout, learning rate, inputs and seeds."""
import copy,json,random,time,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import DataLoader,TensorDataset
from experiment_google_rnn_local_20261026 import build,normalize_window,OHLCV
from train_stock_direction_v2 import load,metrics,sample_weights
from equity_data import digest

OUT=Path('ml/reports/google_rnn_sweep_20261026')
SNAP=Path('ml/data/research/vn30_2006_20261023')
BASE=dict(hidden=16,layers=1,dropout=0.,lr=.001,norm='channel',max_epochs=20,patience=4)

class SweepRNN(nn.Module):
 def __init__(self,cfg):
  super().__init__();layer=nn.LSTM if cfg['family']=='lstm' else nn.GRU
  self.recurrent=layer(5,cfg['hidden'],num_layers=cfg['layers'],dropout=cfg['dropout'] if cfg['layers']>1 else 0.,batch_first=True)
  self.drop=nn.Dropout(cfg['dropout']);self.head=nn.Linear(cfg['hidden'],1)
 def forward(self,x):
  seq,_=self.recurrent(x);return self.head(self.drop(seq[:,-1])).squeeze(-1)

def save(path,obj):path.write_text(json.dumps(obj,indent=2,default=str))
def seed_all(seed):random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)
def prob(net,x):
 net.eval();parts=[]
 with torch.no_grad():
  for i in range(0,len(x),2048):parts.append(torch.sigmoid(net(torch.from_numpy(x[i:i+2048]))).numpy())
 return np.concatenate(parts)

def alternate_window(raw,kind):
 if kind=='joint_price':
  z=raw.copy();lo=raw[:,:4].min();span=raw[:,:4].max()-lo;z[:,:4]=2*(raw[:,:4]-lo)/(span if span else 1)-1
  z[:,4]=normalize_window(raw)[:,4];return z.astype(np.float32)
 if kind=='relative':
  z=raw.copy();z[:,:4]=np.log(raw[:,:4]/raw[-1,3]);z[:,4]=np.log(raw[:,4]/raw[:,4].mean());return z.astype(np.float32)
 raise ValueError(kind)

def train_slice(panel,boundary,years):
 tr=panel.loc[panel.label_end<pd.Timestamp(boundary)]
 if years:tr=tr.loc[tr.date>=pd.Timestamp(boundary)-pd.DateOffset(years=years)]
 return tr

def fit_one(tr,v,x,cfg,seed=42,epochs=None):
 seed_all(seed);net=SweepRNN(cfg);optim=torch.optim.Adam(net.parameters(),lr=cfg['lr'])
 w=sample_weights(tr).astype(np.float32);data=TensorDataset(torch.from_numpy(x[tr.sequence_id.to_numpy(int)]),torch.tensor(tr.target.to_numpy(),dtype=torch.float32),torch.from_numpy(w))
 loader=DataLoader(data,batch_size=1024 if len(tr)>3000 else 256,shuffle=True,generator=torch.Generator().manual_seed(seed),num_workers=0)
 best=-1.;chosen=1;state=None;stale=0;history=[]
 for epoch in range(1,(epochs or cfg['max_epochs'])+1):
  net.train();total=0
  for xb,yb,wb in loader:
   optim.zero_grad();loss=(nn.functional.binary_cross_entropy_with_logits(net(xb),yb,reduction='none')*wb).mean()
   if not torch.isfinite(loss):raise ValueError('Nonfinite loss')
   loss.backward();nn.utils.clip_grad_norm_(net.parameters(),1.);optim.step();total+=float(loss.detach())*len(xb)
  entry=dict(epoch=epoch,train_loss=total/len(tr))
  if v is not None and len(v):
   pp=prob(net,x[v.sequence_id.to_numpy(int)]);yy=v.target.to_numpy();pred=pp>=.5
   score=.5*(np.mean(pred[yy==1]) + np.mean(~pred[yy==0])) if len(np.unique(yy))==2 else float(np.mean(pred==yy))
   entry['balanced_accuracy']=float(score)
   if score>best+.0005:best=score;chosen=epoch;state=copy.deepcopy(net.state_dict());stale=0
   else:stale+=1
  history.append(entry)
  if v is not None and len(v) and stale>=cfg['patience']:break
 if state is not None:net.load_state_dict(state)
 return net,chosen if v is not None and len(v) else (epochs or cfg['max_epochs']),history

def evaluate_recipe(panel,x,cfg,phase,directory,seed=42,selection=None):
 directory.mkdir(parents=True,exist_ok=True)
 boundary='2019-01-01' if phase=='validation' else '2023-01-01'
 tr=train_slice(panel,boundary,cfg['years'])
 target=panel.loc[panel.date.between('2019-01-01','2022-12-31')&(panel.label_end<=pd.Timestamp('2022-12-31'))] if phase=='validation' else panel.loc[panel.date>=pd.Timestamp('2023-01-01')]
 assert tr.label_end.max()<target.date.min()
 # Always fit a pooled model: primary for pooled recipes, explicit fallback for cold-start stocks in individual recipes.
 selected_epochs=None if selection is None else selection['pooled_epochs']
 net,chosen,history=fit_one(tr,target if phase=='validation' else None,x,cfg,seed,selected_epochs)
 output=target[['date','ticker','label_end','target','sequence_id']].copy();output['score']=prob(net,x[target.sequence_id.to_numpy(int)]);output['prior']=float(tr.target.mean());output['fallback']=cfg['scope']=='individual'
 torch.save(net.state_dict(),directory/'pooled.pt');audits=dict(train_rows=len(tr),train_first=str(tr.date.min().date()),last_label=str(tr.label_end.max().date()),pooled_epochs=chosen,history=history,individual={},seed=seed)
 if cfg['scope']=='individual':
  for ticker,g in target.groupby('ticker'):
   tt=tr.loc[tr.ticker==ticker]
   if len(tt)<128 or tt.target.nunique()<2:
    audits['individual'][ticker]=dict(fallback=True,reason='Fewer than 128 mature training samples or one class',train_rows=len(tt));continue
   selected=(selection or {}).get('individual',{}).get(ticker,{})
   epoch=selected.get('epochs',selected_epochs or chosen)
   local,ep,hist=fit_one(tt,g if phase=='validation' else None,x,cfg,seed,None if phase=='validation' else epoch)
   output.loc[g.index,'score']=prob(local,x[g.sequence_id.to_numpy(int)]);output.loc[g.index,'prior']=float(tt.target.mean());output.loc[g.index,'fallback']=False
   torch.save(local.state_dict(),directory/f'{ticker}.pt');audits['individual'][ticker]=dict(fallback=False,train_rows=len(tt),first=str(tt.date.min().date()),last_label=str(tt.label_end.max().date()),epochs=ep,history=hist)
 output.to_csv(directory/'predictions.csv',index=False);save(directory/'audit.json',audits)
 m=metrics(output.target,output.score);record=dict(config=cfg,metrics=m,baseline=metrics(output.target,output.prior),always_up_accuracy=float(output.target.mean()),fallback_rows=int(output.fallback.sum()),actual_individual_models=sum(not v['fallback'] for v in audits['individual'].values()),selection=audits)
 save(directory/'results.json',record)
 print(phase,str(directory), 'accuracy',round(m['accuracy'],4),'balanced',round(m['balanced_accuracy'],4),'AUC',round(m['auc'],4),'locals',record['actual_individual_models'],flush=True)
 return record

def rank(record):return record['metrics']['balanced_accuracy'],record['metrics']['auc'],-record['metrics']['brier']

def run():
 torch.set_num_threads(1);OUT.mkdir(parents=True,exist_ok=False)
 stage_a=[dict(BASE,family=f,scope=s,years=y) for f in ['lstm','gru'] for s in ['pooled','individual'] for y in [0,5,10]]
 tuning=[dict(hidden=32),dict(hidden=64),dict(layers=2),dict(dropout=.2),dict(lr=.0003),dict(lr=.003),dict(norm='joint_price'),dict(norm='relative')]
 protocol=dict(source_sha256=digest(__file__),snapshot_sha256=digest(SNAP/'manifest.json'),stage_a=stage_a,stage_b='On T+5 validation winner, change one factor at a time using eight registered variants; max 30 epochs, patience 5. Not exhaustive Cartesian grid.',stage_b_variants=tuning,stage_c='Transfer T+5-selected pooled, individual and all-history recipes to T+10/T+20; validate separately; lock per-horizon before testing',seeds=[42,7,123],seed_policy='Seed 42 is primary. Additional seeds for per-horizon winner; report all, never select by test seed.',validation='Before 2019 train; 2019–2022 validation labels mature before 2023',test='Before 2023 refit; fixed-weight 2023–2026 retrospective evaluation',scope_fallback='Individual models require >=128 mature samples and two classes; otherwise pooled fallback, counts explicit. New test-only tickers use pooled epoch count.',normalizations=['channel minmax past window','joint OHLC minmax + separate volume','log prices relative to window-final close + log volume relative to window mean'],limits=['Screening caps differ from previous max100 experiment','Current basket and unverified adjustment basis','Previously inspected historical test years','Overlapping labels; not blind forward or profitability test'],production_eligible=False)
 save(OUT/'protocol.json',protocol)
 frames,events,audits=load(SNAP);save(OUT/'data_audit.json',audits);cache={};aligned={t:f.reindex(frames['VNINDEX'].index) for t,f in frames.items()}
 def data(h,norm):
  if h not in cache:
   panel,x=build(frames,h);cache[h]=dict(panel=panel,channel=x);panel.groupby('ticker').agg(rows=('date','size'),first=('date','min'),last=('date','max')).to_csv(OUT/f'coverage_t{h}.csv');print('DATA',h,len(panel),panel.date.min(),flush=True)
  item=cache[h]
  if norm not in item:
   arrays=[]
   for row in item['panel'].itertuples():
    f=aligned[row.ticker];pos=f.index.get_loc(row.date)
    arrays.append(alternate_window(f.iloc[pos-29:pos+1][OHLCV].to_numpy(float),norm))
   item[norm]=np.asarray(arrays,np.float32);assert np.isfinite(item[norm]).all()
  return item['panel'],item[norm]
 trials=[]
 for i,cfg in enumerate(stage_a):
  panel,x=data(5,cfg['norm']);r=evaluate_recipe(panel,x,cfg,'validation',OUT/'stage_a'/f'{i:02d}');r['id']=f'a{i:02d}';trials.append(r);save(OUT/'validation_leaderboard.json',trials)
 base=max(trials,key=rank)
 save(OUT/'stage_b_base_before_fit.json',base)
 for i,change in enumerate(tuning):
  cfg=dict(base['config'],**change);cfg.update(max_epochs=30,patience=5)
  panel,x=data(5,cfg['norm']);r=evaluate_recipe(panel,x,cfg,'validation',OUT/'stage_b'/f'{i:02d}');r['id']=f'b{i:02d}';trials.append(r);save(OUT/'validation_leaderboard.json',trials)
 selected5={key:max([r for r in trials if predicate(r)],key=rank) for key,predicate in dict(pooled=lambda r:r['config']['scope']=='pooled',individual=lambda r:r['config']['scope']=='individual',all_history=lambda r:r['config']['years']==0).items()}
 save(OUT/'locked_t5_before_test.json',selected5)
 allresults={}
 for horizon in [5,10,20]:
  selected=selected5
  if horizon!=5:
   selected={}
   for key,record in selected5.items():
    cfg=record['config'];panel,x=data(horizon,cfg['norm']);r=evaluate_recipe(panel,x,cfg,'validation',OUT/f't{horizon}'/'validation'/key);selected[key]=r
  save(OUT/f'locked_t{horizon}_before_test.json',selected);winner=max(selected.values(),key=rank);save(OUT/f'winner_t{horizon}_before_test.json',winner)
  outputs={}
  for key,record in selected.items():
   cfg=record['config'];panel,x=data(horizon,cfg['norm']);outputs[key]=evaluate_recipe(panel,x,cfg,'test',OUT/f't{horizon}'/'test'/key,selection=record['selection'])
  seedresults=[]
  for seed in [7,123]:
   cfg=winner['config'];panel,x=data(horizon,cfg['norm']);seedresults.append(evaluate_recipe(panel,x,cfg,'test',OUT/f't{horizon}'/'seeds'/str(seed),seed=seed,selection=winner['selection']))
  allresults[str(horizon)]=dict(validation_selected=selected,winner=winner,primary_test=outputs,additional_seeds=seedresults)
  save(OUT/'results.json',allresults)
 print('DONE',flush=True)
if __name__=='__main__':run()

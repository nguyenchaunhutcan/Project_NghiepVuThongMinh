"""Pooled VN100 models with chronological and completely held-out-symbol evaluation.
No downloaded packages, no modification of legacy research models or financial data.
"""
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import json,hashlib,shutil,argparse
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.kernel_approximation import Nystroem
from sklearn.linear_model import LogisticRegression
from catboost import CatBoostClassifier
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType
import onnx,onnxruntime as ort
from onnx import helper as h,TensorProto as T,numpy_helper as nh
from vn100_training_data import build,load_frames
from train_stock_direction_v2 import FEATURES,panel_from,metrics,sample_weights

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'ml/reports/universal_stock_20261026'
BUNDLE=ROOT/'backend/src/main/resources/stock-forecast-universal'
DATA=ROOT/'ml/data/vn100/current'
def save(path,data):path.write_text(json.dumps(data,indent=2,allow_nan=False,default=str)+'\n')
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def fit(kind,data):
 x=data[FEATURES].to_numpy(np.float32);y=data.target.astype(int);w=sample_weights(data)
 if kind=='catboost':
  model=CatBoostClassifier(iterations=220,depth=4,learning_rate=.04,l2_leaf_reg=20,random_seed=42,thread_count=2,verbose=False,allow_writing_files=False,auto_class_weights='Balanced');model.fit(x,y,sample_weight=w)
 else:
  stages=[StandardScaler()]
  if kind=='rbf':stages.append(Nystroem(kernel='rbf',gamma=.01,n_components=128,random_state=42,n_jobs=2))
  stages.append(LogisticRegression(C=.1,class_weight='balanced',max_iter=1500,random_state=42))
  model=make_pipeline(*stages);model.fit(x,y,logisticregression__sample_weight=w)
 return model

def export(kind,model):
 path=BUNDLE/(kind+'.onnx')
 if kind=='rbf':
  scaler,kernel,linear=[s[1] for s in model.steps];constants=[]
  def c(name,a):constants.append(nh.from_array(np.asarray(a,np.float32),name))
  c('mean',scaler.mean_);c('scale',scaler.scale_);centers=kernel.components_.astype(np.float32)
  c('centers',centers.T);c('norms',(centers**2).sum(axis=1).reshape(1,-1));c('two',2);c('zero',0);c('gamma',-float(kernel.gamma));c('normal',kernel.normalization_.T);c('coef',linear.coef_.T);c('bias',linear.intercept_);c('one',1);constants.append(nh.from_array(np.array([1],np.int64),'axis'))
  specs=[('Sub',['features','mean'],'centered'),('Div',['centered','scale'],'x'),('Mul',['x','x'],'square'),('ReduceSum',['square','axis'],'xnorm'),('MatMul',['x','centers'],'dot'),('Mul',['dot','two'],'twodot'),('Add',['xnorm','norms'],'sum'),('Sub',['sum','twodot'],'distance'),('Max',['distance','zero'],'positive'),('Mul',['positive','gamma'],'negative'),('Exp',['negative'],'kernel'),('MatMul',['kernel','normal'],'embedding'),('MatMul',['embedding','coef'],'linear'),('Add',['linear','bias'],'logit'),('Sigmoid',['logit'],'up'),('Sub',['one','up'],'down')]
  nodes=[h.make_node(op,ins,[out],**({'keepdims':1} if op=='ReduceSum' else {})) for op,ins,out in specs];nodes.append(h.make_node('Concat',['down','up'],['probabilities'],axis=1))
  graph=h.make_model(h.make_graph(nodes,'pooled_rbf',[h.make_tensor_value_info('features',T.FLOAT,[None,32])],[h.make_tensor_value_info('probabilities',T.FLOAT,[None,2])],constants),opset_imports=[h.make_opsetid('',15)])
 elif kind=='catboost':
  model.save_model(str(path),format='onnx');graph=onnx.load(path);z=next(n for n in graph.graph.node if n.op_type=='ZipMap');tensor=z.input[0];graph.graph.node.remove(z);graph.graph.node.append(h.make_node('Identity',[tensor],['probabilities']));del graph.graph.output[:];graph.graph.output.append(h.make_tensor_value_info('probabilities',T.FLOAT,[None,2]));graph.opset_import.append(h.make_opsetid('',15))
 else:
  graph=convert_sklearn(model,initial_types=[('features',FloatTensorType([None,32]))],options={id(model.steps[-1][1]):{'zipmap':False}},target_opset=15)
  probability=graph.graph.output[1];del graph.graph.output[:];graph.graph.output.append(probability)
 graph.ir_version=8;onnx.checker.check_model(graph);onnx.save(graph,path)
 options=ort.SessionOptions();options.intra_op_num_threads=1;options.inter_op_num_threads=1
 return ort.InferenceSession(str(path),sess_options=options,providers=['CPUExecutionProvider'])

def run():
 OUT.mkdir(parents=True,exist_ok=False);BUNDLE.mkdir(parents=True,exist_ok=True)
 frozen=OUT/'source_data';frozen.mkdir();shutil.copy2(DATA/'manifest.json',frozen/'manifest.json')
 for file in DATA.glob('symbols/*/*'):
  if file.name in ['ohlcv.csv.gz','dnse.csv.gz','audit.json']:
   dest=frozen/file.relative_to(DATA);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(file,dest)
 panel,calendar,receipt=build(frozen);mature=panel.dropna(subset=['target','label_end'])
 tickers=receipt['tickers'];unseen=sorted(tickers,key=lambda t:hashlib.sha256(('unseen-v1-'+t).encode()).hexdigest())[:20]
 train=mature[(mature.label_end<pd.Timestamp('2023-01-01'))&~mature.ticker.isin(unseen)]
 test=mature[mature.date>=pd.Timestamp('2023-01-01')]
 save(OUT/'protocol.json',dict(features=FEATURES,receipt=receipt,unseen_symbols=unseen,train_tickers=sorted(train.ticker.unique()),train_rows=len(train),first=str(train.date.min()),last_training_label=str(train.label_end.max()),test_start='2023-01-01',horizon=20,selection='Fixed three configurations before evaluation; no holdout selection',limitations=['Current VN100 membership survivorship','Adjustment conventions unverified; conservative exclusions','Retrospective history already inspected, not blind forward performance','Overlapping labels and correlated stocks','Final refit includes held-out symbols; evaluation refers to separate frozen 80-symbol fits']))
 # DNSE source-shift audit uses only past labels from the same evaluation boundary.
 frames,_=load_frames(frozen)
 for t in frames:
  f=pd.read_csv(frozen/f'symbols/{t}/dnse.csv.gz',parse_dates=['Date']).set_index('Date').sort_index();f['valid']=(f.Volume>0)&(f.Close>0)&np.isfinite(f.Close)&~f.Close.pct_change(fill_method=None).abs().gt(.2);frames[t]=f
 dnse,dc=panel_from(frames,tickers=tickers);dtest=dnse[(dnse.date>=pd.Timestamp('2023-01-01'))&dnse.target.notna()]
 report={};registry=[];fixtures=[]
 # Full aligned DNSE bars for Java/Python feature parity, with short-history masks.
 for ticker in ['FPT','VND','DBC','TCX','VPL']:
  dates=dc[-300:];bars=[]
  for day in dates:
   def value(t,key):
    f=frames[t]
    return float(f.loc[day,key]) if day in f.index and np.isfinite(f.loc[day,key]) else None
   bars.append(dict(date=str(day.date()),close=value(ticker,'Close'),volume=value(ticker,'Volume'),market=value('VNINDEX','Close'),marketVolume=value('VNINDEX','Volume'),vn30=value('VN30','Close'),vn30Volume=value('VN30','Volume')))
  last=dnse[(dnse.ticker==ticker)&(dnse.date==dates[-1])]
  fixtures.append(dict(ticker=ticker,bars=bars,features=last.iloc[0][FEATURES].to_numpy(float).tolist() if len(last) else None))
 for kind in ['logistic','catboost','rbf']:
  print('EVALUATE',kind,len(train),flush=True);model=fit(kind,train);prior=float(train.target.mean());entry={}
  for name,part in [('training_pool',test[~test.ticker.isin(unseen)]),('unseen',test[test.ticker.isin(unseen)]),('all',test),('dnse_unseen',dtest[dtest.ticker.isin(unseen)])]:
   p=model.predict_proba(part[FEATURES].to_numpy(np.float32))[:,1];entry[name]=dict(metrics=metrics(part.target,p),baseline=metrics(part.target,np.full(len(part),prior)),per_ticker={t:metrics(g.target,model.predict_proba(g[FEATURES].to_numpy(np.float32))[:,1]) for t,g in part.groupby('ticker')})
  report[kind]=entry;save(OUT/'evaluation.json',report)
  print('UNSEEN',kind,entry['unseen']['metrics'],flush=True)
  print('REFIT',kind,len(mature),flush=True);model=fit(kind,mature);sess=export(kind,model);probe=panel[FEATURES].tail(1000).to_numpy(np.float32);delta=float(np.max(abs(sess.run(None,{'features':probe})[0][:,1]-model.predict_proba(probe)[:,1])));assert delta<1e-4
  for fixture in fixtures:
   if fixture['features'] is not None:fixture.setdefault('scores',{})[kind]=float(sess.run(None,{'features':np.array([fixture['features']],np.float32)})[0][0,1])
  e=entry['all']['metrics'];registry.append(dict(id=kind,name={'logistic':'Logistic','catboost':'CatBoost','rbf':'RBF xấp xỉ'}[kind],file=kind+'.onnx',sha256=sha(BUNDLE/(kind+'.onnx')),version=kind+'-vn100-dynamic-v1-20261026',trainedThrough=str(mature.label_end.max().date()),trainingTickers=sorted(mature.ticker.unique()),parityMaxError=delta,evaluation=dict(accuracy=e['accuracy'],auc=e['auc'],majority_accuracy=entry['all']['baseline']['accuracy'],test_start=str(test.date.min().date()),test_end=str(test.date.max().date()),unseen=entry['unseen']['metrics'],dnse_unseen=entry['dnse_unseen']['metrics'],note=f'Retrospective pooled {train.ticker.nunique()}-symbol fit before 2023; 20 symbols entirely excluded, five candidate symbols lack pre-2023 training history. Final deployed fit uses all eligible VN100.')))
  save(BUNDLE/'contract.json',dict(schema_version=1,features=FEATURES,horizonSessions=20,models=registry));save(BUNDLE/'parity.json',fixtures)
 save(OUT/'summary.json',dict(rows=len(mature),first=str(mature.date.min()),last_label=str(mature.label_end.max()),trained_tickers=sorted(mature.ticker.unique()),unseen=unseen,models=registry));print('DONE',flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--data',type=Path,default=DATA);p.add_argument('--output',type=Path,default=OUT);p.add_argument('--bundle',type=Path,default=BUNDLE);a=p.parse_args();DATA,OUT,BUNDLE=a.data,a.output,a.bundle;run()

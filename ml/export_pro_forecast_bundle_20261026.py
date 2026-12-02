"""Package existing trained candidates without retraining; export a portable approximate RBF ONNX."""
import json,hashlib,shutil
from pathlib import Path
import joblib,numpy as np,pandas as pd,onnx,onnxruntime as ort
from onnx import helper as h,TensorProto as T,numpy_helper as nh
from train_stock_direction_v2 import load,panel_from,FEATURES
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'backend/src/main/resources/stock-forecast-pro'

def digest(raw):return hashlib.sha256(raw).hexdigest()
def run():
 OUT.mkdir(exist_ok=True)
 frames,_,_=load(ROOT/'ml/data/research/vn30_2006_20261023');panel,calendar=panel_from(frames)
 day=calendar.max();latest=panel.loc[panel.date.eq(day)];probe=panel[FEATURES].tail(1000).to_numpy(np.float32)
 model=joblib.load(ROOT/'ml/artifacts/admin_rbf_full_history_20261026/model.joblib');scaler,kernel,logistic=[s[1] for s in model.steps]
 constants=[]
 def c(name,arr):constants.append(nh.from_array(np.asarray(arr,np.float32),name));return name
 c('mean',scaler.mean_);c('scale',scaler.scale_);components=kernel.components_.astype(np.float32)
 c('componentsT',components.T);c('norms',np.sum(components**2,axis=1).reshape(1,-1));c('two',2);c('zero',0);c('neg_gamma',-float(kernel.gamma));c('normalizationT',kernel.normalization_.T);c('coefT',logistic.coef_.T);c('intercept',logistic.intercept_);c('one',1)
 constants.append(nh.from_array(np.array([1],np.int64),'axis'))
 nodes=[h.make_node('Sub',['features','mean'],['centered']),h.make_node('Div',['centered','scale'],['scaled']),h.make_node('Mul',['scaled','scaled'],['squares']),h.make_node('ReduceSum',['squares','axis'],['xnorm'],keepdims=1),h.make_node('MatMul',['scaled','componentsT'],['dot']),h.make_node('Mul',['dot','two'],['twodot']),h.make_node('Add',['xnorm','norms'],['normsum']),h.make_node('Sub',['normsum','twodot'],['rawdistance']),h.make_node('Max',['rawdistance','zero'],['distance']),h.make_node('Mul',['distance','neg_gamma'],['negative']),h.make_node('Exp',['negative'],['kernel']),h.make_node('MatMul',['kernel','normalizationT'],['embedding']),h.make_node('MatMul',['embedding','coefT'],['linear']),h.make_node('Add',['linear','intercept'],['logit']),h.make_node('Sigmoid',['logit'],['up']),h.make_node('Sub',['one','up'],['down']),h.make_node('Concat',['down','up'],['probabilities'],axis=1)]
 graph=h.make_graph(nodes,'admin_approximate_rbf',[h.make_tensor_value_info('features',T.FLOAT,[None,32])],[h.make_tensor_value_info('probabilities',T.FLOAT,[None,2])],constants)
 exported=h.make_model(graph,opset_imports=[h.make_opsetid('',15)]);exported.ir_version=8;onnx.checker.check_model(exported);raw=exported.SerializeToString();(OUT/'rbf.onnx').write_bytes(raw)
 sess=ort.InferenceSession(raw,providers=['CPUExecutionProvider']);error=float(np.max(abs(sess.run(None,{'features':probe})[0][:,1]-model.predict_proba(probe)[:,1])));assert error<1e-4
 cat=onnx.load(ROOT/'ml/reports/admin_full_history_20261026/candidate.onnx');old=ort.InferenceSession(cat.SerializeToString(),providers=['CPUExecutionProvider']);original=old.run(None,{old.get_inputs()[0].name:probe})[1]
 expected=np.array([v[1] for v in original]) if isinstance(original,list) else original[:,1]
 zip_nodes=[n for n in cat.graph.node if n.op_type=='ZipMap']
 assert len(zip_nodes)==1
 tensor=zip_nodes[0].input[0];cat.graph.node.remove(zip_nodes[0]);cat.graph.node.append(h.make_node('Identity',[tensor],['pro_probabilities']))
 cat.opset_import.append(h.make_opsetid('',15));cat.ir_version=8;del cat.graph.output[:];cat.graph.output.append(h.make_tensor_value_info('pro_probabilities',T.FLOAT,[None,2]));onnx.checker.check_model(cat);catraw=cat.SerializeToString();(OUT/'catboost.onnx').write_bytes(catraw)
 cs=ort.InferenceSession(catraw,providers=['CPUExecutionProvider']);caterror=float(np.max(abs(cs.run(None,{cs.get_inputs()[0].name:probe})[0][:,1]-expected)));assert caterror<1e-6
 inputs=dict(schema_version=1,as_of=str(day.date()),features=FEATURES,tickers={r.ticker:r[FEATURES].to_numpy(float).tolist() for _,r in latest.iterrows()},source='Bộ dữ liệu lịch sử đã kiểm tra; đầu vào được phát hành theo từng snapshot đóng phiên.')
 inputsraw=(json.dumps(inputs,allow_nan=False)+'\n').encode();(OUT/'inputs.json').write_bytes(inputsraw)
 registry=[]
 for key,delta in [('catboost',caterror),('rbf',error)]:
  report=ROOT/('ml/reports/admin_full_history_20261026' if key=='catboost' else 'ml/reports/admin_kernels_20261026')
  result=json.loads((report/'results.json').read_text());m=result['model'] if key=='catboost' else result['families']['kernel']['metrics'];pred=pd.read_csv(report/('predictions.csv' if key=='catboost' else 'predictions_kernel.csv'))
  registry.append(dict(id=key,name='CatBoost' if key=='catboost' else 'RBF xấp xỉ',version=key+'-full-history-20261026',file=key+'.onnx',sha256=digest((OUT/(key+'.onnx')).read_bytes()),parity_max_abs_error=delta,tickers=sorted(inputs['tickers']),features=FEATURES,horizonSessions=20,trainedThrough='2026-10-23',evaluation=dict(accuracy=m['accuracy'],auc=m['auc'],brier=m['brier'],majority_accuracy=float(pred.target.mean()),test_start=pred.date.min(),test_end=pred.date.max(),note='Kiểm định lịch sử, tái huấn luyện theo quý; chưa phải forward test.')))
 samples=latest[FEATURES].to_numpy(np.float32)
 fixture=dict(tickers=latest.ticker.to_list(),rbf=sess.run(None,{'features':samples})[0][:,1].tolist(),catboost=cs.run(None,{cs.get_inputs()[0].name:samples})[0][:,1].tolist())
 (OUT/'parity.json').write_text(json.dumps(fixture)+'\n')
 contract=dict(schema_version=1,inputs_sha256=digest(inputsraw),models=registry)
 (OUT/'contract.json').write_text(json.dumps(contract,indent=2,ensure_ascii=False)+'\n');print('EXPORTED',len(latest),'tickers','rbf parity',error,'cat parity',caterror,flush=True)
if __name__=='__main__':run()

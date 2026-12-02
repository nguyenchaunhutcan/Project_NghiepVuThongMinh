"""Export selected v2 members, verify final graph parity, assemble separate bundle."""
from __future__ import annotations
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
import importlib.util
import json
from pathlib import Path
import shutil
import zipfile
import joblib
import numpy as np
import pandas as pd
import onnx
from onnx import TensorProto as T,helper as h
import onnxruntime as ort
import onnxmltools
from onnxmltools.convert.common.data_types import FloatTensorType
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType as SkFloat
from onnx_tree_export import convert_lightgbm_float32
from export_vnindex_ultra_v3_onnx import UltraV3OnnxBuilder
from train_vnindex_long_horizons import horizon_targets
from train_vnindex_long_horizons_v2 import prepare,predict_member,norm,write,sha,OUT,ROOT

BUNDLE=ROOT/'deployment/vnindex_multihorizon_v2_20261111'


class AdaptiveOnnxBuilder(UltraV3OnnxBuilder):
    def __init__(self,spec):
        self.source=spec
        super().__init__(dict(union_features=spec['union_features'],prep_by_group={str(i):m['prep'] for i,m in enumerate(spec['members'])}))

    def native_member(self,member,index):
        family=member['config']['family']
        prior=self.const(member['prior'].reshape(1,3))
        if family=='prior':
            count=self.op('Gather',self.op('Shape','features'),self.const([0],np.int64),axis=0)
            shape=self.op('Concat',count,self.const([3],np.int64),axis=0)
            return self.op('Expand',prior,shape)
        if family=='analog':
            self.spec['analog']=member['analog']
            return self.add_analog_knn(self.unsqueeze('horizon_sigma',[1]),prior)
        x=self.preprocess_group(str(index))
        model=member['model'];dim=len(member['prep']['cols'])
        if family=='ridge':
            z=self.cast(self.op('Add',self.op('MatMul',x,self.const(model.coef_.reshape(-1,1),np.float32)),self.const([model.intercept_],np.float32)))
        else:
            if family in ['lgb','lgb_reg']:
                converted=convert_lightgbm_float32(model,dim)
            elif family=='xgb':
                converted=onnxmltools.convert_xgboost(model,initial_types=[('input',FloatTensorType([None,dim]))],target_opset=15)
            else:
                converted=convert_sklearn(model,initial_types=[('input',SkFloat([None,dim]))],options={id(model):{'zipmap':False}},target_opset=15)
            converted=onnx.compose.add_prefix(converted,self.name('member')+'_')
            self.nodes.append(h.make_node('Identity',[x],[converted.graph.input[0].name]))
            self.nodes.extend(converted.graph.node)
            self.constants.extend(converted.graph.initializer)
            if family!='lgb_reg':
                return self.cast(converted.graph.output[1].name)
            z=self.cast(converted.graph.output[0].name)
        bear=self.op('Sigmoid',self.op('Mul',self.op('Sub',self.const([[-1.]]),z),self.const(1.62)))
        bull=self.op('Sub',self.const([[1.]]),self.op('Sigmoid',self.op('Mul',self.op('Sub',self.const([[1.]]),z),self.const(1.62))))
        side=self.op('Sub',self.op('Sub',self.const([[1.]]),bear),bull)
        mass=self.op('Concat',bear,side,bull,axis=1)
        return self.normalize(self.op('Div',self.op('Max',mass,self.const(1e-8)),self.op('Sqrt',prior)))

    def build(self):
        spec=self.source;config=spec['config']
        probabilities=[self.native_member(m,i) for i,m in enumerate(spec['members'])]
        raw=self.normalize(self.op('Sum',*[self.op('Mul',p,self.const(w)) for p,w in zip(probabilities,spec['weights'])]))
        alpha=2/(config['ema_span']+1)
        ema=self.op('Where','contiguous',self.op('Add',self.op('Mul',raw,self.const(alpha)),self.op('Mul','previous_ema',self.const(1-alpha))),raw)
        blend=config['ema_blend']
        scores=self.normalize(self.op('Mul',self.op('Add',self.op('Mul',raw,self.const(1-blend)),self.op('Mul',ema,self.const(blend))),self.const([config['tilt']])))
        prediction=self.op('ArgMax',scores,axis=1,keepdims=0)
        signal=self.op('Sub',prediction,self.const(1,np.int64))
        outputs=[]
        for name,value,dtype,shape in [('class_scores',scores,T.DOUBLE,[None,3]),('signal',signal,T.INT64,[None]),('prediction',prediction,T.INT64,[None]),('ema',ema,T.DOUBLE,[None,3]),('raw_scores',raw,T.DOUBLE,[None,3])]:
            self.nodes.append(h.make_node('Identity',[value],[name]));outputs.append(h.make_tensor_value_info(name,dtype,shape))
        inputs=[h.make_tensor_value_info('features',T.DOUBLE,[None,len(self.features)]),h.make_tensor_value_info('horizon_sigma',T.DOUBLE,[None]),h.make_tensor_value_info('previous_ema',T.DOUBLE,[None,3]),h.make_tensor_value_info('contiguous',T.BOOL,[])]
        model=h.make_model(h.make_graph(self.nodes,'long_horizon_v2',inputs,outputs,self.constants),opset_imports=[h.make_opsetid('',15),h.make_opsetid('ai.onnx.ml',3)],ir_version=8)
        h.set_model_props(model,dict(horizon_sessions=str(spec['horizon']),asof_date=spec['asof_date'],recipe='adaptive_long_horizon_v2',feature_count=str(len(self.features))))
        onnx.checker.check_model(model)
        return model


def export_final(horizon,base,close):
    folder=OUT/f'T{horizon}'
    spec=joblib.load(folder/'final_spec.joblib')
    frame=horizon_targets(base,close,horizon)
    path=folder/'model.onnx'
    onnx.save(AdaptiveOnnxBuilder(spec).build(),path)
    options=ort.SessionOptions();options.intra_op_num_threads=1;options.inter_op_num_threads=1
    session=ort.InferenceSession(str(path),sess_options=options,providers=['CPUExecutionProvider'])
    rows=frame.iloc[-250:]
    raw=norm(sum(w*predict_member(m,rows) for m,w in zip(spec['members'],spec['weights'])))
    alpha=2/(spec['config']['ema_span']+1);blend=spec['config']['ema_blend']
    state=np.full((1,3),1/3);expected_ema=None;error=0.;class_match=True
    for i in range(len(rows)):
        expected_ema=raw[i] if i==0 else alpha*raw[i]+(1-alpha)*expected_ema
        expected=norm((((1-blend)*raw[i]+blend*expected_ema)*np.asarray(spec['config']['tilt']))[None,:])[0]
        output=session.run(None,dict(features=rows.iloc[i:i+1][spec['union_features']].to_numpy(float),horizon_sigma=rows.horizon_sigma.iloc[i:i+1].to_numpy(float),previous_ema=state,contiguous=np.array(i>0)))
        result=dict(zip([o.name for o in session.get_outputs()],output));state=result['ema']
        np.testing.assert_allclose(result['raw_scores'][0],raw[i],atol=5e-6,rtol=5e-5)
        np.testing.assert_allclose(result['class_scores'][0],expected,atol=5e-6,rtol=5e-5)
        error=max(error,float(np.max(abs(result['raw_scores'][0]-raw[i]))),float(np.max(abs(result['class_scores'][0]-expected))))
        class_match &= int(result['prediction'][0])==int(expected.argmax())
    assert class_match
    verification=dict(status='PASS',sequential_sessions=250,max_absolute_score_error=error,all_predicted_classes_match=True,onnxruntime_version=ort.__version__,model_sha256=sha(path),note='Final graph conversion parity; historical OOF scores are from native refits, not in-sample final graph metrics.')
    write(folder/'onnx_verification.json',verification)
    template=json.loads((ROOT/f'reports/multihorizon_ensemble_20261111/T{horizon}/final/contract.json').read_text())
    template.update(schema='vnindex.adaptive_long_horizon.onnx.contract/v2',recipe_id='adaptive_long_horizon_v2',model_sha256=sha(path),model_size_bytes=path.stat().st_size,configuration=spec['config'],mature_training_rows_by_member=[m['train_rows'] for m in spec['members']],selected_members=[m['config']['name'] for m in spec['members']],benchmark_performance=json.loads((folder/'summary.json').read_text()))
    template.pop('mature_training_rows',None)
    template.pop('latest_mature_training_date',None)
    template.pop('latest_mature_label_end_date',None)
    template['inputs']['features'].update(shape=['N',len(spec['union_features'])],order=spec['union_features'],nan_handling='training_medians; no missing-indicator masks; per-member scaling in graph')
    template['outputs']['ema']['description']=f'Persist EMA span {spec["config"]["ema_span"]}; model-version-specific state'
    template['training_members']=[{k:m[k] for k in ['config','train_rows','last_train_origin','last_train_label_end','boundary']} for m in spec['members']]
    write(folder/'contract.json',template)
    print(f'T{horizon} ONNX PASS: {len(spec["union_features"])} input columns, max error={error:.3g}',flush=True)


def assemble(base,close):
    original=ROOT/'artifacts/vnindex_ultra_v3_onnx_20261108_deploy/model.onnx'
    old=ROOT/'deployment/vnindex_multihorizon_20261111'
    BUNDLE.mkdir(parents=True,exist_ok=True)
    for name in ['inference.py','verify_bundle.py','requirements.txt']:
        shutil.copy2(old/name,BUNDLE/name)
    (BUNDLE/'models').mkdir(exist_ok=True)
    shutil.copytree(old/'models/T20',BUNDLE/'models/T20',dirs_exist_ok=True)
    assert sha(original)==sha(BUNDLE/'models/T20/model.onnx')
    for horizon in [60,120]:
        dest=BUNDLE/'models'/f'T{horizon}';dest.mkdir(exist_ok=True)
        for src,name in [('model.onnx','model.onnx'),('contract.json','contract.json'),('onnx_verification.json','verification.json'),('summary.json','evaluation.json'),('final_parameters.json','model_parameters.json'),('feature_ablation.json','feature_ablation.json')]:
            shutil.copy2(OUT/f'T{horizon}'/src,dest/name)
    shutil.copy2(OUT/'plan.json',BUNDLE/'training_plan.json')
    module_spec=importlib.util.spec_from_file_location('release_inference',BUNDLE/'inference.py');module=importlib.util.module_from_spec(module_spec);module_spec.loader.exec_module(module)
    (BUNDLE/'examples').mkdir(exist_ok=True)
    for horizon in [20,60,120]:
        model=module.Forecaster(horizon,BUNDLE);examples=[];expected=[];state=None
        frame=horizon_targets(base,close,horizon)
        for i in range(len(frame)-3,len(frame)):
            row=frame.iloc[i]
            payload=dict(date=str(frame.index[i].date()),previous_trading_date=str(frame.index[i-1].date()),horizon_sigma=float(row.horizon_sigma),features={c:float(row[c]) if pd.notna(row[c]) else None for c in model.columns})
            result,state=model.predict(payload,state);examples.append(payload);expected.append(result)
        write(BUNDLE/'examples'/f'T{horizon}.json',examples);write(BUNDLE/'examples'/f'T{horizon}_expected.json',expected);write(BUNDLE/'examples'/f'T{horizon}_single.json',examples[0])
    write(BUNDLE/'release.json',dict(status='retrospective_development_candidate',T20='original ONNX copied unchanged; historical 6x benchmark not revalidated for this graph',T20_sha256=sha(original),long_horizons={str(h):{k:json.loads((OUT/f'T{h}'/'summary.json').read_text())[k] for k in ['mean_macro_f1','pooled_macro_f1','previous_mean_macro_f1','previous_pooled_macro_f1']} for h in [60,120]}))
    checksums=[]
    for path in sorted(BUNDLE.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts and path.name!='SHA256SUMS.txt':
            checksums.append(f'{sha(path)}  {path.relative_to(BUNDLE).as_posix()}')
    (BUNDLE/'SHA256SUMS.txt').write_text('\n'.join(checksums)+'\n')
    archive=BUNDLE.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as handle:
        for path in sorted(BUNDLE.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                handle.write(path,path.relative_to(BUNDLE.parent))
    print(f'New bundle: {archive}; original T20 unchanged',flush=True)


def main():
    base,close,_,_=prepare()
    for horizon in [60,120]:
        export_final(horizon,base,close)
    assemble(base,close)


if __name__=='__main__':
    main()

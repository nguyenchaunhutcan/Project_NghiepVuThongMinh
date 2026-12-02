"""Reproducible T60/T120 training, nested chronological validation, ONNX export.

Run from WSL: python3 ml/train_vnindex_long_horizons.py
This is a new horizon-specific deployment recipe, NOT the historical T20 v3 score.
"""
from __future__ import annotations

import os
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import argparse
import hashlib
import json
from pathlib import Path
import time
import warnings

import joblib
import numpy as np
import onnx
from onnx import TensorProto as T, helper as h
import onnxruntime as ort
import pandas as pd
from scipy.special import expit
from sklearn.metrics import f1_score, classification_report, confusion_matrix

from export_vnindex_ultra_v3_onnx import (
    train_full_maturity_components, UltraV3OnnxBuilder,
)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data/super_vnindex_2006_2026'
OUT = ROOT / 'reports/multihorizon_ensemble_20261111'


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def horizon_targets(frame, close, horizon):
    result = frame.copy()
    sigma = np.log(close / close.shift(1)).rolling(20).std(ddof=1) * np.sqrt(horizon)
    forward = np.log(close.shift(-horizon) / close)
    result['horizon_sigma'] = sigma
    result['future_log_return'] = forward
    result['label_end_date'] = pd.Series(close.index, index=close.index).shift(-horizon)
    result['label'] = pd.Series(np.where(forward < -sigma, 0, np.where(forward > sigma, 2, 1)), index=close.index, dtype=float).where(forward.notna() & sigma.gt(0) & np.isfinite(sigma))
    return result


def fit_before(frame, boundary, groups):
    history = frame.loc[frame.index < boundary]
    spec = train_full_maturity_components(history, groups)
    assert pd.Timestamp(spec['latest_mature_label_end']) < boundary
    return spec


def normalize(p):
    return p / p.sum(axis=1, keepdims=True)


def component_scores(spec, rows):
    """Match native graph arithmetic including the z-regressor logistic mapping."""
    scaled = {}
    for group, info in spec['prep_by_group'].items():
        raw = rows[info['cols']].to_numpy(dtype=np.float64)
        assert not np.isinf(raw).any()
        imp = np.where(np.isnan(raw), info['median'], raw)
        full = np.concatenate([imp, np.isnan(raw).astype(float)], axis=1)
        scaled[group] = np.clip((full - info['mean']) / info['std'], -20, 20).astype(np.float32)
    parts = []
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='X does not have valid feature names')
        for entry in spec['models']:
            x = scaled[entry['group']]
            if entry['kind'] == 'classifier':
                p = entry['model'].predict_proba(x).astype(np.float64)
            else:
                z = entry['model'].predict(x)
                bear = expit(1.62 * (-1 - z) / .85)
                bull = 1 - expit(1.62 * (1 - z) / .85)
                p = normalize(np.maximum(np.column_stack([bear, np.maximum(1-bear-bull, 1e-8), bull]), 1e-8) / spec['prior'])
            parts.append(p)
    ana = spec['analog']
    raw = rows[ana['cols']].to_numpy(dtype=np.float64)
    x = np.clip((np.where(np.isnan(raw), ana['median'], raw)-ana['median'])/ana['scale'], -10, 10)
    analog = []
    for i, query in enumerate(x):
        d = np.sqrt(np.sum((query-ana['scaled_population'])**2, axis=1))
        ids = np.argsort(d, kind='stable')[:ana['neighbors']]
        dist = d[ids]
        bw = np.median(dist) or 1.0
        w = np.exp(-.5*(dist/bw)**2)
        w /= w.sum()
        p_pair = []
        for key, bound in [('raw_returns', rows.horizon_sigma.iloc[i]), ('norm_returns', 1.0)]:
            atoms = ana[key][ids]
            b, u = atoms < -bound, atoms > bound
            mass = np.array([w[b].sum(), w[~(b|u)].sum(), w[u].sum()])
            adjusted = np.maximum(mass, 1e-8) / spec['prior']
            p_pair.append(adjusted/adjusted.sum())
        analog.append(np.mean(p_pair, axis=0))
    return np.stack(parts + [np.asarray(analog)], axis=0)


def weight_recipes(spec):
    legacy = [e['weight'] for e in spec['models']] + [spec['analog']['weight']]
    equal = [1/27 if e['name'].startswith(('lgb_d1_seed', 'lgb_d2_seed')) else 1/9 for e in spec['models']] + [1/9]
    broad = []
    for e in spec['models']:
        name = e['name']
        broad.append(.15/3 if name.startswith('lgb_d2_seed') else {
            'lgb_base_D5_curated': .35, 'lgb_base_D4_omnibus': .35,
            'lgb_base_D3_shock_cross': .10, 'lgb_zreg_D6_ultra': .025,
        }.get(name, 0.0))
    return {'initial_v3_weights': legacy, 'equal_nine_families': equal, 'broad_features': broad + [.025]}


def smooth_scores(raw, config):
    alpha = 2/(config['ema_span']+1)
    ema = np.empty_like(raw)
    for i, p in enumerate(raw):
        ema[i] = p if i == 0 else alpha*p + (1-alpha)*ema[i-1]
    blend = config['ema_blend']
    return normalize(((1-blend)*raw+blend*ema)*np.asarray(config['tilt'])), ema


def select_config(frame, boundary, groups, horizon):
    # Validation targets must be fully observed BEFORE outer test starts.
    eligible = frame.loc[(frame.index < boundary) & (frame.label_end_date < boundary) & frame.label.notna()]
    validation = eligible.iloc[-252:]
    spec = fit_before(frame, validation.index[0], groups)
    parts = component_scores(spec, validation)
    candidates = []
    for recipe, weights in weight_recipes(spec).items():
        raw = normalize(np.einsum('k,knc->nc', weights, parts))
        for span in sorted(set([1, 12, horizon//2, horizon])):
            for tilt in [[1., 1., 1.], [1.18, .94, 1.]]:
                config = dict(weight_recipe=recipe, weights=weights, ema_span=span, ema_blend=0. if span == 1 else .92, tilt=tilt, gates=False)
                scores, _ = smooth_scores(raw, config)
                metric = f1_score(validation.label.astype(int), scores.argmax(axis=1), average='macro', labels=[0,1,2], zero_division=0)
                candidates.append(dict(config=config, validation_macro_f1=float(metric)))
    best = max(candidates, key=lambda v: v['validation_macro_f1'])
    return best['config'], dict(validation_start=str(validation.index[0].date()), validation_end=str(validation.index[-1].date()), validation_rows=len(validation), latest_validation_label_end=str(validation.label_end_date.max().date()), inner_training_rows=spec['mature_rows'], inner_latest_label_end=spec['latest_mature_label_end'], candidates=candidates)


class HorizonOnnxBuilder(UltraV3OnnxBuilder):
    """Reuse proven converters; horizon-specific blend/EMA, with T20 gates disabled."""
    def build(self):
        config = self.spec['config']
        prior = self.const(self.spec['prior'].reshape(1, 3))
        tensors = {g: self.preprocess_group(g) for g in self.spec['prep_by_group']}
        probabilities = [self.add_lightgbm(e, tensors[e['group']], prior) for e in self.spec['models']]
        probabilities.append(self.add_analog_knn(self.unsqueeze('horizon_sigma', [1]), prior))
        raw = self.normalize(self.op('Sum', *[self.op('Mul', p, self.const(w)) for p,w in zip(probabilities, config['weights'])]))
        alpha = 2/(config['ema_span']+1)
        ema = self.op('Where', 'contiguous', self.op('Add', self.op('Mul', raw, self.const(alpha)), self.op('Mul', 'previous_ema', self.const(1-alpha))), raw)
        blend = config['ema_blend']
        scores = self.normalize(self.op('Mul', self.op('Add', self.op('Mul', raw, self.const(1-blend)), self.op('Mul', ema, self.const(blend))), self.const([config['tilt']])))
        prediction = self.op('ArgMax', scores, axis=1, keepdims=0)
        signal = self.op('Sub', prediction, self.const(1, np.int64))
        outputs = []
        for name, value, dtype, shape in [('class_scores',scores,T.DOUBLE,[None,3]), ('signal',signal,T.INT64,[None]), ('prediction',prediction,T.INT64,[None]), ('ema',ema,T.DOUBLE,[None,3]), ('raw_scores',raw,T.DOUBLE,[None,3])]:
            self.nodes.append(h.make_node('Identity', [value], [name]))
            outputs.append(h.make_tensor_value_info(name,dtype,shape))
        inputs = [h.make_tensor_value_info('features',T.DOUBLE,[None,len(self.features)]), h.make_tensor_value_info('horizon_sigma',T.DOUBLE,[None]), h.make_tensor_value_info('previous_ema',T.DOUBLE,[None,3]), h.make_tensor_value_info('contiguous',T.BOOL,[])]
        model = h.make_model(h.make_graph(self.nodes,'vnindex_long_horizon',inputs,outputs,self.constants),opset_imports=[h.make_opsetid('',15),h.make_opsetid('ai.onnx.ml',3)],ir_version=8)
        h.set_model_props(model, {'horizon_sessions':str(self.spec['horizon']), 'asof_date':self.spec['asof_date'], 'recipe':'long_horizon_nested_v1'})
        onnx.checker.check_model(model)
        return model


def export_and_verify(spec, rows, path, full_sequence=True):
    onnx.save(HorizonOnnxBuilder(spec).build(), path)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(path), sess_options=options, providers=['CPUExecutionProvider'])
    parts = component_scores(spec, rows)
    raw = normalize(np.einsum('k,knc->nc', spec['config']['weights'], parts))
    expected, native_ema = smooth_scores(raw, spec['config'])
    state = np.full((1,3),1/3)
    actual = []
    max_error = 0.
    # Entire OOS sequence is evaluated by exported graph, not just sampled parity.
    for i in range(len(rows)):
        values = session.run(None, {'features':rows.iloc[i:i+1][spec['union_features']].to_numpy(dtype=np.float64), 'horizon_sigma':rows.horizon_sigma.iloc[i:i+1].to_numpy(dtype=np.float64), 'previous_ema':state, 'contiguous':np.array(i>0)})
        result = dict(zip([v.name for v in session.get_outputs()],values))
        state = result['ema']
        actual.append(result['class_scores'][0])
        max_error = max(max_error,float(np.max(abs(result['class_scores'][0]-expected[i]))),float(np.max(abs(state[0]-native_ema[i]))),float(np.max(abs(result['raw_scores'][0]-raw[i]))))
    actual = np.asarray(actual)
    np.testing.assert_allclose(actual,expected,atol=2e-6,rtol=2e-5)
    assert np.array_equal(actual.argmax(axis=1), expected.argmax(axis=1))
    assert np.isfinite(actual).all()
    np.testing.assert_allclose(actual.sum(axis=1),1.,atol=1e-8)
    return actual, dict(status='PASS',sequential_rows=len(rows),max_python_onnx_absolute_error=max_error,exact_predicted_class_match=True,onnxruntime_version=ort.__version__,sha256=digest(path))


def run_horizon(base, close, groups, folds, horizon):
    dest = OUT / f'T{horizon}'
    dest.mkdir(parents=True, exist_ok=True)
    frame = horizon_targets(base,close,horizon)
    frame[['label','label_end_date','future_log_return','horizon_sigma']].to_parquet(dest/'targets.parquet')
    records, predictions = [], []
    for fold in folds:
        year = fold['year']
        dates = pd.DatetimeIndex(fold['evaluation_dates'])
        test = frame.loc[frame.index.intersection(dates)]
        test = test.loc[test.label.notna()]
        if test.empty:
            continue
        directory = dest / str(year)
        directory.mkdir(exist_ok=True)
        boundary = test.index[0]
        print(f'T{horizon} {year}: selecting config on mature historical validation...',flush=True)
        config, selection = select_config(frame,boundary,groups,horizon)
        write_json(directory/'selection.json',selection)
        spec = fit_before(frame,boundary,groups)
        spec.update(config=config,horizon=horizon)
        joblib.dump(spec,directory/'training_spec.joblib',compress=3)
        print(f'T{horizon} {year}: export + full OOS ONNX verification ({len(test)} sessions)',flush=True)
        scores, verification = export_and_verify(spec,test,directory/'model.onnx')
        pred = scores.argmax(axis=1)
        truth = test.label.to_numpy(dtype=int)
        prior_pred = np.full(len(test),np.argmax(spec['prior']))
        record = dict(year=year,train_rows=spec['mature_rows'],train_asof=spec['asof_date'],last_train_origin=spec['latest_mature_date'],last_train_label_end=spec['latest_mature_label_end'],test_start=str(test.index[0].date()),test_end=str(test.index[-1].date()),test_rows=len(test),macro_f1=float(f1_score(truth,pred,average='macro',labels=[0,1,2],zero_division=0)),majority_baseline_macro_f1=float(f1_score(truth,prior_pred,average='macro',labels=[0,1,2],zero_division=0)),class_counts=np.bincount(truth,minlength=3).tolist(),config=config,verification=verification,confusion_matrix=confusion_matrix(truth,pred,labels=[0,1,2]).tolist())
        records.append(record)
        write_json(directory/'result.json',record)
        output = pd.DataFrame({'Date':test.index,'year':year,'label':truth,'prediction':pred,'baseline':prior_pred,'bear':scores[:,0],'sideway':scores[:,1],'bull':scores[:,2]})
        predictions.append(output)
        print(f'T{horizon} {year}: Macro-F1 {record["macro_f1"]:.4%}; train {spec["mature_rows"]}; parity PASS',flush=True)
    pooled = pd.concat(predictions,ignore_index=True)
    pooled.to_csv(dest/'oos_predictions.csv',index=False)
    summary = dict(horizon_sessions=horizon,mean_annual_macro_f1=float(np.mean([r['macro_f1'] for r in records])),pooled_macro_f1=float(f1_score(pooled.label,pooled.prediction,average='macro',labels=[0,1,2],zero_division=0)),pooled_majority_baseline_macro_f1=float(f1_score(pooled.label,pooled.baseline,average='macro',labels=[0,1,2],zero_division=0)),test_rows=len(pooled),annual_results=records,classification_report=classification_report(pooled.label,pooled.prediction,labels=[0,1,2],target_names=['bear','sideway','bull'],output_dict=True,zero_division=0))
    write_json(dest/'summary.json',summary)
    # Choose final production config only on historical validation, never outer scores.
    config, selection = select_config(frame,frame.index[-1]+pd.Timedelta(days=1),groups,horizon)
    write_json(dest/'final_selection.json',selection)
    spec = train_full_maturity_components(frame,groups)
    spec.update(config=config,horizon=horizon)
    final = dest/'final'
    final.mkdir(exist_ok=True)
    joblib.dump(spec,final/'training_spec.joblib',compress=3)
    _, verification = export_and_verify(spec,frame.iloc[-250:],final/'model.onnx')
    write_json(final/'verification.json',verification)
    template = json.loads((ROOT/'artifacts/vnindex_ultra_v3_onnx_20261108_deploy/contract.json').read_text())
    template.update(schema='vnindex.long_horizon.onnx.contract/v1',recipe_id='long_horizon_nested_v1',horizon_sessions=horizon,model_sha256=digest(final/'model.onnx'),model_size_bytes=(final/'model.onnx').stat().st_size,asof_date=spec['asof_date'],mature_training_rows=spec['mature_rows'],latest_mature_training_date=spec['latest_mature_date'],latest_mature_label_end_date=spec['latest_mature_label_end'],configuration=config,benchmark_performance={k:v for k,v in summary.items() if k not in ['annual_results','classification_report']})
    template['inputs']['horizon_sigma']['units']=f'log_return_{horizon}_session_volatility'
    template['outputs']['ema']['description']=f'Persist causal EMA state, span={config["ema_span"]}; separate state per horizon/model version'
    template['label_definition']=dict(return_formula='log(Close[t+H]/Close[t])',threshold_formula='std(last 20 daily log returns, ddof=1)*sqrt(H)',classes={'0':'return < -threshold','1':'-threshold <= return <= threshold','2':'return > threshold'},forecast_at='after session t closes',volatility_scaling_assumption='sqrt(time) heuristic; long-horizon volatility is not guaranteed')
    write_json(final/'contract.json',template)
    parameters = [{'name':e['name'],'group':e['group'],'kind':e['kind'],'parameters':e['model'].get_params(),'actual_boosting_iterations':e['model'].n_iter_} for e in spec['models']]
    write_json(dest/'model_parameters.json',dict(tree_models=parameters,analog_neighbors=spec['analog']['neighbors'],config=config,epochs='Not applicable to these tree models; see n_estimators and actual_boosting_iterations'))
    print(f'T{horizon} COMPLETE: mean={summary["mean_annual_macro_f1"]:.4%}, pooled={summary["pooled_macro_f1"]:.4%}',flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--horizons',type=int,nargs='+',default=[60,120],choices=[60,120])
    args = parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    base = pd.read_parquet(DATA/'super_dataset.parquet')
    prices = pd.read_csv(ROOT/'data/team_vnindex_2006_20261029/prices/VNINDEX.csv',parse_dates=['Date']).set_index('Date').sort_index()
    close = prices.Close.reindex(base.index)
    assert close.notna().all() and base.index.is_unique and base.index.is_monotonic_increasing
    check = horizon_targets(base,close,20)
    np.testing.assert_allclose(check.label,base.label,equal_nan=True)
    np.testing.assert_allclose(check.horizon_sigma,base.horizon_sigma,equal_nan=True)
    assert check.label_end_date.equals(base.label_end_date)
    groups = json.loads((DATA/'feature_groups.json').read_text())
    folds = json.loads((ROOT/'reports/team_trend_all_history_20261106/folds.json').read_text())
    write_json(OUT/'provenance.json',dict(dataset_sha256=digest(DATA/'super_dataset.parquet'),prices_sha256=digest(ROOT/'data/team_vnindex_2006_20261029/prices/VNINDEX.csv'),trainer_sha256=digest(Path(__file__)),component_source_sha256=digest(ROOT/'export_vnindex_ultra_v3_onnx.py'),tree_converter_sha256=digest(ROOT/'onnx_tree_export.py'),data_start=str(base.index[0].date()),data_end=str(base.index[-1].date()),dataset_rows=len(base),t20_label_reproduction='PASS',protocol='Annual expanding-window 2022-2026, purged horizon maturity; 252-origin inner validation, maturity-purged inner train; 24 predefined configurations; annual EMA reset; ONNX sequential OOS scores; final refit is not an OOS result',limitations=['Features and D5/D6 groups were designed previously on this historical dataset; this is retrospective evaluation, not untouched prospective performance.','Labels overlap across origins: observations are dependent; no IID confidence intervals claimed.','R1-R3 gates disabled for long horizons; weights, EMA and tilt selected on inner historical validation.','All historically available rows are used after 59-session warmup, with naturally shorter coverage for some inputs.']))
    start = time.time()
    for horizon in args.horizons:
        run_horizon(base,close,groups,folds,horizon)
    print(f'ALL REQUESTED HORIZONS DONE in {time.time()-start:.1f}s',flush=True)


if __name__ == '__main__':
    main()

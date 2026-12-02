"""Check fixed family blend against cached causal predictions and independent F1."""
import hashlib
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'reports/long_horizon_v2_20261111'
OUT=ROOT/'reports/long_horizon_robust_20261111'


def main():
    assert json.loads((SOURCE/'verification.json').read_text())['status']=='PASS'
    plan=json.loads((OUT/'plan.json').read_text())
    assert hashlib.sha256((ROOT/'train_vnindex_long_horizons_robust.py').read_bytes()).hexdigest()==plan['robust_trainer_sha256']
    assert hashlib.sha256((ROOT/'artifacts/vnindex_ultra_v3_onnx_20261108_deploy/model.onnx').read_bytes()).hexdigest()==plan['t20_original_sha256']
    results={}
    for horizon in [60,120]:
        folder=OUT/f'T{horizon}';saved=pd.read_csv(folder/'oos_predictions.csv',parse_dates=['Date'])
        previous=pd.read_csv(ROOT/f'reports/multihorizon_ensemble_20261111/T{horizon}/oos_predictions.csv',parse_dates=['Date'])
        pd.testing.assert_series_equal(saved.Date,previous.Date)
        np.testing.assert_array_equal(saved.label,previous.label)
        np.testing.assert_array_equal(saved.old_prediction,previous.prediction)
        dates=[];parts=[]
        for path in sorted((SOURCE/f'T{horizon}').glob('block_*.npz')):
            a=np.load(path);dates.extend(a['dates']);parts.append(a['probabilities'])
        dates=pd.DatetimeIndex(dates);parts=np.concatenate(parts,axis=1)
        weights=json.loads((folder/'family_weights.json').read_text())
        family_probabilities=[]
        for name,family in weights['families'].items():
            assert abs(family['weight']-1/6)<1e-12
            ids=[i for i,c in enumerate(plan['candidates']) if c['name'] in [m['name'] for m in family['members']]]
            family_probabilities.append(parts[ids].mean(axis=0))
        expected=np.mean(family_probabilities,axis=0)
        expected/=expected.sum(1,keepdims=True)
        ids=dates.get_indexer(saved.Date);assert (ids>=0).all()
        np.testing.assert_allclose(expected[ids],saved[['bear','sideway','bull']].to_numpy(),atol=1e-12)
        np.testing.assert_array_equal(expected[ids].argmax(1),saved.prediction)
        yearly=[float(f1_score(g.label,g.prediction,average='macro',labels=[0,1,2],zero_division=0)) for _,g in saved.groupby('year')]
        pooled=float(f1_score(saved.label,saved.prediction,average='macro',labels=[0,1,2],zero_division=0))
        summary=json.loads((folder/'summary.json').read_text())
        assert abs(np.mean(yearly)-summary['mean_macro_f1'])<1e-12
        assert abs(pooled-summary['pooled_macro_f1'])<1e-12
        spec=joblib.load(folder/'final_spec.joblib')
        assert len(spec['members'])==20 and abs(sum(spec['weights'])-1)<1e-12
        assert spec['config']['ema_blend']==0 and spec['config']['tilt']==[1.,1.,1.]
        assert not {'label','horizon_sigma','label_end_date','future_log_return'}&set(spec['union_features'])
        for member in spec['members']:
            assert member['config']['family']!='prior' and member['config']['group']!='D2'
            assert pd.Timestamp(member['last_train_label_end'])<=pd.Timestamp(spec['asof_date'])
        results[f'T{horizon}']=dict(status='PASS',test_rows=len(saved),mean_macro_f1=float(np.mean(yearly)),pooled_macro_f1=pooled,input_count=len(spec['union_features']),selected_members=20,checks=['same dates/labels as v1','independent family average reconstructs probabilities','independent metric recomputation','no EMA/tilt tuning','final target exclusion/maturity','shared candidate temporal audit PASS','original T20 checksum unchanged'])
    receipt=dict(status='PASS',evaluation_status='retrospective development; fixed rule designed after viewing T60 v2 results',horizons=results)
    (OUT/'verification.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':
    main()

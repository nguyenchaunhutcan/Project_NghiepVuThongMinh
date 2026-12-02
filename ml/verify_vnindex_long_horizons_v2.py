"""Independent checks against sklearn F1 and pandas EMA for v2 saved streams."""
import hashlib
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'reports/long_horizon_v2_20261111'


def main():
    plan=json.loads((OUT/'plan.json').read_text())
    assert hashlib.sha256((ROOT/'train_vnindex_long_horizons_v2.py').read_bytes()).hexdigest()==plan['trainer_sha256']
    assert hashlib.sha256((ROOT/'artifacts/vnindex_ultra_v3_onnx_20261108_deploy/model.onnx').read_bytes()).hexdigest()==plan['t20_original_sha256']
    manifest=hashlib.sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest()
    base=pd.read_parquet(ROOT/'data/super_vnindex_2006_2026/super_dataset.parquet')
    report={}
    for horizon in [60,120]:
        folder=OUT/f'T{horizon}'
        targets=pd.read_parquet(ROOT/f'reports/multihorizon_ensemble_20261111/T{horizon}/targets.parquet')
        all_dates=[];all_parts=[];blocks=0
        for path in sorted(folder.glob('block_*.npz')):
            archive=np.load(path)
            assert archive['manifest'].item()==manifest
            dates=pd.DatetimeIndex(archive['dates']);parts=archive['probabilities']
            assert parts.shape==(len(plan['candidates']),len(dates),3)
            assert np.isfinite(parts).all() and (parts>=0).all()
            np.testing.assert_allclose(parts.sum(2),1.,atol=1e-6)
            receipts=json.loads(path.with_suffix('.json').read_text())
            for config,receipt in zip(plan['candidates'],receipts):
                boundary=dates[0]
                assert config==receipt['config']
                assert pd.Timestamp(receipt['boundary'])==boundary
                mask=targets.label.notna() & (targets.index<boundary) & (targets.label_end_date<boundary) & (np.arange(len(targets))>=59)
                if config['window']:
                    mask &= targets.index>=boundary-pd.DateOffset(years=config['window'])
                assert receipt['train_rows']==int(mask.sum())
                assert pd.Timestamp(receipt['last_train_label_end'])==targets.loc[mask].label_end_date.max()<boundary
            all_dates.extend(dates);all_parts.append(parts);blocks+=1
        dates=pd.DatetimeIndex(all_dates)
        assert dates.is_unique and dates.is_monotonic_increasing
        parts=np.concatenate(all_parts,axis=1)
        predictions=pd.read_csv(folder/'oos_predictions.csv',parse_dates=['Date'])
        previous=pd.read_csv(ROOT/f'reports/multihorizon_ensemble_20261111/T{horizon}/oos_predictions.csv',parse_dates=['Date'])
        pd.testing.assert_series_equal(predictions.Date,previous.Date)
        np.testing.assert_array_equal(predictions.label,previous.label)
        np.testing.assert_array_equal(predictions.old_prediction,previous.prediction)
        yearly=[]
        for year,test in predictions.groupby('year'):
            saved=json.loads((folder/f'selection_{year}.json').read_text())
            cfg=saved['selection']['config']
            weights=np.asarray(cfg['weights'])
            assert (weights>=0).all() and abs(weights.sum()-1)<1e-12
            first=test.Date.min()
            selection=saved['selection']
            assert pd.Timestamp(selection['latest_validation_label_end'])<first
            validation=(dates.year>=year-3)&(dates.year<year)&(targets.loc[dates,'label_end_date'].to_numpy()<np.datetime64(first))
            assert selection['validation_rows']==int(validation.sum())
            mask=dates.isin(test.Date)
            raw=np.einsum('k,knc->nc',weights,parts[:,mask])
            # Different EMA implementation from trainer's explicit recursion.
            ema=pd.DataFrame(raw).ewm(span=cfg['ema_span'],adjust=False).mean().to_numpy()
            expected=((1-cfg['ema_blend'])*raw+cfg['ema_blend']*ema)*np.asarray(cfg['tilt'])
            expected/=expected.sum(1,keepdims=True)
            np.testing.assert_allclose(expected,test[['bear','sideway','bull']].to_numpy(),atol=1e-12)
            np.testing.assert_array_equal(expected.argmax(1),test.prediction)
            value=f1_score(test.label,test.prediction,labels=[0,1,2],average='macro',zero_division=0)
            assert abs(value-saved['macro_f1'])<1e-12
            yearly.append(value)
        summary=json.loads((folder/'summary.json').read_text())
        pooled=f1_score(predictions.label,predictions.prediction,labels=[0,1,2],average='macro',zero_division=0)
        assert abs(pooled-summary['pooled_macro_f1'])<1e-12
        assert abs(np.mean(yearly)-summary['mean_macro_f1'])<1e-12
        final=joblib.load(folder/'final_spec.joblib')
        assert final['horizon']==horizon
        assert abs(sum(final['weights'])-1)<1e-12
        assert not set(['label','label_end_date','future_log_return','horizon_sigma']) & set(final['union_features'])
        for member in final['members']:
            assert pd.Timestamp(member['last_train_label_end'])<=base.index[-1]
            info=member['prep']
            assert info['add_missing_mask'] is False
            assert np.isfinite(info['median']).all() and np.isfinite(info['mean']).all() and np.all(info['std']>0)
        report[f'T{horizon}']=dict(status='PASS',candidate_refit_blocks=blocks,oos_rows=len(predictions),mean_macro_f1=float(np.mean(yearly)),pooled_macro_f1=float(pooled),checks=['same dates/labels as v1','all candidate train windows and target maturity','OOF finite normalized scores','historical selection label availability','independent pandas EMA reproduces predictions','independent sklearn F1','final preprocessing/input target exclusion','T20 original checksum unchanged'])
    receipt=dict(status='PASS',evaluation_status='retrospective development',horizons=report)
    (OUT/'verification.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':
    main()

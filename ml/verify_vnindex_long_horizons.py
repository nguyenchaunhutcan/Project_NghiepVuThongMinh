"""Independent audit of saved labels, purging, selection and OOS metric arithmetic."""
import json
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
import joblib

ROOT = Path(__file__).resolve().parent
REPORT = ROOT/'reports/multihorizon_ensemble_20261111'


def main():
    base = pd.read_parquet(ROOT/'data/super_vnindex_2006_2026/super_dataset.parquet')
    close = pd.read_csv(ROOT/'data/team_vnindex_2006_20261029/prices/VNINDEX.csv',parse_dates=['Date']).set_index('Date').Close.reindex(base.index)
    folds = json.loads((ROOT/'reports/team_trend_all_history_20261106/folds.json').read_text())
    results = {}
    for horizon in [60,120]:
        folder = REPORT/f'T{horizon}'
        targets = pd.read_parquet(folder/'targets.parquet')
        forward = np.log(close.shift(-horizon)/close)
        sigma = np.log(close/close.shift(1)).rolling(20).std(ddof=1)*np.sqrt(horizon)
        label = pd.Series(np.select([forward < -sigma,forward > sigma],[0.,2.],default=1.),index=base.index).where(forward.notna() & sigma.gt(0))
        np.testing.assert_allclose(targets.label,label,equal_nan=True)
        np.testing.assert_allclose(targets.horizon_sigma,sigma,equal_nan=True)
        assert targets.label.iloc[-horizon:].isna().all()
        assert targets.label_end_date.equals(pd.Series(base.index,index=base.index).shift(-horizon).rename('label_end_date'))
        predictions = pd.read_csv(folder/'oos_predictions.csv',parse_dates=['Date'])
        assert not predictions.Date.duplicated().any()
        annual = []
        for fold in folds:
            year = fold['year']
            test = predictions.loc[predictions.year == year]
            eligible_dates = pd.DatetimeIndex(fold['evaluation_dates']).intersection(targets.index[targets.label.notna()])
            assert pd.DatetimeIndex(test.Date).equals(eligible_dates)
            boundary = test.Date.min()
            valid_train = targets.label.notna() & (targets.index < boundary) & (targets.label_end_date < boundary) & (np.arange(len(targets)) >= 59)
            result = json.loads((folder/str(year)/'result.json').read_text())
            assert result['train_rows'] == int(valid_train.sum())
            assert targets.loc[valid_train].label_end_date.max() < boundary
            assert pd.Timestamp(result['last_train_label_end']) == targets.loc[valid_train].label_end_date.max()
            np.testing.assert_array_equal(test.label,targets.loc[test.Date,'label'])
            np.testing.assert_array_equal(test.prediction,test[['bear','sideway','bull']].to_numpy().argmax(axis=1))
            score = f1_score(test.label,test.prediction,average='macro',labels=[0,1,2],zero_division=0)
            assert abs(score-result['macro_f1']) < 1e-12
            annual.append(score)
            selection = json.loads((folder/str(year)/'selection.json').read_text())
            assert len(selection['candidates']) == 24
            assert pd.Timestamp(selection['inner_latest_label_end']) < pd.Timestamp(selection['validation_start'])
            assert pd.Timestamp(selection['latest_validation_label_end']) < boundary
            winner = max(selection['candidates'],key=lambda x:x['validation_macro_f1'])
            assert winner['config'] == result['config']
            assert result['config']['gates'] is False
            assert result['verification']['status'] == 'PASS'
            assert result['verification']['sequential_rows'] == len(test)
        summary = json.loads((folder/'summary.json').read_text())
        pooled = f1_score(predictions.label,predictions.prediction,average='macro',labels=[0,1,2],zero_division=0)
        assert abs(pooled-summary['pooled_macro_f1']) < 1e-12
        assert abs(np.mean(annual)-summary['mean_annual_macro_f1']) < 1e-12
        final = joblib.load(folder/'final/training_spec.joblib')
        assert final['mature_rows'] == len(base)-59-horizon
        assert final['horizon'] == horizon
        assert not set(['label','future_log_return','horizon_sigma','label_end_date']) & set(final['union_features'])
        graph = folder/'final/model.onnx'
        contract = json.loads((folder/'final/contract.json').read_text())
        assert hashlib.sha256(graph.read_bytes()).hexdigest() == contract['model_sha256']
        assert contract['horizon_sessions'] == horizon
        assert contract['benchmark_performance']['pooled_macro_f1'] == pooled
        results[f'T{horizon}'] = dict(status='PASS',outer_folds=len(annual),oos_rows=len(predictions),final_training_rows=final['mature_rows'],mean_macro_f1=float(np.mean(annual)),pooled_macro_f1=float(pooled),checks=['independent label recreation','no immature train labels','inner selection chronology and winner','OOS dates/targets/score argmax','recomputed annual/pooled F1','all fold ONNX parity receipts','final row count/feature target exclusion/checksum'])
    receipt = dict(status='PASS',horizons=results)
    (REPORT/'verification.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(receipt,indent=2))


if __name__ == '__main__':
    main()

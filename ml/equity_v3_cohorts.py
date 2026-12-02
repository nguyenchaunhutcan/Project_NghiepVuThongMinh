"""Four pre-specified separate-head comparisons for stock/ETF domain heterogeneity."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from equity_data import load_snapshot, save_json, digest
from equity_adaptive import prepare as baseline_prepare, predict as old_predict, FEATURES as OLD_FEATURES
from equity_research import VALIDATION, DEVELOPMENT, purged_train
from equity_v3 import matured, metrics, fold_summary, daily_ic, block_interval, BASELINE, BLENDS
from equity_execution import daily_screen

WITHIN = ['ret1', 'ret5', 'ret20', 'ret60', 'vol20']
FEATURES = OLD_FEATURES + ['cohort_' + name for name in WITHIN]
CONFIGS = [dict(window=w, alpha=a) for w in [252, 504] for a in [10., 100.]]


def prepare(frames):
    p, c, a = baseline_prepare(frames)
    for name in WITHIN:
        p['cohort_' + name] = p.groupby(['date', 'is_etf'])[name].rank(pct=True)
    return p, c, a


def fit(train, config):
    # Global rank targets anchor both heads to the same ordinal scale.
    labels = train.groupby('date').target.rank(pct=True) - .5
    heads = {}
    for cohort in [0., 1.]:
        rows = train.loc[train.is_etf == cohort]
        if len(rows) < 100:
            raise ValueError('Insufficient observed cohort history')
        weights = 1 / rows.groupby('date').date.transform('size').to_numpy()
        weights *= len(weights) / weights.sum()
        model = make_pipeline(StandardScaler(), Ridge(alpha=config['alpha']))
        model.fit(rows[FEATURES].to_numpy(), labels.loc[rows.index].to_numpy(), ridge__sample_weight=weights)
        heads[cohort] = model
    return heads


def infer(heads, rows):
    result = pd.Series(index=rows.index, dtype=float)
    for cohort, model in heads.items():
        selected = rows.loc[rows.is_etf == cohort]
        if len(selected):
            result.loc[selected.index] = model.predict(selected[FEATURES].to_numpy())
    if not np.isfinite(result).all():
        raise ValueError('Unknown cohort or missing prediction')
    return result.to_numpy()


def predict(p, c, start, end, config):
    dates = c[(c >= pd.Timestamp(start)) & (c <= pd.Timestamp(end))]
    parts, audit = [], []
    for offset in range(0, len(dates), 20):
        first, last = dates[offset], dates[min(offset + 19, len(dates) - 1)]
        tr = purged_train(p, first)
        td = sorted(tr.date.unique()); tr = tr.loc[tr.date >= td[max(0, len(td) - config['window'])]]
        te = p.loc[p.date.between(first, last)].copy()
        if te.empty:
            continue
        te['prediction'] = infer(fit(tr, config), te)
        te['split_start'] = str(pd.Timestamp(start).date()); parts.append(te)
        audit.append(dict(forecast_start=str(first.date()), max_train_label_end=str(tr.label_end.max().date()),
                          stock_rows=int((tr.is_etf == 0).sum()), etf_rows=int((tr.is_etf == 1).sum())))
    return pd.concat(parts), audit


def export(p, c, config, output):
    import onnx
    import onnxruntime as ort
    from onnx import helper, numpy_helper, TensorProto
    output.mkdir()
    tr = purged_train(p, c.max() + pd.Timedelta(days=1)); td = sorted(tr.date.unique())
    tr = tr.loc[tr.date >= td[max(0, len(td) - config['window'])]]
    heads = fit(tr, config)
    nodes, constants = [], []
    for cohort, suffix in [(0., 'stock'), (1., 'etf')]:
        scaler, ridge = heads[cohort].steps[0][1], heads[cohort].steps[1][1]
        coef = ridge.coef_ / scaler.scale_
        bias = ridge.intercept_ - coef @ scaler.mean_
        constants += [numpy_helper.from_array(coef.astype(np.float32).reshape(-1, 1), suffix + '_W'),
                      numpy_helper.from_array(np.array([bias], dtype=np.float32), suffix + '_B')]
        nodes += [helper.make_node('MatMul', ['X', suffix + '_W'], [suffix + '_mat']),
                  helper.make_node('Add', [suffix + '_mat', suffix + '_B'], [suffix + '_score'])]
    constants += [numpy_helper.from_array(np.array([FEATURES.index('is_etf')], dtype=np.int64), 'type_index'),
                  numpy_helper.from_array(np.array([1.], dtype=np.float32), 'etf_flag')]
    nodes += [helper.make_node('Gather', ['X', 'type_index'], ['type_value'], axis=1),
              helper.make_node('Equal', ['type_value', 'etf_flag'], ['is_etf']),
              helper.make_node('Where', ['is_etf', 'etf_score', 'stock_score'], ['Y'])]
    graph = helper.make_graph(nodes, 'SeparateCohortRidge', [helper.make_tensor_value_info('X', TensorProto.FLOAT, [None, len(FEATURES)])],
                              [helper.make_tensor_value_info('Y', TensorProto.FLOAT, [None, 1])], constants)
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid('', 15)], ir_version=8)
    onnx.checker.check_model(model); path = output / 'ranking.onnx'; path.write_bytes(model.SerializeToString())
    latest = p.loc[p.date == p.date.max()].copy(); x = latest[FEATURES].to_numpy(dtype=np.float32)
    expected = infer(heads, latest.assign(**{f: x[:, i] for i, f in enumerate(FEATURES)}))
    session = ort.InferenceSession(str(path), providers=['CPUExecutionProvider'])
    actual = np.asarray(session.run(None, {'X': x})[0]).reshape(-1)
    np.testing.assert_allclose(actual, expected, atol=1e-5, rtol=1e-4)
    fixture = latest[['date', 'ticker'] + FEATURES].copy(); fixture['expected_python'] = expected; fixture['actual_onnx'] = actual
    fixture.to_csv(output / 'ranking_parity.csv', index=False)
    save_json(output / 'contract.json', dict(status='OFFLINE_DEVELOPMENT_CANDIDATE_NOT_APPROVED',
        generated_at=datetime.now(timezone.utc).isoformat(), feature_date=str(p.date.max().date()),
        features=FEATURES, model_sha256=digest(path), train_label_end=str(tr.label_end.max().date()),
        score_semantics='Globally anchored ordinal rank, not probability or expected return',
        production_eligible=False, order_creation_allowed=False, market_regime_changed=False,
        is_prospective_paper_forecast=False))


def run(snapshot, output):
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    source = output / 'source'; source.mkdir()
    deps = ['equity_v3_cohorts.py', 'equity_v3.py', 'equity_adaptive.py', 'equity_v2.py', 'equity_research.py', 'equity_execution.py', 'equity_data.py']
    for name in deps:
        (source / name).write_bytes((Path(__file__).parent / name).read_bytes())
    save_json(output / 'protocol.json', dict(mode='EXPOSED_HISTORY_COHORT_DEVELOPMENT', configs=CONFIGS, features=FEATURES,
        created_at=datetime.now(timezone.utc).isoformat(), snapshot_sha256=digest(Path(snapshot) / 'manifest.json'),
        source_sha256={n: digest(Path(__file__).parent / n) for n in deps},
        motivation='Existing development ETF rank IC is persistently negative. This observation is prior exposure, not a fresh test.',
        selection='Max mean validation pooled IC, subject to no mean stock or ETF IC regression versus baseline; exact ties keep baseline',
        validation=VALIDATION, development=DEVELOPMENT, policy_candidates=BLENDS,
        production_eligible=False, website_snapshot_updated=False, market_regime_changed=False))
    frames, _ = load_snapshot(snapshot); p, c, a = prepare(frames); save_json(output / 'coverage.json', a)
    trials, saved = [], {}
    for index, config in enumerate([BASELINE] + CONFIGS):
        folds, predictions, boundaries = [], [], []
        for start, end in VALIDATION:
            pred, audit = (old_predict if index == 0 else predict)(p, c, start, end, config)
            scored = matured(pred, end); folds.append(fold_summary(scored)); predictions.append(scored); boundaries += audit
        means = {key: float(np.mean([f[key]['rank_ic'] if f[key]['rank_ic'] is not None else -1 for f in folds])) for key in ['all', 'stocks', 'etfs']}
        entry = dict(id=index, baseline=index == 0, config=config, means=means, validation=folds)
        trials.append(entry); saved[index] = predictions
        save_json(output / 'trials.json', trials); save_json(output / f'boundaries_{index}.json', boundaries)
        print('COHORT_VALIDATION', index, config, means, flush=True)
    base = trials[0]['means']
    eligible = [trials[0]] + [t for t in trials[1:] if all(t['means'][k] >= base[k] for k in base)]
    selected = max(eligible, key=lambda x: x['means']['all']); save_json(output / 'locked_model.json', selected)
    policies = []
    for blend in BLENDS:
        deltas = []
        for rows in saved[selected['id']]:
            screen = daily_screen(rows, frames, c, blend=blend)
            deltas.append(screen['metrics']['model']['total_return'] - screen['metrics']['historical']['total_return'])
        policies.append(dict(blend=blend, advantage=float(np.mean(deltas)), folds=deltas))
    policy = max(policies, key=lambda x: (x['advantage'], -x['blend'])); save_json(output / 'locked_policy.json', dict(selected=policy, candidates=policies))
    folds, rows = [], []
    for start, end in DEVELOPMENT:
        pred, audit = (old_predict if selected['baseline'] else predict)(p, c, start, end, selected['config'])
        old, _ = old_predict(p, c, start, end, BASELINE)
        scored, base_rows = matured(pred, end), matured(old, end)
        pair = pd.concat([daily_ic(scored).rename('new'), daily_ic(base_rows).rename('old')], axis=1).dropna()
        entry = dict(start=start, end=end, selected=fold_summary(scored), baseline=fold_summary(base_rows),
                     paired_advantage=block_interval(pair['new'] - pair['old']), boundaries=audit)
        screen = daily_screen(scored, frames, c, blend=policy['blend'])
        pd.DataFrame(screen.pop('curve')).to_csv(output / f'{start}_nav.csv', index=False)
        pd.DataFrame(screen.pop('trades')).to_csv(output / f'{start}_trades.csv', index=False)
        entry['portfolio'] = screen; folds.append(entry); rows.append(pred)
        save_json(output / 'development.json', folds)
        print('COHORT_DEVELOPMENT', start, {k:entry['selected'][k]['rank_ic'] for k in ['all','stocks','etfs']}, flush=True)
    pd.concat(rows).to_csv(output / 'predictions.csv', index=False)
    if not selected['baseline']:
        export(p, c, selected['config'], output / 'candidate')
    report = dict(status='NOT_APPROVED', selected=selected, policy=policy, development=folds,
        production_eligible=False, order_creation_allowed=False, market_regime_changed=False, website_snapshot_updated=False,
        failed_gates=['No untouched forward evidence', 'Price adjustment not certified', 'Simulation execution assumptions unverified'])
    if policy['blend'] == 0:
        report['failed_gates'].append('Validation selected zero ML allocation')
    save_json(output / 'report.json', report); print('COHORT_COMPLETE', flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--snapshot', type=Path, required=True); parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(); run(args.snapshot, args.output)

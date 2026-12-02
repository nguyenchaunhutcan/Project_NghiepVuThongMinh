"""Bounded, development-only rolling alpha comparison. Never publishes to the app."""
import argparse
from datetime import datetime, timezone
import importlib.metadata
from pathlib import Path
import json
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from equity_data import load_snapshot, save_json, digest, ETFS
from equity_adaptive import prepare as baseline_prepare, predict as baseline_predict
from equity_research import VALIDATION, DEVELOPMENT, purged_train, prediction_metrics
from equity_execution import daily_screen

RANK_INPUTS = ['ret1', 'ret5', 'ret10', 'ret20', 'ret60', 'ret120', 'vol20', 'volume20',
               'relative20', 'skip20_120', 'risk_mom20', 'risk_mom60', 'residual20',
               'vol_ratio', 'close_location', 'intraday']
FEATURES = ['v3_rank_' + name for name in RANK_INPUTS] + [
    'is_etf', 'market20', 'market60', 'market_vol20',
    'momentum_market', 'reversal_market', 'volume_price', 'momentum_volatility']
CONFIGS = [dict(family='ridge', window=w, alpha=a) for w in [252, 504] for a in [10., 100.]] + [
    dict(family='boost', window=w, leaves=l) for w in [504, 1008] for l in [7, 15]]
BASELINE = dict(window=252, alpha=10., label='rank')
BLENDS = [0., .25, .5, .75]


def prepare(frames):
    panel, calendar, audit = baseline_prepare(frames)
    panel['skip20_120'] = (1 + panel.ret120) / (1 + panel.ret20) - 1
    panel['risk_mom20'] = panel.ret20 / (panel.vol20 * np.sqrt(20)).clip(lower=.02)
    panel['risk_mom60'] = panel.ret60 / (panel.vol60 * np.sqrt(60)).clip(lower=.02)
    panel['residual20'] = panel.ret20 - panel.beta60 * panel.market20
    panel['vol_ratio'] = panel.vol5 / panel.vol60.clip(lower=.001)
    market = frames['VNINDEX'].reindex(calendar)
    market_vol = market.Close.pct_change(fill_method=None).rolling(20).std()
    panel['market_vol20'] = panel.date.map(market_vol)
    for ticker, group in panel.groupby('ticker'):
        observed = frames[ticker].reindex(pd.DatetimeIndex(group.date))
        width = (observed.High - observed.Low).clip(lower=1e-8)
        panel.loc[group.index, 'close_location'] = ((observed.Close - observed.Low) / width).to_numpy()
        panel.loc[group.index, 'intraday'] = (observed.Close / observed.Open - 1).to_numpy()
    for name in RANK_INPUTS:
        panel['v3_rank_' + name] = panel.groupby('date')[name].rank(pct=True) - .5
    panel['momentum_market'] = panel.v3_rank_ret60 * panel.market20
    panel['reversal_market'] = panel.v3_rank_ret5 * panel.market20
    panel['volume_price'] = panel.v3_rank_volume20 * panel.v3_rank_ret5
    panel['momentum_volatility'] = panel.v3_rank_risk_mom20 * panel.market_vol20
    ready = np.isfinite(panel[FEATURES]).all(axis=1)
    audit['v3'] = dict(features=len(FEATURES), dropped_nonfinite=int((~ready).sum()),
                       price_basis='Same unverified provider-adjusted basis as v2',
                       rank_scope='Same signal date, fixed current universe; no sector/fundamental claims')
    return panel.loc[ready].copy(), calendar, audit


def fit(train, config):
    y = train.groupby('date').target.rank(pct=True).to_numpy() - .5
    date_count = train.groupby('date').date.transform('size').to_numpy()
    age = (train.date.max() - train.date).dt.days.to_numpy() / (365.25 / 252)
    weights = np.exp2(-age / 126.) / date_count
    weights *= len(weights) / weights.sum()
    if config['family'] == 'ridge':
        model = make_pipeline(StandardScaler(), Ridge(alpha=config['alpha']))
        model.fit(train[FEATURES].to_numpy(), y, ridge__sample_weight=weights)
    else:
        model = LGBMRegressor(n_estimators=150, learning_rate=.03, num_leaves=config['leaves'],
                              min_child_samples=150, reg_lambda=20., random_state=42,
                              n_jobs=2, verbosity=-1, deterministic=True, force_col_wise=True)
        model.fit(train[FEATURES].to_numpy(), y, sample_weight=weights)
    return model


def predict(panel, calendar, start, end, config):
    dates = calendar[(calendar >= pd.Timestamp(start)) & (calendar <= pd.Timestamp(end))]
    parts, audits = [], []
    for offset in range(0, len(dates), 20):
        boundary = dates[offset]
        last = dates[min(offset + 19, len(dates) - 1)]
        train = purged_train(panel, boundary)
        training_dates = sorted(train.date.unique())
        train = train.loc[train.date >= training_dates[max(0, len(training_dates) - config['window'])]]
        test = panel.loc[panel.date.between(boundary, last)].copy()
        if test.empty:
            continue
        if len(train) < 100:
            raise ValueError('Insufficient mature training rows')
        model = fit(train, config)
        test['prediction'] = model.predict(test[FEATURES].to_numpy())
        test['split_start'] = str(pd.Timestamp(start).date())
        parts.append(test)
        audits.append(dict(forecast_start=str(boundary.date()), forecast_end=str(last.date()),
                           max_train_label_end=str(train.label_end.max().date()),
                           training_rows=len(train), training_dates=int(train.date.nunique())))
    if not parts:
        raise ValueError('No feature-ready forecast rows')
    return pd.concat(parts), audits


def matured(rows, end):
    return rows.loc[rows.label_end.notna() & (rows.label_end <= pd.Timestamp(end)) & rows.target.notna()].copy()


def daily_ic(rows):
    values = {}
    for day, group in rows.dropna(subset=['target', 'prediction']).groupby('date'):
        if len(group) >= 3 and group.target.nunique() >= 2:
            values[day] = float(group.prediction.rank().corr(group.target.rank())) if group.prediction.nunique() > 1 else 0.
    return pd.Series(values, dtype=float).sort_index()


def block_interval(values, block=20, iterations=1000, seed=42):
    values = np.asarray(values, dtype=float)
    if not len(values) or not np.isfinite(values).all():
        return dict(mean=None, low=None, high=None, samples=0, block_sessions=block)
    # Moving-block bootstrap, with contiguous observed dates inside each input fold.
    block = min(block, len(values))
    rng = np.random.default_rng(seed)
    offsets = np.arange(block)
    means = np.empty(iterations)
    for i in range(iterations):
        starts = rng.integers(0, len(values) - block + 1, size=int(np.ceil(len(values) / block)))
        sample = values[(starts[:, None] + offsets).reshape(-1)[:len(values)]]
        means[i] = sample.mean()
    return dict(mean=float(values.mean()), low=float(np.quantile(means, .025)),
                high=float(np.quantile(means, .975)), samples=len(values), block_sessions=block,
                interpretation='Descriptive development uncertainty, not independent forward evidence')


def metrics(rows):
    result = prediction_metrics(rows)
    result.pop('mae', None)
    ic = daily_ic(rows)
    return dict(**result, ic_interval_20=block_interval(ic, 20), ic_interval_60=block_interval(ic, 60),
                score_semantics='Ordinal score, not probability or expected return')


def fold_summary(rows):
    return dict(all=metrics(rows), stocks=metrics(rows.loc[rows.is_etf == 0]), etfs=metrics(rows.loc[rows.is_etf == 1]))


def export_candidate(panel, calendar, config, baseline, output):
    import onnxruntime as ort
    from skl2onnx import to_onnx
    from onnxmltools import convert_lightgbm
    from onnxmltools.convert.common.data_types import FloatTensorType
    from equity_adaptive import FEATURES as BASE_FEATURES
    output.mkdir()
    boundary = calendar.max() + pd.Timedelta(days=1)
    train = purged_train(panel, boundary)
    td = sorted(train.date.unique())
    train = train.loc[train.date >= td[max(0, len(td) - config['window'])]]
    if baseline:
        y = train.groupby('date').target.rank(pct=True).to_numpy() - .5
        weights = 1 / train.groupby('date').date.transform('size').to_numpy()
        weights *= len(weights) / weights.sum()
        model = make_pipeline(StandardScaler(), Ridge(alpha=config['alpha']))
        model.fit(train[BASE_FEATURES].to_numpy(), y, ridge__sample_weight=weights)
        features = BASE_FEATURES
    else:
        model = fit(train, config)
        features = FEATURES
    date = panel.date.max()
    latest = panel.loc[panel.date == date].copy()
    x = latest[features].to_numpy(dtype=np.float32)
    if not baseline and config['family'] == 'boost':
        onnx_model = convert_lightgbm(model, initial_types=[('X', FloatTensorType([None, len(features)]))], target_opset=15)
    else:
        onnx_model = to_onnx(model, x[:1], target_opset=15)
    path = output / 'ranking.onnx'
    path.write_bytes(onnx_model.SerializeToString())
    session = ort.InferenceSession(str(path), providers=['CPUExecutionProvider'])
    input_name = session.get_inputs()[0].name
    actual = np.asarray(session.run(None, {input_name: x})[0]).reshape(-1)
    expected = model.predict(x)
    np.testing.assert_allclose(actual, expected, atol=1e-5, rtol=1e-4)
    fixture = latest[['date', 'ticker'] + features].copy()
    fixture['expected_python'] = expected
    fixture['actual_onnx'] = actual
    fixture.to_csv(output / 'ranking_parity.csv', index=False)
    save_json(output / 'contract.json', dict(status='OFFLINE_DEVELOPMENT_CANDIDATE_NOT_APPROVED',
        generated_at=datetime.now(timezone.utc).isoformat(), feature_date=str(date.date()), features=features,
        input_name=input_name, model_sha256=digest(path), training_label_end=str(train.label_end.max().date()),
        production_eligible=False, order_creation_allowed=False, market_regime_changed=False,
        is_prospective_paper_forecast=False, predictions=[dict(ticker=t, ordinal_score=float(s)) for t, s in zip(latest.ticker, actual)]))


def run(snapshot, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    dependencies = ['equity_v3.py', 'equity_adaptive.py', 'equity_v2.py', 'equity_execution.py', 'equity_research.py', 'equity_data.py']
    source = output / 'source'; source.mkdir()
    for name in dependencies:
        (source / name).write_bytes((Path(__file__).parent / name).read_bytes())
    protocol = dict(created_at=datetime.now(timezone.utc).isoformat(), mode='EXPOSED_HISTORY_DEVELOPMENT_ONLY_V3',
        source_sha256={n: digest(Path(__file__).parent / n) for n in dependencies},
        snapshot_sha256=digest(Path(snapshot) / 'manifest.json'), features=FEATURES, configs=CONFIGS,
        baseline=BASELINE, validation=VALIDATION, development=DEVELOPMENT, refit_sessions=20,
        sample_weight='Date-balanced and fixed 126-session-equivalent recency half-life',
        selection='Mean validation date-rank IC over 3 folds; old baseline competes and wins exact ties',
        policy_selection='Mean independent-fold validation net advantage, then smaller ML blend on exact ties',
        policy_candidates=BLENDS, training_purge='Label end strictly before each refit boundary',
        scoring_purge='Validation/development scores use only labels matured by fold end',
        historical_exposure='These periods have been viewed before. No fresh holdout or production promotion claim.',
        packages={n: importlib.metadata.version(n) for n in ['numpy', 'pandas', 'scikit-learn', 'lightgbm', 'onnxruntime']},
        production_eligible=False, market_regime_changed=False)
    save_json(output / 'protocol.json', protocol)
    frames, _ = load_snapshot(snapshot)
    panel, calendar, audit = prepare(frames)
    save_json(output / 'coverage.json', audit)
    trials, saved = [], {}
    for index, config in enumerate([BASELINE] + CONFIGS):
        parts, folds, boundaries = [], [], []
        for start, end in VALIDATION:
            pred, bounds = (baseline_predict if index == 0 else predict)(panel, calendar, start, end, config)
            scored = matured(pred, end)
            folds.append(metrics(scored)); parts.append(scored); boundaries += bounds
        score = float(np.mean([m['rank_ic'] if m['rank_ic'] is not None else -1 for m in folds]))
        trial = dict(id=index, baseline=index == 0, config=config, mean_validation_ic=score, validation=folds)
        trials.append(trial); saved[index] = parts
        save_json(output / 'trials.json', trials)
        save_json(output / f'boundaries_{index}.json', boundaries)
        print('VALIDATION', index, config, 'IC', round(score, 6), flush=True)
    selected = max(trials, key=lambda t: t['mean_validation_ic'])
    save_json(output / 'locked_model.json', selected)
    policies = []
    for blend in BLENDS:
        advantages = []
        for rows in saved[selected['id']]:
            screen = daily_screen(rows, frames, calendar, blend=blend)
            advantages.append(screen['metrics']['model']['total_return'] - screen['metrics']['historical']['total_return'])
        policies.append(dict(blend=blend, mean_net_advantage=float(np.mean(advantages)), fold_advantages=advantages))
        print('POLICY', policies[-1], flush=True)
    policy = max(policies, key=lambda p: (p['mean_net_advantage'], -p['blend']))
    save_json(output / 'locked_policy.json', dict(selected=policy, candidates=policies))
    development, all_rows = [], []
    for start, end in DEVELOPMENT:
        pred, boundaries = (baseline_predict if selected['baseline'] else predict)(panel, calendar, start, end, selected['config'])
        baseline_rows, _ = baseline_predict(panel, calendar, start, end, BASELINE)
        scored, old = matured(pred, end), matured(baseline_rows, end)
        pairing = pd.concat([daily_ic(scored).rename('candidate'), daily_ic(old).rename('baseline')], axis=1).dropna()
        difference = pairing.candidate - pairing.baseline
        entry = dict(start=start, end=end, selected=fold_summary(scored), baseline=fold_summary(old),
                     paired_ic_advantage=block_interval(difference, 20), boundaries=boundaries, portfolios=[])
        # A fixed 50% diagnostic is reported even if policy chooses zero; never used to select model/policy.
        for blend in sorted(set([policy['blend'], .5])):
            screen = daily_screen(scored, frames, calendar, blend=blend)
            pd.DataFrame(screen.pop('curve')).to_csv(output / f'{start}_blend{blend}_nav.csv', index=False)
            pd.DataFrame(screen.pop('trades')).to_csv(output / f'{start}_blend{blend}_trades.csv', index=False)
            entry['portfolios'].append(screen)
        development.append(entry); all_rows.append(pred)
        save_json(output / 'development.json', development)
        print('DEVELOPMENT', start, 'new', entry['selected']['all']['rank_ic'], 'old', entry['baseline']['all']['rank_ic'], flush=True)
    rows = pd.concat(all_rows); rows.to_csv(output / 'predictions.csv', index=False)
    scopes = []
    for scope, subset in [('user_example', ['FPT', 'HPG', 'TCB', 'MBB', 'VNM', 'E1VFVN30']), ('etfs', ETFS)]:
        screened = daily_screen(rows, frames, calendar, blend=policy['blend'], subset=subset)
        pd.DataFrame(screened.pop('curve')).to_csv(output / f'{scope}_nav.csv', index=False)
        pd.DataFrame(screened.pop('trades')).to_csv(output / f'{scope}_trades.csv', index=False)
        scopes.append(dict(scope=scope, **screened))
    export_candidate(panel, calendar, selected['config'], selected['baseline'], output / 'candidate')
    failed = ['No matured untouched forward cohort', 'Provider adjustment/corporate actions not certified',
              'Fixed current universe has survivorship bias', 'Daily simulator execution assumptions are not exchange certification']
    if policy['blend'] == 0:
        failed.append('Validation still chose zero ML allocation')
    mean_delta = float(np.mean([f['paired_ic_advantage']['mean'] for f in development]))
    if mean_delta <= 0:
        failed.append('No mean paired development rank-IC improvement over existing baseline')
    report = dict(status='NOT_APPROVED', selected=selected, policy=policy, development=development,
                  paired_mean_fold_ic_advantage=mean_delta, scopes=scopes, failed_gates=failed,
                  production_eligible=False, order_creation_allowed=False, market_regime_changed=False,
                  website_snapshot_updated=False, training_completed=True)
    save_json(output / 'report.json', report)
    print('COMPLETE', output / 'report.json', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--snapshot', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.snapshot, args.output)

"""Development-only per-security return research, chronological and purged.

No production writes, no orders, and no assertion that a historical replay is an
independent holdout. The saved protocol precedes model fitting.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge, LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from catboost import CatBoostRegressor
from lightgbm import LGBMRegressor, LGBMRanker

from equity_data import ROOT, UNIVERSE, ETFS, digest, load_snapshot, save_json

FEATURES = ['ret1', 'ret5', 'ret20', 'ret60', 'ret120', 'ma20', 'ma60', 'ma200',
            'vol20', 'vol60', 'drawdown60', 'relative20', 'relative60', 'market20',
            'marketvol20', 'volume_ratio', 'is_etf']
CANDIDATES = [('ridge', {'alpha': a}) for a in [1., 10., 100.]] + [
    ('lightgbm', dict(n_estimators=200, num_leaves=7, min_child_samples=150)),
    ('lightgbm', dict(n_estimators=350, num_leaves=15, min_child_samples=100)),
    ('catboost', dict(iterations=200, depth=4, l2_leaf_reg=10)),
    ('catboost', dict(iterations=350, depth=6, l2_leaf_reg=20)),
    ('ranker', dict(n_estimators=200, num_leaves=7, min_child_samples=150)),
    ('ranker', dict(n_estimators=350, num_leaves=15, min_child_samples=100)),
]
VALIDATION = [('2023-01-03', '2023-06-30'), ('2023-07-03', '2023-12-29'), ('2024-01-02', '2024-06-28')]
DEVELOPMENT = [('2024-07-01', '2024-12-31'), ('2025-01-02', '2025-06-30'),
               ('2025-07-01', '2025-12-31'), ('2026-01-02', '2026-06-30'), ('2026-07-01', '2026-10-22')]


def make_panel(frames, horizon=20):
    market = frames['VNINDEX']
    market = market.loc[(market.index.day_of_week < 5) & (market.Close > 0) & (market.Volume > 0)]
    calendar = market.index
    mc = market.Close
    mr = mc.pct_change(fill_method=None)
    rows, audits = [], {}
    for ticker in UNIVERSE:
        if ticker not in frames:
            continue
        f = frames[ticker].reindex(calendar).copy()
        valid = np.isfinite(f[['Open', 'High', 'Low', 'Close', 'Volume']]).all(axis=1)
        valid &= (f[['Open', 'High', 'Low', 'Close']] > 0).all(axis=1) & (f.Volume > 0)
        valid &= (f.High >= f[['Open', 'Close', 'Low']].max(axis=1)) & (f.Low <= f[['Open', 'Close', 'High']].min(axis=1))
        # A >20% close discontinuity needs corporate-action review. Do not invent an adjustment.
        jumps = f.Close.pct_change(fill_method=None).abs() > .20
        valid &= ~jumps
        c = f.Close.where(valid)
        op = f.Open.where(valid)
        r = c.pct_change(fill_method=None)
        x = pd.DataFrame(index=calendar)
        for lag in [1, 5, 20, 60, 120]:
            x[f'ret{lag}'] = c / c.shift(lag) - 1
        for window in [20, 60, 200]:
            x[f'ma{window}'] = c / c.rolling(window, min_periods=window).mean() - 1
        x['vol20'] = r.rolling(20).std()
        x['vol60'] = r.rolling(60).std()
        x['drawdown60'] = c / c.rolling(60).max() - 1
        x['market20'] = mc / mc.shift(20) - 1
        x['marketvol20'] = mr.rolling(20).std()
        x['relative20'] = x.ret20 - x.market20
        x['relative60'] = x.ret60 - (mc / mc.shift(60) - 1)
        x['volume_ratio'] = f.Volume.where(valid) / f.Volume.where(valid).rolling(60).median()
        x['is_etf'] = float(ticker in ETFS)
        # Close(t) features; execute open(t+1), exit open(t+1+H).
        x['realized'] = op.shift(-(horizon + 1)) / op.shift(-1) - 1
        x['market_realized'] = market.Open.shift(-(horizon + 1)) / market.Open.shift(-1) - 1
        x['target'] = x.realized - x.market_realized
        x['label_end'] = pd.Series(calendar, index=calendar).shift(-(horizon + 1))
        x['entry_date'] = pd.Series(calendar, index=calendar).shift(-1)
        x['ticker'] = ticker
        x['date'] = calendar
        # Restrict path of labels to observed, valid traded bars. This is missing-label handling,
        # not information used to select tradable tickers at prediction time.
        complete = valid.iloc[::-1].rolling(horizon + 1, min_periods=horizon + 1).sum().iloc[::-1].shift(-1).eq(horizon + 1)
        x.loc[~complete, ['target', 'realized']] = np.nan
        x = x.replace([np.inf, -np.inf], np.nan)
        feature_ready = x[FEATURES].notna().all(axis=1)
        rows.append(x.loc[feature_ready])
        audits[ticker] = dict(bars=len(frames[ticker]), on_calendar=int(f.Close.notna().sum()),
            feature_rows=int(feature_ready.sum()), labeled_rows=int((feature_ready & x.target.notna()).sum()),
            quarantined_jump_dates=[str(d.date()) for d in calendar[jumps]],
            rows_not_tradable=int((~valid).sum()))
    panel = pd.concat(rows, ignore_index=True).sort_values(['date', 'ticker']).reset_index(drop=True)
    if panel.duplicated(['date', 'ticker']).any():
        raise ValueError('Duplicate panel observations')
    return panel, calendar, audits


def purged_train(panel, boundary):
    boundary = pd.Timestamp(boundary)
    train = panel.loc[(panel.date < boundary) & (panel.label_end < boundary) & panel.target.notna()].copy()
    if train.empty or train.label_end.max() >= boundary:
        raise ValueError('Empty or leaking training split')
    return train


class RankReturnModel:
    """Rank by date; map score to excess-return units with purged temporal calibration.

    Calibration never uses the prediction period. Raw ranking outputs are not
    interpreted as expected returns or probabilities.
    """
    def __init__(self, params, seed):
        self.params, self.seed = params, seed

    def estimator(self):
        return LGBMRanker(**self.params, learning_rate=.03, reg_lambda=10, random_state=self.seed,
            n_jobs=2, verbosity=-1, deterministic=True, force_col_wise=True, label_gain=[0, 1, 3, 7, 15])

    def fit(self, x, y, sample_weight, dates, label_end):
        dates = pd.Series(np.asarray(dates))
        label_end = pd.Series(np.asarray(label_end))
        calibration_start = pd.Timestamp(sorted(dates.unique())[-126])
        inner = (dates < calibration_start) & (label_end < calibration_start)
        calibration = dates >= calibration_start
        if inner.sum() < 100 or calibration.sum() < 100:
            raise ValueError('Insufficient purged ranking calibration')
        def relevance(mask):
            subset = pd.DataFrame({'date': dates[mask], 'target': np.asarray(y)[mask]})
            return np.minimum(4, np.floor(subset.groupby('date').target.rank(pct=True).to_numpy() * 5)).astype(int)
        probe = self.estimator()
        probe.fit(x[inner], relevance(inner), group=dates[inner].groupby(dates[inner], sort=True).size().to_numpy(),
                  sample_weight=np.asarray(sample_weight)[inner])
        raw = probe.predict(x[calibration]).reshape(-1, 1)
        mapper = LinearRegression(positive=True).fit(raw, np.asarray(y)[calibration],
                  sample_weight=np.asarray(sample_weight)[calibration])
        self.scale, self.intercept = float(mapper.coef_[0]), float(mapper.intercept_)
        self.model = self.estimator()
        mask = np.ones(len(y), dtype=bool)
        self.model.fit(x, relevance(mask), group=dates.groupby(dates, sort=True).size().to_numpy(), sample_weight=sample_weight)
        self.calibration_end = str(label_end[calibration].max().date())
        return self

    def predict(self, x):
        return self.model.predict(x) * self.scale + self.intercept


def model_for(family, params, seed):
    if family == 'ranker':
        return RankReturnModel(params, seed)
    if family == 'ridge':
        return make_pipeline(StandardScaler(), Ridge(**params))
    if family == 'lightgbm':
        return LGBMRegressor(**params, learning_rate=.03, reg_lambda=10, colsample_bytree=.8,
                             random_state=seed, n_jobs=2, verbosity=-1, deterministic=True, force_col_wise=True)
    return CatBoostRegressor(**params, learning_rate=.03, loss_function='RMSE', random_seed=seed,
                             thread_count=2, verbose=False, allow_writing_files=False)


def fit_predict(panel, start, end, family, params, seed=42, separate=False):
    train = purged_train(panel, start)
    test = panel.loc[panel.date.between(pd.Timestamp(start), pd.Timestamp(end))].copy()
    if test.empty:
        raise ValueError(f'No prediction dates: {start}')
    # Date-balanced weights: a day with more stocks is not a more independent sample.
    outputs = []
    for group in ([False, True] if separate else [None]):
        tr = train if group is None else train.loc[train.is_etf.eq(float(group))]
        te = test if group is None else test.loc[test.is_etf.eq(float(group))]
        if te.empty:
            continue
        if len(tr) < 100:
            raise ValueError(f'Insufficient training rows for group={group}')
        model = model_for(family, params, seed)
        weights = 1. / tr.groupby('date').date.transform('size').to_numpy()
        weights *= len(weights) / weights.sum()
        kwargs = {'ridge__sample_weight': weights} if family == 'ridge' else {'sample_weight': weights}
        if family == 'ranker':
            kwargs.update(dates=tr.date.to_numpy(), label_end=tr.label_end.to_numpy())
        model.fit(tr[FEATURES].to_numpy(), tr.target.to_numpy(), **kwargs)
        part = te.copy()
        part['prediction'] = model.predict(te[FEATURES].to_numpy())
        outputs.append(part)
    result = pd.concat(outputs).sort_values(['date', 'ticker'])
    result['split_start'] = start
    return result


def prediction_metrics(rows):
    labeled = rows.dropna(subset=['target', 'prediction'])
    daily = []
    spreads = []
    for _, group in labeled.groupby('date'):
        if len(group) < 3 or group.target.nunique() < 2:
            continue
        if group.prediction.nunique() < 2:
            # A model that cannot distinguish securities gets zero rank skill, not a skipped hard date.
            daily.append(0.)
            spreads.append(0.)
            continue
        daily.append(float(spearmanr(group.prediction, group.target).statistic))
        ranked = group.sort_values('prediction')
        k = max(1, len(group) // 3)
        spreads.append(float(ranked.tail(k).target.mean() - ranked.head(k).target.mean()))
    return dict(rows=len(rows), labeled_rows=len(labeled), ranked_dates=len(daily),
                rank_ic=float(np.mean(daily)) if daily else None,
                top_minus_bottom=float(np.mean(spreads)) if spreads else None,
                mae=float(np.mean(np.abs(labeled.target - labeled.prediction))) if len(labeled) else None)


def allocation(scores, covariance, cap=.35, risk=5.):
    n = len(scores)
    if n < 2:
        raise ValueError('At least two assets required')
    cap = max(cap, 1. / n)  # Feasible for small user subsets; disclosed in contract.
    cov = np.nan_to_num(covariance, nan=0.) + np.eye(n) * 1e-6
    result = minimize(lambda w: .5 * risk * (w @ cov @ w) - scores @ w,
                      np.full(n, 1. / n), jac=lambda w: risk * cov @ w - scores,
                      bounds=[(0., cap)] * n, constraints=[{'type': 'eq', 'fun': lambda w: w.sum() - 1.,
                      'jac': lambda w: np.ones(n)}], method='SLSQP', options={'maxiter': 300, 'ftol': 1e-10})
    if not result.success:
        raise ValueError(f'Allocation solver failed: {result.message}')
    return result.x


def portfolio_screen(rows, frames, calendar, horizon=20, cost_multiplier=1.):
    """Lot-aware DEVELOPMENT screen. Settlement/market-impact model is not certified.

    At each pre-fixed signal date candidates are selected using features only.
    Missing future valuation fails the block; never silently select only future survivors.
    """
    names = ['model', 'equal', 'momentum', 'historical', 'buy_hold']
    holdings = {name: {} for name in names}
    cash = {name: 100_000_000. for name in names}
    totals = {name: 0. for name in names}
    paths, periods, failures = [], [], []
    last_exit = None
    costs = dict(buy=.002 * cost_multiplier, sell=.003 * cost_multiplier)  # Screening assumptions, NOT certified tariff.
    for date, group in rows.groupby('date'):
        pos = calendar.get_indexer([date])[0]
        if pos % horizon or pos + horizon + 1 >= len(calendar):
            continue
        entry, exit_date = calendar[pos + 1], calendar[pos + horizon + 1]
        if last_exit is not None and entry < last_exit:
            continue
        tickers = group.ticker.tolist()  # No target/label-availability selection.
        if len(tickers) < 3:
            failures.append(dict(date=str(date.date()), reason='Fewer than 3 feature-ready securities'))
            continue
        all_needed = sorted(set(tickers) | {t for state in holdings.values() for t in state})
        sessions = calendar[pos + 1:pos + horizon + 2]
        valuation = pd.DataFrame({t: frames[t].Open.reindex(sessions) for t in all_needed})
        traded = pd.DataFrame({t: frames[t].Volume.reindex(sessions) > 0 for t in all_needed})
        if valuation.isna().any().any() or (valuation <= 0).any().any() or not traded.all().all():
            failures.append(dict(date=str(date.date()), reason='Missing/nontraded valuation; whole block excluded and gate blocked'))
            continue
        # Covariance only uses prices observed by signal date; no backwards filling.
        past = pd.DataFrame({t: frames[t].Close.reindex(calendar[:pos + 1]) for t in tickers}).pct_change(fill_method=None).tail(252).dropna()
        if len(past) < 60:
            failures.append(dict(date=str(date.date()), reason='Insufficient common covariance history'))
            continue
        covariance = past.cov().to_numpy() * horizon
        historic = past.mean().to_numpy() * horizon
        score = group.set_index('ticker').loc[tickers, 'prediction'].to_numpy()
        momentum = group.set_index('ticker').loc[tickers, 'relative60'].to_numpy() / 3.
        weights = dict(model=allocation(score, covariance), equal=np.full(len(tickers), 1 / len(tickers)),
                       momentum=allocation(momentum, covariance), historical=allocation(historic, covariance))
        before = {}
        for strategy in names:
            old = holdings[strategy]
            nav = cash[strategy] + sum(q * valuation.loc[entry, t] for t, q in old.items())
            before[strategy] = nav
            if strategy == 'buy_hold' and old:
                continue
            w = weights.get(strategy, weights['equal'])
            # Reserve 1% cash for transaction charges; lot=100. Explicit screening policy.
            desired = {t: int(np.floor(nav * .99 * w[i] / valuation.loc[entry, t] / 100)) * 100 for i, t in enumerate(tickers)}
            for ticker in sorted(set(old) | set(desired)):
                sell = max(old.get(ticker, 0) - desired.get(ticker, 0), 0)
                gross = sell * valuation.loc[entry, ticker]
                cash[strategy] += gross * (1 - costs['sell'])
                totals[strategy] += gross * costs['sell']
                old[ticker] = old.get(ticker, 0) - sell
            for ticker in tickers:
                want = max(desired[ticker] - old.get(ticker, 0), 0)
                unit = valuation.loc[entry, ticker] * (1 + costs['buy'])
                buy = min(want, max(0, int(np.floor(cash[strategy] / unit / 100)) * 100))
                cash[strategy] -= buy * unit
                totals[strategy] += buy * valuation.loc[entry, ticker] * costs['buy']
                old[ticker] = old.get(ticker, 0) + buy
            holdings[strategy] = {t: q for t, q in old.items() if q}
        for session in sessions:
            point = {'date': str(session.date())}
            for strategy in names:
                point[strategy] = float(cash[strategy] + sum(q * valuation.loc[session, t] for t, q in holdings[strategy].items()))
            paths.append(point)
        periods.append(dict(date=str(date.date()), entry=str(entry.date()), exit=str(exit_date.date()),
                            **{s: paths[-1][s] / before[s] - 1 for s in names}))
        last_exit = exit_date
    metrics = {}
    if paths:
        curve = pd.DataFrame(paths).drop_duplicates('date', keep='last').set_index('date')
        for name in names:
            daily = curve[name].pct_change().dropna()
            metrics[name] = dict(return_after_screen_costs=float(curve[name].iloc[-1] / 100_000_000 - 1),
                max_drawdown_on_observed_daily_opens=float((curve[name] / curve[name].cummax() - 1).min()),
                fees=float(totals[name]), observations=len(daily))
    return dict(metrics=metrics, periods=periods, curve=paths, missing_blocks=failures,
                limitations=['DEVELOPMENT ONLY', 'Prices/corporate actions not independently verified',
                'Assumed buy cost 0.2%, sell cost 0.3%; stress test required',
                'Settlement and market-impact restrictions not certified; not a production trading simulator',
                'No forced terminal liquidation; buy-and-hold initialized at first eligible block'])


def block_interval(values, seed=42, iterations=1000, block=3):
    values = np.asarray(values, dtype=float)
    if len(values) < 10:
        return None
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(iterations):
        ix = np.concatenate([(rng.integers(len(values)) + np.arange(block)) % len(values)
                             for _ in range(int(np.ceil(len(values) / block)))])[:len(values)]
        draws.append(float(values[ix].mean()))
    return [float(x) for x in np.quantile(draws, [.025, .975])]


def run(snapshot, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    frames, manifest = load_snapshot(snapshot)
    protocol = dict(schema_version=1, mode='DEVELOPMENT_ONLY', created_at=datetime.now(timezone.utc).isoformat(),
        snapshot=str(snapshot), snapshot_sha256=digest(Path(snapshot) / 'manifest.json'), horizon=20,
        features=FEATURES, candidates=CANDIDATES, validation=VALIDATION, development=DEVELOPMENT,
        seed=42, additional_seeds=[7, 99], feature_time='close(t)', entry='open(t+1)', exit='open(t+21)',
        label='security_open_return_minus_index_open_return',
        selection_metric='mean daily rank IC on validation dates, pooled; shared versus separate group training',
        allocation=dict(risk=5., cap=.35, small_subset_cap='max(0.35,1/n)', lot=100, initial_budget=100000000),
        no_final_holdout_claim=True, production_gate_requires=['verified_data', 'unseen_holdout', 'certified_execution', 'statistical_advantage'],
        versions={p: importlib.metadata.version(p) for p in ['numpy', 'pandas', 'scikit-learn', 'lightgbm', 'catboost', 'onnx', 'onnxruntime']})
    protocol['script_sha256'] = digest(__file__)
    protocol['source_sha256'] = {name: digest(ROOT / name) for name in ['equity_data.py', 'equity_snapshot.py']}
    (output / 'training_source.py').write_bytes(Path(__file__).read_bytes())
    protocol['revision_reason'] = 'Development iteration: add ranking objective after weak regression validation; 252-period historical screen'
    protocol['rank_calibration'] = 'Last 126 training dates; inner labels purged before calibration start; positive linear mapping'
    save_json(output / 'protocol.json', protocol)  # Must exist before constructing labels/fitting.
    panel, calendar, audits = make_panel(frames)
    save_json(output / 'data_audit.json', dict(snapshot_audit=manifest['audits'], feature_audit=audits,
             rows=len(panel), earliest=str(panel.date.min().date()), latest=str(panel.date.max().date())))
    panel.to_parquet(output / 'panel.parquet', index=False) if importlib.util.find_spec('pyarrow') else panel.to_csv(output / 'panel.csv', index=False)
    trials = []
    for index, (family, params) in enumerate(CANDIDATES):
        for separate in ([False, True] if family != 'ridge' else [False]):
            per_fold = []
            for start, end in VALIDATION:
                rows = fit_predict(panel, start, end, family, params, separate=separate)
                per_fold.append(prediction_metrics(rows))
            score = float(np.mean([m['rank_ic'] if m['rank_ic'] is not None else 0. for m in per_fold]))
            trial = dict(id=index, family=family, params=params, separate=separate, rank_ic=score, validation=per_fold)
            trials.append(trial)
            save_json(output / 'trials.json', trials)
            print('validation', family, params, 'separate=', separate, 'IC=', round(score, 4), flush=True)
    chosen = max(trials, key=lambda x: x['rank_ic'])
    save_json(output / 'locked_candidate.json', chosen)
    predictions, folds = [], []
    for start, end in DEVELOPMENT:
        rows = fit_predict(panel, start, end, chosen['family'], chosen['params'], separate=chosen['separate'])
        predictions.append(rows)
        fold = dict(start=start, end=end, all=prediction_metrics(rows),
                    stocks=prediction_metrics(rows.loc[rows.is_etf.eq(0)]), etfs=prediction_metrics(rows.loc[rows.is_etf.eq(1)]))
        folds.append(fold)
        print('development', start, fold['all'], flush=True)
    predictions = pd.concat(predictions)
    predictions.to_csv(output / 'development_predictions.csv', index=False)
    screen = portfolio_screen(predictions, frames, calendar)
    if screen['curve']:
        pd.DataFrame(screen.pop('curve')).to_csv(output / 'screen_daily_nav.csv', index=False)
    periods = screen['periods']
    advantages = {base: block_interval([p['model'] - p[base] for p in periods]) for base in ['equal', 'historical']}
    seeds = []
    for seed in [7, 99]:
        checks = [prediction_metrics(fit_predict(panel, start, end, chosen['family'], chosen['params'], seed,
                      chosen['separate'])) for start, end in DEVELOPMENT]
        seeds.append(dict(seed=seed, folds=checks))
    report = dict(status='RESEARCH_CANDIDATE_NOT_APPROVED', production_eligible=False,
        selected=chosen, development_folds=folds, seed_sensitivity=seeds, portfolio_screen=screen,
        paired_period_advantage_95pct=advantages,
        failed_gates=['Single broker source; adjustment methodology unverified',
            'No fresh independent holdout: historical periods already researched',
            'Execution/settlement/slippage model not certified; results are a screening proxy'],
        quality_signal=dict(positive_ic_folds=sum(f['all']['rank_ic'] is not None and f['all']['rank_ic'] > 0 for f in folds),
             total_folds=len(folds), proxy_interval_positive_vs_both=all(v is not None and v[0] > 0 for v in advantages.values())))
    if screen['missing_blocks']:
        report['failed_gates'].append('Missing tradeable future valuation blocks in portfolio screen')
    save_json(output / 'report.json', report)
    export_candidate(panel, chosen, output)
    print('Report:', output / 'report.json', flush=True)


def export_candidate(panel, chosen, output):
    """Export numerical regression candidates, validate ONNX Runtime parity offline."""
    import onnxruntime as ort
    import onnxmltools
    from onnxmltools.convert.common.data_types import FloatTensorType as TreeFloat
    from skl2onnx import to_onnx
    latest = panel.date.max()
    train = purged_train(panel, latest + pd.Timedelta(days=1))
    artifact = output / 'candidate'
    artifact.mkdir()
    evidence = []
    for group in ([False, True] if chosen['separate'] else [None]):
        subset = train if group is None else train.loc[train.is_etf.eq(float(group))]
        model = model_for(chosen['family'], chosen['params'], 42)
        w = 1 / subset.groupby('date').date.transform('size').to_numpy()
        w *= len(w) / w.sum()
        kwargs = {'ridge__sample_weight': w} if chosen['family'] == 'ridge' else {'sample_weight': w}
        x = subset[FEATURES].to_numpy()
        if chosen['family'] == 'ranker':
            kwargs.update(dates=subset.date.to_numpy(), label_end=subset.label_end.to_numpy())
        model.fit(x, subset.target.to_numpy(), **kwargs)
        name = 'pooled' if group is None else ('etf' if group else 'stocks')
        path = artifact / f'{name}.onnx'
        if chosen['family'] == 'catboost':
            model.save_model(str(path), format='onnx')
        elif chosen['family'] in ['lightgbm', 'ranker']:
            exported = onnxmltools.convert_lightgbm(model.model if chosen['family'] == 'ranker' else model, initial_types=[('features', TreeFloat([None, len(FEATURES)]))], target_opset=15)
            if chosen['family'] == 'ranker':
                import onnx
                previous = exported.graph.output[0].name
                exported.graph.initializer.extend([
                    onnx.numpy_helper.from_array(np.array([model.scale], dtype=np.float32), 'cal_scale'),
                    onnx.numpy_helper.from_array(np.array([model.intercept], dtype=np.float32), 'cal_intercept')])
                exported.graph.node.extend([
                    onnx.helper.make_node('Mul', [previous, 'cal_scale'], ['scaled_rank']),
                    onnx.helper.make_node('Add', ['scaled_rank', 'cal_intercept'], ['calibrated_return'])])
                exported.graph.output[0].name = 'calibrated_return'
                onnx.checker.check_model(exported)
            path.write_bytes(exported.SerializeToString())
        else:
            path.write_bytes(to_onnx(model, x[:1].astype(np.float32), target_opset=15).SerializeToString())
        session = ort.InferenceSession(str(path), providers=['CPUExecutionProvider'])
        sample = subset[FEATURES].tail(300).to_numpy(dtype=np.float32)
        actual = np.asarray(session.run(None, {session.get_inputs()[0].name: sample})[0]).reshape(-1)
        expected = np.asarray(model.predict(sample)).reshape(-1)
        np.testing.assert_allclose(actual, expected, atol=1e-5, rtol=1e-4)
        fixture = subset[['date', 'ticker'] + FEATURES].tail(300).copy()
        fixture['expected_python'] = expected
        fixture['actual_onnx'] = actual
        fixture.to_csv(artifact / f'{name}_parity.csv', index=False)
        evidence.append(dict(group=name, sha256=digest(path), max_absolute_error=float(np.max(np.abs(actual - expected))),
                             input_name=session.get_inputs()[0].name, output_name=session.get_outputs()[0].name))
    save_json(artifact / 'contract.json', dict(status='RESEARCH_ONLY', production_eligible=False, features=FEATURES,
         horizon=20, target='excess_open_return', known_at='close(t)', models=evidence,
         train_label_end_max=str(train.label_end.max().date()), feature_cutoff=str(latest.date()),
         universe=sorted(train.ticker.unique()), java_parity='NOT_YET_VALIDATED', probability_output=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--snapshot', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.snapshot, args.output)

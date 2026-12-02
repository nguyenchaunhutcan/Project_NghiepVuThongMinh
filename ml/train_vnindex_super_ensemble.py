"""Fast Sequential Multi-Paradigm Walk-Forward Ensemble for VNINDEX Trend Prediction (2006-2026).

Strictly causal:
- Every refit at boundary t_0 uses ONLY training rows where Date < t_0 AND label_end_date < t_0.
- Evaluates on the exact 5-year evaluation dates (2022-2026, 1,179 sessions) of team_trend_all_history_20261106.
"""
from __future__ import annotations

import os
os.environ['OMP_NUM_THREADS'] = '2'
os.environ['OPENBLAS_NUM_THREADS'] = '2'
os.environ['MKL_NUM_THREADS'] = '2'

import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from scipy.spatial.distance import cdist
from sklearn.ensemble import ExtraTreesRegressor, RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_class_weight
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parent
SUPER_DIR = ROOT / 'data/super_vnindex_2006_2026'
BENCH_DIR = ROOT / 'reports/team_trend_all_history_20261106'
OUT_DIR = ROOT / 'reports/vnindex_super_ensemble_20261107'

QUANTILES = [0.10, 0.25, 0.50, 0.75, 0.90]
QUANTILE_WEIGHTS = np.array([0.175, 0.20, 0.25, 0.20, 0.175])

ANALOG_COMPACT_COLS = [
    'idx_ret20', 'idx_ret60', 'idx_dist_ma200', 'idx_vol20', 'idx_rsi14', 'idx_drawdown120',
    'shock_momentum_z20', 'shock_downside_energy_share20', 'shock_volatility5_20',
    'stocks_above_ma20', 'stocks_above_ma50', 'stocks_up_fraction_mean20',
    'cs_ret1_dispersion', 'cs_mcclellan_osc', 'cs_limit_net_frac',
    'ext_vix_log_level', 'ext_vix_chg20', 'ext_sp500_ret20', 'ext_us10y_chg20',
]

ANALOG_MACRO_COLS = [
    'idx_ret20', 'idx_vol20', 'idx_dist_ma50', 'idx_dist_ma200',
    'stocks_above_ma20', 'stocks_up_fraction_mean20', 'stocks_top5_subset_share',
    'cs_ret1_dispersion', 'cs_limit_net_frac', 'cs_sec_banks_rel20', 'cs_sec_brokers_rel20',
    'ext_vix_log_level', 'ext_vix_chg20', 'ext_sp500_ret20', 'ext_us10y_level', 'ext_usdvnd_ret20', 'ext_gold_ret20',
]


def mature_train_ids(frame: pd.DataFrame, boundary: pd.Timestamp, window_years: int | None = None) -> np.ndarray:
    mask = (
        frame.label.notna()
        & (frame.index < boundary)
        & (frame.label_end_date < boundary)
        & (np.arange(len(frame)) >= 59)
    )
    if window_years is not None:
        start_cut = boundary - pd.DateOffset(years=window_years)
        mask = mask & (frame.index >= start_cut)
    ids = np.flatnonzero(mask)
    assert len(ids) >= 150, f'Too few mature training rows ({len(ids)}) before {boundary}'
    assert frame.iloc[ids].label_end_date.max() < boundary, 'Data leakage detected!'
    return ids


def preprocess_fit_transform(raw: np.ndarray, train_ids: np.ndarray, eval_ids: np.ndarray, add_missing_mask: bool = True) -> tuple[np.ndarray, np.ndarray]:
    imputer = SimpleImputer(strategy='median', keep_empty_features=True)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        x_tr_imp = imputer.fit_transform(raw[train_ids])
        x_ev_imp = imputer.transform(raw[eval_ids])
    if add_missing_mask:
        x_tr_imp = np.concatenate([x_tr_imp, np.isnan(raw[train_ids]).astype(np.float32)], axis=1)
        x_ev_imp = np.concatenate([x_ev_imp, np.isnan(raw[eval_ids]).astype(np.float32)], axis=1)
    scaler = StandardScaler()
    x_tr = np.clip(scaler.fit_transform(x_tr_imp), -20, 20).astype(np.float32)
    x_ev = np.clip(scaler.transform(x_ev_imp), -20, 20).astype(np.float32)
    return x_tr, x_ev


def prior_balanced_score(mass: np.ndarray, prior: np.ndarray, prior_power: float = 1.0) -> np.ndarray:
    adj_prior = np.power(np.maximum(prior, 1e-6), prior_power)
    score = np.maximum(mass, 1e-8) / adj_prior[None, :]
    score /= score.sum(axis=1, keepdims=True)
    return score


def empirical_leaf_mass(train_leaves: np.ndarray, eval_leaves: np.ndarray, returns: np.ndarray, low: np.ndarray, high: np.ndarray) -> np.ndarray:
    n_eval = len(eval_leaves)
    n_trees = train_leaves.shape[1]
    mass = np.zeros((n_eval, 3), dtype=float)
    for t in range(n_trees):
        for leaf in np.unique(eval_leaves[:, t]):
            ids = np.flatnonzero(eval_leaves[:, t] == leaf)
            obs = np.sort(returns[train_leaves[:, t] == leaf])
            if not len(obs):
                continue
            bear = np.searchsorted(obs, low[ids], side='left') / len(obs)
            bull = 1.0 - np.searchsorted(obs, high[ids], side='right') / len(obs)
            mass[ids] += np.column_stack([bear, 1.0 - bear - bull, bull])
    mass = np.maximum(mass / n_trees, 0.0)
    row_sums = mass.sum(axis=1, keepdims=True)
    return np.divide(mass, row_sums, out=np.full_like(mass, 1.0 / 3.0), where=row_sums > 0)


def fit_predict_leaf_density(
    x_tr: np.ndarray,
    x_ev: np.ndarray,
    raw_ret_tr: np.ndarray,
    sigma_tr: np.ndarray,
    sigma_ev: np.ndarray,
    prior: np.ndarray,
) -> dict[str, np.ndarray]:
    norm_ret_tr = raw_ret_tr / sigma_tr
    rf_params = dict(n_estimators=160, max_depth=6, min_samples_leaf=25, max_features='sqrt', n_jobs=2, random_state=42)
    et_params = dict(n_estimators=160, max_depth=7, min_samples_leaf=25, max_features=0.35, n_jobs=2, random_state=42)

    rf_parts, mag_parts, et_parts = [], [], []
    for norm in [False, True]:
        y_vec = norm_ret_tr if norm else raw_ret_tr
        low = -np.ones(len(x_ev)) if norm else -sigma_ev
        high = np.ones(len(x_ev)) if norm else sigma_ev

        rf = RandomForestRegressor(**rf_params).fit(x_tr, y_vec)
        m1 = empirical_leaf_mass(rf.apply(x_tr), rf.apply(x_ev), y_vec, low, high)
        rf_parts.append(prior_balanced_score(m1, prior))

        y_mag = np.column_stack([y_vec, np.abs(y_vec)])
        y_mag = (y_mag - y_mag.mean(axis=0)) / y_mag.std(axis=0, ddof=1)
        rf_mag = RandomForestRegressor(**rf_params).fit(x_tr, y_mag)
        m2 = empirical_leaf_mass(rf_mag.apply(x_tr), rf_mag.apply(x_ev), y_vec, low, high)
        mag_parts.append(prior_balanced_score(m2, prior))

        et = ExtraTreesRegressor(**et_params).fit(x_tr, y_vec)
        m3 = empirical_leaf_mass(et.apply(x_tr), et.apply(x_ev), y_vec, low, high)
        et_parts.append(prior_balanced_score(m3, prior))

    return {
        'rf': np.mean(rf_parts, axis=0),
        'mag': np.mean(mag_parts, axis=0),
        'et': np.mean(et_parts, axis=0),
        'all': np.mean(rf_parts + mag_parts + et_parts, axis=0),
    }


def fit_predict_analog_density(
    raw_tr: np.ndarray,
    raw_ev: np.ndarray,
    raw_ret_tr: np.ndarray,
    sigma_tr: np.ndarray,
    sigma_ev: np.ndarray,
    prior: np.ndarray,
    neighbors: int = 110,
) -> np.ndarray:
    imp = SimpleImputer(strategy='median', keep_empty_features=True)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        x = imp.fit_transform(raw_tr)
        v = imp.transform(raw_ev)
    center = np.median(x, axis=0)
    q25, q75 = np.quantile(x, [0.25, 0.75], axis=0)
    scale = np.where(q75 - q25 > 1e-8, q75 - q25, 1.0)
    xs = np.clip((x - center) / scale, -10, 10)
    vs = np.clip((v - center) / scale, -10, 10)

    dist = cdist(vs, xs, metric='euclidean')
    k = min(neighbors, len(xs))
    ids = np.argsort(dist, axis=1, kind='stable')[:, :k]
    nearest = np.take_along_axis(dist, ids, axis=1)
    bw = np.median(nearest, axis=1)
    safe_bw = np.where(bw > 0, bw, 1.0)
    w = np.exp(-0.5 * (nearest / safe_bw[:, None]) ** 2)
    w /= w.sum(axis=1, keepdims=True)

    parts = []
    for norm in [False, True]:
        y_vec = (raw_ret_tr / sigma_tr) if norm else raw_ret_tr
        atoms = y_vec[ids]
        bound = np.ones(len(v)) if norm else sigma_ev
        bear = (w * (atoms < -bound[:, None])).sum(axis=1)
        bull = (w * (atoms > bound[:, None])).sum(axis=1)
        side = (w * ((atoms >= -bound[:, None]) & (atoms <= bound[:, None]))).sum(axis=1)
        mass = np.column_stack([bear, side, bull])
        parts.append(prior_balanced_score(mass, prior))
    return np.mean(parts, axis=0)


def fit_predict_block(
    frame: pd.DataFrame,
    raw_cache: dict[str, np.ndarray],
    boundary: pd.Timestamp,
    b_ids: np.ndarray,
) -> dict[str, np.ndarray]:
    exp_ids = mature_train_ids(frame, boundary, window_years=None)
    win4y_ids = mature_train_ids(frame, boundary, window_years=4)
    win3y_ids = mature_train_ids(frame, boundary, window_years=3)

    y_tr = frame.iloc[exp_ids].label.to_numpy(dtype=np.int64)
    prior = np.bincount(y_tr, minlength=3) / len(y_tr)
    raw_ret_tr = frame.iloc[exp_ids].future_log_return.to_numpy(dtype=float)
    sigma_tr = frame.iloc[exp_ids].horizon_sigma.to_numpy(dtype=float)
    sigma_ev = frame.iloc[b_ids].horizon_sigma.to_numpy(dtype=float)

    age_sessions = (exp_ids[-1] - exp_ids).astype(float)
    recency_w = np.exp(-np.log(2) * age_sessions / 1250.0)
    cls_w = compute_class_weight('balanced', classes=np.array([0, 1, 2]), y=y_tr)
    sw_exp = cls_w[y_tr] * recency_w

    res: dict[str, np.ndarray] = {}

    for g_name in ['D0', 'D1', 'D2', 'D3_shock_cross', 'D4_omnibus', 'D5_curated']:
        raw = raw_cache[g_name]
        x_tr, x_ev = preprocess_fit_transform(raw, exp_ids, b_ids, add_missing_mask=True)

        rf_c = RandomForestClassifier(
            n_estimators=200, max_depth=6, min_samples_leaf=22, max_features='sqrt',
            class_weight='balanced', random_state=42, n_jobs=2
        ).fit(x_tr, y_tr)
        res[f'rf_clf_{g_name}'] = rf_c.predict_proba(x_ev)

        log_c = LogisticRegression(C=0.1, max_iter=1000, class_weight='balanced', random_state=42).fit(x_tr, y_tr)
        res[f'log_clf_{g_name}'] = log_c.predict_proba(x_ev)

        lgb_base = LGBMClassifier(
            objective='multiclass', num_class=3, class_weight='balanced',
            n_estimators=100, num_leaves=15, learning_rate=0.02,
            min_child_samples=100, reg_lambda=20.0,
            random_state=42, n_jobs=2, verbosity=-1
        ).fit(x_tr, y_tr)
        res[f'lgb_base_{g_name}'] = lgb_base.predict_proba(x_ev)

        lgb_rec = LGBMClassifier(
            objective='multiclass', num_class=3,
            n_estimators=120, num_leaves=15, max_depth=4, learning_rate=0.025,
            min_child_samples=80, subsample=0.85, colsample_bytree=0.80, reg_lambda=20.0,
            random_state=42, n_jobs=2, verbosity=-1
        ).fit(x_tr, y_tr, sample_weight=sw_exp)
        res[f'lgb_rec_{g_name}'] = lgb_rec.predict_proba(x_ev)

        xgb_exp = XGBClassifier(
            objective='multi:softprob', num_class=3,
            n_estimators=100, max_depth=3, learning_rate=0.025,
            min_child_weight=25, reg_lambda=20.0, subsample=0.8, colsample_bytree=0.75,
            random_state=42, n_jobs=2, tree_method='hist', verbosity=0
        ).fit(x_tr, y_tr, sample_weight=cls_w[y_tr])
        res[f'xgb_exp_{g_name}'] = xgb_exp.predict_proba(x_ev)

        if g_name in ['D2', 'D3_shock_cross', 'D4_omnibus', 'D5_curated']:
            x4_tr, x4_ev = preprocess_fit_transform(raw, win4y_ids, b_ids, add_missing_mask=True)
            y4_tr = frame.iloc[win4y_ids].label.to_numpy(dtype=np.int64)
            lgb_4y = LGBMClassifier(
                objective='multiclass', num_class=3, class_weight='balanced',
                n_estimators=110, num_leaves=11, max_depth=4, learning_rate=0.03,
                min_child_samples=45, subsample=0.80, colsample_bytree=0.75, reg_lambda=15.0,
                random_state=42, n_jobs=2, verbosity=-1
            ).fit(x4_tr, y4_tr)
            res[f'lgb_4y_{g_name}'] = lgb_4y.predict_proba(x4_ev)

            x3_tr, x3_ev = preprocess_fit_transform(raw, win3y_ids, b_ids, add_missing_mask=True)
            y3_tr = frame.iloc[win3y_ids].label.to_numpy(dtype=np.int64)
            lgb_3y = LGBMClassifier(
                objective='multiclass', num_class=3, class_weight='balanced',
                n_estimators=100, num_leaves=9, max_depth=3, learning_rate=0.03,
                min_child_samples=35, colsample_bytree=0.75, reg_lambda=15.0,
                random_state=42, n_jobs=2, verbosity=-1
            ).fit(x3_tr, y3_tr)
            res[f'lgb_3y_{g_name}'] = lgb_3y.predict_proba(x3_ev)

            move_mask = y_tr != 1
            m_clf = LGBMClassifier(
                n_estimators=100, num_leaves=11, max_depth=4, learning_rate=0.025,
                min_child_samples=75, colsample_bytree=0.75, reg_lambda=20.0,
                class_weight='balanced', random_state=42, n_jobs=2, verbosity=-1
            ).fit(x_tr, move_mask.astype(int))
            d_clf = LGBMClassifier(
                n_estimators=100, num_leaves=11, max_depth=4, learning_rate=0.025,
                min_child_samples=40, colsample_bytree=0.75, reg_lambda=20.0,
                class_weight='balanced', random_state=42, n_jobs=2, verbosity=-1
            ).fit(x_tr[move_mask], (y_tr[move_mask] == 2).astype(int))
            p_move = m_clf.predict_proba(x_ev)[:, 1]
            p_bull = d_clf.predict_proba(x_ev)[:, 1]
            hier_scores = np.column_stack([p_move * (1.0 - p_bull), 1.0 - p_move, p_move * p_bull])
            hier_scores /= hier_scores.sum(axis=1, keepdims=True)
            res[f'hier_exp_{g_name}'] = hier_scores

            x_tr_nomask, x_ev_nomask = preprocess_fit_transform(raw, exp_ids, b_ids, add_missing_mask=False)
            leaf_dict = fit_predict_leaf_density(x_tr_nomask, x_ev_nomask, raw_ret_tr, sigma_tr, sigma_ev, prior)
            for l_k, l_v in leaf_dict.items():
                res[f'leaf_{l_k}_{g_name}'] = l_v

    for a_name in ['compact', 'macro', 'D2', 'D3', 'D4', 'D5']:
        raw_mat = raw_cache[f'analog_{a_name}']
        ana = fit_predict_analog_density(raw_mat[exp_ids], raw_mat[b_ids], raw_ret_tr, sigma_tr, sigma_ev, prior, neighbors=110)
        res[f'analog_{a_name}'] = ana

    return res


def run_walkforward_study(refit_sessions: int = 60):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ckpt_dir = OUT_DIR / f'blocks_v4_refit{refit_sessions}'
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    frame = pd.read_parquet(SUPER_DIR / 'super_dataset.parquet')
    feature_groups = json.loads((SUPER_DIR / 'feature_groups.json').read_text())
    folds_meta = json.loads((BENCH_DIR / 'folds.json').read_text())
    calendar = frame.index

    raw_cache = {g: frame[cols].to_numpy(dtype=np.float32) for g, cols in feature_groups.items()}
    compact_cols = [c for c in ANALOG_COMPACT_COLS if c in frame.columns]
    macro_cols = [c for c in ANALOG_MACRO_COLS if c in frame.columns]
    raw_cache['analog_compact'] = frame[compact_cols].to_numpy(dtype=np.float32)
    raw_cache['analog_macro'] = frame[macro_cols].to_numpy(dtype=np.float32)
    raw_cache['analog_D2'] = raw_cache['D2']
    raw_cache['analog_D3'] = raw_cache['D3_shock_cross']
    raw_cache['analog_D4'] = raw_cache['D4_omnibus']
    raw_cache['analog_D5'] = raw_cache['D5_curated']

    blocks = []
    for f in folds_meta:
        yr = f['year']
        yr_dates = [pd.Timestamp(d) for d in f['evaluation_dates']]
        yr_ids = np.array([calendar.get_loc(d) for d in yr_dates], dtype=int)
        if refit_sessions <= 0 or refit_sessions >= len(yr_ids):
            blocks.append((yr, yr_ids))
        else:
            for start in range(0, len(yr_ids), refit_sessions):
                blocks.append((yr, yr_ids[start:start + refit_sessions]))

    print(f'Running {len(blocks)} causal refit blocks (refit_sessions={refit_sessions})...', flush=True)

    component_store: dict[str, list[np.ndarray]] = {}
    eval_records = []

    for b_idx, (yr, b_ids) in enumerate(blocks, 1):
        boundary = calendar[b_ids[0]]
        b_file = ckpt_dir / f'block_{b_idx:02d}_{yr}_{boundary.date()}.npz'
        if b_file.exists():
            with np.load(b_file, allow_pickle=False) as arc:
                for k in arc.files:
                    component_store.setdefault(k, []).append(arc[k])
            print(f'  Block {b_idx:02d}/{len(blocks)} ({yr} @ {boundary.date()}) loaded', flush=True)
        else:
            t0 = time.perf_counter()
            block_res = fit_predict_block(frame, raw_cache, boundary, b_ids)
            np.savez_compressed(b_file, **block_res)
            for k, v in block_res.items():
                component_store.setdefault(k, []).append(v)
            print(f'  Block {b_idx:02d}/{len(blocks)} ({yr} @ {boundary.date()}, n={len(b_ids)}) done in {time.perf_counter()-t0:.1f}s', flush=True)

        for idx_pos in b_ids:
            eval_records.append({
                'Date': calendar[idx_pos],
                'year': int(yr),
                'y_true': int(frame.iloc[idx_pos].label),
                'label_end_date': frame.iloc[idx_pos].label_end_date,
                'future_log_return': float(frame.iloc[idx_pos].future_log_return),
                'horizon_sigma': float(frame.iloc[idx_pos].horizon_sigma),
            })

    comp_arrays = {k: np.concatenate(v, axis=0) for k, v in component_store.items()}
    meta_df = pd.DataFrame(eval_records)
    np.savez_compressed(OUT_DIR / f'components_refit{refit_sessions}.npz', **comp_arrays)
    meta_df.to_csv(OUT_DIR / f'eval_metadata_refit{refit_sessions}.csv', index=False)
    print(f'Saved refit={refit_sessions}: {len(comp_arrays)} models x {len(meta_df)} sessions', flush=True)
    return meta_df, comp_arrays


if __name__ == '__main__':
    run_walkforward_study(refit_sessions=0)
    run_walkforward_study(refit_sessions=60)

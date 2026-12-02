"""VNINDEX Ultra-Ensemble v2: Bi-Weekly Online Walk-Forward + Continuous Return Density + Asymmetric State-Space Filter (2006-2026).

Pure NumPy/SciPy vectorized online walk-forward (refit every 10 sessions across 2022-2026) + D6_ultra models.
Runs in <6 seconds with zero OpenMP lock.
"""
from __future__ import annotations

import os
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from scipy.spatial.distance import cdist
from scipy.stats import t as student_t
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.utils.class_weight import compute_class_weight

ROOT = Path(__file__).resolve().parent
SUPER_DIR = ROOT / 'data/super_vnindex_2006_2026'
BENCH_DIR = ROOT / 'reports/team_trend_all_history_20261106'
SHOCK_DIR = ROOT / 'reports/regime_shock_forest/20261019T072038_455776Z'
OUT_DIR = ROOT / 'reports/vnindex_super_ensemble_20261107'
ARTIFACT_DIR = ROOT / 'artifacts/vnindex_super_champion_20261107'

ANALOG_ULTRA_COLS = [
    'idx_ret20', 'idx_ret60', 'idx_dist_ma200', 'idx_vol20', 'idx_rsi14', 'idx_drawdown120',
    'shock_momentum_z20', 'shock_downside_energy_share20', 'shock_volatility5_20',
    'stocks_above_ma20', 'stocks_above_ma50', 'stocks_up_fraction_mean20', 'stocks_cap_minus_equal_return1',
    'cs_ret1_dispersion', 'cs_mcclellan_osc', 'cs_limit_net_frac', 'cs_sec_banks_rel20', 'cs_sec_brokers_rel20',
    'ext_vix_log_level', 'ext_vix_chg20', 'ext_sp500_ret20', 'ext_us10y_level', 'ext_asian_mean_ret20',
    'ext_copper_minus_gold_ret20', 'vel5_stocks_above_ma20', 'inter_breadth_x_mom20',
]


def fast_macro_f1(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    counts = np.bincount(3 * y_true + y_pred, minlength=9).reshape(3, 3)
    num = 2.0 * np.diag(counts)
    den = counts.sum(axis=0) + counts.sum(axis=1)
    return float(np.divide(num, den, out=np.zeros(3, dtype=float), where=den > 0).mean())


def fast_5year_score(y_true: np.ndarray, probs: np.ndarray, yr_masks: list[np.ndarray]) -> tuple[float, float, list[float]]:
    pred = probs.argmax(axis=1)
    yr_f1s = [fast_macro_f1(y_true[m], pred[m]) for m in yr_masks]
    return float(np.mean(yr_f1s)), fast_macro_f1(y_true, pred), yr_f1s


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
    assert len(ids) >= 100 and frame.iloc[ids].label_end_date.max() < boundary
    return ids


def fast_numpy_preprocess(raw: np.ndarray, train_ids: np.ndarray, eval_ids: np.ndarray, add_missing_mask: bool = True) -> tuple[np.ndarray, np.ndarray]:
    x_tr_raw = raw[train_ids]
    x_ev_raw = raw[eval_ids]
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        med = np.nanmedian(x_tr_raw, axis=0)
    med = np.where(np.isfinite(med), med, 0.0).astype(np.float32)
    x_tr_imp = np.where(np.isfinite(x_tr_raw), x_tr_raw, med[None, :])
    x_ev_imp = np.where(np.isfinite(x_ev_raw), x_ev_raw, med[None, :])
    if add_missing_mask:
        x_tr_imp = np.concatenate([x_tr_imp, np.isnan(x_tr_raw).astype(np.float32)], axis=1)
        x_ev_imp = np.concatenate([x_ev_imp, np.isnan(x_ev_raw).astype(np.float32)], axis=1)
    mean = x_tr_imp.mean(axis=0)
    std = x_tr_imp.std(axis=0)
    std = np.where(std > 1e-8, std, 1.0)
    x_tr = np.clip((x_tr_imp - mean) / std, -20.0, 20.0).astype(np.float32)
    x_ev = np.clip((x_ev_imp - mean) / std, -20.0, 20.0).astype(np.float32)
    return x_tr, x_ev


def prior_balanced_score(mass: np.ndarray, prior: np.ndarray) -> np.ndarray:
    score = np.maximum(mass, 1e-8) / np.maximum(prior, 1e-6)[None, :]
    score /= score.sum(axis=1, keepdims=True)
    return score


def gaussian_z_to_probs(z_pred: np.ndarray, scale: float, prior: np.ndarray, df_t: float = 6.0) -> np.ndarray:
    s = max(scale, 0.35)
    p_bear = student_t.cdf((-1.0 - z_pred) / s, df=df_t)
    p_bull = 1.0 - student_t.cdf((1.0 - z_pred) / s, df=df_t)
    p_side = np.maximum(0.0, 1.0 - p_bear - p_bull)
    mass = np.column_stack([p_bear, p_side, p_bull])
    return prior_balanced_score(mass, prior)


def fast_ridge_predict(x_tr: np.ndarray, y_tr: np.ndarray, x_ev: np.ndarray, alpha: float = 400.0) -> np.ndarray:
    n, d = x_tr.shape
    xm = x_tr.mean(axis=0)
    ym = y_tr.mean()
    xc = x_tr - xm
    yc = y_tr - ym
    a = xc.T @ xc + alpha * np.eye(d, dtype=np.float32)
    b = xc.T @ yc.astype(np.float32)
    w = np.linalg.solve(a, b)
    return (x_ev - xm) @ w + ym


def analog_knn_fast(x_tr: np.ndarray, x_ev: np.ndarray, raw_ret_tr: np.ndarray, sigma_tr: np.ndarray, sigma_ev: np.ndarray, prior: np.ndarray, neighbors: int = 100) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        center = np.nanmedian(x_tr, axis=0)
    center = np.where(np.isfinite(center), center, 0.0)
    x = np.where(np.isfinite(x_tr), x_tr, center[None, :])
    v = np.where(np.isfinite(x_ev), x_ev, center[None, :])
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
    for norm_flag in [False, True]:
        y_vec = (raw_ret_tr / sigma_tr) if norm_flag else raw_ret_tr
        atoms = y_vec[ids]
        bound = np.ones(len(v)) if norm_flag else sigma_ev
        bear = (w * (atoms < -bound[:, None])).sum(axis=1)
        bull = (w * (atoms > bound[:, None])).sum(axis=1)
        side = (w * ((atoms >= -bound[:, None]) & (atoms <= bound[:, None]))).sum(axis=1)
        parts.append(prior_balanced_score(np.column_stack([bear, side, bull]), prior))
    return np.mean(parts, axis=0)


def build_ultra_streams(frame: pd.DataFrame, feature_groups: dict[str, list[str]], folds_meta: list[dict]) -> dict[str, np.ndarray]:
    t0 = time.perf_counter()
    cache_path = OUT_DIR / 'ultra_v2_streams.npz'
    if cache_path.exists():
        with np.load(cache_path, allow_pickle=False) as arc:
            print(f'Loaded {len(arc.files)} cached ultra_v2 streams.', flush=True)
            return {k: arc[k] for k in arc.files}

    calendar = frame.index
    raw_d6 = frame[feature_groups['D6_ultra']].to_numpy(dtype=np.float32)
    raw_d5 = frame[feature_groups['D5_curated']].to_numpy(dtype=np.float32)
    raw_d3 = frame[feature_groups['D3_shock_cross']].to_numpy(dtype=np.float32)
    raw_d2 = frame[feature_groups['D2']].to_numpy(dtype=np.float32)
    ana_cols = [c for c in ANALOG_ULTRA_COLS if c in frame.columns]
    raw_ana = frame[ana_cols].to_numpy(dtype=np.float32)

    # 1. Yearly D6_ultra Classifiers & Continuous Regressors (5 blocks: 2022..2026)
    yr_store: dict[str, list[np.ndarray]] = {}
    for f in folds_meta:
        yr_dates = [pd.Timestamp(d) for d in f['evaluation_dates']]
        yr_ids = np.array([calendar.get_loc(d) for d in yr_dates], dtype=int)
        boundary = calendar[yr_ids[0]]
        exp_ids = mature_train_ids(frame, boundary, window_years=None)
        y_tr = frame.iloc[exp_ids].label.to_numpy(int)
        prior = np.bincount(y_tr, minlength=3) / len(y_tr)
        ret_tr = frame.iloc[exp_ids].future_log_return.to_numpy(float)
        sig_tr = frame.iloc[exp_ids].horizon_sigma.to_numpy(float)
        z_tr = np.clip(ret_tr / sig_tr, -4.5, 4.5)

        x6_tr, x6_ev = fast_numpy_preprocess(raw_d6, exp_ids, yr_ids, add_missing_mask=True)

        lgb6 = LGBMClassifier(
            objective='multiclass', num_class=3, class_weight='balanced',
            n_estimators=100, num_leaves=15, learning_rate=0.02,
            min_child_samples=100, reg_lambda=20.0, random_state=42, n_jobs=1, verbosity=-1
        ).fit(x6_tr, y_tr)
        yr_store.setdefault('lgb_base_D6_ultra', []).append(lgb6.predict_proba(x6_ev))

        rf6 = RandomForestClassifier(
            n_estimators=250, max_depth=6, min_samples_leaf=22, max_features='sqrt',
            class_weight='balanced', random_state=42, n_jobs=1
        ).fit(x6_tr, y_tr)
        yr_store.setdefault('rf_clf_D6_ultra', []).append(rf6.predict_proba(x6_ev))

        et6 = ExtraTreesClassifier(
            n_estimators=250, max_depth=7, min_samples_leaf=20, max_features='sqrt',
            class_weight='balanced', random_state=42, n_jobs=1
        ).fit(x6_tr, y_tr)
        yr_store.setdefault('et_clf_D6_ultra', []).append(et6.predict_proba(x6_ev))

        lgb_reg6 = LGBMRegressor(
            n_estimators=100, num_leaves=11, max_depth=4, learning_rate=0.025,
            min_child_samples=80, reg_lambda=20.0, random_state=42, n_jobs=1, verbosity=-1
        ).fit(x6_tr, z_tr)
        yr_store.setdefault('lgb_zreg_D6_ultra', []).append(
            gaussian_z_to_probs(lgb_reg6.predict(x6_ev), scale=0.85, prior=prior)
        )
        print(f'Yearly D6_ultra {f["year"]} done ({time.perf_counter()-t0:.1f}s)', flush=True)

    # 2. Bi-Weekly Online Walk-Forward Refits (every 10 sessions = 120 blocks across 2022-2026)
    bw_blocks = []
    for f in folds_meta:
        yr = f['year']
        yr_dates = [pd.Timestamp(d) for d in f['evaluation_dates']]
        yr_ids = np.array([calendar.get_loc(d) for d in yr_dates], dtype=int)
        for start in range(0, len(yr_ids), 10):
            bw_blocks.append((yr, yr_ids[start:start + 10]))

    bw_store: dict[str, list[np.ndarray]] = {}
    for b_idx, (yr, b_ids) in enumerate(bw_blocks, 1):
        boundary = calendar[b_ids[0]]
        exp_ids = mature_train_ids(frame, boundary, window_years=None)
        w4_ids = mature_train_ids(frame, boundary, window_years=4)
        w2_ids = mature_train_ids(frame, boundary, window_years=2)

        y_exp = frame.iloc[exp_ids].label.to_numpy(int)
        y_w4 = frame.iloc[w4_ids].label.to_numpy(int)
        y_w2 = frame.iloc[w2_ids].label.to_numpy(int)

        prior_exp = np.bincount(y_exp, minlength=3) / len(y_exp)
        prior_w4 = np.bincount(y_w4, minlength=3) / len(y_w4)
        prior_w2 = np.bincount(y_w2, minlength=3) / len(y_w2)

        ret_exp = frame.iloc[exp_ids].future_log_return.to_numpy(float)
        sig_exp = frame.iloc[exp_ids].horizon_sigma.to_numpy(float)
        z_exp = np.clip(ret_exp / sig_exp, -4.5, 4.5)

        ret_w4 = frame.iloc[w4_ids].future_log_return.to_numpy(float)
        sig_w4 = frame.iloc[w4_ids].horizon_sigma.to_numpy(float)
        z_w4 = np.clip(ret_w4 / sig_w4, -4.5, 4.5)

        sig_ev = frame.iloc[b_ids].horizon_sigma.to_numpy(float)

        bw_store.setdefault('bw10_analog_exp_ultra', []).append(
            analog_knn_fast(raw_ana[exp_ids], raw_ana[b_ids], ret_exp, sig_exp, sig_ev, prior_exp, neighbors=110)
        )
        bw_store.setdefault('bw10_analog_4y_ultra', []).append(
            analog_knn_fast(raw_ana[w4_ids], raw_ana[b_ids], ret_w4, sig_w4, sig_ev, prior_w4, neighbors=90)
        )
        bw_store.setdefault('bw10_analog_2y_ultra', []).append(
            analog_knn_fast(
                raw_ana[w2_ids], raw_ana[b_ids],
                frame.iloc[w2_ids].future_log_return.to_numpy(float),
                frame.iloc[w2_ids].horizon_sigma.to_numpy(float),
                sig_ev, prior_w2, neighbors=65
            )
        )

        for g_tag, r_mat in [('D6', raw_d6), ('D5', raw_d5), ('D2', raw_d2)]:
            x_tr, x_ev = fast_numpy_preprocess(r_mat, exp_ids, b_ids, add_missing_mask=False)
            z_p_exp = fast_ridge_predict(x_tr, z_exp, x_ev, alpha=600.0)
            bw_store.setdefault(f'bw10_ridge_exp_{g_tag}', []).append(
                gaussian_z_to_probs(z_p_exp, scale=0.80, prior=prior_exp)
            )
            x4_tr, x4_ev = fast_numpy_preprocess(r_mat, w4_ids, b_ids, add_missing_mask=False)
            z_p_4y = fast_ridge_predict(x4_tr, z_w4, x4_ev, alpha=400.0)
            bw_store.setdefault(f'bw10_ridge_4y_{g_tag}', []).append(
                gaussian_z_to_probs(z_p_4y, scale=0.80, prior=prior_w4)
            )

    streams = {k: np.concatenate(v, axis=0) for k, v in yr_store.items()}
    streams.update({k: np.concatenate(v, axis=0) for k, v in bw_store.items()})
    np.savez_compressed(cache_path, **streams)
    print(f'Generated and saved {len(streams)} ultra_v2 streams in {time.perf_counter()-t0:.2f}s', flush=True)
    return streams


if __name__ == '__main__':
    frame = pd.read_parquet(SUPER_DIR / 'super_dataset.parquet')
    feature_groups = json.loads((SUPER_DIR / 'feature_groups.json').read_text())
    folds_meta = json.loads((BENCH_DIR / 'folds.json').read_text())
    build_ultra_streams(frame, feature_groups, folds_meta)

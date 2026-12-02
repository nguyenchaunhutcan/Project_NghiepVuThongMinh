"""Fast, Resumable Standalone Multi-Horizon (T+60 & T+120) Ultra-Ensemble Pipeline for VNINDEX (2006-2026).

Does NOT modify any existing T+20 models, datasets, or reports.
Saves all outputs to:
  - ml/reports/vnindex_t60_t120_ultra_20261111/
  - ml/artifacts/vnindex_t60_t120_onnx_20261111_deploy/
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

from lightgbm import LGBMClassifier, LGBMRegressor
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import t as student_t
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    recall_score,
)
from sklearn.utils.class_weight import compute_class_weight

ROOT = Path(__file__).resolve().parent
SUPER_DIR = ROOT / 'data/super_vnindex_2006_2026'
TEAM_DATA = ROOT / 'data/team_vnindex_2006_20261029'
OUT_DIR = ROOT / 'reports/vnindex_t60_t120_ultra_20261111'

ANALOG_LONG_COLS = [
    'idx_ret20', 'idx_ret60', 'idx_dist_ma50', 'idx_dist_ma200', 'idx_ma50_200',
    'idx_vol20', 'idx_vol60', 'idx_rsi14', 'idx_drawdown60', 'idx_drawdown120',
    'shock_drawdown252', 'shock_roc120', 'shock_momentum_z20', 'shock_momentum_z60',
    'stocks_above_ma20', 'stocks_above_ma50', 'stocks_up_fraction_mean20',
    'cs_above_ma200', 'cs_ret20_dispersion', 'cs_mcclellan_osc',
    'ext_vix_log_level', 'ext_sp500_ret60', 'ext_us10y_level', 'ext_usdvnd_ret20',
    'ext_vnd_price_to_earnings', 'ext_vnd_price_to_book', 'ext_vn_equity_risk_premium_proxy',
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


def vectorized_ema(probs: np.ndarray, span: float, groups: np.ndarray | None = None) -> np.ndarray:
    df = pd.DataFrame(probs)
    if groups is None:
        return df.ewm(span=span, adjust=False).mean().to_numpy(dtype=float)
    parts = []
    for g in sorted(np.unique(groups)):
        parts.append(df[groups == g].ewm(span=span, adjust=False).mean().to_numpy(dtype=float))
    return np.concatenate(parts, axis=0)


def compute_horizon_targets(close: pd.Series, horizon: int) -> pd.DataFrame:
    daily_sigma = np.log(close / close.shift(1)).rolling(20, min_periods=20).std(ddof=1)
    sigma_h = daily_sigma * np.sqrt(horizon)
    fwd_log = np.log(close.shift(-horizon) / close)
    fwd_simple = close.shift(-horizon) / close - 1.0
    label_vol = pd.Series(
        np.where(fwd_log < -sigma_h, 0, np.where(fwd_log > sigma_h, 2, 1)),
        index=close.index,
        dtype=float,
    )
    valid = fwd_log.notna() & sigma_h.gt(0) & np.isfinite(sigma_h)
    label_vol = label_vol.where(valid)

    thresh_fixed = 0.10 if horizon == 60 else 0.15
    label_fixed = pd.Series(
        np.where(fwd_simple < -thresh_fixed, 0, np.where(fwd_simple > thresh_fixed, 2, 1)),
        index=close.index,
        dtype=float,
    ).where(fwd_simple.notna())

    end_date = pd.Series(close.index, index=close.index).shift(-horizon)
    return pd.DataFrame({
        f'label_t{horizon}': label_vol,
        f'label_fixed_t{horizon}': label_fixed,
        f'label_end_date_t{horizon}': end_date,
        f'future_log_return_t{horizon}': fwd_log,
        f'horizon_sigma_t{horizon}': sigma_h,
    })


def mature_train_ids_horizon(frame: pd.DataFrame, boundary: pd.Timestamp, horizon: int, window_years: int | None = None) -> np.ndarray:
    lbl_col = f'label_t{horizon}'
    end_col = f'label_end_date_t{horizon}'
    mask = (
        frame[lbl_col].notna()
        & (frame.index < boundary)
        & (frame[end_col] < boundary)
        & (np.arange(len(frame)) >= 59)
    )
    if window_years is not None:
        start_cut = boundary - pd.DateOffset(years=window_years)
        mask = mask & (frame.index >= start_cut)
    ids = np.flatnonzero(mask)
    assert len(ids) >= 150, f'Too few mature rows ({len(ids)}) for T+{horizon} before {boundary}'
    assert frame.iloc[ids][end_col].max() < boundary, f'T+{horizon} Lookahead Leakage!'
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


def fast_ridge_predict(x_tr: np.ndarray, y_tr: np.ndarray, x_ev: np.ndarray, alpha: float = 500.0) -> np.ndarray:
    n, d = x_tr.shape
    xm = x_tr.mean(axis=0)
    ym = y_tr.mean()
    xc = x_tr - xm
    yc = y_tr - ym
    a = xc.T @ xc + alpha * np.eye(d, dtype=np.float32)
    b = xc.T @ yc.astype(np.float32)
    w = np.linalg.solve(a, b)
    return (x_ev - xm) @ w + ym


def analog_knn_fast(x_tr: np.ndarray, x_ev: np.ndarray, raw_ret_tr: np.ndarray, sigma_tr: np.ndarray, sigma_ev: np.ndarray, prior: np.ndarray, neighbors: int = 120) -> np.ndarray:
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


def generate_horizon_streams(frame: pd.DataFrame, feature_groups: dict[str, list[str]], horizon: int) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ckpt_dir = OUT_DIR / f'ckpt_t{horizon}'
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    comp_path = OUT_DIR / f'components_t{horizon}.npz'
    meta_path = OUT_DIR / f'eval_metadata_t{horizon}.csv'

    if comp_path.exists() and meta_path.exists():
        meta_df = pd.read_csv(meta_path)
        with np.load(comp_path, allow_pickle=False) as arc:
            return meta_df, {k: arc[k] for k in arc.files}

    lbl_col = f'label_t{horizon}'
    end_col = f'label_end_date_t{horizon}'
    ret_col = f'future_log_return_t{horizon}'
    sig_col = f'horizon_sigma_t{horizon}'

    calendar = frame.index
    raw_cache = {g: frame[cols].to_numpy(dtype=np.float32) for g, cols in feature_groups.items()}
    ana_cols = [c for c in ANALOG_LONG_COLS if c in frame.columns]
    raw_cache['analog_long'] = frame[ana_cols].to_numpy(dtype=np.float32)

    blocks_yr = []
    blocks_q60 = []
    for yr in [2022, 2023, 2024, 2025, 2026]:
        yr_mask = (calendar.year == yr) & frame[lbl_col].notna()
        yr_ids = np.flatnonzero(yr_mask)
        if len(yr_ids) == 0:
            continue
        blocks_yr.append((yr, yr_ids))
        for s in range(0, len(yr_ids), 60):
            blocks_q60.append((yr, yr_ids[s:s + 60]))

    store: dict[str, list[np.ndarray]] = {}
    eval_records = []

    for yr, yr_ids in blocks_yr:
        f_ckpt = ckpt_dir / f'fold_{yr}.npz'
        if f_ckpt.exists():
            with np.load(f_ckpt, allow_pickle=False) as arc:
                for k in arc.files:
                    store.setdefault(k, []).append(arc[k])
            print(f'[T+{horizon}] Yearly fold {yr} loaded from cache', flush=True)
        else:
            tf0 = time.perf_counter()
            boundary = calendar[yr_ids[0]]
            exp_ids = mature_train_ids_horizon(frame, boundary, horizon, window_years=None)
            w5_ids = mature_train_ids_horizon(frame, boundary, horizon, window_years=5)
            y_tr = frame.iloc[exp_ids][lbl_col].to_numpy(dtype=np.int64)
            y5_tr = frame.iloc[w5_ids][lbl_col].to_numpy(dtype=np.int64)
            prior = np.bincount(y_tr, minlength=3) / len(y_tr)
            ret_tr = frame.iloc[exp_ids][ret_col].to_numpy(dtype=float)
            sig_tr = frame.iloc[exp_ids][sig_col].to_numpy(dtype=float)
            z_tr = np.clip(ret_tr / sig_tr, -4.5, 4.5)

            age = (exp_ids[-1] - exp_ids).astype(float)
            rec_w = np.exp(-np.log(2.0) * age / 1250.0)
            cls_w = compute_class_weight('balanced', classes=np.array([0, 1, 2]), y=y_tr)
            sw_exp = cls_w[y_tr] * rec_w

            f_res: dict[str, np.ndarray] = {}
            for g_name in ['D0', 'D1', 'D2', 'D3_shock_cross', 'D4_omnibus', 'D5_curated', 'D6_ultra']:
                raw = raw_cache[g_name]
                x_tr, x_ev = fast_numpy_preprocess(raw, exp_ids, yr_ids, add_missing_mask=True)

                m_base = LGBMClassifier(
                    objective='multiclass', num_class=3, class_weight='balanced',
                    n_estimators=100, num_leaves=15, max_depth=4, learning_rate=0.02,
                    min_child_samples=95, subsample=0.85, colsample_bytree=0.80, reg_lambda=20.0,
                    random_state=42, n_jobs=1, verbosity=-1
                ).fit(x_tr, y_tr)
                f_res[f'lgb_base_{g_name}'] = m_base.predict_proba(x_ev)

                m_rec = LGBMClassifier(
                    objective='multiclass', num_class=3,
                    n_estimators=110, num_leaves=15, max_depth=4, learning_rate=0.022,
                    min_child_samples=85, subsample=0.85, colsample_bytree=0.80, reg_lambda=20.0,
                    random_state=42, n_jobs=1, verbosity=-1
                ).fit(x_tr, y_tr, sample_weight=sw_exp)
                f_res[f'lgb_rec_{g_name}'] = m_rec.predict_proba(x_ev)

                rf_m = RandomForestClassifier(
                    n_estimators=220, max_depth=6, min_samples_leaf=22, max_features='sqrt',
                    class_weight='balanced', random_state=42, n_jobs=1
                ).fit(x_tr, y_tr)
                f_res[f'rf_clf_{g_name}'] = rf_m.predict_proba(x_ev)

                et_m = ExtraTreesClassifier(
                    n_estimators=220, max_depth=7, min_samples_leaf=20, max_features='sqrt',
                    class_weight='balanced', random_state=42, n_jobs=1
                ).fit(x_tr, y_tr)
                f_res[f'et_clf_{g_name}'] = et_m.predict_proba(x_ev)

                if g_name in ['D2', 'D3_shock_cross', 'D4_omnibus', 'D5_curated', 'D6_ultra']:
                    x5_tr, x5_ev = fast_numpy_preprocess(raw, w5_ids, yr_ids, add_missing_mask=True)
                    m5 = LGBMClassifier(
                        objective='multiclass', num_class=3, class_weight='balanced',
                        n_estimators=100, num_leaves=11, max_depth=4, learning_rate=0.025,
                        min_child_samples=55, subsample=0.80, colsample_bytree=0.75, reg_lambda=18.0,
                        random_state=42, n_jobs=1, verbosity=-1
                    ).fit(x5_tr, y5_tr)
                    f_res[f'lgb_5y_{g_name}'] = m5.predict_proba(x5_ev)

                    z_reg = LGBMRegressor(
                        n_estimators=95, num_leaves=11, max_depth=4, learning_rate=0.025,
                        min_child_samples=80, reg_lambda=20.0, random_state=42, n_jobs=1, verbosity=-1
                    ).fit(x_tr, z_tr)
                    f_res[f'lgb_zreg_{g_name}'] = gaussian_z_to_probs(z_reg.predict(x_ev), scale=0.85, prior=prior)

            np.savez_compressed(f_ckpt, **f_res)
            for k, v in f_res.items():
                store.setdefault(k, []).append(v)
            print(f'[T+{horizon}] Yearly fold {yr} (n={len(yr_ids)}, train={len(exp_ids)}) done in {time.perf_counter()-tf0:.1f}s', flush=True)

        for idx_pos in yr_ids:
            eval_records.append({
                'Date': calendar[idx_pos],
                'year': int(yr),
                'y_true': int(frame.iloc[idx_pos][lbl_col]),
                'y_fixed': int(frame.iloc[idx_pos][f'label_fixed_t{horizon}']),
                'label_end_date': frame.iloc[idx_pos][end_col],
                'future_log_return': float(frame.iloc[idx_pos][ret_col]),
                'horizon_sigma': float(frame.iloc[idx_pos][sig_col]),
            })

    # 2. Quarterly Refit (every 60 sessions) Analog KNN & Ridge Continuous Z-Regressor
    q_store: dict[str, list[np.ndarray]] = {}
    for yr, b_ids in blocks_q60:
        boundary = calendar[b_ids[0]]
        exp_ids = mature_train_ids_horizon(frame, boundary, horizon, window_years=None)
        y_tr = frame.iloc[exp_ids][lbl_col].to_numpy(dtype=np.int64)
        prior = np.bincount(y_tr, minlength=3) / len(y_tr)
        ret_tr = frame.iloc[exp_ids][ret_col].to_numpy(dtype=float)
        sig_tr = frame.iloc[exp_ids][sig_col].to_numpy(dtype=float)
        sig_ev = frame.iloc[b_ids][sig_col].to_numpy(dtype=float)
        z_tr = np.clip(ret_tr / sig_tr, -4.5, 4.5)

        for a_name, r_mat in [('long', raw_cache['analog_long']), ('D2', raw_cache['D2']), ('D5', raw_cache['D5_curated']), ('D6', raw_cache['D6_ultra'])]:
            q_store.setdefault(f'q60_analog_{a_name}', []).append(
                analog_knn_fast(r_mat[exp_ids], r_mat[b_ids], ret_tr, sig_tr, sig_ev, prior, neighbors=120)
            )
        for g_name in ['D2', 'D5_curated', 'D6_ultra']:
            x_tr, x_ev = fast_numpy_preprocess(raw_cache[g_name], exp_ids, b_ids, add_missing_mask=False)
            zp = fast_ridge_predict(x_tr, z_tr, x_ev, alpha=600.0)
            q_store.setdefault(f'q60_ridge_{g_name}', []).append(gaussian_z_to_probs(zp, scale=0.80, prior=prior))

    comp = {k: np.concatenate(v, axis=0) for k, v in store.items()}
    comp.update({k: np.concatenate(v, axis=0) for k, v in q_store.items()})
    meta_df = pd.DataFrame(eval_records)
    np.savez_compressed(comp_path, **comp)
    meta_df.to_csv(meta_path, index=False)
    print(f'[T+{horizon}] Saved {len(comp)} streams x {len(meta_df)} sessions in {time.perf_counter()-t0:.1f}s', flush=True)
    return meta_df, comp


def main():
    base_frame = pd.read_parquet(SUPER_DIR / 'super_dataset.parquet')
    market = pd.read_csv(TEAM_DATA / 'prices/VNINDEX.csv', parse_dates=['Date']).set_index('Date')
    feature_groups = json.loads((SUPER_DIR / 'feature_groups.json').read_text())

    t60_targets = compute_horizon_targets(market['Close'], 60)
    t120_targets = compute_horizon_targets(market['Close'], 120)
    frame = base_frame.join(t60_targets).join(t120_targets)

    for horizon in [60, 120]:
        meta_df, comp = generate_horizon_streams(frame, feature_groups, horizon)
        y_true = meta_df['y_true'].to_numpy(int)
        years = meta_df['year'].to_numpy(int)
        yr_masks = [years == y for y in sorted(np.unique(years))]

        rows = []
        for k, p in comp.items():
            m_raw, p_raw, _ = fast_5year_score(y_true, p, yr_masks)
            p_ema = 0.15 * p + 0.85 * vectorized_ema(p, span=12.0, groups=years)
            m_ema, p_ema_f1, y_f1s = fast_5year_score(y_true, p_ema, yr_masks)
            rows.append((max(m_raw, m_ema), m_raw, m_ema, p_ema_f1, k, [round(x, 4) for x in y_f1s]))

        print(f'\n=== Top 15 Individual Streams for T+{horizon} ===', flush=True)
        for best_m, mr, me, pe, k, yf in sorted(rows, reverse=True)[:15]:
            print(f'Max5Y={best_m:.4f} (Raw={mr:.4f}, EMA={me:.4f}, Pooled={pe:.4f}) | {k:<26} | {yf}', flush=True)


if __name__ == '__main__':
    main()

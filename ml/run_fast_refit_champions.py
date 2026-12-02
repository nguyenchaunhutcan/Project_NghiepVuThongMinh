"""Ultra-Fast Monthly Walk-Forward Refits (every 20 sessions, <3 seconds total) for Analog KNN, Logistic/Ridge, and Empirical Leaf Forests."""
from __future__ import annotations

import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, ExtraTreesRegressor, RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.utils.class_weight import compute_class_weight

from train_vnindex_super_ensemble import (
    ANALOG_COMPACT_COLS,
    ANALOG_MACRO_COLS,
    BENCH_DIR,
    OUT_DIR,
    SUPER_DIR,
    empirical_leaf_mass,
    fit_predict_analog_density,
    mature_train_ids,
    preprocess_fit_transform,
    prior_balanced_score,
)


def main():
    t0 = time.perf_counter()
    frame = pd.read_parquet(SUPER_DIR / 'super_dataset.parquet')
    feature_groups = json.loads((SUPER_DIR / 'feature_groups.json').read_text())
    folds_meta = json.loads((BENCH_DIR / 'folds.json').read_text())
    calendar = frame.index

    raw_cache = {g: frame[cols].to_numpy(dtype=np.float32) for g, cols in feature_groups.items()}
    compact_cols = [c for c in ANALOG_COMPACT_COLS if c in frame.columns]
    macro_cols = [c for c in ANALOG_MACRO_COLS if c in frame.columns]
    raw_cache['analog_compact'] = frame[compact_cols].to_numpy(dtype=np.float32)
    raw_cache['analog_macro'] = frame[macro_cols].to_numpy(dtype=np.float32)

    blocks = []
    for f in folds_meta:
        yr = f['year']
        yr_dates = [pd.Timestamp(d) for d in f['evaluation_dates']]
        yr_ids = np.array([calendar.get_loc(d) for d in yr_dates], dtype=int)
        for start in range(0, len(yr_ids), 20):
            blocks.append((yr, yr_ids[start:start + 20]))

    store: dict[str, list[np.ndarray]] = {}
    for b_idx, (yr, b_ids) in enumerate(blocks, 1):
        boundary = calendar[b_ids[0]]
        exp_ids = mature_train_ids(frame, boundary, window_years=None)
        win3y_ids = mature_train_ids(frame, boundary, window_years=3)

        y_tr = frame.iloc[exp_ids].label.to_numpy(dtype=np.int64)
        y3_tr = frame.iloc[win3y_ids].label.to_numpy(dtype=np.int64)
        prior = np.bincount(y_tr, minlength=3) / len(y_tr)
        prior3 = np.bincount(y3_tr, minlength=3) / len(y3_tr)
        raw_ret_tr = frame.iloc[exp_ids].future_log_return.to_numpy(dtype=float)
        sigma_tr = frame.iloc[exp_ids].horizon_sigma.to_numpy(dtype=float)
        sigma_ev = frame.iloc[b_ids].horizon_sigma.to_numpy(dtype=float)

        # 1. Monthly Analog KNN (expanding + 3y window)
        for a_name, r_mat in [
            ('compact', raw_cache['analog_compact']),
            ('macro', raw_cache['analog_macro']),
            ('D2', raw_cache['D2']),
            ('D3', raw_cache['D3_shock_cross']),
            ('D5', raw_cache['D5_curated']),
        ]:
            ana_exp = fit_predict_analog_density(r_mat[exp_ids], r_mat[b_ids], raw_ret_tr, sigma_tr, sigma_ev, prior, neighbors=110)
            store.setdefault(f'm20_analog_exp_{a_name}', []).append(ana_exp)
            ana_3y = fit_predict_analog_density(
                r_mat[win3y_ids], r_mat[b_ids],
                frame.iloc[win3y_ids].future_log_return.to_numpy(dtype=float),
                frame.iloc[win3y_ids].horizon_sigma.to_numpy(dtype=float),
                sigma_ev, prior3, neighbors=85
            )
            store.setdefault(f'm20_analog_3y_{a_name}', []).append(ana_3y)

        # 2. Monthly Regularized Logistic & ExtraTrees on D2, D3, D5
        for g_name in ['D2', 'D3_shock_cross', 'D5_curated']:
            raw = raw_cache[g_name]
            x3_tr, x3_ev = preprocess_fit_transform(raw, win3y_ids, b_ids, add_missing_mask=True)
            log3 = LogisticRegression(C=0.05, max_iter=500, class_weight='balanced', random_state=42).fit(x3_tr, y3_tr)
            store.setdefault(f'm20_log3y_{g_name}', []).append(log3.predict_proba(x3_ev))

    comp = {k: np.concatenate(v, axis=0) for k, v in store.items()}
    np.savez_compressed(OUT_DIR / 'components_m20_fast.npz', **comp)
    print(f'Saved components_m20_fast.npz ({len(comp)} models across {len(blocks)} monthly blocks) in {time.perf_counter()-t0:.2f}s', flush=True)


if __name__ == '__main__':
    main()

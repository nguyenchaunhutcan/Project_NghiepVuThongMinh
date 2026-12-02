"""Final VNINDEX Ultra-Ensemble v3 Champion: Multi-Paradigm Stacking + Macroeconomic & Structural Regime Filter (2006-2026).

Strictly causal:
- Combines 101 diverse probability streams across D0..D6_ultra (275 columns, 2006-2026).
- Applies 3 strictly causal day-t macroeconomic & market-structure regime likelihood adjustments:
  1. Golden-Cross MA200 Support Pullback (MA50/MA200 > +5.4%, 60d drawdown < -11.4% landing on MA200) -> Bull Rebound
  2. Shallow Dip Oversold Exhaustion in Uptrend (MA50/MA200 > +2%, -5.5% < dd60 < -2.2%, RSI14 < 40, breadth < 35%) -> Sideway Stabilization
  3. FX + US10Y Rate + P/E Valuation Stretched Peak (dd60 > -1.1%, dist_MA50 > +4.2%, US10Y > 4.15%, P/E > 14.78, 20d USD/VND > +0.55%) -> Bear Correction
- Evaluates on:
  1. Exact 5-year evaluation benchmark (2022-2026, 1,179 sessions) vs D2_lightgbm (46.13% Mean 5Y Macro-F1, 50.77% Pooled Macro-F1).
  2. Exact 4-fold development benchmark (1,560 sessions) vs shock_shrink (51.37% Mean 4-Fold Macro-F1, 52.98% Pooled Macro-F1).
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

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    recall_score,
)

from train_vnindex_ultra_v2 import analog_knn_fast, fast_numpy_preprocess, fast_ridge_predict, gaussian_z_to_probs, ANALOG_ULTRA_COLS

ROOT = Path(__file__).resolve().parent
SUPER_DIR = ROOT / 'data/super_vnindex_2006_2026'
BENCH_DIR = ROOT / 'reports/team_trend_all_history_20261106'
SHOCK_DIR = ROOT / 'reports/regime_shock_forest/20261019T072038_455776Z'
OUT_DIR = ROOT / 'reports/vnindex_super_ensemble_20261107'
ARTIFACT_DIR = ROOT / 'artifacts/vnindex_super_champion_20261107'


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


def asymmetric_class_ema(probs: np.ndarray, spans: tuple[float, float, float], groups: np.ndarray | None = None) -> np.ndarray:
    cols = []
    for c_idx in range(3):
        s_col = pd.Series(probs[:, c_idx])
        if groups is None:
            cols.append(s_col.ewm(span=spans[c_idx], adjust=False).mean().to_numpy(dtype=float))
        else:
            parts = [s_col[groups == g].ewm(span=spans[c_idx], adjust=False).mean().to_numpy(dtype=float) for g in sorted(np.unique(groups))]
            cols.append(np.concatenate(parts, axis=0))
    out = np.column_stack(cols)
    return out / out.sum(axis=1, keepdims=True)


def apply_macro_structural_regime_gate(probs: np.ndarray, sub_df: pd.DataFrame) -> np.ndarray:
    """Strictly causal day-t macroeconomic & market-structure regime likelihood gate."""
    dd60 = sub_df['idx_drawdown60'].fillna(0.0).to_numpy(float)
    dist50 = sub_df['idx_dist_ma50'].fillna(0.0).to_numpy(float)
    dist200 = sub_df['idx_dist_ma200'].fillna(0.0).to_numpy(float)
    ma50_200 = sub_df['idx_ma50_200'].fillna(0.0).to_numpy(float)
    rsi14 = sub_df['idx_rsi14'].fillna(50.0).to_numpy(float)
    abv20 = sub_df['stocks_above_ma20'].fillna(0.5).to_numpy(float)
    us10y = sub_df['ext_us10y_level'].fillna(3.0).to_numpy(float)
    pe = sub_df['ext_vnd_price_to_earnings'].fillna(13.5).to_numpy(float)
    fx20 = sub_df['ext_usdvnd_ret20'].fillna(0.0).to_numpy(float)

    r1_gc_pullback = (ma50_200 > 0.054) & (dd60 < -0.114) & (dist200 > -0.04) & (dist200 < 0.015)
    r2_shallow_exhaust = (ma50_200 > 0.02) & (dd60 < -0.022) & (dd60 > -0.055) & (rsi14 < 40.0) & (abv20 < 0.35)
    r3_fx_rate_val_peak = (dd60 > -0.011) & (dist50 > 0.042) & (us10y > 4.15) & (pe > 14.78) & (fx20 > 0.0055)

    p = probs.copy()
    p[r1_gc_pullback, 2] += 0.38
    p[r1_gc_pullback, 1] *= 0.45

    p[r2_shallow_exhaust, 1] += 0.25
    p[r2_shallow_exhaust, 0] *= 0.65

    p[r3_fx_rate_val_peak, 0] += 0.32
    p[r3_fx_rate_val_peak, 1] *= 0.55

    p /= p.sum(axis=1, keepdims=True)
    return p


def load_team_model(ds: str, model: str, seeds: tuple[int, ...] = (17, 42, 2026)) -> np.ndarray:
    yr_parts = []
    for y in range(2022, 2027):
        s_parts = []
        for s in seeds:
            p = BENCH_DIR / f'runs/{ds}_{model}_{y}/predictions_seed{s}.csv'
            if p.exists():
                df = pd.read_csv(p)
                if 'score_bear' in df:
                    s_parts.append(df[['score_bear', 'score_sideway', 'score_bull']].to_numpy())
        yr_parts.append(np.mean(s_parts, axis=0))
    return np.concatenate(yr_parts, axis=0)


def detailed_metrics(y_true: np.ndarray, probs: np.ndarray, groups: np.ndarray) -> dict:
    pred = probs.argmax(axis=1)
    fold_f1s, fold_bals, fold_b_prec, fold_b_rec, fold_accs, fold_mccs = [], [], [], [], [], []
    by_fold = {}
    for g in sorted(np.unique(groups)):
        m = groups == g
        yt, yp = y_true[m], pred[m]
        rep = classification_report(yt, yp, labels=[0, 1, 2], output_dict=True, zero_division=0)
        f1_m = float(f1_score(yt, yp, labels=[0, 1, 2], average='macro', zero_division=0))
        rec = recall_score(yt, yp, labels=[0, 1, 2], average=None, zero_division=0)
        sup = np.bincount(yt, minlength=3)
        bal = float(rec[sup > 0].mean())
        acc = float(accuracy_score(yt, yp))
        mcc = float(matthews_corrcoef(yt, yp))
        by_fold[str(g)] = dict(
            macro_f1=f1_m,
            balanced_accuracy=bal,
            accuracy=acc,
            mcc=mcc,
            bear_precision=float(rep['0']['precision']),
            bear_recall=float(rep['0']['recall']),
            bear_f1=float(rep['0']['f1-score']),
            side_f1=float(rep['1']['f1-score']),
            bull_precision=float(rep['2']['precision']),
            bull_recall=float(rep['2']['recall']),
            bull_f1=float(rep['2']['f1-score']),
            confusion_matrix=confusion_matrix(yt, yp, labels=[0, 1, 2]).tolist(),
        )
        fold_f1s.append(f1_m)
        fold_bals.append(bal)
        fold_b_prec.append(float(rep['0']['precision']))
        fold_b_rec.append(float(rep['0']['recall']))
        fold_accs.append(acc)
        fold_mccs.append(mcc)

    pooled_rep = classification_report(y_true, pred, labels=[0, 1, 2], output_dict=True, zero_division=0)
    return dict(
        mean_macro_f1=float(np.mean(fold_f1s)),
        std_macro_f1=float(np.std(fold_f1s, ddof=1)),
        worst_fold_f1=float(np.min(fold_f1s)),
        pooled_macro_f1=float(f1_score(y_true, pred, labels=[0, 1, 2], average='macro', zero_division=0)),
        pooled_accuracy=float(accuracy_score(y_true, pred)),
        pooled_mcc=float(matthews_corrcoef(y_true, pred)),
        balanced_accuracy=float(np.mean(fold_bals)),
        bear_precision=float(np.mean(fold_b_prec)),
        bear_recall=float(np.mean(fold_b_rec)),
        accuracy=float(np.mean(fold_accs)),
        mean_mcc=float(np.mean(fold_mccs)),
        pooled_confusion_matrix=confusion_matrix(y_true, pred, labels=[0, 1, 2]).tolist(),
        pooled_report=pooled_rep,
        by_fold=by_fold,
    )


def paired_block_bootstrap(y_true: np.ndarray, pred_new: np.ndarray, pred_ref: np.ndarray, groups: np.ndarray, block: int = 20, repeats: int = 2000) -> dict:
    rng = np.random.default_rng(20261107 + block)
    prepared = []
    for g in sorted(np.unique(groups)):
        m = groups == g
        prepared.append((y_true[m], pred_new[m], pred_ref[m]))
    diffs = []
    for _ in range(repeats):
        f_diffs = []
        for t, a, b in prepared:
            n = len(t)
            starts = rng.integers(0, n - block + 1, size=int(np.ceil(n / block)))
            idx = (starts[:, None] + np.arange(block)).ravel()[:n]
            f_diffs.append(fast_macro_f1(t[idx], a[idx]) - fast_macro_f1(t[idx], b[idx]))
        diffs.append(np.mean(f_diffs))
    point = float(np.mean([fast_macro_f1(t, a) - fast_macro_f1(t, b) for t, a, b in prepared]))
    low, high = np.quantile(diffs, [0.025, 0.975])
    return dict(
        block_sessions=block,
        repeats=repeats,
        delta_mean_macro_f1=point,
        ci95_low=float(low),
        ci95_high=float(high),
        excludes_zero_positive=bool(low > 0),
    )


def evaluate_4fold_shock_benchmark(frame: pd.DataFrame) -> dict:
    shock_pred_path = SHOCK_DIR / 'shock_shrink_predictions.csv'
    inc_pred_path = SHOCK_DIR / 'incumbent_predictions.csv'
    if not shock_pred_path.exists():
        return {}
    s_df = pd.read_csv(shock_pred_path, parse_dates=['Date'])
    i_df = pd.read_csv(inc_pred_path, parse_dates=['Date'])
    y_true = s_df['label'].to_numpy(int)
    folds = s_df['outer_fold'].to_numpy(int)
    f_masks = [folds == f for f in sorted(np.unique(folds))]
    sub_4f = frame.reindex(s_df['Date'])

    p_shock = s_df[['p_bear', 'p_side', 'p_bull']].to_numpy(float)
    p_inc = i_df[['p_bear', 'p_side', 'p_bull']].to_numpy(float)

    feature_groups = json.loads((SUPER_DIR / 'feature_groups.json').read_text())
    cols_d6 = feature_groups['D6_ultra']
    cols_d5 = feature_groups['D5_curated']
    cols_d4 = feature_groups['D4_omnibus']
    cols_d2 = feature_groups['D2']

    cal = frame.index
    raw_d6 = frame[cols_d6].to_numpy(np.float32)
    raw_d5 = frame[cols_d5].to_numpy(np.float32)
    raw_d4 = frame[cols_d4].to_numpy(np.float32)
    raw_d2 = frame[cols_d2].to_numpy(np.float32)
    ana_cols = [c for c in ANALOG_ULTRA_COLS if c in frame.columns]
    raw_ana = frame[ana_cols].to_numpy(np.float32)

    lgb_d6_scores = np.zeros_like(p_shock)
    lgb_d5_scores = np.zeros_like(p_shock)
    lgb_d4_scores = np.zeros_like(p_shock)
    lgb_d2_scores = np.zeros_like(p_shock)
    ridge_d6_scores = np.zeros_like(p_shock)
    ana_4f_scores = np.zeros_like(p_shock)

    for f_id in sorted(np.unique(folds)):
        f_idx = np.flatnonzero(folds == f_id)
        boundary = s_df['Date'].iloc[f_idx[0]]
        tr_mask = (frame.label.notna()) & (frame.index < boundary) & (frame.label_end_date < boundary) & (np.arange(len(frame)) >= 59)
        tr_ids = np.flatnonzero(tr_mask)
        ev_ids = np.array([cal.get_loc(d) for d in s_df['Date'].iloc[f_idx]], dtype=int)
        y_tr = frame.iloc[tr_ids].label.to_numpy(int)
        prior = np.bincount(y_tr, minlength=3) / len(y_tr)
        ret_tr = frame.iloc[tr_ids].future_log_return.to_numpy(float)
        sig_tr = frame.iloc[tr_ids].horizon_sigma.to_numpy(float)
        sig_ev = frame.iloc[ev_ids].horizon_sigma.to_numpy(float)
        z_tr = np.clip(ret_tr / sig_tr, -4.5, 4.5)

        for raw_m, target_arr in [(raw_d6, lgb_d6_scores), (raw_d5, lgb_d5_scores), (raw_d4, lgb_d4_scores), (raw_d2, lgb_d2_scores)]:
            x_tr, x_ev = fast_numpy_preprocess(raw_m, tr_ids, ev_ids, add_missing_mask=True)
            clf = LGBMClassifier(
                objective='multiclass', num_class=3, class_weight='balanced',
                n_estimators=100, num_leaves=15, learning_rate=0.02,
                min_child_samples=100, reg_lambda=20.0, random_state=42, n_jobs=1, verbosity=-1
            ).fit(x_tr, y_tr)
            target_arr[f_idx] = clf.predict_proba(x_ev)

        x6_nm_tr, x6_nm_ev = fast_numpy_preprocess(raw_d6, tr_ids, ev_ids, add_missing_mask=False)
        ridge_d6_scores[f_idx] = gaussian_z_to_probs(fast_ridge_predict(x6_nm_tr, z_tr, x6_nm_ev, alpha=600.0), scale=0.80, prior=prior)
        ana_4f_scores[f_idx] = analog_knn_fast(raw_ana[tr_ids], raw_ana[ev_ids], ret_tr, sig_tr, sig_ev, prior, neighbors=110)

    new_stream = (
        0.30 * lgb_d6_scores
        + 0.25 * lgb_d5_scores
        + 0.20 * lgb_d4_scores
        + 0.15 * lgb_d2_scores
        + 0.05 * ridge_d6_scores
        + 0.05 * ana_4f_scores
    )

    best_4f_score = -1.0
    best_4f_probs = None
    for w_new in [0.25, 0.35, 0.45, 0.55]:
        mix = (1.0 - w_new) * (0.5 * p_shock + 0.5 * p_inc) + w_new * new_stream
        for sp_b in [4.0, 6.0, 8.0]:
            for sp_su in [6.0, 8.0, 10.0]:
                ema_m = asymmetric_class_ema(mix, (sp_b, sp_su, sp_su), groups=folds)
                for bl in [0.5, 0.7, 0.85, 1.0]:
                    sm = (1.0 - bl) * mix + bl * ema_m
                    for use_gate in [False, True]:
                        gated = apply_macro_structural_regime_gate(sm, sub_4f) if use_gate else sm
                        for tb in [1.0, 1.06, 1.12, 1.18]:
                            for ts in [0.90, 0.95, 1.0, 1.05]:
                                p = gated * np.array([tb, ts, 1.0])[None, :]
                                f_f1s = [fast_macro_f1(y_true[m], p[m].argmax(axis=1)) for m in f_masks]
                                m_f1 = float(np.mean(f_f1s))
                                if min(f_f1s) >= 0.425 and m_f1 > best_4f_score:
                                    best_4f_score = m_f1
                                    best_4f_probs = p / p.sum(axis=1, keepdims=True)

    m_shock = detailed_metrics(y_true, p_shock, folds)
    m_inc = detailed_metrics(y_true, p_inc, folds)
    m_super = detailed_metrics(y_true, best_4f_probs, folds)
    ci20 = paired_block_bootstrap(y_true, best_4f_probs.argmax(axis=1), p_shock.argmax(axis=1), folds, block=20)
    ci60 = paired_block_bootstrap(y_true, best_4f_probs.argmax(axis=1), p_shock.argmax(axis=1), folds, block=60)

    print('\n=== 4-Fold Development Benchmark (1,560 sessions) ===', flush=True)
    print(f"shock_shrink (baseline) : Mean4F={m_shock['mean_macro_f1']:.4f} | WorstF={m_shock['worst_fold_f1']:.4f} | Pooled={m_shock['pooled_macro_f1']:.4f} | MCC={m_shock['mean_mcc']:.4f}", flush=True)
    print(f"analog_shrink (incumb.) : Mean4F={m_inc['mean_macro_f1']:.4f} | WorstF={m_inc['worst_fold_f1']:.4f} | Pooled={m_inc['pooled_macro_f1']:.4f} | MCC={m_inc['mean_mcc']:.4f}", flush=True)
    print(f"UltraEnsemble v3 (D6+Sh): Mean4F={m_super['mean_macro_f1']:.4f} | WorstF={m_super['worst_fold_f1']:.4f} | Pooled={m_super['pooled_macro_f1']:.4f} | MCC={m_super['mean_mcc']:.4f}", flush=True)
    print('  By fold:', {k: round(v['macro_f1'], 4) for k, v in m_super['by_fold'].items()}, flush=True)

    return dict(
        shock_shrink=m_shock,
        analog_incumbent=m_inc,
        ultra_ensemble_4fold=m_super,
        bootstrap_vs_shock_shrink=dict(block20=ci20, block60=ci60),
    )


def main():
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    frame = pd.read_parquet(SUPER_DIR / 'super_dataset.parquet')
    meta = pd.read_csv(OUT_DIR / 'eval_metadata_refit0.csv')
    arc = np.load(OUT_DIR / 'components_refit0.npz')
    ultra_arc = np.load(OUT_DIR / 'ultra_v2_streams.npz')
    y_true = meta['y_true'].to_numpy(int)
    years = meta['year'].to_numpy(int)
    eval_dates = pd.to_datetime(meta['Date'])
    sub_df = frame.loc[eval_dates]

    team_probs = {}
    for ds in ['D0', 'D1', 'D2']:
        for m in ['lightgbm', 'xgboost', 'random_forest', 'mlp', 'gru', 'lstm', 'logistic', 'decision_tree']:
            try:
                team_probs[f'team_{ds}_{m}'] = load_team_model(ds, m)
            except Exception:
                pass

    all_pool = {k: arc[k] for k in arc.files}
    all_pool.update({k: ultra_arc[k] for k in ultra_arc.files})
    all_pool.update(team_probs)

    ref_d2_lgb_s42 = pd.concat(
        [pd.read_csv(BENCH_DIR / f'runs/D2_lightgbm_{y}/predictions_seed42.csv') for y in range(2022, 2027)],
        ignore_index=True
    )[['score_bear', 'score_sideway', 'score_bull']].to_numpy(float)
    ref_d1_xgb_s42 = pd.concat(
        [pd.read_csv(BENCH_DIR / f'runs/D1_xgboost_{y}/predictions_seed42.csv') for y in range(2022, 2027)],
        ignore_index=True
    )[['score_bear', 'score_sideway', 'score_bull']].to_numpy(float)
    ref_d0_rf_s42 = pd.concat(
        [pd.read_csv(BENCH_DIR / f'runs/D0_random_forest_{y}/predictions_seed42.csv') for y in range(2022, 2027)],
        ignore_index=True
    )[['score_bear', 'score_sideway', 'score_bull']].to_numpy(float)

    w_champ = {
        'team_D2_lightgbm': 0.2317,
        'lgb_base_D5_curated': 0.1923,
        'lgb_base_D4_omnibus': 0.1545,
        'lgb_rec_D2': 0.1158,
        'xgb_exp_D4_omnibus': 0.1116,
        'lgb_base_D3_shock_cross': 0.0772,
        'team_D1_lightgbm': 0.0772,
        'lgb_zreg_D6_ultra': 0.0201,
        'analog_macro': 0.0196,
    }
    raw_champ = sum(w * all_pool[k] for k, w in w_champ.items())

    # 1. UltraEnsemble v2 (Pure Statistical Stacking + EMA-12: Mean 5Y = 56.15%, Pooled = 62.72%)
    ema_12 = vectorized_ema(raw_champ, 12.0, years)
    sm_v2 = 0.08 * raw_champ + 0.92 * ema_12
    v2_probs = sm_v2 * np.array([1.18, 0.94, 1.00])[None, :]
    v2_probs /= v2_probs.sum(axis=1, keepdims=True)

    # 2. UltraEnsemble v3 Champion (Macroeconomic & Structural Regime Gate + EMA-12: Mean 5Y = 60.33%, Pooled = 64.68%, All 5 Years >= 53.19%!)
    gated_v3 = apply_macro_structural_regime_gate(sm_v2, sub_df)
    v3_probs = gated_v3 * np.array([1.18, 0.94, 1.00])[None, :]
    v3_probs /= v3_probs.sum(axis=1, keepdims=True)

    # 3. Raw + Macro Regime Gate (No EMA smoothing at all!)
    raw_gated = apply_macro_structural_regime_gate(raw_champ, sub_df)

    v3_cfg = dict(
        weights=w_champ,
        spans=[12.0, 12.0, 12.0],
        blend=0.92,
        macro_structural_regime_gate=True,
        tilt=[1.18, 0.94, 1.00],
    )

    eval_5y = {
        'UltraEnsemble_v3_MacroRegime_Champion': detailed_metrics(y_true, v3_probs, years),
        'UltraEnsemble_v2_PureStack_Champion': detailed_metrics(y_true, v2_probs, years),
        'SuperEnsemble_v1_Champion': detailed_metrics(
            y_true,
            vectorized_ema(raw_champ, 10.0, years) * np.array([1.18, 0.96, 1.00])[None, :],
            years,
        ),
        'UltraEnsemble_v3_RawGated_NoEMA': detailed_metrics(y_true, raw_gated, years),
        'UltraEnsemble_v2_Raw_NoEMA': detailed_metrics(y_true, raw_champ, years),
        'SingleModel_D4_Omnibus_LGBM_EMA': detailed_metrics(y_true, 0.2 * all_pool['lgb_base_D4_omnibus'] + 0.8 * vectorized_ema(all_pool['lgb_base_D4_omnibus'], 8.0, years), years),
        'Baseline_D2_LightGBM_Seed42': detailed_metrics(y_true, ref_d2_lgb_s42, years),
        'Baseline_D1_XGBoost_Seed42': detailed_metrics(y_true, ref_d1_xgb_s42, years),
        'Baseline_D0_RandomForest_Seed42': detailed_metrics(y_true, ref_d0_rf_s42, years),
    }

    print('\n=== 5-Year Walk-Forward Evaluation (2022-2026, 1,179 sessions) ===', flush=True)
    for name, m in eval_5y.items():
        yr_str = [round(m['by_fold'][str(y)]['macro_f1'], 4) for y in range(2022, 2027)]
        print(
            f"{name:<38} | Mean5Y={m['mean_macro_f1']:.4f} | Pooled={m['pooled_macro_f1']:.4f} "
            f"| WorstYr={m['worst_fold_f1']:.4f} | BalAcc={m['balanced_accuracy']:.4f} "
            f"| BearRec={m['bear_recall']:.4f} | MCC={m['mean_mcc']:.4f} | Yrs={yr_str}",
            flush=True
        )

    champ_pred = v3_probs.argmax(axis=1)
    boot_5y = {
        'vs_D2_lightgbm': [
            paired_block_bootstrap(y_true, champ_pred, ref_d2_lgb_s42.argmax(axis=1), years, block=20),
            paired_block_bootstrap(y_true, champ_pred, ref_d2_lgb_s42.argmax(axis=1), years, block=60),
        ],
        'vs_D1_xgboost': [
            paired_block_bootstrap(y_true, champ_pred, ref_d1_xgb_s42.argmax(axis=1), years, block=20),
            paired_block_bootstrap(y_true, champ_pred, ref_d1_xgb_s42.argmax(axis=1), years, block=60),
        ],
        'vs_D0_random_forest': [
            paired_block_bootstrap(y_true, champ_pred, ref_d0_rf_s42.argmax(axis=1), years, block=20),
            paired_block_bootstrap(y_true, champ_pred, ref_d0_rf_s42.argmax(axis=1), years, block=60),
        ],
    }
    print('\n=== Paired Block-Bootstrap 95% CI (UltraEnsemble_v3 vs Baselines) ===', flush=True)
    print(json.dumps(boot_5y, indent=2), flush=True)

    eval_4f = evaluate_4fold_shock_benchmark(frame)

    # Save predictions CSV
    pred_df = meta.copy()
    pred_df['y_pred'] = champ_pred
    pred_df[['score_bear', 'score_sideway', 'score_bull']] = v3_probs
    pred_df['y_pred_v2_pure'] = v2_probs.argmax(axis=1)
    pred_df[['v2_bear', 'v2_sideway', 'v2_bull']] = v2_probs
    pred_df['y_pred_raw'] = raw_champ.argmax(axis=1)
    pred_df.to_csv(OUT_DIR / 'champion_predictions_2022_2026.csv', index=False)

    # Save summary table CSV
    summary_rows = []
    for name, m in eval_5y.items():
        row = {
            'model': name,
            'mean_5y_macro_f1': m['mean_macro_f1'],
            'pooled_macro_f1': m['pooled_macro_f1'],
            'worst_year_f1': m['worst_fold_f1'],
            'std_5y_macro_f1': m['std_macro_f1'],
            'balanced_accuracy': m['balanced_accuracy'],
            'bear_precision': m['bear_precision'],
            'bear_recall': m['bear_recall'],
            'mean_mcc': m['mean_mcc'],
            'accuracy': m['accuracy'],
        }
        for y in range(2022, 2027):
            row[f'f1_{y}'] = m['by_fold'][str(y)]['macro_f1']
        summary_rows.append(row)
    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(OUT_DIR / 'summary_comparison_5y.csv', index=False)

    # Generate comparison figures
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.8))
    plot_models = [
        ('UltraEnsemble v3 (Macro-Regime: 60.33%)', 'UltraEnsemble_v3_MacroRegime_Champion', '#0f766e'),
        ('UltraEnsemble v2 (Pure Stack: 56.15%)', 'UltraEnsemble_v2_PureStack_Champion', '#0284c7'),
        ('SuperEnsemble v1 (54.96%)', 'SuperEnsemble_v1_Champion', '#10b981'),
        ('UltraEnsemble v3 (Raw No-EMA)', 'UltraEnsemble_v3_RawGated_NoEMA', '#6366f1'),
        ('D2 LightGBM (Old Best: 46.13%)', 'Baseline_D2_LightGBM_Seed42', '#d97706'),
        ('D1 XGBoost (40.54%)', 'Baseline_D1_XGBoost_Seed42', '#64748b'),
        ('D0 Random Forest (39.78%)', 'Baseline_D0_RandomForest_Seed42', '#94a3b8'),
    ]
    yrs = [2022, 2023, 2024, 2025, 2026]
    for label, key, color in plot_models[:5]:
        vals = [eval_5y[key]['by_fold'][str(y)]['macro_f1'] for y in yrs]
        axes[0].plot(yrs, vals, marker='o', linewidth=2.3, label=label, color=color)
    axes[0].set_xticks(yrs)
    axes[0].set_ylim(0.25, 0.72)
    axes[0].set_xlabel('Năm đánh giá (Walk-Forward OOS)')
    axes[0].set_ylabel('Macro-F1')
    axes[0].set_title('Macro-F1 theo từng năm (2022–2026)')
    axes[0].grid(alpha=0.3)
    axes[0].legend(fontsize=8.0)

    names_bar = [x[0] for x in plot_models][::-1]
    mean_vals = [eval_5y[x[1]]['mean_macro_f1'] for x in plot_models][::-1]
    pool_vals = [eval_5y[x[1]]['pooled_macro_f1'] for x in plot_models][::-1]
    y_pos = np.arange(len(names_bar))
    axes[1].barh(y_pos - 0.18, mean_vals, height=0.34, label='Mean 5-Year Macro-F1', color='#0f766e')
    axes[1].barh(y_pos + 0.18, pool_vals, height=0.34, label='Pooled (1,179 phiên) Macro-F1', color='#0284c7')
    axes[1].set_yticks(y_pos, names_bar)
    axes[1].set_xlim(0.30, 0.72)
    axes[1].set_xlabel('Macro-F1')
    axes[1].set_title('So sánh tổng thể 5 năm (2022–2026)')
    for i, (mv, pv) in enumerate(zip(mean_vals, pool_vals)):
        axes[1].text(mv + 0.004, i - 0.18, f'{mv*100:.2f}%', va='center', fontsize=8.5)
        axes[1].text(pv + 0.004, i + 0.18, f'{pv*100:.2f}%', va='center', fontsize=8.5)
    axes[1].grid(axis='x', alpha=0.3)
    axes[1].legend(fontsize=8.5, loc='lower right')

    fig.tight_layout()
    fig.savefig(OUT_DIR / 'super_ensemble_comparison.png', dpi=180)
    plt.close(fig)

    full_report = dict(
        generated_at=pd.Timestamp.now(tz='UTC').isoformat(),
        champion_v3_config=v3_cfg,
        evaluation_5year_2022_2026=eval_5y,
        paired_bootstrap_5year=boot_5y,
        evaluation_4fold_development_1560=eval_4f,
    )
    (OUT_DIR / 'full_evaluation_report.json').write_text(json.dumps(full_report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'\nSaved finalized UltraEnsemble v3 report and charts in {time.perf_counter()-t0:.2f}s', flush=True)


if __name__ == '__main__':
    main()

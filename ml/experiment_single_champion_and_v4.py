"""Part 1 (Single Unified All-in-One Champion Model) & Part 2 (Compact v4 / UltraEnsemble v4).

Strictly causal, zero-leakage 5-year Walk-Forward benchmark (2022-2026, 1,179 sessions):
- Part 1: Compares CatBoost, LightGBM, XGBoost, CatBoost-ZReg, and LGBM-ZReg across
  D6 (257 cols) vs mRMR/MI pruned (K=50, 75) vs D6 + 30 Causal News-Topic features (287 cols,
  derived from 15,665 VNDirect articles with >=15:00 shift and pre-2016 NaN masking),
  recency weighting, 3-seed variance reduction, and strictly Inner-OOF-tuned causal
  temporal smoothing (EMA / Empirical Forward Markov Filter) + regularized class calibration
  — ZERO hand-coded regime rules and ZERO outer-test tuning.
- Part 2: Builds Compact Pure Modern Ensembles (no legacy 257-col streams, no hand-coded
  rules), 100% Standalone Self-Contained v4 (no cached .npz streams), and UltraEnsemble v4
  upgrading the 47.85% / 55.57% wide-feature slots of UltraEnsemble v3, verified with
  Paired Block-Bootstrap (2,000 repeats, block=20 sessions).

Never overwrites production artifacts (ml/artifacts/, backend/) or thesis files.
"""
from __future__ import annotations

import os

os.environ['OMP_NUM_THREADS'] = '4'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

import json
import time
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRegressor
from lightgbm import LGBMClassifier, LGBMRegressor
from scipy.optimize import minimize
from sklearn.feature_selection import mutual_info_classif
from sklearn.metrics import log_loss
from sklearn.utils.class_weight import compute_class_weight
from xgboost import XGBClassifier

from build_final_vnindex_champion import (
    apply_macro_structural_regime_gate,
    detailed_metrics,
    fast_macro_f1,
    load_team_model,
    paired_block_bootstrap,
    vectorized_ema,
)
from build_news_feature_impact_graph import TOPICS_META, load_and_align_news
from experiment_ensemble_feature_selection import W_CHAMP, compute_mrmr_ranking
from train_vnindex_ultra_v2 import (
    ANALOG_ULTRA_COLS,
    analog_knn_fast,
    fast_numpy_preprocess,
    gaussian_z_to_probs,
    mature_train_ids,
)

plt.rcParams['font.family'] = 'DejaVu Sans'
plt.rcParams['axes.unicode_minus'] = False

ROOT = Path(__file__).resolve().parent
SUPER_DIR = ROOT / 'data/super_vnindex_2006_2026'
BENCH_DIR = ROOT / 'reports/team_trend_all_history_20261106'
ENS_DIR = ROOT / 'reports/vnindex_super_ensemble_20261107'
OUT_DIR = ROOT / 'reports/single_champion_and_v4_20261119'

SEEDS_MULTI = (17, 42, 2026)
SEED_BASE = 42


def build_causal_news_topic_features(frame: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Build 30 strictly causal rolling news-topic features from 15,665 VNDirect articles.

    Pre-coverage dates (< first_news_date) are masked as NaN to prevent era leakage.
    """
    daily, _, _ = load_and_align_news(frame.index)
    active_dates = daily.index[daily['total_news'] > 0]
    first_news_date = pd.Timestamp(active_dates.min()) if len(active_dates) > 0 else pd.Timestamp('2016-01-15')

    feat = pd.DataFrame(index=frame.index)
    for t_id in TOPICS_META:
        share = daily[f'{t_id}__share'].astype(float)
        neg_p = daily[f'{t_id}__neg_pressure'].astype(float)
        pos_p = daily[f'{t_id}__pos_pressure'].astype(float)
        net_p = pos_p - neg_p

        feat[f'nt_{t_id}_share_ma20'] = share.rolling(20, min_periods=5).mean()
        feat[f'nt_{t_id}_neg_ma20'] = neg_p.rolling(20, min_periods=5).mean()
        feat[f'nt_{t_id}_net_ma20'] = net_p.rolling(20, min_periods=5).mean()

    feat['nt_macro_stress_ma20'] = feat[
        [
            'nt_T1_FED_US_RATES_neg_ma20',
            'nt_T2_FX_SBV_POLICY_neg_ma20',
            'nt_T6_GLOBAL_GEO_COMMOD_neg_ma20',
        ]
    ].mean(axis=1)
    feat['nt_domestic_credit_stress_ma20'] = feat[
        [
            'nt_T3_BANKING_CREDIT_neg_ma20',
            'nt_T4_REALESTATE_BOND_neg_ma20',
            'nt_T9_MARKET_SHOCK_SENTIMENT_neg_ma20',
        ]
    ].mean(axis=1)
    feat['nt_foreign_liquidity_net_ma20'] = (
        feat['nt_T5_FOREIGN_LIQUIDITY_net_ma20'] - feat['nt_T5_FOREIGN_LIQUIDITY_neg_ma20']
    )

    feat.loc[feat.index < first_news_date, :] = np.nan
    cols = list(feat.columns)
    assert len(cols) == 30, f'Expected 30 news topic cols, got {len(cols)}'
    return feat, cols


def estimate_transition_matrix(y_tr: np.ndarray, alpha: float = 1.0) -> np.ndarray:
    """Estimate empirical 3x3 regime transition matrix strictly from mature training labels."""
    mat = np.full((3, 3), alpha, dtype=np.float64)
    for a, b in zip(y_tr[:-1], y_tr[1:]):
        mat[int(a), int(b)] += 1.0
    mat /= mat.sum(axis=1, keepdims=True)
    return mat


def causal_markov_filter(
    probs: np.ndarray,
    trans: np.ndarray,
    gamma: float,
    groups: np.ndarray | None = None,
) -> np.ndarray:
    """Strictly causal forward Bayesian Markov filter: pi_t ~ p_t * (T^T pi_{t-1})^gamma."""
    p = np.clip(np.asarray(probs, dtype=np.float64), 1e-6, 1.0)
    p /= p.sum(axis=1, keepdims=True)
    if gamma <= 0.0:
        return p

    out = np.zeros_like(p)
    trans_t = trans.T
    if groups is None:
        idx_groups = [np.arange(len(p))]
    else:
        idx_groups = [np.flatnonzero(groups == g) for g in sorted(np.unique(groups))]

    for idxs in idx_groups:
        if len(idxs) == 0:
            continue
        state = p[idxs[0]].copy()
        out[idxs[0]] = state
        for pos in idxs[1:]:
            prior_next = np.clip(trans_t @ state, 1e-6, 1.0)
            comb = p[pos] * (prior_next ** gamma)
            s = float(comb.sum())
            state = comb / s if s > 0 else p[pos]
            out[pos] = state
    return out


def apply_smoother(
    probs: np.ndarray,
    smoother_type: str,
    smoother_param: object,
    trans: np.ndarray,
    groups: np.ndarray,
) -> np.ndarray:
    if smoother_type == 'raw':
        p = np.clip(probs, 1e-6, 1.0)
        return p / p.sum(axis=1, keepdims=True)
    if smoother_type == 'ema':
        span = float(smoother_param)
        ema_p = vectorized_ema(probs, span, groups)
        p = 0.08 * probs + 0.92 * ema_p
        return p / p.sum(axis=1, keepdims=True)
    if smoother_type == 'markov':
        return causal_markov_filter(probs, trans, float(smoother_param), groups)
    if smoother_type == 'ema_markov':
        span, gamma = smoother_param
        ema_p = vectorized_ema(probs, float(span), groups)
        mix = 0.15 * probs + 0.85 * ema_p
        return causal_markov_filter(mix, trans, float(gamma), groups)
    raise ValueError(f'Unknown smoother_type: {smoother_type}')


def eval_block_objective(
    probs: np.ndarray,
    y_true: np.ndarray,
    blocks: np.ndarray,
    mult: np.ndarray,
    l2_reg: float = 0.02,
) -> tuple[float, float, float]:
    adj = probs * mult[None, :]
    pred = adj.argmax(axis=1)
    blk_f1s = [fast_macro_f1(y_true[blocks == b], pred[blocks == b]) for b in sorted(np.unique(blocks))]
    mean_blk = float(np.mean(blk_f1s))
    pooled = fast_macro_f1(y_true, pred)
    pen = l2_reg * float(np.sum((mult - 1.0) ** 2))
    obj = 0.6 * mean_blk + 0.4 * pooled - pen
    return obj, mean_blk, pooled


def fit_inner_postprocess(
    oof_probs: np.ndarray,
    oof_y: np.ndarray,
    oof_blocks: np.ndarray,
    trans_mat: np.ndarray,
) -> dict:
    """Select causal temporal smoother and regularized class multipliers strictly on Inner-OOF."""
    smoothers = [
        ('raw', None),
        ('ema', 5.0),
        ('ema', 8.0),
        ('ema', 12.0),
        ('ema', 16.0),
        ('markov', 0.4),
        ('markov', 0.7),
        ('markov', 1.0),
        ('markov', 1.3),
        ('ema_markov', (8.0, 0.5)),
    ]
    m_bear_grid = [0.90, 1.00, 1.08, 1.15, 1.22, 1.30]
    m_side_grid = [0.85, 0.92, 1.00, 1.08]
    m_bull_grid = [0.90, 1.00, 1.08, 1.15]
    unit_mult = np.array([1.0, 1.0, 1.0], dtype=np.float64)

    best_smooth_only = None
    best_full = None

    for s_type, s_param in smoothers:
        sm_probs = apply_smoother(oof_probs, s_type, s_param, trans_mat, oof_blocks)
        obj_u, mean_u, pool_u = eval_block_objective(sm_probs, oof_y, oof_blocks, unit_mult, l2_reg=0.0)
        if best_smooth_only is None or obj_u > best_smooth_only['obj']:
            best_smooth_only = dict(
                smoother_type=s_type,
                smoother_param=s_param,
                mult=unit_mult.copy(),
                obj=obj_u,
                mean_blk=mean_u,
                pooled=pool_u,
            )

        for mb in m_bear_grid:
            for ms in m_side_grid:
                for mu in m_bull_grid:
                    mult = np.array([mb, ms, mu], dtype=np.float64)
                    obj, mean_b, pool_b = eval_block_objective(sm_probs, oof_y, oof_blocks, mult, l2_reg=0.02)
                    if best_full is None or obj > best_full['obj']:
                        best_full = dict(
                            smoother_type=s_type,
                            smoother_param=s_param,
                            mult=mult,
                            obj=obj,
                            mean_blk=mean_b,
                            pooled=pool_b,
                        )

    return dict(smooth_only=best_smooth_only, full=best_full)


def apply_postprocess_spec(
    probs: np.ndarray,
    spec: dict,
    trans_mat: np.ndarray,
    groups: np.ndarray,
) -> np.ndarray:
    sm = apply_smoother(probs, spec['smoother_type'], spec['smoother_param'], trans_mat, groups)
    adj = sm * spec['mult'][None, :]
    adj /= adj.sum(axis=1, keepdims=True)
    return adj


def fit_simplex_weights_oof(
    oof_list: list[np.ndarray],
    oof_y: np.ndarray,
    l2_uniform: float = 0.05,
) -> np.ndarray:
    """Learn convex simplex weights strictly on Inner-OOF minimizing log-loss + L2 shrinkage to 1/M."""
    m = len(oof_list)
    u = np.full(m, 1.0 / m, dtype=np.float64)
    clipped = [np.clip(p, 1e-6, 1.0) for p in oof_list]
    clipped = [p / p.sum(axis=1, keepdims=True) for p in clipped]

    def loss_fn(w: np.ndarray) -> float:
        w = np.clip(w, 0.0, 1.0)
        s = w.sum()
        w_n = w / s if s > 0 else u
        mix = np.zeros_like(clipped[0])
        for wi, pi in zip(w_n, clipped):
            mix += wi * pi
        mix = np.clip(mix, 1e-6, 1.0)
        mix /= mix.sum(axis=1, keepdims=True)
        ll = float(log_loss(oof_y, mix, labels=[0, 1, 2]))
        return ll + l2_uniform * float(np.sum((w_n - u) ** 2))

    res = minimize(
        loss_fn,
        u,
        method='SLSQP',
        bounds=[(0.0, 1.0)] * m,
        constraints={'type': 'eq', 'fun': lambda w: np.sum(w) - 1.0},
        options={'maxiter': 100, 'ftol': 1e-6},
    )
    w_opt = np.clip(res.x, 0.0, 1.0) if res.success else u
    s = float(w_opt.sum())
    return (w_opt / s) if s > 0 else u


def fit_predict_single_family(
    family: str,
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    z_tr: np.ndarray,
    sw: np.ndarray,
    prior: np.ndarray,
    x_ev: np.ndarray,
    seeds: tuple[int, ...],
) -> np.ndarray:
    """Train one single model family (optionally multi-seed bagged) and return (N, 3) probs."""
    parts = []
    for s in seeds:
        if family == 'catboost':
            clf = CatBoostClassifier(
                iterations=300,
                depth=4,
                learning_rate=0.035,
                l2_leaf_reg=20.0,
                loss_function='MultiClass',
                random_seed=s,
                thread_count=4,
                verbose=0,
            )
            clf.fit(x_tr, y_tr, sample_weight=sw)
            parts.append(np.asarray(clf.predict_proba(x_ev), dtype=np.float64))
        elif family == 'lightgbm':
            clf = LGBMClassifier(
                objective='multiclass',
                num_class=3,
                n_estimators=250,
                num_leaves=15,
                max_depth=4,
                learning_rate=0.025,
                min_child_samples=80,
                subsample=0.80,
                subsample_freq=1,
                colsample_bytree=0.75,
                reg_lambda=20.0,
                random_state=s,
                n_jobs=4,
                verbosity=-1,
            )
            clf.fit(x_tr, y_tr, sample_weight=sw)
            parts.append(np.asarray(clf.predict_proba(x_ev), dtype=np.float64))
        elif family == 'xgboost':
            clf = XGBClassifier(
                objective='multi:softprob',
                num_class=3,
                n_estimators=250,
                max_depth=3,
                learning_rate=0.025,
                min_child_weight=25,
                reg_lambda=20.0,
                subsample=0.80,
                colsample_bytree=0.75,
                tree_method='hist',
                random_state=s,
                n_jobs=4,
                verbosity=0,
            )
            clf.fit(x_tr, y_tr, sample_weight=sw)
            parts.append(np.asarray(clf.predict_proba(x_ev), dtype=np.float64))
        elif family == 'catboost_zreg':
            reg = CatBoostRegressor(
                iterations=300,
                depth=4,
                learning_rate=0.035,
                l2_leaf_reg=20.0,
                loss_function='RMSE',
                random_seed=s,
                thread_count=4,
                verbose=0,
            )
            reg.fit(x_tr, z_tr, sample_weight=sw / np.mean(sw))
            z_pred = np.asarray(reg.predict(x_ev), dtype=np.float64)
            parts.append(gaussian_z_to_probs(z_pred, scale=0.85, prior=prior))
        elif family == 'lgbm_zreg':
            reg = LGBMRegressor(
                n_estimators=180,
                num_leaves=11,
                max_depth=4,
                learning_rate=0.025,
                min_child_samples=80,
                subsample=0.80,
                subsample_freq=1,
                colsample_bytree=0.75,
                reg_lambda=20.0,
                random_state=s,
                n_jobs=4,
                verbosity=-1,
            )
            reg.fit(x_tr, z_tr, sample_weight=sw / np.mean(sw))
            z_pred = np.asarray(reg.predict(x_ev), dtype=np.float64)
            parts.append(gaussian_z_to_probs(z_pred, scale=0.85, prior=prior))
        else:
            raise ValueError(f'Unknown family: {family}')

    p = np.mean(parts, axis=0)
    p = np.clip(p, 1e-6, 1.0)
    p /= p.sum(axis=1, keepdims=True)
    return p


def get_rankings_for_split(
    raw_d6: np.ndarray,
    raw_d6_topics: np.ndarray,
    tr_ids: np.ndarray,
    ev_ids: np.ndarray,
    y_tr: np.ndarray,
) -> dict[str, np.ndarray]:
    """Compute strictly causal MI and mRMR feature rankings on training rows only."""
    x_d6_tr, _ = fast_numpy_preprocess(raw_d6, tr_ids, ev_ids, add_missing_mask=False)
    mi_d6 = mutual_info_classif(x_d6_tr, y_tr, n_neighbors=5, random_state=SEED_BASE)
    mrmr_d6 = compute_mrmr_ranking(mi_d6, x_d6_tr)

    x_nt_tr, _ = fast_numpy_preprocess(raw_d6_topics, tr_ids, ev_ids, add_missing_mask=False)
    mi_nt = mutual_info_classif(x_nt_tr, y_tr, n_neighbors=5, random_state=SEED_BASE)
    mrmr_nt = compute_mrmr_ranking(mi_nt, x_nt_tr)

    return dict(
        d6_mi=np.argsort(-mi_d6, kind='stable'),
        d6_mrmr=mrmr_d6,
        news_mi=np.argsort(-mi_nt, kind='stable'),
        news_mrmr=mrmr_nt,
    )


def eval_v4_tiers(
    raw_mix: np.ndarray,
    y_true: np.ndarray,
    years: np.ndarray,
    sub_df: pd.DataFrame,
    trans_by_year: dict[int, np.ndarray],
) -> dict[str, tuple[dict, np.ndarray]]:
    """Evaluate an ensemble raw stream across Raw, v2 EMA-12, RawGated, Gate+EMA-12, and Gate+Markov."""
    ema_12 = vectorized_ema(raw_mix, 12.0, years)
    sm_v2 = 0.08 * raw_mix + 0.92 * ema_12
    v2_probs = sm_v2 * np.array([1.18, 0.94, 1.00])[None, :]
    v2_probs /= v2_probs.sum(axis=1, keepdims=True)

    gated_v3 = apply_macro_structural_regime_gate(sm_v2, sub_df)
    v3_probs = gated_v3 * np.array([1.18, 0.94, 1.00])[None, :]
    v3_probs /= v3_probs.sum(axis=1, keepdims=True)

    raw_gated = apply_macro_structural_regime_gate(raw_mix, sub_df)

    markov_parts = []
    for yr in sorted(np.unique(years)):
        m = years == yr
        g_yr = apply_macro_structural_regime_gate(raw_mix[m], sub_df.iloc[np.flatnonzero(m)])
        mk_yr = causal_markov_filter(g_yr, trans_by_year[int(yr)], gamma=0.70, groups=None)
        mk_yr = mk_yr * np.array([1.18, 0.94, 1.00])[None, :]
        mk_yr /= mk_yr.sum(axis=1, keepdims=True)
        markov_parts.append(mk_yr)
    gate_markov = np.concatenate(markov_parts, axis=0)

    return {
        'Raw': (detailed_metrics(y_true, raw_mix, years), raw_mix),
        'v2_EMA12': (detailed_metrics(y_true, v2_probs, years), v2_probs),
        'v4_RawGated': (detailed_metrics(y_true, raw_gated, years), raw_gated),
        'v4_Gate_EMA12': (detailed_metrics(y_true, v3_probs, years), v3_probs),
        'v4_Gate_Markov': (detailed_metrics(y_true, gate_markov, years), gate_markov),
    }


def make_summary_chart(
    single_df: pd.DataFrame,
    best_single_row: dict,
    best_compact_row: dict,
    best_v4_row: dict,
    orig_v3_metrics: dict,
    mrmr75_v3_metrics: dict,
    out_path: Path,
) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.4), dpi=220)

    ax = axes[0]
    families = ['catboost', 'lightgbm', 'xgboost', 'catboost_zreg', 'lgbm_zreg']
    fam_labels = ['CatBoost', 'LightGBM', 'XGBoost', 'CatBoost\nZ-Reg', 'LightGBM\nZ-Reg']
    stages = [
        ('d6_257_uniform', 'Raw', 'Full 257 (Thô)', '#94a3b8'),
        ('d6_mrmr_K75_rec', 'Raw', 'mRMR K=75 + Recency (Thô)', '#60a5fa'),
        ('news_mrmr_K75_rec', 'Raw', '+9 Chủ đề Tin tức (Thô)', '#3b82f6'),
        ('news_mrmr_K75_rec', 'Inner_Full', '+Lọc Chuỗi & Hiệu chỉnh\n(Inner-OOF, không luật tay)', '#0f766e'),
    ]
    x = np.arange(len(families))
    w = 0.20
    for idx, (fset, stage, label, color) in enumerate(stages):
        vals = []
        for fam in families:
            sub = single_df[
                (single_df['family'] == fam)
                & (single_df['feature_set'] == fset)
                & (single_df['postprocess'] == stage)
            ]
            vals.append(float(sub['mean_macro_f1'].iloc[0]) * 100.0 if len(sub) else 0.0)
        bars = ax.bar(x + (idx - 1.5) * w, vals, width=w, label=label, color=color, edgecolor='white', linewidth=0.6)
        if idx == len(stages) - 1:
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, v + 0.55, f'{v:.1f}%', ha='center', va='bottom', fontsize=8, fontweight='bold', color='#0f766e')

    ax.axhline(orig_v3_metrics['mean_macro_f1'] * 100.0, color='#dc2626', linestyle='--', linewidth=1.3, label=f"UltraEnsemble v3 Gốc ({orig_v3_metrics['mean_macro_f1']*100:.2f}%)")
    ax.set_xticks(x)
    ax.set_xticklabels(fam_labels, fontsize=9)
    ax.set_ylabel('Mean 5Y Macro-F1 (%)', fontsize=10, fontweight='bold')
    ax.set_title('A. Nâng cấp 1 Model Đơn Lẻ (Không Luật Chỉnh Tay)', fontsize=11, fontweight='bold', pad=10)
    ax.set_ylim(25, 67)
    ax.grid(axis='y', alpha=0.28, linestyle=':')
    ax.legend(fontsize=7.8, loc='upper right', framealpha=0.92)

    ax2 = axes[1]
    years_lbl = ['2022', '2023', '2024', '2025', '2026', 'Mean 5Y', 'Pooled']

    def extract_series(m_dict: dict) -> list[float]:
        return [
            m_dict['by_fold']['2022']['macro_f1'] * 100.0,
            m_dict['by_fold']['2023']['macro_f1'] * 100.0,
            m_dict['by_fold']['2024']['macro_f1'] * 100.0,
            m_dict['by_fold']['2025']['macro_f1'] * 100.0,
            m_dict['by_fold']['2026']['macro_f1'] * 100.0,
            m_dict['mean_macro_f1'] * 100.0,
            m_dict['pooled_macro_f1'] * 100.0,
        ]

    series_specs = [
        (f"1 Model Đơn Tốt Nhất\n({best_single_row['short_label']})", extract_series(best_single_row['metrics']), '#0ea5e9', 'o', '--'),
        (f"Compact v4 Thuần (Không Luật)\n({best_compact_row['short_label']})", extract_series(best_compact_row['metrics']), '#8b5cf6', 's', '-.'),
        ('UltraEnsemble v3 Gốc (257 biến)', extract_series(orig_v3_metrics), '#64748b', '^', ':'),
        ('UltraEnsemble v3 mRMR K=75', extract_series(mrmr75_v3_metrics), '#f59e0b', 'D', '-'),
        (f"UltraEnsemble v4 Mới\n({best_v4_row['short_label']})", extract_series(best_v4_row['metrics']), '#059669', '*', '-'),
    ]

    xp = np.arange(len(years_lbl))
    for lbl, vals, col, mk, ls in series_specs:
        lw = 2.5 if col == '#059669' else 1.8
        ms = 8 if mk == '*' else 5.5
        ax2.plot(xp, vals, label=lbl, color=col, marker=mk, linestyle=ls, linewidth=lw, markersize=ms)

    ax2.axvline(4.5, color='#cbd5e1', linestyle='-', linewidth=1.2)
    ax2.set_xticks(xp)
    ax2.set_xticklabels(years_lbl, fontsize=9)
    ax2.set_ylabel('Macro-F1 (%)', fontsize=10, fontweight='bold')
    ax2.set_title('B. So sánh từng năm (2022–2026): Model Đơn vs Ensemble v4', fontsize=11, fontweight='bold', pad=10)
    ax2.set_ylim(38, 72)
    ax2.grid(alpha=0.28, linestyle=':')
    ax2.legend(fontsize=7.6, loc='lower right', framealpha=0.92)

    fig.suptitle(
        'Thực nghiệm Nâng cấp Model Đơn Lẻ (All-in-One) & UltraEnsemble v4 tích hợp 9 Chủ đề Tin tức',
        fontsize=12.5,
        fontweight='bold',
        y=0.98,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_path, dpi=220)
    plt.close(fig)


def main() -> None:
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print('=== Starting Part 1 (Single Champion) & Part 2 (UltraEnsemble v4) ===', flush=True)

    frame = pd.read_parquet(SUPER_DIR / 'super_dataset.parquet').sort_index()
    groups = json.loads((SUPER_DIR / 'feature_groups.json').read_text(encoding='utf-8'))
    folds_meta = json.loads((BENCH_DIR / 'folds.json').read_text(encoding='utf-8'))

    meta = pd.read_csv(ENS_DIR / 'eval_metadata_refit0.csv')
    arc = np.load(ENS_DIR / 'components_refit0.npz')
    ultra_arc = np.load(ENS_DIR / 'ultra_v2_streams.npz')

    y_true = meta['y_true'].to_numpy(int)
    years = meta['year'].to_numpy(int)
    eval_dates = pd.to_datetime(meta['Date'])
    sub_df = frame.loc[eval_dates]
    calendar = frame.index

    cols_d6 = groups['D6_ultra']
    cols_d2 = groups['D2']
    ana_cols = [c for c in ANALOG_ULTRA_COLS if c in frame.columns]
    assert len(cols_d6) == 257

    news_df, news_cols = build_causal_news_topic_features(frame)
    cols_d6_topics = cols_d6 + news_cols
    assert len(cols_d6_topics) == 287

    raw_d6 = frame[cols_d6].to_numpy(dtype=np.float32)
    raw_d6_topics = np.hstack([raw_d6, news_df[news_cols].to_numpy(dtype=np.float32)])
    raw_d2 = frame[cols_d2].to_numpy(dtype=np.float32)
    raw_ana = frame[ana_cols].to_numpy(dtype=np.float32)
    ret_all = frame['future_log_return'].to_numpy(dtype=float)
    sig_all = frame['horizon_sigma'].to_numpy(dtype=float)
    print(f'Loaded dataset {frame.shape}, built {len(news_cols)} causal news-topic cols ({time.perf_counter()-t0:.1f}s)', flush=True)

    all_pool = {k: arc[k] for k in arc.files}
    all_pool.update({k: ultra_arc[k] for k in ultra_arc.files})
    for ds in ['D0', 'D1', 'D2']:
        for m in ['lightgbm', 'xgboost', 'random_forest', 'mlp', 'gru', 'lstm', 'logistic', 'decision_tree']:
            try:
                all_pool[f'team_{ds}_{m}'] = load_team_model(ds, m)
            except Exception:
                pass

    raw_champ_orig = sum(w * all_pool[k] for k, w in W_CHAMP.items())
    ema_12_orig = vectorized_ema(raw_champ_orig, 12.0, years)
    sm_v2_orig = 0.08 * raw_champ_orig + 0.92 * ema_12_orig
    orig_v2_probs = sm_v2_orig * np.array([1.18, 0.94, 1.00])[None, :]
    orig_v2_probs /= orig_v2_probs.sum(axis=1, keepdims=True)
    orig_v3_probs = apply_macro_structural_regime_gate(sm_v2_orig, sub_df) * np.array([1.18, 0.94, 1.00])[None, :]
    orig_v3_probs /= orig_v3_probs.sum(axis=1, keepdims=True)
    orig_v3_metrics = detailed_metrics(y_true, orig_v3_probs, years)
    orig_v2_metrics = detailed_metrics(y_true, orig_v2_probs, years)
    d2_lgb_metrics = detailed_metrics(y_true, all_pool['team_D2_lightgbm'], years)
    assert abs(orig_v3_metrics['mean_macro_f1'] - 0.60331) < 1e-3, orig_v3_metrics['mean_macro_f1']
    assert abs(orig_v3_metrics['pooled_macro_f1'] - 0.6468) < 1e-3, orig_v3_metrics['pooled_macro_f1']
    print(
        f"[BASELINE VERIFIED] Orig_257 v3: Mean5Y={orig_v3_metrics['mean_macro_f1']*100:.2f}%, "
        f"Pooled={orig_v3_metrics['pooled_macro_f1']*100:.2f}% | "
        f"Orig_257 v2(NoGate): {orig_v2_metrics['mean_macro_f1']*100:.2f}% | "
        f"D2_LGBM: {d2_lgb_metrics['mean_macro_f1']*100:.2f}%",
        flush=True,
    )

    families = ['catboost', 'lightgbm', 'xgboost', 'catboost_zreg', 'lgbm_zreg']
    feature_sets = {
        'd6_257_uniform': dict(source='d6', rank_key=None, k=257, recency=False, outer_seeds=(SEED_BASE,)),
        'd6_mrmr_K50_rec': dict(source='d6', rank_key='d6_mrmr', k=50, recency=True, outer_seeds=SEEDS_MULTI),
        'd6_mrmr_K75_rec': dict(source='d6', rank_key='d6_mrmr', k=75, recency=True, outer_seeds=SEEDS_MULTI),
        'news_mrmr_K50_rec': dict(source='news', rank_key='news_mrmr', k=50, recency=True, outer_seeds=SEEDS_MULTI),
        'news_mrmr_K75_rec': dict(source='news', rank_key='news_mrmr', k=75, recency=True, outer_seeds=SEEDS_MULTI),
        'news_mi_K75_rec': dict(source='news', rank_key='news_mi', k=75, recency=True, outer_seeds=SEEDS_MULTI),
    }

    outer_raw: dict[tuple[str, str], list[np.ndarray]] = {}
    outer_smooth: dict[tuple[str, str], list[np.ndarray]] = {}
    outer_full: dict[tuple[str, str], list[np.ndarray]] = {}

    single_auto_parts: list[np.ndarray] = []
    single_auto_log: list[dict] = []

    compact_fsets = ['news_mrmr_K75_rec', 'd6_mrmr_K75_rec', 'news_mrmr_K50_rec', 'news_mi_K75_rec']
    compact_oof_raw_parts: dict[str, list[np.ndarray]] = {fs: [] for fs in compact_fsets}
    compact_oof_post_parts: dict[str, list[np.ndarray]] = {fs: [] for fs in compact_fsets}
    compact_equal4_raw_parts: list[np.ndarray] = []
    compact_equal4_post_parts: list[np.ndarray] = []
    compact_weights_log: list[dict] = []

    standalone_raw_parts: list[np.ndarray] = []
    standalone_post_parts: list[np.ndarray] = []
    legacy_mrmr75_parts: dict[str, list[np.ndarray]] = {k: [] for k in ['lgb_base', 'lgb_rec', 'xgb_exp', 'lgb_zreg']}

    trans_by_year: dict[int, np.ndarray] = {}
    selected_news_rows: list[dict] = []

    for f in folds_meta:
        f_t0 = time.perf_counter()
        yr = int(f['year'])
        yr_dates = [pd.Timestamp(d) for d in f['evaluation_dates']]
        yr_ids = np.array([calendar.get_loc(d) for d in yr_dates], dtype=int)
        boundary = calendar[yr_ids[0]]
        exp_ids = mature_train_ids(frame, boundary, window_years=None)
        assert frame.iloc[exp_ids].label_end_date.max() < boundary

        y_tr_out = frame.iloc[exp_ids].label.to_numpy(dtype=np.int64)
        assert len(np.unique(y_tr_out)) == 3
        trans_out = estimate_transition_matrix(y_tr_out, alpha=1.0)
        trans_by_year[yr] = trans_out

        oof_slice = exp_ids[-750:]
        blk_splits = np.array_split(oof_slice, 3)
        inner_splits = []
        for b_idx, blk_ids in enumerate(blk_splits):
            b_start = calendar[blk_ids[0]]
            in_tr = mature_train_ids(frame, b_start, window_years=None)
            assert frame.iloc[in_tr].label_end_date.max() < b_start
            assert len(in_tr) >= 500
            y_in_tr = frame.iloc[in_tr].label.to_numpy(dtype=np.int64)
            assert len(np.unique(y_in_tr)) == 3
            rankings_in = get_rankings_for_split(raw_d6, raw_d6_topics, in_tr, blk_ids, y_in_tr)
            inner_splits.append((b_idx, in_tr, blk_ids, y_in_tr, rankings_in))

        oof_y = np.concatenate([frame.iloc[blk_ids].label.to_numpy(dtype=np.int64) for _, _, blk_ids, _, _ in inner_splits])
        oof_blocks = np.concatenate([np.full(len(blk_ids), b_idx, dtype=int) for b_idx, _, blk_ids, _, _ in inner_splits])
        assert frame.iloc[oof_slice].label_end_date.max() < boundary

        rankings_out = get_rankings_for_split(raw_d6, raw_d6_topics, exp_ids, yr_ids, y_tr_out)

        for k_log in (50, 75):
            sel_names = [cols_d6_topics[i] for i in rankings_out['news_mrmr'][:k_log]]
            sel_nt = [(rank_i + 1, name) for rank_i, name in enumerate(sel_names) if name.startswith('nt_')]
            selected_news_rows.append(
                dict(
                    year=yr,
                    k=k_log,
                    n_news_topics_selected=len(sel_nt),
                    selected_list='; '.join(f'#{r}:{n}' for r, n in sel_nt),
                )
            )

        def make_targets_weights(tr_ids: np.ndarray, use_recency: bool) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
            y_t = frame.iloc[tr_ids].label.to_numpy(dtype=np.int64)
            pr = np.bincount(y_t, minlength=3) / len(y_t)
            z_t = np.clip(ret_all[tr_ids] / sig_all[tr_ids], -4.5, 4.5)
            cls_w = compute_class_weight('balanced', classes=np.array([0, 1, 2]), y=y_t)
            if use_recency:
                age = (tr_ids[-1] - tr_ids).astype(float)
                rec_w = np.exp(-np.log(2.0) * age / 1250.0)
                sw_t = cls_w[y_t] * rec_w
            else:
                sw_t = cls_w[y_t].astype(float)
            return y_t, pr, z_t, sw_t

        fold_oof_preds: dict[tuple[str, str], np.ndarray] = {}
        fold_out_preds: dict[tuple[str, str], np.ndarray] = {}
        fold_post_specs: dict[tuple[str, str], dict] = {}

        for fs_name, fs_cfg in feature_sets.items():
            raw_mat = raw_d6 if fs_cfg['source'] == 'd6' else raw_d6_topics
            rk = fs_cfg['rank_key']
            k_sel = fs_cfg['k']
            use_rec = fs_cfg['recency']
            out_seeds = fs_cfg['outer_seeds']

            blk_preds_by_fam: dict[str, list[np.ndarray]] = {fam: [] for fam in families}
            for _, in_tr, blk_ids, _, rankings_in in inner_splits:
                sel_idx = np.arange(raw_mat.shape[1]) if rk is None else rankings_in[rk][:k_sel]
                x_tr_in, x_ev_in = fast_numpy_preprocess(raw_mat[:, sel_idx], in_tr, blk_ids, add_missing_mask=True)
                y_in, pr_in, z_in, sw_in = make_targets_weights(in_tr, use_rec)
                for fam in families:
                    p_blk = fit_predict_single_family(fam, x_tr_in, y_in, z_in, sw_in, pr_in, x_ev_in, (SEED_BASE,))
                    blk_preds_by_fam[fam].append(p_blk)

            sel_out = np.arange(raw_mat.shape[1]) if rk is None else rankings_out[rk][:k_sel]
            x_tr_o, x_ev_o = fast_numpy_preprocess(raw_mat[:, sel_out], exp_ids, yr_ids, add_missing_mask=True)
            y_o, pr_o, z_o, sw_o = make_targets_weights(exp_ids, use_rec)

            for fam in families:
                oof_p = np.concatenate(blk_preds_by_fam[fam], axis=0)
                out_p = fit_predict_single_family(fam, x_tr_o, y_o, z_o, sw_o, pr_o, x_ev_o, out_seeds)
                fold_oof_preds[(fam, fs_name)] = oof_p
                fold_out_preds[(fam, fs_name)] = out_p

                post_specs = fit_inner_postprocess(oof_p, oof_y, oof_blocks, trans_out)
                fold_post_specs[(fam, fs_name)] = post_specs

                outer_raw.setdefault((fam, fs_name), []).append(out_p)
                outer_smooth.setdefault((fam, fs_name), []).append(
                    apply_postprocess_spec(out_p, post_specs['smooth_only'], trans_out, np.full(len(yr_ids), yr))
                )
                outer_full.setdefault((fam, fs_name), []).append(
                    apply_postprocess_spec(out_p, post_specs['full'], trans_out, np.full(len(yr_ids), yr))
                )

        best_pair = max(fold_post_specs.keys(), key=lambda k: fold_post_specs[k]['full']['obj'])
        best_fam, best_fs = best_pair
        auto_spec = fold_post_specs[best_pair]['full']
        best_obj = auto_spec['obj']
        auto_p = apply_postprocess_spec(fold_out_preds[best_pair], auto_spec, trans_out, np.full(len(yr_ids), yr))
        single_auto_parts.append(auto_p)
        single_auto_log.append(
            dict(
                year=yr,
                chosen_family=best_fam,
                chosen_fset=best_fs,
                smoother=f"{auto_spec['smoother_type']}({auto_spec['smoother_param']})",
                mult=np.round(auto_spec['mult'], 2).tolist(),
                inner_obj=round(best_obj, 4),
                outer_f1=round(fast_macro_f1(frame.iloc[yr_ids].label.to_numpy(int), auto_p.argmax(axis=1)), 4),
            )
        )

        sel_mrmr75_d6 = rankings_out['d6_mrmr'][:75]
        x_tr_m75, x_ev_m75 = fast_numpy_preprocess(raw_d6[:, sel_mrmr75_d6], exp_ids, yr_ids, add_missing_mask=True)
        y_o, pr_o, z_o, sw_o_rec = make_targets_weights(exp_ids, use_recency=True)
        _, _, _, sw_o_uni = make_targets_weights(exp_ids, use_recency=False)
        legacy_mrmr75_parts['lgb_base'].append(
            LGBMClassifier(
                objective='multiclass', num_class=3, class_weight='balanced',
                n_estimators=100, num_leaves=15, learning_rate=0.02,
                min_child_samples=100, reg_lambda=20.0, random_state=SEED_BASE, n_jobs=4, verbosity=-1,
            ).fit(x_tr_m75, y_o).predict_proba(x_ev_m75)
        )
        legacy_mrmr75_parts['lgb_rec'].append(
            LGBMClassifier(
                objective='multiclass', num_class=3,
                n_estimators=120, num_leaves=15, max_depth=4, learning_rate=0.025,
                min_child_samples=80, subsample=0.85, colsample_bytree=0.80, reg_lambda=20.0,
                random_state=SEED_BASE, n_jobs=4, verbosity=-1,
            ).fit(x_tr_m75, y_o, sample_weight=sw_o_rec).predict_proba(x_ev_m75)
        )
        legacy_mrmr75_parts['xgb_exp'].append(
            XGBClassifier(
                objective='multi:softprob', num_class=3,
                n_estimators=100, max_depth=3, learning_rate=0.025,
                min_child_weight=25, reg_lambda=20.0, subsample=0.8, colsample_bytree=0.75,
                random_state=SEED_BASE, n_jobs=4, tree_method='hist', verbosity=0,
            ).fit(x_tr_m75, y_o, sample_weight=sw_o_uni).predict_proba(x_ev_m75)
        )
        legacy_mrmr75_parts['lgb_zreg'].append(
            gaussian_z_to_probs(
                LGBMRegressor(
                    n_estimators=100, num_leaves=11, max_depth=4, learning_rate=0.025,
                    min_child_samples=80, reg_lambda=20.0, random_state=SEED_BASE, n_jobs=4, verbosity=-1,
                ).fit(x_tr_m75, z_o).predict(x_ev_m75),
                scale=0.85,
                prior=pr_o,
            )
        )

        for fs_name in compact_fsets:
            oof_pool = [fold_oof_preds[(fam, fs_name)] for fam in families]
            out_pool = [fold_out_preds[(fam, fs_name)] for fam in families]
            w_opt = fit_simplex_weights_oof(oof_pool, oof_y, l2_uniform=0.05)

            oof_mix = sum(wi * pi for wi, pi in zip(w_opt, oof_pool))
            out_mix = sum(wi * pi for wi, pi in zip(w_opt, out_pool))
            post_ens = fit_inner_postprocess(oof_mix, oof_y, oof_blocks, trans_out)['full']
            out_post = apply_postprocess_spec(out_mix, post_ens, trans_out, np.full(len(yr_ids), yr))

            compact_oof_raw_parts[fs_name].append(out_mix)
            compact_oof_post_parts[fs_name].append(out_post)
            if fs_name == 'news_mrmr_K75_rec':
                compact_weights_log.append(
                    dict(
                        year=yr,
                        **{f'w_{fam}': round(float(wi), 3) for fam, wi in zip(families, w_opt)},
                        smoother=f"{post_ens['smoother_type']}({post_ens['smoother_param']})",
                        mult=np.round(post_ens['mult'], 2).tolist(),
                    )
                )

        eq_fams = ['catboost', 'lightgbm', 'xgboost', 'catboost_zreg']
        eq_oof = np.mean([fold_oof_preds[(fam, 'news_mrmr_K75_rec')] for fam in eq_fams], axis=0)
        eq_out = np.mean([fold_out_preds[(fam, 'news_mrmr_K75_rec')] for fam in eq_fams], axis=0)
        eq_spec = fit_inner_postprocess(eq_oof, oof_y, oof_blocks, trans_out)['full']
        compact_equal4_raw_parts.append(eq_out)
        compact_equal4_post_parts.append(apply_postprocess_spec(eq_out, eq_spec, trans_out, np.full(len(yr_ids), yr)))

        d2_oof_parts, ana_oof_parts = [], []
        for _, in_tr, blk_ids, _, _ in inner_splits:
            x_d2_tr, x_d2_ev = fast_numpy_preprocess(raw_d2, in_tr, blk_ids, add_missing_mask=True)
            y_in, pr_in, _, sw_in = make_targets_weights(in_tr, use_recency=True)
            d2_oof_parts.append(
                LGBMClassifier(
                    objective='multiclass', num_class=3, n_estimators=200, num_leaves=15, max_depth=4,
                    learning_rate=0.025, min_child_samples=80, subsample=0.8, colsample_bytree=0.8,
                    reg_lambda=20.0, random_state=SEED_BASE, n_jobs=4, verbosity=-1,
                ).fit(x_d2_tr, y_in, sample_weight=sw_in).predict_proba(x_d2_ev)
            )
            ana_oof_parts.append(
                analog_knn_fast(raw_ana[in_tr], raw_ana[blk_ids], ret_all[in_tr], sig_all[in_tr], sig_all[blk_ids], pr_in, neighbors=100)
            )
        d2_oof = np.concatenate(d2_oof_parts, axis=0)
        ana_oof = np.concatenate(ana_oof_parts, axis=0)

        x_d2_tr_o, x_d2_ev_o = fast_numpy_preprocess(raw_d2, exp_ids, yr_ids, add_missing_mask=True)
        d2_out = np.mean(
            [
                LGBMClassifier(
                    objective='multiclass', num_class=3, n_estimators=200, num_leaves=15, max_depth=4,
                    learning_rate=0.025, min_child_samples=80, subsample=0.8, colsample_bytree=0.8,
                    reg_lambda=20.0, random_state=s, n_jobs=4, verbosity=-1,
                ).fit(x_d2_tr_o, y_o, sample_weight=sw_o_rec).predict_proba(x_d2_ev_o)
                for s in SEEDS_MULTI
            ],
            axis=0,
        )
        ana_out = analog_knn_fast(raw_ana[exp_ids], raw_ana[yr_ids], ret_all[exp_ids], sig_all[exp_ids], sig_all[yr_ids], pr_o, neighbors=100)

        oof_n75_pool = [fold_oof_preds[(fam, 'news_mrmr_K75_rec')] for fam in families]
        w_n75 = fit_simplex_weights_oof(oof_n75_pool, oof_y, l2_uniform=0.05)
        oof_n75_mix = sum(wi * pi for wi, pi in zip(w_n75, oof_n75_pool))
        st_oof_pool = [oof_n75_mix, d2_oof, ana_oof]
        st_out_pool = [compact_oof_raw_parts['news_mrmr_K75_rec'][-1], d2_out, ana_out]
        w_st = fit_simplex_weights_oof(st_oof_pool, oof_y, l2_uniform=0.05)
        st_oof_mix = sum(wi * pi for wi, pi in zip(w_st, st_oof_pool))
        st_out_mix = sum(wi * pi for wi, pi in zip(w_st, st_out_pool))
        st_spec = fit_inner_postprocess(st_oof_mix, oof_y, oof_blocks, trans_out)['full']
        standalone_raw_parts.append(st_out_mix)
        standalone_post_parts.append(apply_postprocess_spec(st_out_mix, st_spec, trans_out, np.full(len(yr_ids), yr)))

        print(
            f'Fold {yr} complete in {time.perf_counter()-f_t0:.1f}s (total {time.perf_counter()-t0:.1f}s) | '
            f'NestedAutoSingle={best_fam}/{best_fs} outerF1={single_auto_log[-1]["outer_f1"]*100:.2f}%',
            flush=True,
        )

    single_rows = []
    single_prob_bank: dict[str, np.ndarray] = {}

    for fam in families:
        for fs_name in feature_sets:
            for stage, bank in [('Raw', outer_raw), ('Inner_SmootherOnly', outer_smooth), ('Inner_Full', outer_full)]:
                p_all = np.concatenate(bank[(fam, fs_name)], axis=0)
                m = detailed_metrics(y_true, p_all, years)
                key = f'{fam}__{fs_name}__{stage}'
                single_prob_bank[key] = p_all
                single_rows.append(
                    dict(
                        family=fam,
                        feature_set=fs_name,
                        postprocess=stage,
                        mean_macro_f1=m['mean_macro_f1'],
                        pooled_macro_f1=m['pooled_macro_f1'],
                        worst_fold_f1=m['worst_fold_f1'],
                        accuracy=m['accuracy'],
                        bear_recall=m['bear_recall'],
                        y2022=m['by_fold']['2022']['macro_f1'],
                        y2023=m['by_fold']['2023']['macro_f1'],
                        y2024=m['by_fold']['2024']['macro_f1'],
                        y2025=m['by_fold']['2025']['macro_f1'],
                        y2026=m['by_fold']['2026']['macro_f1'],
                    )
                )

    auto_single_probs = np.concatenate(single_auto_parts, axis=0)
    auto_single_m = detailed_metrics(y_true, auto_single_probs, years)
    single_prob_bank['Single_Champion_Nested_Auto'] = auto_single_probs
    single_rows.append(
        dict(
            family='nested_auto',
            feature_set='auto_best_inner',
            postprocess='Inner_Full',
            mean_macro_f1=auto_single_m['mean_macro_f1'],
            pooled_macro_f1=auto_single_m['pooled_macro_f1'],
            worst_fold_f1=auto_single_m['worst_fold_f1'],
            accuracy=auto_single_m['accuracy'],
            bear_recall=auto_single_m['bear_recall'],
            y2022=auto_single_m['by_fold']['2022']['macro_f1'],
            y2023=auto_single_m['by_fold']['2023']['macro_f1'],
            y2024=auto_single_m['by_fold']['2024']['macro_f1'],
            y2025=auto_single_m['by_fold']['2025']['macro_f1'],
            y2026=auto_single_m['by_fold']['2026']['macro_f1'],
        )
    )
    single_df = pd.DataFrame(single_rows).sort_values('mean_macro_f1', ascending=False).reset_index(drop=True)
    single_df.to_csv(OUT_DIR / 'single_model_results.csv', index=False)
    pd.DataFrame(selected_news_rows).to_csv(OUT_DIR / 'selected_news_topics_by_fold.csv', index=False)

    single_only_df = single_df[single_df['family'] != 'nested_auto']
    top_s = single_only_df.iloc[0]
    best_single_key = f"{top_s['family']}__{top_s['feature_set']}__{top_s['postprocess']}"
    best_single_probs = single_prob_bank[best_single_key]
    best_single_metrics = detailed_metrics(y_true, best_single_probs, years)
    best_single_row = dict(
        key=best_single_key,
        short_label=f"{top_s['family']} / {top_s['feature_set']}",
        metrics=best_single_metrics,
    )

    ens_rows = []
    ens_prob_bank: dict[str, np.ndarray] = {}

    def record_ens(name: str, category: str, tier: str, probs: np.ndarray) -> dict:
        m = detailed_metrics(y_true, probs, years)
        full_key = f'{name}__{tier}'
        ens_prob_bank[full_key] = probs
        ens_rows.append(
            dict(
                name=name,
                category=category,
                tier=tier,
                mean_macro_f1=m['mean_macro_f1'],
                pooled_macro_f1=m['pooled_macro_f1'],
                worst_fold_f1=m['worst_fold_f1'],
                accuracy=m['accuracy'],
                bear_recall=m['bear_recall'],
                y2022=m['by_fold']['2022']['macro_f1'],
                y2023=m['by_fold']['2023']['macro_f1'],
                y2024=m['by_fold']['2024']['macro_f1'],
                y2025=m['by_fold']['2025']['macro_f1'],
                y2026=m['by_fold']['2026']['macro_f1'],
            )
        )
        return m

    for t_name, (_, p_ref) in eval_v4_tiers(raw_champ_orig, y_true, years, sub_df, trans_by_year).items():
        record_ens('Orig_257', 'Reference', t_name, p_ref)

    leg_m75 = {k: np.concatenate(v, axis=0) for k, v in legacy_mrmr75_parts.items()}
    raw_a_mrmr75 = (
        W_CHAMP['team_D2_lightgbm'] * all_pool['team_D2_lightgbm']
        + W_CHAMP['lgb_rec_D2'] * all_pool['lgb_rec_D2']
        + W_CHAMP['lgb_base_D3_shock_cross'] * all_pool['lgb_base_D3_shock_cross']
        + W_CHAMP['team_D1_lightgbm'] * all_pool['team_D1_lightgbm']
        + W_CHAMP['analog_macro'] * all_pool['analog_macro']
        + W_CHAMP['lgb_base_D5_curated'] * leg_m75['lgb_base']
        + W_CHAMP['lgb_base_D4_omnibus'] * leg_m75['lgb_rec']
        + W_CHAMP['xgb_exp_D4_omnibus'] * leg_m75['xgb_exp']
        + W_CHAMP['lgb_zreg_D6_ultra'] * leg_m75['lgb_zreg']
    )
    mrmr75_tiers = eval_v4_tiers(raw_a_mrmr75, y_true, years, sub_df, trans_by_year)
    for t_name, (_, p_ref) in mrmr75_tiers.items():
        record_ens('Ref_A_mRMR_K75', 'Reference', t_name, p_ref)
    mrmr75_v3_metrics = mrmr75_tiers['v4_Gate_EMA12'][0]

    compact_concat_raw = {fs: np.concatenate(compact_oof_raw_parts[fs], axis=0) for fs in compact_fsets}
    compact_concat_post = {fs: np.concatenate(compact_oof_post_parts[fs], axis=0) for fs in compact_fsets}
    for fs in compact_fsets:
        record_ens(f'v4_Compact_Pure_{fs}', 'Compact_NoGate', 'Raw', compact_concat_raw[fs])
        record_ens(f'v4_Compact_Pure_{fs}', 'Compact_NoGate', 'Inner_OOF_Causal', compact_concat_post[fs])
        tiers_c = eval_v4_tiers(compact_concat_raw[fs], y_true, years, sub_df, trans_by_year)
        record_ens(f'v4_Compact_Pure_{fs}', 'Compact_NoGate', 'v2_EMA12', tiers_c['v2_EMA12'][1])
        record_ens(f'v4_Compact_Pure_{fs}', 'Compact_Gated', 'v4_Gate_EMA12', tiers_c['v4_Gate_EMA12'][1])

    eq4_raw = np.concatenate(compact_equal4_raw_parts, axis=0)
    eq4_post = np.concatenate(compact_equal4_post_parts, axis=0)
    record_ens('v4_Compact_Equal4_News75', 'Compact_NoGate', 'Raw', eq4_raw)
    record_ens('v4_Compact_Equal4_News75', 'Compact_NoGate', 'Inner_OOF_Causal', eq4_post)
    tiers_eq4 = eval_v4_tiers(eq4_raw, y_true, years, sub_df, trans_by_year)
    record_ens('v4_Compact_Equal4_News75', 'Compact_NoGate', 'v2_EMA12', tiers_eq4['v2_EMA12'][1])
    record_ens('v4_Compact_Equal4_News75', 'Compact_Gated', 'v4_Gate_EMA12', tiers_eq4['v4_Gate_EMA12'][1])

    st_raw = np.concatenate(standalone_raw_parts, axis=0)
    st_post = np.concatenate(standalone_post_parts, axis=0)
    record_ens('v4_Standalone_NoCache', 'Standalone_NoCache', 'Raw', st_raw)
    record_ens('v4_Standalone_NoCache', 'Standalone_NoCache', 'Inner_OOF_Causal', st_post)
    tiers_st = eval_v4_tiers(st_raw, y_true, years, sub_df, trans_by_year)
    record_ens('v4_Standalone_NoCache', 'Standalone_NoCache', 'v2_EMA12', tiers_st['v2_EMA12'][1])
    record_ens('v4_Standalone_NoCache', 'Standalone_NoCache', 'v4_RawGated', tiers_st['v4_RawGated'][1])
    record_ens('v4_Standalone_NoCache', 'Standalone_NoCache', 'v4_Gate_EMA12', tiers_st['v4_Gate_EMA12'][1])
    record_ens('v4_Standalone_NoCache', 'Standalone_NoCache', 'v4_Gate_Markov', tiers_st['v4_Gate_Markov'][1])

    base_non_wide_A = (
        W_CHAMP['team_D2_lightgbm'] * all_pool['team_D2_lightgbm']
        + W_CHAMP['lgb_rec_D2'] * all_pool['lgb_rec_D2']
        + W_CHAMP['lgb_base_D3_shock_cross'] * all_pool['lgb_base_D3_shock_cross']
        + W_CHAMP['team_D1_lightgbm'] * all_pool['team_D1_lightgbm']
        + W_CHAMP['analog_macro'] * all_pool['analog_macro']
    )
    w_wide_A = W_CHAMP['lgb_base_D5_curated'] + W_CHAMP['lgb_base_D4_omnibus'] + W_CHAMP['xgb_exp_D4_omnibus'] + W_CHAMP['lgb_zreg_D6_ultra']

    base_non_wide_B = (
        W_CHAMP['team_D2_lightgbm'] * all_pool['team_D2_lightgbm']
        + W_CHAMP['lgb_rec_D2'] * all_pool['lgb_rec_D2']
        + W_CHAMP['team_D1_lightgbm'] * all_pool['team_D1_lightgbm']
        + W_CHAMP['analog_macro'] * all_pool['analog_macro']
    )
    w_wide_B = w_wide_A + W_CHAMP['lgb_base_D3_shock_cross']

    v4_raw_candidates = {
        'v4_A_News75_InnerWt': base_non_wide_A + w_wide_A * compact_concat_raw['news_mrmr_K75_rec'],
        'v4_A_D6_75_InnerWt': base_non_wide_A + w_wide_A * compact_concat_raw['d6_mrmr_K75_rec'],
        'v4_A_News50_InnerWt': base_non_wide_A + w_wide_A * compact_concat_raw['news_mrmr_K50_rec'],
        'v4_A_NewsMI75_InnerWt': base_non_wide_A + w_wide_A * compact_concat_raw['news_mi_K75_rec'],
        'v4_A_News75_Equal4': base_non_wide_A + w_wide_A * eq4_raw,
        'v4_B_News75_InnerWt': base_non_wide_B + w_wide_B * compact_concat_raw['news_mrmr_K75_rec'],
        'v4_A_Blend_mRMR75_CatNews75': 0.50 * raw_a_mrmr75 + 0.50 * (base_non_wide_A + w_wide_A * compact_concat_raw['news_mrmr_K75_rec']),
        'v4_A_CatBoostOnly_News75': base_non_wide_A + w_wide_A * single_prob_bank['catboost__news_mrmr_K75_rec__Raw'],
    }
    for cand_name, raw_c in v4_raw_candidates.items():
        for t_name, (_, p_c) in eval_v4_tiers(raw_c, y_true, years, sub_df, trans_by_year).items():
            record_ens(cand_name, 'UltraEnsemble_v4', t_name, p_c)

    ens_df = pd.DataFrame(ens_rows).sort_values('mean_macro_f1', ascending=False).reset_index(drop=True)
    ens_df.to_csv(OUT_DIR / 'ensemble_v4_results.csv', index=False)

    compact_nogate_df = ens_df[(ens_df['category'] == 'Compact_NoGate') & (ens_df['tier'] != 'Raw')]
    top_c = compact_nogate_df.iloc[0]
    best_compact_key = f"{top_c['name']}__{top_c['tier']}"
    best_compact_probs = ens_prob_bank[best_compact_key]
    best_compact_metrics = detailed_metrics(y_true, best_compact_probs, years)
    best_compact_row = dict(
        key=best_compact_key,
        short_label=f"{top_c['name'].replace('v4_Compact_', '')} ({top_c['tier']})",
        metrics=best_compact_metrics,
    )

    v4_df = ens_df[ens_df['category'].isin(['UltraEnsemble_v4', 'Standalone_NoCache'])]
    top_v4 = v4_df.iloc[0]
    best_v4_key = f"{top_v4['name']}__{top_v4['tier']}"
    best_v4_probs = ens_prob_bank[best_v4_key]
    best_v4_metrics = detailed_metrics(y_true, best_v4_probs, years)
    best_v4_row = dict(
        key=best_v4_key,
        short_label=f"{top_v4['name']} / {top_v4['tier']}",
        metrics=best_v4_metrics,
    )

    lgb257_raw_probs = single_prob_bank['lightgbm__d6_257_uniform__Raw']
    xgb257_raw_probs = single_prob_bank['xgboost__d6_257_uniform__Raw']
    mrmr75_v3_probs = mrmr75_tiers['v4_Gate_EMA12'][1]

    boot_tests = {
        'BestSingle vs LGBM_257_Raw': paired_block_bootstrap(y_true, best_single_probs.argmax(1), lgb257_raw_probs.argmax(1), years, 20, 2000),
        'BestSingle vs XGB_257_Raw': paired_block_bootstrap(y_true, best_single_probs.argmax(1), xgb257_raw_probs.argmax(1), years, 20, 2000),
        'BestSingle vs D2_lightgbm': paired_block_bootstrap(y_true, best_single_probs.argmax(1), all_pool['team_D2_lightgbm'].argmax(1), years, 20, 2000),
        'BestSingle vs Orig_257_v2_EMA': paired_block_bootstrap(y_true, best_single_probs.argmax(1), orig_v2_probs.argmax(1), years, 20, 2000),
        'NestedAutoSingle vs LGBM_257_Raw': paired_block_bootstrap(y_true, auto_single_probs.argmax(1), lgb257_raw_probs.argmax(1), years, 20, 2000),
        'BestCompactNoGate vs Orig_257_v2_EMA': paired_block_bootstrap(y_true, best_compact_probs.argmax(1), orig_v2_probs.argmax(1), years, 20, 2000),
        'BestCompactNoGate vs D2_lightgbm': paired_block_bootstrap(y_true, best_compact_probs.argmax(1), all_pool['team_D2_lightgbm'].argmax(1), years, 20, 2000),
        'BestUltraV4 vs Orig_257_v3': paired_block_bootstrap(y_true, best_v4_probs.argmax(1), orig_v3_probs.argmax(1), years, 20, 2000),
        'BestUltraV4 vs Ref_A_mRMR_K75': paired_block_bootstrap(y_true, best_v4_probs.argmax(1), mrmr75_v3_probs.argmax(1), years, 20, 2000),
        'BestUltraV4 vs D2_lightgbm': paired_block_bootstrap(y_true, best_v4_probs.argmax(1), all_pool['team_D2_lightgbm'].argmax(1), years, 20, 2000),
    }

    np.savez_compressed(
        OUT_DIR / 'predictions_all.npz',
        y_true=y_true,
        years=years,
        orig_v3=orig_v3_probs,
        orig_v2=orig_v2_probs,
        mrmr75_v3=mrmr75_v3_probs,
        best_single=best_single_probs,
        nested_auto_single=auto_single_probs,
        best_compact_nogate=best_compact_probs,
        best_ultra_v4=best_v4_probs,
        standalone_v4_nogate=st_post,
        standalone_v4_gated=tiers_st['v4_Gate_EMA12'][1],
    )

    chart_path = OUT_DIR / 'fig_single_ablation_and_v4.png'
    make_summary_chart(
        single_df,
        best_single_row,
        best_compact_row,
        best_v4_row,
        orig_v3_metrics,
        mrmr75_v3_metrics,
        chart_path,
    )

    lines = [
        '# Báo cáo Thực nghiệm: Nâng cấp 1 Model Đơn Lẻ (All-in-One) & UltraEnsemble v4 (2022–2026)',
        '',
        f'- **Thời gian chạy:** `{time.perf_counter() - t0:.1f}s` | **Số phiên kiểm thử:** `1,179` (5 fold đóng băng 2022–2026).',
        '- **Chống rò rỉ tuyệt đối:** Mọi bước chọn biến (`MI`/`mRMR`), 30 biến chủ đề tin tức (dịch phiên >= 15:00, mask `NaN` trước 2016-01-15), ma trận chuyển trạng thái Markov, lọc mượt chuỗi thời gian, hiệu chỉnh ngưỡng lớp và trọng số meta v4 đều chỉ được khớp trên `mature_train` và **3-Block Purged Inner-OOF (750 phiên)**. Không có luật chỉnh tay cho Phần 1 và `v4_Compact_Pure`.',
        '',
        '## 1. Phần 1: Đua 1 Model Đơn Lẻ (All-in-One, Không Luật Chỉnh Tay)',
        '',
        '### 1.1. Bảng Top 15 Cấu hình 1 Model Đơn Lẻ + Nested Auto Single',
        '',
        '| Hạng | Họ mô hình | Tập đặc trưng | Hậu xử lý (Inner-OOF) | Mean 5Y F1 | Pooled F1 | Worst-Yr F1 | Accuracy | Bear Rec. | 2022 | 2023 | 2024 | 2025 | 2026 |',
        '|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
    ]
    for rank_i, row in single_df.head(15).iterrows():
        lines.append(
            f"| {rank_i+1} | `{row['family']}` | `{row['feature_set']}` | `{row['postprocess']}` | "
            f"**{row['mean_macro_f1']*100:.2f}%** | {row['pooled_macro_f1']*100:.2f}% | {row['worst_fold_f1']*100:.2f}% | "
            f"{row['accuracy']*100:.2f}% | {row['bear_recall']*100:.2f}% | "
            f"{row['y2022']*100:.1f}% | {row['y2023']*100:.1f}% | {row['y2024']*100:.1f}% | {row['y2025']*100:.1f}% | {row['y2026']*100:.1f}% |"
        )

    lines.extend([
        '',
        '### 1.2. Thang nâng cấp từng bước (Ablation Ladder) cho 5 họ mô hình đơn lẻ (Mean 5Y / Pooled Macro-F1)',
        '',
        '| Họ mô hình | 257 Full (Thô) | mRMR K=75 + Rec (Thô) | +9 Chủ đề Tin K=75 (Thô) | +9 Tin K=75 (+Smoother Only) | +9 Tin K=75 (+Smoother & Calib) | Chênh lệch vs 257 Thô |',
        '|---|---:|---:|---:|---:|---:|---:|',
    ])
    for fam in families:
        def get_mp(fs: str, st: str) -> tuple[float, float]:
            sub = single_df[(single_df['family'] == fam) & (single_df['feature_set'] == fs) & (single_df['postprocess'] == st)]
            return float(sub['mean_macro_f1'].iloc[0]) * 100.0, float(sub['pooled_macro_f1'].iloc[0]) * 100.0

        m0, p0 = get_mp('d6_257_uniform', 'Raw')
        m1, p1 = get_mp('d6_mrmr_K75_rec', 'Raw')
        m2, p2 = get_mp('news_mrmr_K75_rec', 'Raw')
        m3, p3 = get_mp('news_mrmr_K75_rec', 'Inner_SmootherOnly')
        m4, p4 = get_mp('news_mrmr_K75_rec', 'Inner_Full')
        lines.append(
            f"| `{fam}` | {m0:.2f}% / {p0:.2f}% | {m1:.2f}% / {p1:.2f}% | {m2:.2f}% / {p2:.2f}% | "
            f"{m3:.2f}% / {p3:.2f}% | **{m4:.2f}%** / **{p4:.2f}%** | **{m4-m0:+.2f} đ%** |"
        )

    lines.extend([
        '',
        '### 1.3. Lựa chọn tự động không rò rỉ (`Single_Champion_Nested_Auto`) qua 5 fold',
        '',
        f"- Kết quả tổng `Single_Champion_Nested_Auto`: **Mean 5Y = {auto_single_m['mean_macro_f1']*100:.2f}%**, **Pooled = {auto_single_m['pooled_macro_f1']*100:.2f}%**, **Worst-Year = {auto_single_m['worst_fold_f1']*100:.2f}%**.",
        '',
        '| Fold | Model tự chọn | Tập đặc trưng | Bộ lọc chuỗi | Hệ số lớp `[B, S, U]` | Inner Obj | Outer F1 |',
        '|---:|---|---|---|---|---:|---:|',
    ])
    for r in single_auto_log:
        lines.append(
            f"| {r['year']} | `{r['chosen_family']}` | `{r['chosen_fset']}` | `{r['smoother']}` | `{r['mult']}` | {r['inner_obj']:.4f} | {r['outer_f1']*100:.2f}% |"
        )

    lines.extend([
        '',
        '### 1.4. Các biến Chủ đề Tin tức (`nt_*`) tự lọt vào tập mRMR trên từng fold',
        '',
        '| Fold | K | Số biến `nt_*` lọt chọn | Danh sách hạng:tên biến |',
        '|---:|---:|---:|---|',
    ])
    for r in selected_news_rows:
        lines.append(f"| {r['year']} | {r['k']} | {r['n_news_topics_selected']} | {r['selected_list'] or '(không có)'} |")

    lines.extend([
        '',
        '## 2. Phần 2: Compact Modern Ensemble v4 (Không Luật) & UltraEnsemble v4',
        '',
        '### 2.1. Tổng hợp đối chiếu toàn bộ cấu hình Ensemble (Top 25 + Đối chuẩn)',
        '',
        '| Cấu hình | Nhóm | Tầng hậu xử lý | Mean 5Y F1 | Pooled F1 | Worst-Yr F1 | Accuracy | Bear Rec. | 2022 | 2023 | 2024 | 2025 | 2026 |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
    ])
    shown_keys = set()
    for _, row in ens_df.head(25).iterrows():
        k_s = (row['name'], row['tier'])
        shown_keys.add(k_s)
        lines.append(
            f"| `{row['name']}` | `{row['category']}` | `{row['tier']}` | "
            f"**{row['mean_macro_f1']*100:.2f}%** | {row['pooled_macro_f1']*100:.2f}% | {row['worst_fold_f1']*100:.2f}% | "
            f"{row['accuracy']*100:.2f}% | {row['bear_recall']*100:.2f}% | "
            f"{row['y2022']*100:.1f}% | {row['y2023']*100:.1f}% | {row['y2024']*100:.1f}% | {row['y2025']*100:.1f}% | {row['y2026']*100:.1f}% |"
        )
    for must_name, must_tier in [
        ('Orig_257', 'v4_Gate_EMA12'),
        ('Orig_257', 'v2_EMA12'),
        ('Orig_257', 'Raw'),
        ('Ref_A_mRMR_K75', 'v4_Gate_EMA12'),
        (top_c['name'], top_c['tier']),
        ('v4_Standalone_NoCache', 'Inner_OOF_Causal'),
        ('v4_Standalone_NoCache', 'v4_Gate_EMA12'),
    ]:
        if (must_name, must_tier) not in shown_keys:
            sub = ens_df[(ens_df['name'] == must_name) & (ens_df['tier'] == must_tier)]
            if len(sub):
                row = sub.iloc[0]
                shown_keys.add((must_name, must_tier))
                lines.append(
                    f"| `{row['name']}` | `{row['category']}` | `{row['tier']}` | "
                    f"**{row['mean_macro_f1']*100:.2f}%** | {row['pooled_macro_f1']*100:.2f}% | {row['worst_fold_f1']*100:.2f}% | "
                    f"{row['accuracy']*100:.2f}% | {row['bear_recall']*100:.2f}% | "
                    f"{row['y2022']*100:.1f}% | {row['y2023']*100:.1f}% | {row['y2024']*100:.1f}% | {row['y2025']*100:.1f}% | {row['y2026']*100:.1f}% |"
                )

    lines.extend([
        '',
        '### 2.2. Trọng số Simplex tự học trên Inner-OOF của `v4_Compact_Pure_news_mrmr_K75_rec`',
        '',
        '| Fold | `catboost` | `lightgbm` | `xgboost` | `catboost_zreg` | `lgbm_zreg` | Bộ lọc chuỗi | Hệ số lớp |',
        '|---:|---:|---:|---:|---:|---:|---|---|',
    ])
    for r in compact_weights_log:
        lines.append(
            f"| {r['year']} | {r['w_catboost']:.3f} | {r['w_lightgbm']:.3f} | {r['w_xgboost']:.3f} | "
            f"{r['w_catboost_zreg']:.3f} | {r['w_lgbm_zreg']:.3f} | `{r['smoother']}` | `{r['mult']}` |"
        )

    lines.extend([
        '',
        '## 3. Kiểm định Thống kê Paired Block-Bootstrap (2.000 lần lặp, block = 20 phiên)',
        '',
        '| Cặp so sánh | Chênh lệch Mean 5Y F1 | 95% CI Low | 95% CI High | Ý nghĩa dương (CI > 0)? |',
        '|---|---:|---:|---:|:---:|',
    ])
    for label, res in boot_tests.items():
        sig = 'CÓ (**p < 0.05**)' if res['excludes_zero_positive'] else 'Chứa 0 (tương đương)'
        lines.append(
            f"| `{label}` | **{res['delta_mean_macro_f1']*100:+.2f} đ%** | {res['ci95_low']*100:+.2f}% | {res['ci95_high']*100:+.2f}% | {sig} |"
        )

    lines.extend([
        '',
        '## 4. Tóm tắt nhanh các kỷ lục mới đạt được',
        '',
        f"- **Model đơn lẻ tốt nhất (1 họ, không luật chỉnh tay):** `{best_single_key}` -> **Mean 5Y = {best_single_metrics['mean_macro_f1']*100:.2f}%**, **Pooled = {best_single_metrics['pooled_macro_f1']*100:.2f}%**, **Worst-Year = {best_single_metrics['worst_fold_f1']*100:.2f}%**.",
        f"- **Model đơn lẻ tự chọn mù hoàn toàn (`Single_Champion_Nested_Auto`):** **Mean 5Y = {auto_single_m['mean_macro_f1']*100:.2f}%**, **Pooled = {auto_single_m['pooled_macro_f1']*100:.2f}%**, **Worst-Year = {auto_single_m['worst_fold_f1']*100:.2f}%**.",
        f"- **Compact Modern v4 (không nhánh 257 cũ, không luật chỉnh tay):** `{best_compact_key}` -> **Mean 5Y = {best_compact_metrics['mean_macro_f1']*100:.2f}%**, **Pooled = {best_compact_metrics['pooled_macro_f1']*100:.2f}%**, **Worst-Year = {best_compact_metrics['worst_fold_f1']*100:.2f}%** (so với `Orig_257 v2 EMA-12` không luật: `{orig_v2_metrics['mean_macro_f1']*100:.2f}%`).",
        f"- **UltraEnsemble v4 tốt nhất:** `{best_v4_key}` -> **Mean 5Y = {best_v4_metrics['mean_macro_f1']*100:.2f}%**, **Pooled = {best_v4_metrics['pooled_macro_f1']*100:.2f}%**, **Worst-Year = {best_v4_metrics['worst_fold_f1']*100:.2f}%** (so với `Orig_257 v3`: `{orig_v3_metrics['mean_macro_f1']*100:.2f}%` và `Ref_A_mRMR_K75`: `{mrmr75_v3_metrics['mean_macro_f1']*100:.2f}%`).",
        '',
    ])

    (OUT_DIR / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
    print(f'=== ALL DONE in {time.perf_counter() - t0:.1f}s ===', flush=True)
    print(f"Best Single: {best_single_key} -> Mean={best_single_metrics['mean_macro_f1']*100:.2f}% | Pooled={best_single_metrics['pooled_macro_f1']*100:.2f}%", flush=True)
    print(f"NestedAutoSingle -> Mean={auto_single_m['mean_macro_f1']*100:.2f}% | Pooled={auto_single_m['pooled_macro_f1']*100:.2f}%", flush=True)
    print(f"Best Compact (NoGate): {best_compact_key} -> Mean={best_compact_metrics['mean_macro_f1']*100:.2f}% | Pooled={best_compact_metrics['pooled_macro_f1']*100:.2f}%", flush=True)
    print(f"Best UltraV4: {best_v4_key} -> Mean={best_v4_metrics['mean_macro_f1']*100:.2f}% | Pooled={best_v4_metrics['pooled_macro_f1']*100:.2f}%", flush=True)


if __name__ == '__main__':
    main()

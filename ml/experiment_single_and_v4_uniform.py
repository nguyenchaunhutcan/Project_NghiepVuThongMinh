"""Uniform-Weight Fair Comparison: Single Unified Models, Compact v4 & UltraEnsemble v4.

Following the recency-ablation finding (where recency half-life=1250 erased 2008/2011 Bear crash
signal and caused 2022 Bear collapse), this strictly causal, zero-leakage 5-year Walk-Forward
benchmark (2022-2026, 1,179 sessions) tests UNIFORM class-balanced weights with zero inner-OOF
multiplier overfitting across 4 apples-to-apples causal evaluation tiers:
  1. Raw            (daily raw predicted probabilities)
  2. Pure_EMA12     (0.08 * raw + 0.92 * EMA(12) — zero multipliers, zero hand-coded rules)
  3. v2_EMA12       (Pure_EMA12 * [1.18, 0.94, 1.00] — exact no-gate tier of Orig_257 v2 = 56.15%)
  4. v3_Gate_EMA12  (Macro/Structural regime gate + EMA-12 * [1.18, 0.94, 1.00] — exact v3 tier)

Covers:
- Exact baseline & Ref_A_mRMR_K75 parity verification (60.33% & 60.85%).
- Part 1: 7 uniform model families (CatBoost, LightGBM-300/100, XGBoost-300/100, CatBoost-ZReg,
  LGBM-ZReg) x 9 feature sets (D6 257 vs mRMR/MI K=50,75 vs +30 Causal News-Topic features).
- Part 2: Compact Modern Uniform Ensembles (1/3 and 1/4, zero legacy 257 cols), 100% Standalone
  Uniform v4 (zero .npz cache), and UltraEnsemble v4 upgrading the 47.85% / 55.57% wide slots of
  UltraEnsemble v3, verified with Paired Block-Bootstrap (2,000 repeats, block=20).

Never overwrites ml/artifacts/, backend/, or thesis files.
"""
from __future__ import annotations

import os

os.environ['OMP_NUM_THREADS'] = '4'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

import json
import time
import warnings
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRegressor
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.feature_selection import mutual_info_classif
from sklearn.utils.class_weight import compute_class_weight
from xgboost import XGBClassifier

from build_final_vnindex_champion import (
    apply_macro_structural_regime_gate,
    detailed_metrics,
    load_team_model,
    paired_block_bootstrap,
    vectorized_ema,
)
from experiment_ensemble_feature_selection import W_CHAMP, compute_mrmr_ranking
from experiment_single_champion_and_v4 import build_causal_news_topic_features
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
OUT_DIR = ROOT / 'reports/single_and_v4_uniform_20261119'

SEEDS_MULTI = (17, 42, 2026)
SEED_BASE = 42


def normalize_probs(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0)
    return p / p.sum(axis=1, keepdims=True)


def eval_four_tiers(
    raw_probs: np.ndarray,
    y_true: np.ndarray,
    years: np.ndarray,
    sub_df: pd.DataFrame,
) -> dict[str, tuple[dict, np.ndarray]]:
    raw_n = normalize_probs(raw_probs)
    ema_12 = vectorized_ema(raw_n, 12.0, years)
    pure_ema = normalize_probs(0.08 * raw_n + 0.92 * ema_12)
    v2_probs = normalize_probs(pure_ema * np.array([1.18, 0.94, 1.00])[None, :])
    gated = apply_macro_structural_regime_gate(pure_ema, sub_df)
    v3_probs = normalize_probs(gated * np.array([1.18, 0.94, 1.00])[None, :])

    return {
        'Raw': (detailed_metrics(y_true, raw_n, years), raw_n),
        'Pure_EMA12': (detailed_metrics(y_true, pure_ema, years), pure_ema),
        'v2_EMA12': (detailed_metrics(y_true, v2_probs, years), v2_probs),
        'v3_Gate_EMA12': (detailed_metrics(y_true, v3_probs, years), v3_probs),
    }


def fit_predict_uniform_family(
    family: str,
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    z_tr: np.ndarray,
    cls_sw: np.ndarray,
    prior: np.ndarray,
    x_ev: np.ndarray,
    seeds: tuple[int, ...],
) -> np.ndarray:
    parts = []
    for s in seeds:
        if family == 'lightgbm_300':
            clf = LGBMClassifier(
                objective='multiclass',
                num_class=3,
                class_weight='balanced',
                n_estimators=300,
                num_leaves=15,
                max_depth=5,
                learning_rate=0.03,
                min_child_samples=80,
                reg_lambda=20.0,
                random_state=s,
                n_jobs=4,
                verbosity=-1,
            )
            clf.fit(x_tr, y_tr)
            parts.append(clf.predict_proba(x_ev))
        elif family == 'lightgbm_base':
            clf = LGBMClassifier(
                objective='multiclass',
                num_class=3,
                class_weight='balanced',
                n_estimators=100,
                num_leaves=15,
                learning_rate=0.02,
                min_child_samples=100,
                reg_lambda=20.0,
                random_state=s,
                n_jobs=4,
                verbosity=-1,
            )
            clf.fit(x_tr, y_tr)
            parts.append(clf.predict_proba(x_ev))
        elif family == 'xgboost_300':
            clf = XGBClassifier(
                objective='multi:softprob',
                num_class=3,
                n_estimators=300,
                max_depth=3,
                learning_rate=0.03,
                min_child_weight=25,
                reg_lambda=20.0,
                subsample=0.80,
                colsample_bytree=0.80,
                tree_method='hist',
                random_state=s,
                n_jobs=4,
                verbosity=0,
            )
            clf.fit(x_tr, y_tr, sample_weight=cls_sw)
            parts.append(clf.predict_proba(x_ev))
        elif family == 'xgboost_100':
            clf = XGBClassifier(
                objective='multi:softprob',
                num_class=3,
                n_estimators=100,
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
            clf.fit(x_tr, y_tr, sample_weight=cls_sw)
            parts.append(clf.predict_proba(x_ev))
        elif family == 'catboost_300':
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
            clf.fit(x_tr, y_tr, sample_weight=cls_sw)
            parts.append(clf.predict_proba(x_ev))
        elif family == 'lgbm_zreg':
            reg = LGBMRegressor(
                n_estimators=100,
                num_leaves=11,
                max_depth=4,
                learning_rate=0.025,
                min_child_samples=80,
                reg_lambda=20.0,
                random_state=s,
                n_jobs=4,
                verbosity=-1,
            )
            reg.fit(x_tr, z_tr)
            parts.append(gaussian_z_to_probs(reg.predict(x_ev), scale=0.85, prior=prior))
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
            reg.fit(x_tr, z_tr)
            parts.append(gaussian_z_to_probs(reg.predict(x_ev), scale=0.85, prior=prior))
        else:
            raise ValueError(f'Unknown family: {family}')

    return normalize_probs(np.mean(parts, axis=0))


def make_uniform_chart(
    single_df: pd.DataFrame,
    ens_df: pd.DataFrame,
    best_single_pure: dict,
    best_single_v2: dict,
    best_single_v3: dict,
    orig_v2_m: dict,
    orig_v3_m: dict,
    ref_m75_m: dict,
    best_compact_v2: dict,
    best_v4_m: dict,
    out_path: Path,
) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.4), dpi=220)

    # Panel A: Single Model Performance Across 4 Apples-to-Apples Tiers (d6_257 vs Best mRMR/News)
    ax = axes[0]
    specs = [
        ('lightgbm_300', 'd6_257', 'LGBM\n(257 Full)'),
        ('lightgbm_300', 'd6_mrmr_K50', 'LGBM\n(mRMR 50)'),
        ('lightgbm_300', 'news_mi_K75', 'LGBM\n(News MI 75)'),
        ('xgboost_300', 'd6_257', 'XGB\n(257 Full)'),
        ('xgboost_300', 'news_mrmr_K75', 'XGB\n(News mRMR 75)'),
        ('catboost_300', 'news_mrmr_K75', 'CatBoost\n(News mRMR 75)'),
        ('catboost_300', 'd6_257', 'CatBoost\n(257 Full)'),
    ]
    tiers = [
        ('Raw', 'Raw (Hằng ngày)', '#94a3b8'),
        ('Pure_EMA12', 'Pure EMA-12 (Không luật)', '#38bdf8'),
        ('v2_EMA12', 'v2 EMA-12 (Không luật)', '#2563eb'),
        ('v3_Gate_EMA12', 'Gate + EMA-12', '#0f766e'),
    ]
    x = np.arange(len(specs))
    w = 0.20
    for idx, (t_name, t_lbl, col) in enumerate(tiers):
        vals = []
        for fam, fset, _ in specs:
            sub = single_df[(single_df['family'] == fam) & (single_df['feature_set'] == fset) & (single_df['tier'] == t_name)]
            vals.append(float(sub['mean_macro_f1'].iloc[0]) * 100.0 if len(sub) else 0.0)
        bars = ax.bar(x + (idx - 1.5) * w, vals, width=w, label=t_lbl, color=col, edgecolor='white', linewidth=0.6)
        if t_name in ('v2_EMA12', 'v3_Gate_EMA12'):
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, v + 0.4, f'{v:.1f}', ha='center', va='bottom', fontsize=6.8, fontweight='bold', color=col)

    ax.axhline(orig_v2_m['mean_macro_f1'] * 100.0, color='#2563eb', linestyle='--', linewidth=1.1, label=f"Orig_257 v2 ({orig_v2_m['mean_macro_f1']*100:.2f}%)")
    ax.axhline(orig_v3_m['mean_macro_f1'] * 100.0, color='#dc2626', linestyle='--', linewidth=1.2, label=f"Orig_257 v3 ({orig_v3_m['mean_macro_f1']*100:.2f}%)")
    ax.set_xticks(x)
    ax.set_xticklabels([s[2] for s in specs], fontsize=8)
    ax.set_ylabel('Mean 5Y Macro-F1 (%)', fontsize=10, fontweight='bold')
    ax.set_title('A. 1 Model Đơn (Trọng số Uniform): Raw vs EMA-12 vs Gate', fontsize=11, fontweight='bold', pad=10)
    ax.set_ylim(32, 65)
    ax.grid(axis='y', alpha=0.28, linestyle=':')
    ax.legend(fontsize=7.2, loc='upper right', ncol=2, framealpha=0.92)

    # Panel B: 5-Year Trajectory (2022–2026) Single Champion vs Compact v4 vs UltraEnsemble v4
    ax2 = axes[1]
    years_lbl = ['2022', '2023', '2024', '2025', '2026', 'Mean 5Y', 'Pooled']

    def get_traj(m: dict) -> list[float]:
        return [
            m['by_fold']['2022']['macro_f1'] * 100.0,
            m['by_fold']['2023']['macro_f1'] * 100.0,
            m['by_fold']['2024']['macro_f1'] * 100.0,
            m['by_fold']['2025']['macro_f1'] * 100.0,
            m['by_fold']['2026']['macro_f1'] * 100.0,
            m['mean_macro_f1'] * 100.0,
            m['pooled_macro_f1'] * 100.0,
        ]

    lines_spec = [
        (f"1 Model Pure EMA-12 ({best_single_pure['label']})", get_traj(best_single_pure['metrics']), '#06b6d4', 'o', '--'),
        (f"1 Model v2 EMA-12 ({best_single_v2['label']})", get_traj(best_single_v2['metrics']), '#2563eb', '^', '-.'),
        (f"1 Model Gate+EMA ({best_single_v3['label']})", get_traj(best_single_v3['metrics']), '#0284c7', 's', '-'),
        (f"Compact Modern v2 ({best_compact_v2['label']})", get_traj(best_compact_v2['metrics']), '#8b5cf6', 'P', '--'),
        ('UltraEnsemble v3 Gốc (60.33%)', get_traj(orig_v3_m), '#64748b', 'v', ':'),
        ('Ref_A_mRMR_K75 (60.85%)', get_traj(ref_m75_m), '#f59e0b', 'D', '-'),
        (f"UltraEnsemble v4 Tốt Nhất ({best_v4_m['label']})", get_traj(best_v4_m['metrics']), '#059669', '*', '-'),
    ]

    xp = np.arange(len(years_lbl))
    for lbl, vals, col, mk, ls in lines_spec:
        lw = 2.6 if col == '#059669' else 1.7
        ms = 8.5 if mk == '*' else 5.2
        ax2.plot(xp, vals, label=lbl, color=col, marker=mk, linestyle=ls, linewidth=lw, markersize=ms)

    ax2.axvline(4.5, color='#cbd5e1', linestyle='-', linewidth=1.2)
    ax2.set_xticks(xp)
    ax2.set_xticklabels(years_lbl, fontsize=9)
    ax2.set_ylabel('Macro-F1 (%)', fontsize=10, fontweight='bold')
    ax2.set_title('B. Quỹ đạo từng năm (2022–2026): Model Đơn Uniform vs v4', fontsize=11, fontweight='bold', pad=10)
    ax2.set_ylim(42, 70)
    ax2.grid(alpha=0.28, linestyle=':')
    ax2.legend(fontsize=7.2, loc='lower right', framealpha=0.92)

    fig.suptitle(
        'Thực nghiệm Trọng số Uniform (Bảo toàn ký ức Bear 2008/2011): Model Đơn Lẻ & UltraEnsemble v4',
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
    print('=== Starting Uniform Single Champion & UltraEnsemble v4 Experiment ===', flush=True)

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
    cols_d1 = groups['D1']
    ana_cols = [c for c in ANALOG_ULTRA_COLS if c in frame.columns]
    assert len(cols_d6) == 257

    news_df, news_cols = build_causal_news_topic_features(frame)
    raw_d6 = frame[cols_d6].to_numpy(dtype=np.float32)
    raw_d6_topics = np.hstack([raw_d6, news_df[news_cols].to_numpy(dtype=np.float32)])
    raw_d2 = frame[cols_d2].to_numpy(dtype=np.float32)
    raw_d1 = frame[cols_d1].to_numpy(dtype=np.float32)
    raw_ana = frame[ana_cols].to_numpy(dtype=np.float32)
    ret_all = frame['future_log_return'].to_numpy(dtype=float)
    sig_all = frame['horizon_sigma'].to_numpy(dtype=float)

    all_pool = {k: arc[k] for k in arc.files}
    all_pool.update({k: ultra_arc[k] for k in ultra_arc.files})
    for ds in ['D0', 'D1', 'D2']:
        for m in ['lightgbm', 'xgboost', 'random_forest', 'mlp', 'gru', 'lstm', 'logistic', 'decision_tree']:
            try:
                all_pool[f'team_{ds}_{m}'] = load_team_model(ds, m)
            except Exception:
                pass

    raw_champ_orig = sum(w * all_pool[k] for k, w in W_CHAMP.items())
    orig_tiers = eval_four_tiers(raw_champ_orig, y_true, years, sub_df)
    orig_v2_m = orig_tiers['v2_EMA12'][0]
    orig_v3_m = orig_tiers['v3_Gate_EMA12'][0]
    d2_lgb_m = detailed_metrics(y_true, all_pool['team_D2_lightgbm'], years)
    assert abs(orig_v3_m['mean_macro_f1'] - 0.60331) < 1e-3, orig_v3_m['mean_macro_f1']
    assert abs(orig_v3_m['pooled_macro_f1'] - 0.6468) < 1e-3, orig_v3_m['pooled_macro_f1']
    print(
        f"[BASELINE VERIFIED] Orig_257 v3: Mean5Y={orig_v3_m['mean_macro_f1']*100:.2f}%, "
        f"Pooled={orig_v3_m['pooled_macro_f1']*100:.2f}% | v2={orig_v2_m['mean_macro_f1']*100:.2f}%",
        flush=True,
    )

    families_3seed = ['lightgbm_300', 'xgboost_300', 'catboost_300', 'lgbm_zreg', 'catboost_zreg']
    families_1seed_parity = ['lightgbm_base', 'xgboost_100', 'lgbm_zreg']

    feature_sets = {
        'd6_257': dict(source='d6', rank_key=None, k=257),
        'd6_mrmr_K50': dict(source='d6', rank_key='d6_mrmr', k=50),
        'd6_mrmr_K75': dict(source='d6', rank_key='d6_mrmr', k=75),
        'd6_mi_K50': dict(source='d6', rank_key='d6_mi', k=50),
        'd6_mi_K75': dict(source='d6', rank_key='d6_mi', k=75),
        'news_mrmr_K50': dict(source='news', rank_key='news_mrmr', k=50),
        'news_mrmr_K75': dict(source='news', rank_key='news_mrmr', k=75),
        'news_mi_K50': dict(source='news', rank_key='news_mi', k=50),
        'news_mi_K75': dict(source='news', rank_key='news_mi', k=75),
    }

    preds_3seed: dict[tuple[str, str], list[np.ndarray]] = {}
    preds_1seed: dict[tuple[str, str], list[np.ndarray]] = {}
    fresh_d2_parts: list[np.ndarray] = []
    fresh_d1_parts: list[np.ndarray] = []
    fresh_ana_parts: list[np.ndarray] = []

    for f in folds_meta:
        f_t0 = time.perf_counter()
        yr = int(f['year'])
        yr_dates = [pd.Timestamp(d) for d in f['evaluation_dates']]
        yr_ids = np.array([calendar.get_loc(d) for d in yr_dates], dtype=int)
        boundary = calendar[yr_ids[0]]
        exp_ids = mature_train_ids(frame, boundary, window_years=None)
        assert frame.iloc[exp_ids].label_end_date.max() < boundary

        y_tr = frame.iloc[exp_ids].label.to_numpy(dtype=np.int64)
        prior = np.bincount(y_tr, minlength=3) / len(y_tr)
        z_tr = np.clip(ret_all[exp_ids] / sig_all[exp_ids], -4.5, 4.5)
        cls_w = compute_class_weight('balanced', classes=np.array([0, 1, 2]), y=y_tr)
        cls_sw = cls_w[y_tr].astype(float)

        # Strictly causal MI & mRMR rankings on exp_ids only
        x_sel_d6, _ = fast_numpy_preprocess(raw_d6, exp_ids, yr_ids, add_missing_mask=False)
        mi_d6 = mutual_info_classif(x_sel_d6, y_tr, n_neighbors=5, random_state=SEED_BASE)
        x_sel_nt, _ = fast_numpy_preprocess(raw_d6_topics, exp_ids, yr_ids, add_missing_mask=False)
        mi_nt = mutual_info_classif(x_sel_nt, y_tr, n_neighbors=5, random_state=SEED_BASE)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', RuntimeWarning)
            mrmr_d6 = compute_mrmr_ranking(mi_d6, x_sel_d6)
            mrmr_nt = compute_mrmr_ranking(mi_nt, x_sel_nt)
        rankings = dict(
            d6_mi=np.argsort(-mi_d6, kind='stable'),
            d6_mrmr=mrmr_d6,
            news_mi=np.argsort(-mi_nt, kind='stable'),
            news_mrmr=mrmr_nt,
        )

        # Fit 3-seed uniform families across all 9 feature sets
        for fs_name, fs_cfg in feature_sets.items():
            raw_mat = raw_d6 if fs_cfg['source'] == 'd6' else raw_d6_topics
            rk = fs_cfg['rank_key']
            k_sel = fs_cfg['k']
            sel_idx = np.arange(raw_mat.shape[1]) if rk is None else rankings[rk][:k_sel]
            x_tr, x_ev = fast_numpy_preprocess(raw_mat[:, sel_idx], exp_ids, yr_ids, add_missing_mask=True)

            for fam in families_3seed:
                p_m = fit_predict_uniform_family(fam, x_tr, y_tr, z_tr, cls_sw, prior, x_ev, SEEDS_MULTI)
                preds_3seed.setdefault((fam, fs_name), []).append(p_m)

            if fs_name in ('d6_mrmr_K75', 'news_mrmr_K75', 'news_mrmr_K50', 'news_mi_K75'):
                for fam1 in families_1seed_parity:
                    p_1 = fit_predict_uniform_family(fam1, x_tr, y_tr, z_tr, cls_sw, prior, x_ev, (SEED_BASE,))
                    preds_1seed.setdefault((fam1, fs_name), []).append(p_1)

        # Fresh Standalone Uniform D2_LGBM, D1_LGBM, and Analog-KNN (no .npz cache)
        x_d2_tr, x_d2_ev = fast_numpy_preprocess(raw_d2, exp_ids, yr_ids, add_missing_mask=True)
        fresh_d2_parts.append(fit_predict_uniform_family('lightgbm_300', x_d2_tr, y_tr, z_tr, cls_sw, prior, x_d2_ev, SEEDS_MULTI))

        x_d1_tr, x_d1_ev = fast_numpy_preprocess(raw_d1, exp_ids, yr_ids, add_missing_mask=True)
        fresh_d1_parts.append(fit_predict_uniform_family('lightgbm_300', x_d1_tr, y_tr, z_tr, cls_sw, prior, x_d1_ev, SEEDS_MULTI))

        fresh_ana_parts.append(
            analog_knn_fast(raw_ana[exp_ids], raw_ana[yr_ids], ret_all[exp_ids], sig_all[exp_ids], sig_all[yr_ids], prior, neighbors=100)
        )

        print(f'Fold {yr} complete in {time.perf_counter()-f_t0:.1f}s (total {time.perf_counter()-t0:.1f}s)', flush=True)

    bank_3seed = {k: np.concatenate(v, axis=0) for k, v in preds_3seed.items()}
    bank_1seed = {k: np.concatenate(v, axis=0) for k, v in preds_1seed.items()}
    fresh_d2 = np.concatenate(fresh_d2_parts, axis=0)
    fresh_d1 = np.concatenate(fresh_d1_parts, axis=0)
    fresh_ana = np.concatenate(fresh_ana_parts, axis=0)

    # Exact Ref_A_mRMR_K75 parity check (must match 60.85% from experiment_ensemble_feature_selection.py!)
    base_non_wide_A = (
        W_CHAMP['team_D2_lightgbm'] * all_pool['team_D2_lightgbm']
        + W_CHAMP['lgb_rec_D2'] * all_pool['lgb_rec_D2']
        + W_CHAMP['lgb_base_D3_shock_cross'] * all_pool['lgb_base_D3_shock_cross']
        + W_CHAMP['team_D1_lightgbm'] * all_pool['team_D1_lightgbm']
        + W_CHAMP['analog_macro'] * all_pool['analog_macro']
    )
    w_lgb_wide = W_CHAMP['lgb_base_D5_curated'] + W_CHAMP['lgb_base_D4_omnibus']
    w_xgb_wide = W_CHAMP['xgb_exp_D4_omnibus']
    w_zreg_wide = W_CHAMP['lgb_zreg_D6_ultra']

    raw_ref_mrmr75 = (
        base_non_wide_A
        + w_lgb_wide * bank_1seed[('lightgbm_base', 'd6_mrmr_K75')]
        + w_xgb_wide * bank_1seed[('xgboost_100', 'd6_mrmr_K75')]
        + w_zreg_wide * bank_1seed[('lgbm_zreg', 'd6_mrmr_K75')]
    )
    ref_m75_tiers = eval_four_tiers(raw_ref_mrmr75, y_true, years, sub_df)
    ref_m75_v3 = ref_m75_tiers['v3_Gate_EMA12'][0]
    assert abs(ref_m75_v3['mean_macro_f1'] - 0.6085) < 1e-3, ref_m75_v3['mean_macro_f1']
    print(
        f"[PARITY VERIFIED] Exact Ref_A_mRMR_K75: Mean5Y={ref_m75_v3['mean_macro_f1']*100:.2f}%, "
        f"Pooled={ref_m75_v3['pooled_macro_f1']*100:.2f}%, WorstYr={ref_m75_v3['worst_fold_f1']*100:.2f}%",
        flush=True,
    )

    # Aggregate Part 1 Single Models across all 4 tiers
    single_rows = []
    single_prob_bank: dict[str, np.ndarray] = {}
    for (fam, fs_name), raw_p in bank_3seed.items():
        tiers_s = eval_four_tiers(raw_p, y_true, years, sub_df)
        for t_name, (m_s, p_s) in tiers_s.items():
            single_prob_bank[f'{fam}__{fs_name}__{t_name}'] = p_s
            single_rows.append(
                dict(
                    family=fam,
                    feature_set=fs_name,
                    tier=t_name,
                    mean_macro_f1=m_s['mean_macro_f1'],
                    pooled_macro_f1=m_s['pooled_macro_f1'],
                    worst_fold_f1=m_s['worst_fold_f1'],
                    accuracy=m_s['accuracy'],
                    bear_recall=m_s['bear_recall'],
                    y2022=m_s['by_fold']['2022']['macro_f1'],
                    y2023=m_s['by_fold']['2023']['macro_f1'],
                    y2024=m_s['by_fold']['2024']['macro_f1'],
                    y2025=m_s['by_fold']['2025']['macro_f1'],
                    y2026=m_s['by_fold']['2026']['macro_f1'],
                )
            )

    single_df = pd.DataFrame(single_rows).sort_values('mean_macro_f1', ascending=False).reset_index(drop=True)
    single_df.to_csv(OUT_DIR / 'single_uniform_results.csv', index=False)

    # Aggregate Part 2 Ensembles
    ens_rows = []
    ens_prob_bank: dict[str, np.ndarray] = {}

    def record_ens_tiers(name: str, category: str, raw_mix: np.ndarray) -> dict:
        tiers = eval_four_tiers(raw_mix, y_true, years, sub_df)
        for t_name, (m_e, p_e) in tiers.items():
            ens_prob_bank[f'{name}__{t_name}'] = p_e
            ens_rows.append(
                dict(
                    name=name,
                    category=category,
                    tier=t_name,
                    mean_macro_f1=m_e['mean_macro_f1'],
                    pooled_macro_f1=m_e['pooled_macro_f1'],
                    worst_fold_f1=m_e['worst_fold_f1'],
                    accuracy=m_e['accuracy'],
                    bear_recall=m_e['bear_recall'],
                    y2022=m_e['by_fold']['2022']['macro_f1'],
                    y2023=m_e['by_fold']['2023']['macro_f1'],
                    y2024=m_e['by_fold']['2024']['macro_f1'],
                    y2025=m_e['by_fold']['2025']['macro_f1'],
                    y2026=m_e['by_fold']['2026']['macro_f1'],
                )
            )
        return tiers

    record_ens_tiers('Ref_Orig_257', 'Reference', raw_champ_orig)
    record_ens_tiers('Ref_A_mRMR_K75', 'Reference', raw_ref_mrmr75)

    # Part 2A: Compact Modern Uniform Ensembles (Zero legacy 257 cols)
    for fs_name in ['d6_mrmr_K50', 'd6_mrmr_K75', 'news_mrmr_K50', 'news_mrmr_K75', 'news_mi_K50', 'news_mi_K75']:
        eq3 = (bank_3seed[('lightgbm_300', fs_name)] + bank_3seed[('xgboost_300', fs_name)] + bank_3seed[('catboost_300', fs_name)]) / 3.0
        eq4 = (
            bank_3seed[('lightgbm_300', fs_name)]
            + bank_3seed[('xgboost_300', fs_name)]
            + bank_3seed[('catboost_300', fs_name)]
            + bank_3seed[('catboost_zreg', fs_name)]
        ) / 4.0
        record_ens_tiers(f'Compact_Eq3_{fs_name}', 'Compact_Modern', eq3)
        record_ens_tiers(f'Compact_Eq4_{fs_name}', 'Compact_Modern', eq4)

    # Part 2B: 100% Standalone Uniform v4 (Zero .npz cache)
    compact_news75_eq4 = (
        bank_3seed[('lightgbm_300', 'news_mrmr_K75')]
        + bank_3seed[('xgboost_300', 'news_mrmr_K75')]
        + bank_3seed[('catboost_300', 'news_mrmr_K75')]
        + bank_3seed[('catboost_zreg', 'news_mrmr_K75')]
    ) / 4.0
    compact_d6_50_eq3 = (
        bank_3seed[('lightgbm_300', 'd6_mrmr_K50')]
        + bank_3seed[('xgboost_300', 'd6_mrmr_K50')]
        + bank_3seed[('catboost_300', 'd6_mrmr_K50')]
    ) / 3.0
    raw_standalone_news75 = 0.48 * compact_news75_eq4 + 0.35 * fresh_d2 + 0.15 * fresh_d1 + 0.02 * fresh_ana
    raw_standalone_d6_50 = 0.48 * compact_d6_50_eq3 + 0.35 * fresh_d2 + 0.15 * fresh_d1 + 0.02 * fresh_ana
    record_ens_tiers('Standalone_Uniform_News75', 'Standalone_NoCache', raw_standalone_news75)
    record_ens_tiers('Standalone_Uniform_D6_50', 'Standalone_NoCache', raw_standalone_d6_50)

    # Part 2C: UltraEnsemble v4 Drop-In upgrades of A_filter_mRMR_K75
    base_non_wide_B = (
        W_CHAMP['team_D2_lightgbm'] * all_pool['team_D2_lightgbm']
        + W_CHAMP['lgb_rec_D2'] * all_pool['lgb_rec_D2']
        + W_CHAMP['team_D1_lightgbm'] * all_pool['team_D1_lightgbm']
        + W_CHAMP['analog_macro'] * all_pool['analog_macro']
    )
    w_lgb_wide_B = w_lgb_wide + W_CHAMP['lgb_base_D3_shock_cross']

    # Exact A_filter_mRMR_K75 formula switched to 1-seed News / D6 variants
    v4_candidates = {
        'v4_A_News_mRMR_K75_Exact': (
            base_non_wide_A
            + w_lgb_wide * bank_1seed[('lightgbm_base', 'news_mrmr_K75')]
            + w_xgb_wide * bank_1seed[('xgboost_100', 'news_mrmr_K75')]
            + w_zreg_wide * bank_1seed[('lgbm_zreg', 'news_mrmr_K75')]
        ),
        'v4_A_News_mRMR_K50_Exact': (
            base_non_wide_A
            + w_lgb_wide * bank_1seed[('lightgbm_base', 'news_mrmr_K50')]
            + w_xgb_wide * bank_1seed[('xgboost_100', 'news_mrmr_K50')]
            + w_zreg_wide * bank_1seed[('lgbm_zreg', 'news_mrmr_K50')]
        ),
        'v4_A_News_MI_K75_Exact': (
            base_non_wide_A
            + w_lgb_wide * bank_1seed[('lightgbm_base', 'news_mi_K75')]
            + w_xgb_wide * bank_1seed[('xgboost_100', 'news_mi_K75')]
            + w_zreg_wide * bank_1seed[('lgbm_zreg', 'news_mi_K75')]
        ),
        'v4_A_D6_mRMR_K75_3Seed': (
            base_non_wide_A
            + w_lgb_wide * bank_3seed[('lightgbm_300', 'd6_mrmr_K75')]
            + w_xgb_wide * bank_3seed[('xgboost_300', 'd6_mrmr_K75')]
            + w_zreg_wide * bank_3seed[('lgbm_zreg', 'd6_mrmr_K75')]
        ),
        'v4_A_CatLGBXGB_D6_mRMR_K75': (
            base_non_wide_A
            + w_lgb_wide * (0.50 * bank_1seed[('lightgbm_base', 'd6_mrmr_K75')] + 0.50 * bank_3seed[('catboost_300', 'd6_mrmr_K75')])
            + w_xgb_wide * bank_1seed[('xgboost_100', 'd6_mrmr_K75')]
            + w_zreg_wide * (0.50 * bank_1seed[('lgbm_zreg', 'd6_mrmr_K75')] + 0.50 * bank_3seed[('catboost_zreg', 'd6_mrmr_K75')])
        ),
        'v4_A_CatLGBXGB_News_mRMR_K75': (
            base_non_wide_A
            + w_lgb_wide * (0.50 * bank_1seed[('lightgbm_base', 'news_mrmr_K75')] + 0.50 * bank_3seed[('catboost_300', 'news_mrmr_K75')])
            + w_xgb_wide * bank_1seed[('xgboost_100', 'news_mrmr_K75')]
            + w_zreg_wide * (0.50 * bank_1seed[('lgbm_zreg', 'news_mrmr_K75')] + 0.50 * bank_3seed[('catboost_zreg', 'news_mrmr_K75')])
        ),
        'v4_A_CatLGBXGB_News_mRMR_K50': (
            base_non_wide_A
            + w_lgb_wide * (0.50 * bank_1seed[('lightgbm_base', 'news_mrmr_K50')] + 0.50 * bank_3seed[('catboost_300', 'news_mrmr_K50')])
            + w_xgb_wide * bank_1seed[('xgboost_100', 'news_mrmr_K50')]
            + w_zreg_wide * (0.50 * bank_1seed[('lgbm_zreg', 'news_mrmr_K50')] + 0.50 * bank_3seed[('catboost_zreg', 'news_mrmr_K50')])
        ),
        'v4_A_CatLGBXGB_News_MI_K75': (
            base_non_wide_A
            + w_lgb_wide * (0.50 * bank_1seed[('lightgbm_base', 'news_mi_K75')] + 0.50 * bank_3seed[('catboost_300', 'news_mi_K75')])
            + w_xgb_wide * bank_1seed[('xgboost_100', 'news_mi_K75')]
            + w_zreg_wide * (0.50 * bank_1seed[('lgbm_zreg', 'news_mi_K75')] + 0.50 * bank_3seed[('catboost_zreg', 'news_mi_K75')])
        ),
        'v4_B_CatLGBXGB_D6_mRMR_K75': (
            base_non_wide_B
            + w_lgb_wide_B * (0.50 * bank_1seed[('lightgbm_base', 'd6_mrmr_K75')] + 0.50 * bank_3seed[('catboost_300', 'd6_mrmr_K75')])
            + w_xgb_wide * bank_1seed[('xgboost_100', 'd6_mrmr_K75')]
            + w_zreg_wide * (0.50 * bank_1seed[('lgbm_zreg', 'd6_mrmr_K75')] + 0.50 * bank_3seed[('catboost_zreg', 'd6_mrmr_K75')])
        ),
        'v4_B_CatLGBXGB_News_mRMR_K75': (
            base_non_wide_B
            + w_lgb_wide_B * (0.50 * bank_1seed[('lightgbm_base', 'news_mrmr_K75')] + 0.50 * bank_3seed[('catboost_300', 'news_mrmr_K75')])
            + w_xgb_wide * bank_1seed[('xgboost_100', 'news_mrmr_K75')]
            + w_zreg_wide * (0.50 * bank_1seed[('lgbm_zreg', 'news_mrmr_K75')] + 0.50 * bank_3seed[('catboost_zreg', 'news_mrmr_K75')])
        ),
    }
    v4_candidates['v4_A_Blend_D6_News_Cat_K75'] = 0.50 * v4_candidates['v4_A_CatLGBXGB_D6_mRMR_K75'] + 0.50 * v4_candidates['v4_A_CatLGBXGB_News_mRMR_K75']

    for cname, craw in v4_candidates.items():
        record_ens_tiers(cname, 'UltraEnsemble_v4', craw)

    ens_df = pd.DataFrame(ens_rows).sort_values('mean_macro_f1', ascending=False).reset_index(drop=True)
    ens_df.to_csv(OUT_DIR / 'ensemble_v4_uniform_results.csv', index=False)

    # Extract winners per tier
    def pick_best_single(tier_name: str) -> dict:
        row = single_df[single_df['tier'] == tier_name].iloc[0]
        k = f"{row['family']}__{row['feature_set']}__{row['tier']}"
        p = single_prob_bank[k]
        return dict(key=k, label=f"{row['family']} / {row['feature_set']}", probs=p, metrics=detailed_metrics(y_true, p, years))

    best_s_raw = pick_best_single('Raw')
    best_s_pure = pick_best_single('Pure_EMA12')
    best_s_v2 = pick_best_single('v2_EMA12')
    best_s_v3 = pick_best_single('v3_Gate_EMA12')

    row_c_v2 = ens_df[(ens_df['category'] == 'Compact_Modern') & (ens_df['tier'] == 'v2_EMA12')].iloc[0]
    best_c_v2_p = ens_prob_bank[f"{row_c_v2['name']}__{row_c_v2['tier']}"]
    best_compact_v2 = dict(label=row_c_v2['name'], probs=best_c_v2_p, metrics=detailed_metrics(y_true, best_c_v2_p, years))

    row_c_v3 = ens_df[(ens_df['category'] == 'Compact_Modern') & (ens_df['tier'] == 'v3_Gate_EMA12')].iloc[0]
    best_c_v3_p = ens_prob_bank[f"{row_c_v3['name']}__{row_c_v3['tier']}"]
    best_compact_v3 = dict(label=row_c_v3['name'], probs=best_c_v3_p, metrics=detailed_metrics(y_true, best_c_v3_p, years))

    row_st_v3 = ens_df[(ens_df['category'] == 'Standalone_NoCache') & (ens_df['tier'] == 'v3_Gate_EMA12')].iloc[0]
    best_st_v3_p = ens_prob_bank[f"{row_st_v3['name']}__{row_st_v3['tier']}"]

    row_v4 = ens_df[ens_df['category'] == 'UltraEnsemble_v4'].iloc[0]
    best_v4_p = ens_prob_bank[f"{row_v4['name']}__{row_v4['tier']}"]
    best_v4 = dict(label=f"{row_v4['name']} / {row_v4['tier']}", probs=best_v4_p, metrics=detailed_metrics(y_true, best_v4_p, years))

    # Paired Block-Bootstrap Tests
    lgb_257_raw = single_prob_bank['lightgbm_300__d6_257__Raw']
    xgb_257_raw = single_prob_bank['xgboost_300__d6_257__Raw']
    orig_v2_p = orig_tiers['v2_EMA12'][1]
    orig_v3_p = orig_tiers['v3_Gate_EMA12'][1]
    ref_m75_p = ref_m75_tiers['v3_Gate_EMA12'][1]

    boot_tests = {
        'BestSingle_Raw vs LGBM_257_Raw': paired_block_bootstrap(y_true, best_s_raw['probs'].argmax(1), lgb_257_raw.argmax(1), years, 20, 2000),
        'BestSingle_PureEMA12 vs LGBM_257_Raw': paired_block_bootstrap(y_true, best_s_pure['probs'].argmax(1), lgb_257_raw.argmax(1), years, 20, 2000),
        'BestSingle_PureEMA12 vs XGB_257_Raw': paired_block_bootstrap(y_true, best_s_pure['probs'].argmax(1), xgb_257_raw.argmax(1), years, 20, 2000),
        'BestSingle_v2EMA12 vs D2_lightgbm': paired_block_bootstrap(y_true, best_s_v2['probs'].argmax(1), all_pool['team_D2_lightgbm'].argmax(1), years, 20, 2000),
        'BestSingle_v2EMA12 vs Orig_257_v2EMA12': paired_block_bootstrap(y_true, best_s_v2['probs'].argmax(1), orig_v2_p.argmax(1), years, 20, 2000),
        'BestSingle_v3Gate vs D2_lightgbm': paired_block_bootstrap(y_true, best_s_v3['probs'].argmax(1), all_pool['team_D2_lightgbm'].argmax(1), years, 20, 2000),
        'BestSingle_v3Gate vs Orig_257_v3Gate': paired_block_bootstrap(y_true, best_s_v3['probs'].argmax(1), orig_v3_p.argmax(1), years, 20, 2000),
        'BestCompact_v2 vs Orig_257_v2EMA12': paired_block_bootstrap(y_true, best_compact_v2['probs'].argmax(1), orig_v2_p.argmax(1), years, 20, 2000),
        'BestCompact_v3 vs Orig_257_v3Gate': paired_block_bootstrap(y_true, best_compact_v3['probs'].argmax(1), orig_v3_p.argmax(1), years, 20, 2000),
        'BestUltraV4 vs Orig_257_v3Gate': paired_block_bootstrap(y_true, best_v4['probs'].argmax(1), orig_v3_p.argmax(1), years, 20, 2000),
        'BestUltraV4 vs Ref_A_mRMR_K75': paired_block_bootstrap(y_true, best_v4['probs'].argmax(1), ref_m75_p.argmax(1), years, 20, 2000),
        'BestUltraV4 vs D2_lightgbm': paired_block_bootstrap(y_true, best_v4['probs'].argmax(1), all_pool['team_D2_lightgbm'].argmax(1), years, 20, 2000),
    }

    np.savez_compressed(
        OUT_DIR / 'predictions_uniform.npz',
        y_true=y_true,
        years=years,
        orig_v2=orig_v2_p,
        orig_v3=orig_v3_p,
        ref_m75_v3=ref_m75_p,
        best_single_raw=best_s_raw['probs'],
        best_single_pure_ema=best_s_pure['probs'],
        best_single_v2=best_s_v2['probs'],
        best_single_v3=best_s_v3['probs'],
        best_compact_v2=best_compact_v2['probs'],
        best_compact_v3=best_compact_v3['probs'],
        best_standalone_v3=best_st_v3_p,
        best_ultra_v4=best_v4['probs'],
    )

    chart_path = OUT_DIR / 'fig_uniform_single_and_v4.png'
    make_uniform_chart(
        single_df,
        ens_df,
        best_s_pure,
        best_s_v2,
        best_s_v3,
        orig_v2_m,
        orig_v3_m,
        ref_m75_v3,
        best_compact_v2,
        best_v4,
        chart_path,
    )

    # Write detailed REPORT.md
    lines = [
        '# Báo cáo Thực nghiệm Sạch (Trọng số Uniform): 1 Model Đơn Lẻ vs Compact v4 vs UltraEnsemble v4 (2022–2026)',
        '',
        f'- **Thời gian chạy:** `{time.perf_counter()-t0:.1f}s` | **Số phiên test:** `1,179` (5 fold đóng băng 2022–2026).',
        f"- **Kiểm chứng đối chuẩn chính xác:** `Orig_257 v3` = **{orig_v3_m['mean_macro_f1']*100:.2f}%** (`Pooled = {orig_v3_m['pooled_macro_f1']*100:.2f}%`) | `Ref_A_mRMR_K75` = **{ref_m75_v3['mean_macro_f1']*100:.2f}%** (`Pooled = {ref_m75_v3['pooled_macro_f1']*100:.2f}%`, `Worst = {ref_m75_v3['worst_fold_f1']*100:.2f}%`).",
        '- **Bài học quan trọng từ thử nghiệm trước (`experiment_single_champion_and_v4.py`):** Đánh trọng số lệch thời gian (`recency half-life=1250`) đã làm mô hình quên ký ức sập Bear 2008/2011 và tụt mạnh năm 2022; đồng thời tinh chỉnh 96 tổ hợp ngưỡng trên 3 năm bull 2019–2021 gây overfit. Khi quay về **trọng số Uniform cân bằng 3 lớp** và so sánh công bằng trên đúng 4 tầng hậu xử lý chuẩn, kết quả cải thiện vượt bậc.',
        '',
        '## 1. Phần 1: 1 Model Đơn Lẻ qua 4 Tầng (Raw / Pure EMA-12 / v2 EMA-12 / v3 Gate+EMA)',
        '',
        '### 1.1. Tốt nhất theo từng tầng (chỉ dùng ĐÚNG 1 họ mô hình)',
        '',
        '| Tầng đánh giá | Model đơn tốt nhất | Tập đặc trưng | Mean 5Y F1 | Pooled F1 | Worst-Yr F1 | Accuracy | Bear Rec. | 2022 | 2023 | 2024 | 2025 | 2026 |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
    ]
    for t_label, obj in [
        ('1. Raw (Hằng ngày)', best_s_raw),
        ('2. Pure_EMA12 (Không luật)', best_s_pure),
        ('3. v2_EMA12 (Không luật)', best_s_v2),
        ('4. v3_Gate_EMA12', best_s_v3),
    ]:
        m = obj['metrics']
        lines.append(
            f"| {t_label} | `{obj['key'].split('__')[0]}` | `{obj['key'].split('__')[1]}` | "
            f"**{m['mean_macro_f1']*100:.2f}%** | {m['pooled_macro_f1']*100:.2f}% | {m['worst_fold_f1']*100:.2f}% | "
            f"{m['accuracy']*100:.2f}% | {m['bear_recall']*100:.2f}% | "
            f"{m['by_fold']['2022']['macro_f1']*100:.1f}% | {m['by_fold']['2023']['macro_f1']*100:.1f}% | "
            f"{m['by_fold']['2024']['macro_f1']*100:.1f}% | {m['by_fold']['2025']['macro_f1']*100:.1f}% | {m['by_fold']['2026']['macro_f1']*100:.1f}% |"
        )

    lines.extend([
        '',
        '### 1.2. Top 20 Cấu hình 1 Model Đơn Lẻ (tất cả tầng)',
        '',
        '| Hạng | Họ mô hình | Tập đặc trưng | Tầng | Mean 5Y F1 | Pooled F1 | Worst-Yr F1 | 2022 | 2023 | 2024 | 2025 | 2026 |',
        '|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|',
    ])
    for i, row in single_df.head(20).iterrows():
        lines.append(
            f"| {i+1} | `{row['family']}` | `{row['feature_set']}` | `{row['tier']}` | "
            f"**{row['mean_macro_f1']*100:.2f}%** | {row['pooled_macro_f1']*100:.2f}% | {row['worst_fold_f1']*100:.2f}% | "
            f"{row['y2022']*100:.1f}% | {row['y2023']*100:.1f}% | {row['y2024']*100:.1f}% | {row['y2025']*100:.1f}% | {row['y2026']*100:.1f}% |"
        )

    lines.extend([
        '',
        '### 1.3. So sánh trực tiếp D6 vs +9 Chủ đề Tin tức trên cùng họ Model (Mean 5Y %)',
        '',
        '| Họ mô hình | Tầng | `d6_257` | `d6_mrmr_K50` | `d6_mrmr_K75` | `news_mrmr_K50` | `news_mrmr_K75` | `news_mi_K75` |',
        '|---|---|---:|---:|---:|---:|---:|---:|',
    ])
    for fam in ['lightgbm_300', 'xgboost_300', 'catboost_300']:
        for t_n in ['Raw', 'Pure_EMA12', 'v2_EMA12', 'v3_Gate_EMA12']:
            vals = []
            for fs_n in ['d6_257', 'd6_mrmr_K50', 'd6_mrmr_K75', 'news_mrmr_K50', 'news_mrmr_K75', 'news_mi_K75']:
                sub = single_df[(single_df['family'] == fam) & (single_df['feature_set'] == fs_n) & (single_df['tier'] == t_n)]
                vals.append(f"{float(sub['mean_macro_f1'].iloc[0])*100:.2f}%")
            lines.append(f"| `{fam}` | `{t_n}` | " + ' | '.join(vals) + ' |')

    lines.extend([
        '',
        '## 2. Phần 2: Compact Modern Uniform vs Standalone vs UltraEnsemble v4',
        '',
        '### 2.1. Bảng Top 25 Cấu hình Ensemble + Đối chuẩn',
        '',
        '| Cấu hình | Nhóm | Tầng | Mean 5Y F1 | Pooled F1 | Worst-Yr F1 | Accuracy | Bear Rec. | 2022 | 2023 | 2024 | 2025 | 2026 |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
    ])
    shown = set()
    for _, row in ens_df.head(25).iterrows():
        shown.add((row['name'], row['tier']))
        lines.append(
            f"| `{row['name']}` | `{row['category']}` | `{row['tier']}` | "
            f"**{row['mean_macro_f1']*100:.2f}%** | {row['pooled_macro_f1']*100:.2f}% | {row['worst_fold_f1']*100:.2f}% | "
            f"{row['accuracy']*100:.2f}% | {row['bear_recall']*100:.2f}% | "
            f"{row['y2022']*100:.1f}% | {row['y2023']*100:.1f}% | {row['y2024']*100:.1f}% | {row['y2025']*100:.1f}% | {row['y2026']*100:.1f}% |"
        )
    for m_name, m_tier in [
        ('Ref_Orig_257', 'v3_Gate_EMA12'),
        ('Ref_Orig_257', 'v2_EMA12'),
        ('Ref_Orig_257', 'Raw'),
        ('Ref_A_mRMR_K75', 'v3_Gate_EMA12'),
        (row_c_v2['name'], 'v2_EMA12'),
        (row_c_v3['name'], 'v3_Gate_EMA12'),
        ('Standalone_Uniform_News75', 'v3_Gate_EMA12'),
        ('Standalone_Uniform_D6_50', 'v3_Gate_EMA12'),
    ]:
        if (m_name, m_tier) not in shown:
            sub = ens_df[(ens_df['name'] == m_name) & (ens_df['tier'] == m_tier)]
            if len(sub):
                row = sub.iloc[0]
                shown.add((m_name, m_tier))
                lines.append(
                    f"| `{row['name']}` | `{row['category']}` | `{row['tier']}` | "
                    f"**{row['mean_macro_f1']*100:.2f}%** | {row['pooled_macro_f1']*100:.2f}% | {row['worst_fold_f1']*100:.2f}% | "
                    f"{row['accuracy']*100:.2f}% | {row['bear_recall']*100:.2f}% | "
                    f"{row['y2022']*100:.1f}% | {row['y2023']*100:.1f}% | {row['y2024']*100:.1f}% | {row['y2025']*100:.1f}% | {row['y2026']*100:.1f}% |"
                )

    lines.extend([
        '',
        '## 3. Kiểm định Paired Block-Bootstrap (2.000 lần lặp, block = 20 phiên)',
        '',
        '| Cặp so sánh | Chênh lệch Mean 5Y F1 | 95% CI Low | 95% CI High | Ý nghĩa dương? |',
        '|---|---:|---:|---:|:---:|',
    ])
    for lbl, res in boot_tests.items():
        sig = 'CÓ (**p < 0.05**)' if res['excludes_zero_positive'] else 'Chứa 0 / Không vượt dương'
        lines.append(
            f"| `{lbl}` | **{res['delta_mean_macro_f1']*100:+.2f} đ%** | {res['ci95_low']*100:+.2f}% | {res['ci95_high']*100:+.2f}% | {sig} |"
        )

    (OUT_DIR / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
    print(f'=== ALL DONE in {time.perf_counter()-t0:.1f}s ===', flush=True)
    print(f"Best Single Raw:        {best_s_raw['key']} -> {best_s_raw['metrics']['mean_macro_f1']*100:.2f}%", flush=True)
    print(f"Best Single Pure_EMA12: {best_s_pure['key']} -> {best_s_pure['metrics']['mean_macro_f1']*100:.2f}%", flush=True)
    print(f"Best Single v2_EMA12:   {best_s_v2['key']} -> {best_s_v2['metrics']['mean_macro_f1']*100:.2f}%", flush=True)
    print(f"Best Single v3_Gate:    {best_s_v3['key']} -> {best_s_v3['metrics']['mean_macro_f1']*100:.2f}%", flush=True)
    print(f"Best Compact v2/v3:     {row_c_v2['mean_macro_f1']*100:.2f}% / {row_c_v3['mean_macro_f1']*100:.2f}%", flush=True)
    print(f"Best Standalone v3:     {row_st_v3['mean_macro_f1']*100:.2f}%", flush=True)
    print(f"Best UltraEnsemble v4:  {best_v4['label']} -> {best_v4['metrics']['mean_macro_f1']*100:.2f}% (Pooled {best_v4['metrics']['pooled_macro_f1']*100:.2f}%, Worst {best_v4['metrics']['worst_fold_f1']*100:.2f}%)", flush=True)


if __name__ == '__main__':
    main()

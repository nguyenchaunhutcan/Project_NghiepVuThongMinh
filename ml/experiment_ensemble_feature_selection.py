"""Verify integrating K=50 Feature Selection (filter_mi / filter_mrmr) into UltraEnsemble v2 / v3.

Reuses cached non-D4/D5/D6 component probability streams (`team_D2_lightgbm`, `lgb_rec_D2`,
`lgb_base_D3_shock_cross`, `team_D1_lightgbm`, `analog_macro`) and replaces the high-dimensional
D4 (243 cols), D5 (233 cols), and D6 (257 cols) streams (47.85% of w_champ) with causal,
fold-specific Feature-Selected subsets (K in [35, 50, 75, 100] out of 257 D6_ultra features).

Strictly causal: selectors, imputation, and scaling fit ONLY on mature training rows
(Date < test_start AND label_end_date < test_start) for each fold (2022-2026).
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

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.feature_selection import mutual_info_classif
from sklearn.metrics import accuracy_score, f1_score, matthews_corrcoef
from sklearn.utils.class_weight import compute_class_weight
from xgboost import XGBClassifier

from build_final_vnindex_champion import (
    apply_macro_structural_regime_gate,
    detailed_metrics,
    load_team_model,
    paired_block_bootstrap,
    vectorized_ema,
)
from train_vnindex_ultra_v2 import fast_numpy_preprocess, gaussian_z_to_probs, mature_train_ids

ROOT = Path(__file__).resolve().parent
SUPER_DIR = ROOT / 'data/super_vnindex_2006_2026'
BENCH_DIR = ROOT / 'reports/team_trend_all_history_20261106'
ENS_DIR = ROOT / 'reports/vnindex_super_ensemble_20261107'
OUT_DIR = ROOT / 'reports/ensemble_feature_selection_20261119'

SEED = 42

W_CHAMP = {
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


def compute_mrmr_ranking(mi: np.ndarray, x_tr: np.ndarray) -> np.ndarray:
    n_feat = len(mi)
    corr = np.abs(np.corrcoef(x_tr, rowvar=False))
    corr = np.nan_to_num(corr, nan=0.0, posinf=0.0, neginf=0.0)
    np.fill_diagonal(corr, 1.0)
    rel = mi / (float(mi.max()) + 1e-12)
    selected: list[int] = []
    remaining = np.ones(n_feat, dtype=bool)
    cum_corr = np.zeros(n_feat, dtype=np.float64)

    first = int(np.argmax(rel))
    selected.append(first)
    remaining[first] = False
    cum_corr += corr[:, first]

    for step in range(1, n_feat):
        scores = np.full(n_feat, -np.inf, dtype=np.float64)
        scores[remaining] = rel[remaining] - (cum_corr[remaining] / step)
        nxt = int(np.argmax(scores))
        selected.append(nxt)
        remaining[nxt] = False
        cum_corr += corr[:, nxt]

    return np.array(selected, dtype=int)


def eval_ensemble_variants(
    raw_mix: np.ndarray,
    y_true: np.ndarray,
    years: np.ndarray,
    sub_df: pd.DataFrame,
    name: str,
) -> dict[str, dict]:
    ema_12 = vectorized_ema(raw_mix, 12.0, years)
    sm_v2 = 0.08 * raw_mix + 0.92 * ema_12
    v2_probs = sm_v2 * np.array([1.18, 0.94, 1.00])[None, :]
    v2_probs /= v2_probs.sum(axis=1, keepdims=True)

    gated_v3 = apply_macro_structural_regime_gate(sm_v2, sub_df)
    v3_probs = gated_v3 * np.array([1.18, 0.94, 1.00])[None, :]
    v3_probs /= v3_probs.sum(axis=1, keepdims=True)

    raw_gated = apply_macro_structural_regime_gate(raw_mix, sub_df)

    return {
        f'{name}_v3_Gate_EMA': (detailed_metrics(y_true, v3_probs, years), v3_probs),
        f'{name}_v2_EMA': (detailed_metrics(y_true, v2_probs, years), v2_probs),
        f'{name}_v3_RawGated': (detailed_metrics(y_true, raw_gated, years), raw_gated),
        f'{name}_Raw': (detailed_metrics(y_true, raw_mix, years), raw_mix),
    }


def main() -> None:
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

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
    assert len(cols_d6) == 257
    raw_d6 = frame[cols_d6].to_numpy(dtype=np.float32)

    all_pool = {k: arc[k] for k in arc.files}
    all_pool.update({k: ultra_arc[k] for k in ultra_arc.files})
    for ds in ['D0', 'D1', 'D2']:
        for m in ['lightgbm', 'xgboost', 'random_forest', 'mlp', 'gru', 'lstm', 'logistic', 'decision_tree']:
            try:
                all_pool[f'team_{ds}_{m}'] = load_team_model(ds, m)
            except Exception:
                pass

    # Verify exact baseline reproduction
    raw_champ_orig = sum(w * all_pool[k] for k, w in W_CHAMP.items())
    orig_eval = eval_ensemble_variants(raw_champ_orig, y_true, years, sub_df, 'Orig_257')
    orig_v3_metrics, orig_v3_probs = orig_eval['Orig_257_v3_Gate_EMA']
    orig_v2_metrics, _ = orig_eval['Orig_257_v2_EMA']
    assert abs(orig_v3_metrics['mean_macro_f1'] - 0.60331) < 1e-3, orig_v3_metrics['mean_macro_f1']
    assert abs(orig_v3_metrics['pooled_macro_f1'] - 0.6468) < 1e-3, orig_v3_metrics['pooled_macro_f1']
    print(
        f"[BASELINE VERIFIED] Orig v3: Mean5Y={orig_v3_metrics['mean_macro_f1']*100:.2f}%, "
        f"Pooled={orig_v3_metrics['pooled_macro_f1']*100:.2f}% | "
        f"Orig v2: Mean5Y={orig_v2_metrics['mean_macro_f1']*100:.2f}%",
        flush=True,
    )

    # Generate causal FS streams for methods ('filter_mi', 'filter_mrmr') and K in [35, 50, 75, 100]
    k_list = [35, 50, 75, 100]
    fs_methods = ['filter_mi', 'filter_mrmr']
    fs_streams: dict[tuple[str, int, str], list[np.ndarray]] = {}
    selected_cols_log: dict[tuple[str, int, int], list[str]] = {}

    for f in folds_meta:
        yr = int(f['year'])
        yr_dates = [pd.Timestamp(d) for d in f['evaluation_dates']]
        yr_ids = np.array([calendar.get_loc(d) for d in yr_dates], dtype=int)
        boundary = calendar[yr_ids[0]]
        exp_ids = mature_train_ids(frame, boundary, window_years=None)
        assert frame.iloc[exp_ids].label_end_date.max() < boundary

        y_tr = frame.iloc[exp_ids].label.to_numpy(dtype=np.int64)
        prior = np.bincount(y_tr, minlength=3) / len(y_tr)
        ret_tr = frame.iloc[exp_ids].future_log_return.to_numpy(dtype=float)
        sig_tr = frame.iloc[exp_ids].horizon_sigma.to_numpy(dtype=float)
        z_tr = np.clip(ret_tr / sig_tr, -4.5, 4.5)

        age_sessions = (exp_ids[-1] - exp_ids).astype(float)
        recency_w = np.exp(-np.log(2) * age_sessions / 1250.0)
        cls_w = compute_class_weight('balanced', classes=np.array([0, 1, 2]), y=y_tr)
        sw_exp = cls_w[y_tr] * recency_w

        # Selector fit strictly on mature training rows (without leakage)
        x_sel_tr, _ = fast_numpy_preprocess(raw_d6, exp_ids, yr_ids, add_missing_mask=False)
        mi = mutual_info_classif(x_sel_tr, y_tr, n_neighbors=5, random_state=SEED)
        rankings = {
            'filter_mi': np.argsort(-mi, kind='stable'),
            'filter_mrmr': compute_mrmr_ranking(mi, x_sel_tr),
        }

        for method in fs_methods:
            rank = rankings[method]
            for k in k_list:
                sel_idx = rank[:k]
                selected_cols_log[(method, k, yr)] = [cols_d6[i] for i in sel_idx]
                x_tr, x_ev = fast_numpy_preprocess(raw_d6[:, sel_idx], exp_ids, yr_ids, add_missing_mask=True)

                # 1. Exact architecture parity with super_ensemble D4/D5/D6 streams
                lgb_base = LGBMClassifier(
                    objective='multiclass', num_class=3, class_weight='balanced',
                    n_estimators=100, num_leaves=15, learning_rate=0.02,
                    min_child_samples=100, reg_lambda=20.0,
                    random_state=SEED, n_jobs=4, verbosity=-1,
                ).fit(x_tr, y_tr)
                fs_streams.setdefault((method, k, 'lgb_base'), []).append(lgb_base.predict_proba(x_ev))

                lgb_rec = LGBMClassifier(
                    objective='multiclass', num_class=3,
                    n_estimators=120, num_leaves=15, max_depth=4, learning_rate=0.025,
                    min_child_samples=80, subsample=0.85, colsample_bytree=0.80, reg_lambda=20.0,
                    random_state=SEED, n_jobs=4, verbosity=-1,
                ).fit(x_tr, y_tr, sample_weight=sw_exp)
                fs_streams.setdefault((method, k, 'lgb_rec'), []).append(lgb_rec.predict_proba(x_ev))

                xgb_exp = XGBClassifier(
                    objective='multi:softprob', num_class=3,
                    n_estimators=100, max_depth=3, learning_rate=0.025,
                    min_child_weight=25, reg_lambda=20.0, subsample=0.8, colsample_bytree=0.75,
                    random_state=SEED, n_jobs=4, tree_method='hist', verbosity=0,
                ).fit(x_tr, y_tr, sample_weight=cls_w[y_tr])
                fs_streams.setdefault((method, k, 'xgb_exp'), []).append(xgb_exp.predict_proba(x_ev))

                lgb_reg = LGBMRegressor(
                    n_estimators=100, num_leaves=11, max_depth=4, learning_rate=0.025,
                    min_child_samples=80, reg_lambda=20.0, random_state=SEED, n_jobs=4, verbosity=-1,
                ).fit(x_tr, z_tr)
                fs_streams.setdefault((method, k, 'lgb_zreg'), []).append(
                    gaussian_z_to_probs(lgb_reg.predict(x_ev), scale=0.85, prior=prior)
                )

                # 2. Tuned 300-tree configs from single_models_full benchmark
                lgb_300 = LGBMClassifier(
                    objective='multiclass', num_class=3, class_weight='balanced',
                    n_estimators=300, num_leaves=15, max_depth=5, learning_rate=0.03,
                    min_child_samples=80, reg_lambda=20.0,
                    random_state=SEED, n_jobs=4, verbosity=-1,
                ).fit(x_tr, y_tr)
                fs_streams.setdefault((method, k, 'lgb_300'), []).append(lgb_300.predict_proba(x_ev))

                xgb_300 = XGBClassifier(
                    objective='multi:softprob', num_class=3,
                    n_estimators=300, max_depth=3, learning_rate=0.03,
                    min_child_weight=25, reg_lambda=20.0, subsample=0.8, colsample_bytree=0.8,
                    random_state=SEED, n_jobs=4, tree_method='hist', verbosity=0,
                ).fit(x_tr, y_tr, sample_weight=cls_w[y_tr])
                fs_streams.setdefault((method, k, 'xgb_300'), []).append(xgb_300.predict_proba(x_ev))

        print(f'Fold {yr} FS streams complete ({time.perf_counter() - t0:.1f}s)', flush=True)

    concat_streams = {key: np.concatenate(parts, axis=0) for key, parts in fs_streams.items()}

    # Evaluate scenarios
    summary_rows: list[dict] = []
    prob_bank: dict[str, np.ndarray] = {}

    def record_eval(label: str, desc: str, n_max_feat: str, raw_mix: np.ndarray) -> None:
        res = eval_ensemble_variants(raw_mix, y_true, years, sub_df, label)
        for v_name, (m, probs) in res.items():
            prob_bank[v_name] = probs
            row = dict(
                scenario=v_name,
                base_config=label,
                description=desc,
                max_features_used=n_max_feat,
                mean_5y_macro_f1=m['mean_macro_f1'],
                pooled_macro_f1=m['pooled_macro_f1'],
                worst_year_f1=m['worst_fold_f1'],
                std_5y_macro_f1=m['std_macro_f1'],
                balanced_accuracy=m['balanced_accuracy'],
                bear_recall=m['bear_recall'],
                accuracy=m['accuracy'],
                mean_mcc=m['mean_mcc'],
            )
            for y in range(2022, 2027):
                row[f'f1_{y}'] = m['by_fold'][str(y)]['macro_f1']
            summary_rows.append(row)

    record_eval(
        'Orig_257',
        'UltraEnsemble gốc (giữ nguyên 9 nhánh D1..D6_ultra 257 features)',
        '257 (D6_ultra)',
        raw_champ_orig,
    )

    for method in fs_methods:
        for k in k_list:
            s_base = concat_streams[(method, k, 'lgb_base')]
            s_rec = concat_streams[(method, k, 'lgb_rec')]
            s_xgb = concat_streams[(method, k, 'xgb_exp')]
            s_zreg = concat_streams[(method, k, 'lgb_zreg')]
            s_lgb300 = concat_streams[(method, k, 'lgb_300')]
            s_xgb300 = concat_streams[(method, k, 'xgb_300')]

            # Scenario A: Drop-in replacement of D4(243), D5(233), D6(257) branches (47.85% weight) using exact same w_champ & hyperparams
            raw_A = (
                W_CHAMP['team_D2_lightgbm'] * all_pool['team_D2_lightgbm']
                + (W_CHAMP['lgb_base_D5_curated'] + W_CHAMP['lgb_base_D4_omnibus']) * s_base
                + W_CHAMP['lgb_rec_D2'] * all_pool['lgb_rec_D2']
                + W_CHAMP['xgb_exp_D4_omnibus'] * s_xgb
                + W_CHAMP['lgb_base_D3_shock_cross'] * all_pool['lgb_base_D3_shock_cross']
                + W_CHAMP['team_D1_lightgbm'] * all_pool['team_D1_lightgbm']
                + W_CHAMP['lgb_zreg_D6_ultra'] * s_zreg
                + W_CHAMP['analog_macro'] * all_pool['analog_macro']
            )
            record_eval(
                f'A_{method}_K{k}',
                f'Drop-in thay D4/D5/D6 (47.85% trọng số) bằng {method} K={k} (cùng siêu tham số)',
                f'{k} (thay D4/D5/D6) + D1..D3',
                raw_A,
            )

            # Scenario B: Compact Ensemble replacing D3(152), D4(243), D5(233), D6(257) = 55.57% weight with FS K features
            raw_B = (
                W_CHAMP['team_D2_lightgbm'] * all_pool['team_D2_lightgbm']
                + (W_CHAMP['lgb_base_D5_curated'] + W_CHAMP['lgb_base_D4_omnibus'] + W_CHAMP['lgb_base_D3_shock_cross']) * s_base
                + W_CHAMP['lgb_rec_D2'] * all_pool['lgb_rec_D2']
                + W_CHAMP['xgb_exp_D4_omnibus'] * s_xgb
                + W_CHAMP['team_D1_lightgbm'] * all_pool['team_D1_lightgbm']
                + W_CHAMP['lgb_zreg_D6_ultra'] * s_zreg
                + W_CHAMP['analog_macro'] * all_pool['analog_macro']
            )
            record_eval(
                f'B_{method}_K{k}',
                f'Compact Ensemble thay D3/D4/D5/D6 (55.57% trọng số) bằng {method} K={k}',
                f'{k} (thay D3..D6) + D1/D2',
                raw_B,
            )

            # Scenario C: Tuned 300-tree FS branches replacing D4/D5/D6 (with lgb_rec_FS blending into recency)
            raw_C = (
                W_CHAMP['team_D2_lightgbm'] * all_pool['team_D2_lightgbm']
                + (W_CHAMP['lgb_base_D5_curated'] + W_CHAMP['lgb_base_D4_omnibus']) * s_lgb300
                + W_CHAMP['lgb_rec_D2'] * (0.5 * all_pool['lgb_rec_D2'] + 0.5 * s_rec)
                + W_CHAMP['xgb_exp_D4_omnibus'] * s_xgb300
                + W_CHAMP['lgb_base_D3_shock_cross'] * all_pool['lgb_base_D3_shock_cross']
                + W_CHAMP['team_D1_lightgbm'] * all_pool['team_D1_lightgbm']
                + W_CHAMP['lgb_zreg_D6_ultra'] * s_zreg
                + W_CHAMP['analog_macro'] * all_pool['analog_macro']
            )
            record_eval(
                f'C_{method}_K{k}_tuned300',
                f'Thay D4/D5/D6 bằng nhánh FS {method} K={k} bản 300 cây + lgb_rec_FS',
                f'{k} (tuned 300 cây) + D1..D3',
                raw_C,
            )

            # Scenario D: Pure FS-only Ensemble (100% dự báo chỉ dựa trên đúng K features + analog_macro 17 cols)
            raw_D = (
                0.35 * s_lgb300
                + 0.25 * s_xgb300
                + 0.20 * s_rec
                + 0.10 * s_base
                + 0.05 * s_zreg
                + 0.05 * all_pool['analog_macro']
            )
            record_eval(
                f'D_PureFS_{method}_K{k}',
                f'Ensemble thuần túy chỉ dùng đúng {k} features ({method}) + analog_macro (17 cột)',
                f'Chỉ {k} features (+17 analog)',
                raw_D,
            )

    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(OUT_DIR / 'ensemble_fs_comparison.csv', index=False)

    # Paired bootstrap check for top K=50 candidate vs Orig_257_v3_Gate_EMA and Baseline_D2_LightGBM
    ref_d2_lgb_s42 = pd.concat(
        [pd.read_csv(BENCH_DIR / f'runs/D2_lightgbm_{y}/predictions_seed42.csv') for y in range(2022, 2027)],
        ignore_index=True,
    )[['score_bear', 'score_sideway', 'score_bull']].to_numpy(float)

    v3_rows = summary_df[summary_df.scenario.str.endswith('_v3_Gate_EMA')].sort_values(
        ['mean_5y_macro_f1', 'pooled_macro_f1'], ascending=[False, False]
    )
    k50_v3_rows = v3_rows[v3_rows.scenario.str.contains('_K50')]
    best_k50_name = str(k50_v3_rows.iloc[0].scenario)
    best_overall_name = str(v3_rows.iloc[0].scenario)

    boot_results = {
        'best_k50_vs_orig_v3': {
            'candidate': best_k50_name,
            'block20': paired_block_bootstrap(y_true, prob_bank[best_k50_name].argmax(axis=1), orig_v3_probs.argmax(axis=1), years, block=20),
            'block60': paired_block_bootstrap(y_true, prob_bank[best_k50_name].argmax(axis=1), orig_v3_probs.argmax(axis=1), years, block=60),
        },
        'best_k50_vs_d2_lgbm': {
            'candidate': best_k50_name,
            'block20': paired_block_bootstrap(y_true, prob_bank[best_k50_name].argmax(axis=1), ref_d2_lgb_s42.argmax(axis=1), years, block=20),
            'block60': paired_block_bootstrap(y_true, prob_bank[best_k50_name].argmax(axis=1), ref_d2_lgb_s42.argmax(axis=1), years, block=60),
        },
    }
    (OUT_DIR / 'bootstrap_tests.json').write_text(json.dumps(boot_results, indent=2, ensure_ascii=False), encoding='utf-8')

    # Print clean summary and write markdown report
    lines = [
        '# Kiểm chứng Tích hợp Feature Selection ($K \\in \\{35, 50, 75, 100\\}$) vào UltraEnsemble v2 / v3',
        '',
        f'- **Thời gian chạy:** {time.perf_counter() - t0:.1f} giây',
        '- **Mục tiêu:** Kiểm tra xem khi thay thế các nhánh dùng 233–257 đặc trưng (`D4_omnibus`, `D5_curated`, `D6_ultra`, chiếm **47.85%** trọng số `w_champ`) hoặc cả `D3_shock_cross` (55.57% trọng số) bằng các tập rút gọn $K$ đặc trưng từ `filter_mi` / `filter_mrmr`, hiệu năng của `UltraEnsemble v2 / v3` có được giữ vững hay cải thiện không.',
        '',
        '## 1. Bảng Tổng hợp UltraEnsemble v3 (EMA-12 + Macro-Structural Gate) — Top cấu hình & Đối chiếu Baseline',
        '',
        '| Cấu hình | Số features nhánh rộng | Mean 5Y Macro-F1 | Pooled Macro-F1 | Worst Year F1 | Bear Recall | 2022 | 2023 | 2024 | 2025 | 2026 |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
    ]

    orig_row = summary_df[summary_df.scenario == 'Orig_257_v3_Gate_EMA'].iloc[0]
    show_df = pd.concat([pd.DataFrame([orig_row]), v3_rows[v3_rows.scenario != 'Orig_257_v3_Gate_EMA'].head(12)], ignore_index=True)
    for _, r in show_df.iterrows():
        lines.append(
            f"| `{r.base_config}` | {r.max_features_used} | **{r.mean_5y_macro_f1*100:.2f}%** | "
            f"**{r.pooled_macro_f1*100:.2f}%** | {r.worst_year_f1*100:.2f}% | {r.bear_recall*100:.2f}% | "
            f"{r.f1_2022*100:.2f}% | {r.f1_2023*100:.2f}% | {r.f1_2024*100:.2f}% | {r.f1_2025*100:.2f}% | {r.f1_2026*100:.2f}% |"
        )

    lines += [
        '',
        '## 2. Đối chiếu theo từng tầng kiến trúc (Raw Stack $\\rightarrow$ v2 EMA $\\rightarrow$ v3 RawGated $\\rightarrow$ v3 Gate+EMA)',
        '',
        '| Cấu hình | Raw Stack (Mean / Pooled) | v2 EMA-12 (Mean / Pooled) | v3 RawGated (Mean / Pooled) | v3 Gate+EMA (Mean / Pooled) |',
        '|---|---:|---:|---:|---:|',
    ]
    base_configs = ['Orig_257'] + [f'{p}_{m}_K50{suf}' for p, suf in [('A', ''), ('B', ''), ('C', '_tuned300'), ('D_PureFS', '')] for m in fs_methods]
    for bc in base_configs:
        sub = summary_df[summary_df.base_config == bc]
        if sub.empty:
            continue
        def fmt(suffix: str) -> str:
            rr = sub[sub.scenario == f'{bc}_{suffix}'].iloc[0]
            return f'{rr.mean_5y_macro_f1*100:.2f}% / {rr.pooled_macro_f1*100:.2f}%'
        lines.append(f'| `{bc}` | {fmt("Raw")} | {fmt("v2_EMA")} | {fmt("v3_RawGated")} | {fmt("v3_Gate_EMA")} |')

    b20 = boot_results['best_k50_vs_orig_v3']['block20']
    b20_d2 = boot_results['best_k50_vs_d2_lgbm']['block20']
    lines += [
        '',
        '## 3. Kiểm định Paired Block-Bootstrap (2.000 lần lặp, block=20 phiên)',
        '',
        f'- `{best_k50_name}` vs `Orig_257_v3_Gate_EMA`: $\\Delta$ Mean 5Y Macro-F1 = **{b20["delta_mean_macro_f1"]*100:+.2f} đ%**, 95% CI = `[{b20["ci95_low"]*100:+.2f}%, {b20["ci95_high"]*100:+.2f}%]`',
        f'- `{best_k50_name}` vs `Baseline_D2_LightGBM`: $\\Delta$ Mean 5Y Macro-F1 = **{b20_d2["delta_mean_macro_f1"]*100:+.2f} đ%**, 95% CI = `[{b20_d2["ci95_low"]*100:+.2f}%, {b20_d2["ci95_high"]*100:+.2f}%]`',
        f'- Best overall v3: `{best_overall_name}`',
    ]
    (OUT_DIR / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
    print('\n=== TOP v3 RESULTS ===')
    print(show_df[['base_config', 'mean_5y_macro_f1', 'pooled_macro_f1', 'worst_year_f1']].head(8).to_string(index=False))
    print(f'Done in {time.perf_counter() - t0:.1f}s -> {OUT_DIR}', flush=True)


if __name__ == '__main__':
    main()

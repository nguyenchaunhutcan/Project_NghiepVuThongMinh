"""Leak-free Walk-Forward Feature Selection Experiment on D6_ultra (257 features).

Evaluates 7 feature selection methods (Filter, Embedded, Wrapper, XAI, Hybrid) across
multiple subset sizes K in [20, 35, 50, 75, 100, 257] on the frozen 5-fold (2022-2026)
VN-Index regime prediction benchmark (1,179 evaluation trading sessions).

Strictly causal: all imputation, scaling, correlation, and feature selection steps
are fit ONLY on mature training rows (Date < test_start AND label_end_date < test_start).
"""
from __future__ import annotations

import os

os.environ['OMP_NUM_THREADS'] = '4'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

import hashlib
import json
import time
import warnings
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import RFE, mutual_info_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_class_weight
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / 'data/super_vnindex_2006_2026/super_dataset.parquet'
GROUPS_PATH = ROOT / 'data/super_vnindex_2006_2026/feature_groups.json'
FOLDS_PATH = ROOT / 'reports/team_trend_all_history_20261106/folds.json'
OUT_DIR = ROOT / 'reports/feature_selection_d6_20261118'

SEED = 42
K_LIST = [20, 35, 50, 75, 100, 257]
MODELS = ['lightgbm', 'xgboost', 'random_forest', 'logistic']
METHODS = [
    'filter_mi',
    'filter_mrmr',
    'embedded_l1',
    'embedded_lgbm_gain',
    'wrapper_rfe',
    'xai_treeshap',
    'hybrid_corr_shap',
]

METHOD_LABELS = {
    'filter_mi': 'Filter: Mutual Information (MI)',
    'filter_mrmr': 'Filter: mRMR (Peng et al., 2005)',
    'embedded_l1': 'Embedded: L1 LASSO Logistic',
    'embedded_lgbm_gain': 'Embedded: LightGBM Split Gain',
    'wrapper_rfe': 'Wrapper: RFE (LightGBM)',
    'xai_treeshap': 'XAI: LightGBM TreeSHAP (Lundberg & Lee, 2017)',
    'hybrid_corr_shap': 'Hybrid: |r|<=0.90 Filter + TreeSHAP (Htun et al., 2023)',
}

CONFIG = {
    'xgboost': dict(
        n_estimators=300,
        max_depth=3,
        learning_rate=0.03,
        min_child_weight=25,
        reg_lambda=20.0,
        subsample=0.8,
        colsample_bytree=0.8,
        objective='multi:softprob',
        num_class=3,
        tree_method='hist',
        n_jobs=4,
    ),
    'lightgbm': dict(
        n_estimators=300,
        num_leaves=15,
        max_depth=5,
        learning_rate=0.03,
        min_child_samples=80,
        reg_lambda=20.0,
        class_weight='balanced',
        objective='multiclass',
        num_class=3,
        n_jobs=4,
        verbosity=-1,
    ),
    'random_forest': dict(
        n_estimators=300,
        max_depth=8,
        min_samples_leaf=20,
        max_features='sqrt',
        class_weight='balanced',
        n_jobs=4,
    ),
    'logistic': dict(
        C=0.1,
        max_iter=3000,
        solver='lbfgs',
        class_weight='balanced',
    ),
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    tmp.replace(path)


def origin_group_map(groups: dict[str, list[str]]) -> dict[str, str]:
    order = ['D0', 'D1', 'D2', 'D3_shock_cross', 'D4_omnibus', 'D6_ultra']
    mapping: dict[str, str] = {}
    for g in order:
        for col in groups[g]:
            mapping.setdefault(col, g)
    return mapping


def reference_preprocess(raw: np.ndarray, train_ids: np.ndarray, eval_ids: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Exact preprocessing from train_vnindex_single_models_full.py for parity assertion."""
    imputer = SimpleImputer(strategy='median', keep_empty_features=True)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        tr = imputer.fit_transform(raw[train_ids])
        ev = imputer.transform(raw[eval_ids])
    tr = np.concatenate([tr, np.isnan(raw[train_ids]).astype(float)], axis=1)
    ev = np.concatenate([ev, np.isnan(raw[eval_ids]).astype(float)], axis=1)
    scaler = StandardScaler()
    tr = np.clip(scaler.fit_transform(tr), -20, 20).astype(np.float32)
    ev = np.clip(scaler.transform(ev), -20, 20).astype(np.float32)
    return tr, ev


def precompute_fold_standardized(
    raw: np.ndarray,
    train_ids: np.ndarray,
    eval_ids: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Precompute column-wise imputed+standardized values and missing flags on train_ids only."""
    raw_tr = raw[train_ids]
    raw_ev = raw[eval_ids]
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        med = np.nanmedian(raw_tr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)

    imp_tr = np.where(np.isfinite(raw_tr), raw_tr, med[None, :])
    imp_ev = np.where(np.isfinite(raw_ev), raw_ev, med[None, :])

    miss_tr = np.isnan(raw_tr).astype(np.float64)
    miss_ev = np.isnan(raw_ev).astype(np.float64)

    def scale_pair(a_tr: np.ndarray, a_ev: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        mu = a_tr.mean(axis=0)
        sd = a_tr.std(axis=0, ddof=0)
        sd = np.where(sd > 0.0, sd, 1.0)
        z_tr = np.clip((a_tr - mu[None, :]) / sd[None, :], -20.0, 20.0).astype(np.float32)
        z_ev = np.clip((a_ev - mu[None, :]) / sd[None, :], -20.0, 20.0).astype(np.float32)
        return z_tr, z_ev

    z_val_tr, z_val_ev = scale_pair(imp_tr, imp_ev)
    z_miss_tr, z_miss_ev = scale_pair(miss_tr, miss_ev)
    assert np.isfinite(z_val_tr).all() and np.isfinite(z_val_ev).all()
    assert np.isfinite(z_miss_tr).all() and np.isfinite(z_miss_ev).all()
    return z_val_tr, z_val_ev, z_miss_tr, z_miss_ev


def slice_preprocessed(
    z_val_tr: np.ndarray,
    z_val_ev: np.ndarray,
    z_miss_tr: np.ndarray,
    z_miss_ev: np.ndarray,
    sel_idx: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    x_tr = np.concatenate([z_val_tr[:, sel_idx], z_miss_tr[:, sel_idx]], axis=1)
    x_ev = np.concatenate([z_val_ev[:, sel_idx], z_miss_ev[:, sel_idx]], axis=1)
    return x_tr, x_ev


def compute_mrmr_ranking(mi: np.ndarray, corr: np.ndarray) -> np.ndarray:
    """Greedy mRMR (Peng et al., 2005) maximizing normalized MI - mean(|corr|)."""
    n_feat = len(mi)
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


def fit_fold_selectors(
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    cols: list[str],
    fold_year: int,
) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray], list[dict[str, object]], dict[str, float]]:
    """Run all 7 feature selection rankings strictly on the fold's mature training matrix."""
    n_rows, n_feat = x_tr.shape
    timings: dict[str, float] = {}

    # 1. Mutual Information
    t0 = time.perf_counter()
    mi = mutual_info_classif(x_tr, y_tr, n_neighbors=5, random_state=SEED)
    rank_mi = np.argsort(-mi, kind='stable')
    timings['filter_mi'] = time.perf_counter() - t0

    # 2. Correlation matrix + mRMR
    t0 = time.perf_counter()
    corr = np.abs(np.corrcoef(x_tr, rowvar=False))
    corr = np.nan_to_num(corr, nan=0.0, posinf=0.0, neginf=0.0)
    np.fill_diagonal(corr, 1.0)
    rank_mrmr = compute_mrmr_ranking(mi, corr)
    timings['filter_mrmr'] = time.perf_counter() - t0

    # 3. Embedded L1 (LASSO Multinomial Logistic Regression)
    t0 = time.perf_counter()
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        l1_clf = LogisticRegression(
            penalty='l1',
            C=0.10,
            solver='liblinear',
            tol=1e-2,
            max_iter=200,
            class_weight='balanced',
            random_state=SEED,
        )
        l1_clf.fit(x_tr, y_tr)
    l1_imp = np.abs(l1_clf.coef_).sum(axis=0)
    rank_l1 = np.lexsort((-mi, -l1_imp))
    timings['embedded_l1'] = time.perf_counter() - t0

    # 4. Embedded LightGBM Split Gain
    t0 = time.perf_counter()
    lgb_sel = LGBMClassifier(
        n_estimators=300,
        num_leaves=15,
        max_depth=5,
        learning_rate=0.03,
        min_child_samples=80,
        reg_lambda=20.0,
        class_weight='balanced',
        objective='multiclass',
        num_class=3,
        importance_type='gain',
        n_jobs=4,
        random_state=SEED,
        verbosity=-1,
    )
    lgb_sel.fit(x_tr, y_tr)
    gain_imp = lgb_sel.feature_importances_.astype(np.float64)
    rank_gain = np.lexsort((-mi, -gain_imp))
    timings['embedded_lgbm_gain'] = time.perf_counter() - t0

    # 5. XAI Native LightGBM TreeSHAP
    t0 = time.perf_counter()
    contrib = np.asarray(lgb_sel.predict(x_tr, pred_contrib=True), dtype=np.float64)
    contrib = contrib.reshape(n_rows, 3, n_feat + 1)[:, :, :n_feat]
    shap_imp = np.abs(contrib).mean(axis=(0, 1))
    rank_shap = np.lexsort((-gain_imp, -shap_imp))
    timings['xai_treeshap'] = time.perf_counter() - t0

    # 6. Hybrid: Collinearity Filter (|r| <= 0.90) + TreeSHAP
    t0 = time.perf_counter()
    primary: list[int] = []
    secondary: list[int] = []
    dropped_pairs: list[dict[str, object]] = []
    for idx in rank_shap:
        idx_int = int(idx)
        if not primary:
            primary.append(idx_int)
            continue
        corrs_kept = corr[idx_int, primary]
        max_pos = int(np.argmax(corrs_kept))
        max_r = float(corrs_kept[max_pos])
        if max_r <= 0.90:
            primary.append(idx_int)
        else:
            kept_idx = primary[max_pos]
            secondary.append(idx_int)
            dropped_pairs.append(
                dict(
                    fold=fold_year,
                    feature_dropped=cols[idx_int],
                    feature_kept=cols[kept_idx],
                    abs_corr=round(max_r, 4),
                    shap_dropped=float(shap_imp[idx_int]),
                    shap_kept=float(shap_imp[kept_idx]),
                )
            )
    rank_hybrid = np.array(primary + secondary, dtype=int)
    timings['hybrid_corr_shap'] = time.perf_counter() - t0

    # 7. Wrapper: RFE with LightGBM
    t0 = time.perf_counter()
    rfe_est = LGBMClassifier(
        n_estimators=80,
        num_leaves=15,
        max_depth=5,
        learning_rate=0.05,
        min_child_samples=80,
        reg_lambda=20.0,
        class_weight='balanced',
        objective='multiclass',
        num_class=3,
        importance_type='gain',
        n_jobs=4,
        random_state=SEED,
        verbosity=-1,
    )
    rfe = RFE(estimator=rfe_est, n_features_to_select=15, step=45)
    rfe.fit(x_tr, y_tr)
    rank_rfe = np.lexsort((-shap_imp, rfe.ranking_))
    timings['wrapper_rfe'] = time.perf_counter() - t0

    rankings = {
        'filter_mi': rank_mi,
        'filter_mrmr': rank_mrmr,
        'embedded_l1': rank_l1,
        'embedded_lgbm_gain': rank_gain,
        'wrapper_rfe': rank_rfe,
        'xai_treeshap': rank_shap,
        'hybrid_corr_shap': rank_hybrid,
    }
    scores = {
        'mi': mi,
        'l1': l1_imp,
        'gain': gain_imp,
        'shap': shap_imp,
        'rfe_step_rank': rfe.ranking_.astype(np.float64),
        'hybrid_primary_count': np.full(n_feat, len(primary), dtype=np.float64),
    }
    return rankings, scores, dropped_pairs, timings


def fit_and_eval_model(
    model_name: str,
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    x_ev: np.ndarray,
    y_ev: np.ndarray,
) -> tuple[np.ndarray, float]:
    tick = time.perf_counter()
    params = dict(CONFIG[model_name], random_state=SEED)
    cls_map = {
        'xgboost': XGBClassifier,
        'lightgbm': LGBMClassifier,
        'random_forest': RandomForestClassifier,
        'logistic': LogisticRegression,
    }
    model = cls_map[model_name](**params)
    kwargs = {}
    if model_name == 'xgboost':
        cw = compute_class_weight('balanced', classes=np.arange(3), y=y_tr)
        kwargs['sample_weight'] = cw[y_tr]
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        model.fit(x_tr, y_tr, **kwargs)
    probs = model.predict_proba(x_ev)
    pred = probs.argmax(axis=1)
    elapsed = time.perf_counter() - tick
    return pred, elapsed


def compute_stability(fold_rankings: dict[int, dict[str, np.ndarray]], cols: list[str]) -> pd.DataFrame:
    years = sorted(fold_rankings.keys())
    rows = []
    for method in METHODS:
        for k in [20, 35, 50, 75, 100]:
            sets = {yr: set(cols[i] for i in fold_rankings[yr][method][:k]) for yr in years}
            jaccards = []
            for y1, y2 in combinations(years, 2):
                inter = len(sets[y1] & sets[y2])
                union = len(sets[y1] | sets[y2])
                jaccards.append(inter / union if union else 0.0)
            freq = {}
            for yr in years:
                for feat in sets[yr]:
                    freq[feat] = freq.get(feat, 0) + 1
            all5 = sum(1 for c in freq.values() if c == len(years))
            ge3 = sum(1 for c in freq.values() if c >= 3)
            rows.append(
                dict(
                    method=method,
                    method_label=METHOD_LABELS[method],
                    k=k,
                    mean_jaccard=float(np.mean(jaccards)),
                    min_jaccard=float(np.min(jaccards)),
                    unique_features_across_folds=len(freq),
                    in_all_5_folds=all5,
                    in_ge_3_folds=ge3,
                )
            )
    return pd.DataFrame(rows)


def build_consensus_table(
    fold_rankings: dict[int, dict[str, np.ndarray]],
    fold_scores: dict[int, dict[str, np.ndarray]],
    cols: list[str],
    group_map: dict[str, str],
) -> pd.DataFrame:
    years = sorted(fold_rankings.keys())
    n_feat = len(cols)
    rows = []
    for idx, feat in enumerate(cols):
        rec: dict[str, object] = {
            'feature': feat,
            'origin_group': group_map.get(feat, 'D6_ultra'),
        }
        for score_key, out_col in [
            ('shap', 'mean_shap'),
            ('gain', 'mean_gain'),
            ('mi', 'mean_mi'),
            ('l1', 'mean_l1'),
        ]:
            rec[out_col] = float(np.mean([fold_scores[yr][score_key][idx] for yr in years]))

        for m in ['hybrid_corr_shap', 'xai_treeshap', 'filter_mrmr', 'wrapper_rfe', 'embedded_l1']:
            ranks = [int(np.flatnonzero(fold_rankings[yr][m] == idx)[0]) + 1 for yr in years]
            rec[f'mean_rank_{m}'] = float(np.mean(ranks))

        rec['freq_hybrid_top20'] = sum(1 for yr in years if idx in set(fold_rankings[yr]['hybrid_corr_shap'][:20]))
        rec['freq_hybrid_top35'] = sum(1 for yr in years if idx in set(fold_rankings[yr]['hybrid_corr_shap'][:35]))
        rec['freq_hybrid_top50'] = sum(1 for yr in years if idx in set(fold_rankings[yr]['hybrid_corr_shap'][:50]))
        rec['freq_shap_top35'] = sum(1 for yr in years if idx in set(fold_rankings[yr]['xai_treeshap'][:35]))
        rec['freq_mrmr_top35'] = sum(1 for yr in years if idx in set(fold_rankings[yr]['filter_mrmr'][:35]))
        rec['freq_rfe_top35'] = sum(1 for yr in years if idx in set(fold_rankings[yr]['wrapper_rfe'][:35]))
        rows.append(rec)

    df = pd.DataFrame(rows)
    df = df.sort_values(
        ['freq_hybrid_top35', 'mean_rank_hybrid_corr_shap', 'mean_shap'],
        ascending=[False, True, False],
    ).reset_index(drop=True)
    df.insert(0, 'consensus_rank', np.arange(1, n_feat + 1))
    return df


def format_pct(val: float) -> str:
    return f'{val * 100:.2f}%'


def generate_markdown_report(
    out_dir: Path,
    summary_df: pd.DataFrame,
    stability_df: pd.DataFrame,
    consensus_df: pd.DataFrame,
    dropped_df: pd.DataFrame,
    selector_timings_df: pd.DataFrame,
    total_seconds: float,
) -> None:
    lines: list[str] = [
        '# Báo cáo Thực nghiệm Feature Selection trên Bộ 257 Đặc trưng (`D6_ultra`)',
        '',
        f'- **Thời gian hoàn tất:** {total_seconds:.1f} giây ({total_seconds / 60.0:.2f} phút)',
        '- **Tập dữ liệu:** `super_dataset.parquet` (5.187 phiên VN-Index, 03/01/2006–28/10/2026), tập `D6_ultra` gồm **257 đặc trưng thô** ($257 \\times 2 = 514$ chiều sau cờ thiếu dữ liệu).',
        '- **Giao thức đánh giá:** Purged Expanding Walk-Forward 5 folds đóng băng (2022, 2023, 2024, 2025, 2026 — tổng cộng **1.179 phiên test**).',
        '- **Chống rò rỉ tương lai (Zero Leakage):** Toàn bộ quá trình điền thiếu, chuẩn hóa, tính tương quan, Mutual Information, L1, LightGBM Gain, RFE và TreeSHAP đều được fit **duy nhất trên tập Train đã trưởng thành nhãn** (`Date < test_start` và `label_end_date < test_start`) của từng fold.',
        '',
        '---',
        '',
        '## 1. Kết luận nhanh: Giảm từ 257 features xuống bao nhiêu thì hiệu quả?',
        '',
    ]

    # Best compact subset (K < 257) vs baseline K=257 per model
    lines.append('| Mô hình | Baseline 257 features (Mean / Pooled Macro-F1) | Cấu hình Feature Selection tốt nhất ($K < 257$) | Số features $K$ | Tỷ lệ giảm | Mean 5Y Macro-F1 | Chênh lệch Mean | Pooled Macro-F1 | Tốc độ fit (s) |')
    lines.append('|---|---:|---|---:|---:|---:|---:|---:|---:|')
    best_overall_rows = []
    for m in MODELS:
        base_row = summary_df[(summary_df.model == m) & (summary_df.k == 257)].iloc[0]
        compact = summary_df[(summary_df.model == m) & (summary_df.k < 257)].sort_values(
            ['mean_macro_f1', 'pooled_macro_f1'], ascending=[False, False]
        )
        best = compact.iloc[0]
        best_overall_rows.append((m, base_row, best))
        delta = (best.mean_macro_f1 - base_row.mean_macro_f1) * 100.0
        red = (1.0 - best.k / 257.0) * 100.0
        lines.append(
            f"| **{m}** | {format_pct(base_row.mean_macro_f1)} / {format_pct(base_row.pooled_macro_f1)} | "
            f"`{best.method}` | **{int(best.k)}** | -{red:.1f}% | "
            f"**{format_pct(best.mean_macro_f1)}** | {delta:+.2f} đ% | {format_pct(best.pooled_macro_f1)} | "
            f"{best.mean_fit_seconds:.2f}s (vs {base_row.mean_fit_seconds:.2f}s) |"
        )

    lines += [
        '',
        '---',
        '',
        '## 2. Đường cong Hiệu năng theo Số lượng Đặc trưng $K$ (Mean 5Y Macro-F1 %)',
        '',
        'Mỗi bảng dưới đây so sánh trực tiếp 7 kỹ thuật Feature Selection tại các ngưỡng $K \\in \\{20, 35, 50, 75, 100\\}$ so với Baseline dùng toàn bộ **257** features.',
        '',
    ]

    for m in MODELS:
        base_row = summary_df[(summary_df.model == m) & (summary_df.k == 257)].iloc[0]
        lines.append(f'### 2.{MODELS.index(m) + 1}. Mô hình `{m}` (Baseline 257 features: Mean F1 = **{format_pct(base_row.mean_macro_f1)}**, Pooled F1 = **{format_pct(base_row.pooled_macro_f1)}**)')
        lines.append('')
        lines.append('| Kỹ thuật Feature Selection | K=20 | K=35 | K=50 | K=75 | K=100 | K=257 (Full) | Tốt nhất ($K<257$) |')
        lines.append('|---|---:|---:|---:|---:|---:|---:|---|')
        for method in METHODS:
            sub = summary_df[(summary_df.model == m) & (summary_df.method == method)]
            vals = {}
            for k in K_LIST:
                r = sub[sub.k == k].iloc[0]
                vals[k] = r.mean_macro_f1
            best_k = max([20, 35, 50, 75, 100], key=lambda kk: vals[kk])
            delta_b = (vals[best_k] - vals[257]) * 100.0
            lines.append(
                f"| `{method}` | {vals[20]*100:.2f}% | {vals[35]*100:.2f}% | {vals[50]*100:.2f}% | "
                f"{vals[75]*100:.2f}% | {vals[100]*100:.2f}% | {vals[257]*100:.2f}% | "
                f"**K={best_k} ({vals[best_k]*100:.2f}%, {delta_b:+.2f} đ%)** |"
            )
        lines.append('')

    lines += [
        '---',
        '',
        '## 3. Chi tiết Cấu hình Tối ưu & Thời gian chạy Selector',
        '',
        '### 3.1. Thời gian thực thi trung bình mỗi fold của các thuật toán chọn lọc (trên 257 cột)',
        '',
        '| Thuật toán | Trung bình / Fold (s) | Nhóm phương pháp |',
        '|---|---:|---|',
    ]
    for method in METHODS:
        t_mean = selector_timings_df[method].mean()
        lines.append(f'| `{method}` | {t_mean:.2f}s | {METHOD_LABELS[method]} |')

    lines += [
        '',
        '### 3.2. Độ ổn định tập đặc trưng qua 5 năm Walk-Forward (Jaccard Similarity)',
        '',
        'Chỉ số Jaccard trung bình giữa 10 cặp fold (2022–2026) đo mức độ nhất quán của tập đặc trưng được chọn khi mở rộng dữ liệu theo thời gian:',
        '',
        '| Kỹ thuật | K=20 Jaccard (All-5 / >=3 folds) | K=35 Jaccard (All-5 / >=3 folds) | K=50 Jaccard (All-5 / >=3 folds) |',
        '|---|---:|---:|---:|',
    ]
    for method in METHODS:
        cells = []
        for k in [20, 35, 50]:
            sr = stability_df[(stability_df.method == method) & (stability_df.k == k)].iloc[0]
            cells.append(f"{sr.mean_jaccard:.3f} ({int(sr.in_all_5_folds)} / {int(sr.in_ge_3_folds)})")
        lines.append(f"| `{method}` | {cells[0]} | {cells[1]} | {cells[2]} |")

    lines += [
        '',
        '---',
        '',
        '## 4. Phân tích Đa cộng tuyến: Những đặc trưng dư thừa ($|r| > 0.90$) bị loại bỏ',
        '',
    ]
    if len(dropped_df):
        per_fold_dropped = dropped_df.groupby('fold').size()
        mean_dropped = float(per_fold_dropped.mean())
        lines.append(
            f'Trong kỹ thuật `hybrid_corr_shap`, trung bình mỗi fold có **{mean_dropped:.1f} / 257 đặc trưng** '
            f'bị đẩy ra khỏi danh sách ưu tiên vì có hệ số tương quan $|r| > 0.90$ với một đặc trưng khác có điểm TreeSHAP cao hơn.'
        )
        lines.append('')
        agg_drop = (
            dropped_df.groupby(['feature_dropped', 'feature_kept'])
            .agg(
                folds_dropped=('fold', 'count'),
                mean_abs_corr=('abs_corr', 'mean'),
                mean_shap_dropped=('shap_dropped', 'mean'),
                mean_shap_kept=('shap_kept', 'mean'),
            )
            .reset_index()
            .sort_values(['folds_dropped', 'mean_abs_corr'], ascending=[False, False])
            .head(20)
        )
        lines.append('| Đặc trưng bị loại | Trùng thông tin với (giữ lại) | Số fold trùng | $|r|$ trung bình | SHAP (bị loại vs giữ lại) |')
        lines.append('|---|---|---:|---:|---:|')
        for _, r in agg_drop.iterrows():
            lines.append(
                f"| `{r.feature_dropped}` | `{r.feature_kept}` | {int(r.folds_dropped)}/5 | {r.mean_abs_corr:.4f} | "
                f"{r.mean_shap_dropped:.5f} vs {r.mean_shap_kept:.5f} |"
            )
    else:
        lines.append('Không có cặp nào vượt ngưỡng $|r| > 0.90$.')

    lines += [
        '',
        '---',
        '',
        '## 5. Top 35 Đặc trưng Cốt lõi Đồng thuận cao nhất (từ 257 features)',
        '',
        'Bảng dưới đây xếp hạng 35 đặc trưng có tần suất xuất hiện trong Top-35 của `hybrid_corr_shap` và hạng trung bình ổn định nhất qua 5 năm (2022–2026):',
        '',
        '| Hạng | Tên đặc trưng | Nhóm gốc | Tần suất Top-35 (Hybrid) | Hạng TB Hybrid | Mean TreeSHAP | Mean MI | Tần suất Top-35 (mRMR) |',
        '|---:|---|---|---:|---:|---:|---:|---:|',
    ]
    for _, r in consensus_df.head(35).iterrows():
        lines.append(
            f"| {int(r.consensus_rank)} | `{r.feature}` | `{r.origin_group}` | "
            f"{int(r.freq_hybrid_top35)}/5 | {r.mean_rank_hybrid_corr_shap:.1f} | "
            f"{r.mean_shap:.5f} | {r.mean_mi:.5f} | {int(r.freq_mrmr_top35)}/5 |"
        )

    lines += [
        '',
        '### Phân bố Top 35 đặc trưng theo nhóm nguồn dữ liệu (`D0`–`D6`)',
        '',
        '| Nhóm gốc | Số lượng trong Top 35 | Tỷ trọng trong Top 35 | Tổng số trong 257 |',
        '|---|---:|---:|---:|',
    ]
    top35_counts = consensus_df.head(35)['origin_group'].value_counts()
    total_counts = consensus_df['origin_group'].value_counts()
    for g in ['D0', 'D1', 'D2', 'D3_shock_cross', 'D4_omnibus', 'D6_ultra']:
        c35 = int(top35_counts.get(g, 0))
        ctot = int(total_counts.get(g, 0))
        lines.append(f'| `{g}` | {c35} | {c35 / 35 * 100:.1f}% | {ctot} |')

    lines += [
        '',
        '---',
        '',
        '## 6. Tài liệu trích dẫn chuẩn học thuật cho Báo cáo',
        '',
        '1. **Guyon, I., & Elisseeff, A. (2003).** *An Introduction to Variable and Feature Selection.* JMLR, 3, 1157–1182.',
        '2. **Peng, H., Long, F., & Ding, C. (2005).** *Feature selection based on mutual information criteria of max-dependency, max-relevance, and min-redundancy.* IEEE TPAMI, 27(8), 1226–1238.',
        '3. **Chandrashekar, G., & Sahin, F. (2014).** *A survey on feature selection methods.* Computers & Electrical Engineering, 40(1), 16–28.',
        '4. **Li, J., Cheng, K., Wang, S., et al. (2017).** *Feature Selection: A Data Perspective.* ACM Computing Surveys, 50(6), 1–45.',
        '5. **Lundberg, S. M., & Lee, S.-I. (2017).** *A Unified Approach to Interpreting Model Predictions.* NeurIPS 30 (SHAP / TreeSHAP).',
        '6. **Htun, H. H., Biehl, M., & Petkov, N. (2023).** *Survey of feature selection and extraction techniques for stock market prediction.* Financial Innovation, 9(1), 26. DOI: 10.1186/s40854-022-00441-7.',
        '',
    ]
    (out_dir / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')


def main() -> None:
    t_start = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    frame = pd.read_parquet(DATA_PATH).sort_index()
    groups = json.loads(GROUPS_PATH.read_text(encoding='utf-8'))
    folds = json.loads(FOLDS_PATH.read_text(encoding='utf-8'))

    cols = groups['D6_ultra']
    assert frame.index.is_unique and len(frame) == 5187, f'Unexpected frame length: {len(frame)}'
    assert len(cols) == 257, f'Expected 257 features in D6_ultra, got {len(cols)}'
    assert not any(c in cols for c in ['label', 'future_log_return', 'label_end_date', 'horizon_sigma'])

    group_map = origin_group_map(groups)
    raw = frame[cols].to_numpy(dtype=np.float64)
    mature = frame.label.notna().to_numpy() & (np.arange(len(frame)) >= 59)

    fold_rankings: dict[int, dict[str, np.ndarray]] = {}
    fold_scores: dict[int, dict[str, np.ndarray]] = {}
    all_dropped: list[dict[str, object]] = []
    selector_timings_rows: list[dict[str, float]] = []
    fold_records: list[dict[str, object]] = []
    pred_store: dict[tuple[str, int, str], list[tuple[np.ndarray, np.ndarray]]] = {}

    for fold_idx, fold in enumerate(folds):
        year = int(fold['year'])
        eval_ids = frame.index.get_indexer(pd.to_datetime(fold['evaluation_dates']))
        assert (eval_ids >= 0).all()
        boundary = frame.index[eval_ids[0]]
        tr_ids = np.flatnonzero(mature & (frame.index < boundary) & (frame.label_end_date < boundary))
        assert len(tr_ids) == int(fold['train_rows']), f'Train row mismatch for {year}'
        assert frame.iloc[tr_ids].label_end_date.max() < boundary, f'Leakage detected in fold {year}!'

        y_tr = frame.iloc[tr_ids].label.to_numpy(dtype=int)
        y_ev = frame.iloc[eval_ids].label.to_numpy(dtype=int)

        z_val_tr, z_val_ev, z_miss_tr, z_miss_ev = precompute_fold_standardized(raw, tr_ids, eval_ids)

        if fold_idx == 0:
            # Verify exact parity with SimpleImputer + StandardScaler from train_vnindex_single_models_full.py
            ref_tr, ref_ev = reference_preprocess(raw, tr_ids, eval_ids)
            all_idx = np.arange(len(cols), dtype=int)
            fast_tr, fast_ev = slice_preprocessed(z_val_tr, z_val_ev, z_miss_tr, z_miss_ev, all_idx)
            assert np.allclose(ref_tr, fast_tr, atol=1e-5), 'Preprocess train parity failed!'
            assert np.allclose(ref_ev, fast_ev, atol=1e-5), 'Preprocess eval parity failed!'
            print(f'[PARITY PASS] Fold {year}: vectorized preprocess matches reference SimpleImputer+StandardScaler (atol=1e-5).', flush=True)

        print(f'\n--- Fold {year}: train={len(tr_ids)}, test={len(eval_ids)}, max_train_label_end={frame.iloc[tr_ids].label_end_date.max().date()} < {boundary.date()} ---', flush=True)
        rankings, scores, dropped_pairs, timings = fit_fold_selectors(z_val_tr, y_tr, cols, year)
        fold_rankings[year] = rankings
        fold_scores[year] = scores
        all_dropped.extend(dropped_pairs)
        selector_timings_rows.append(timings)
        print('  Selectors done:', {k: round(v, 2) for k, v in timings.items()}, f'| dropped(|r|>0.90)={len(dropped_pairs)}', flush=True)

        # Evaluate K=257 baseline once per (fold, model)
        baseline_cache: dict[str, tuple[np.ndarray, float, float, float, float]] = {}
        all_idx = np.arange(len(cols), dtype=int)
        x_tr_full, x_ev_full = slice_preprocessed(z_val_tr, z_val_ev, z_miss_tr, z_miss_ev, all_idx)
        for model_name in MODELS:
            pred, fit_sec = fit_and_eval_model(model_name, x_tr_full, y_tr, x_ev_full, y_ev)
            mf1 = float(f1_score(y_ev, pred, labels=[0, 1, 2], average='macro', zero_division=0))
            acc = float(accuracy_score(y_ev, pred))
            creport = classification_report(y_ev, pred, labels=[0, 1, 2], output_dict=True, zero_division=0)
            bear_rec = float(creport['0']['recall'])
            baseline_cache[model_name] = (pred, fit_sec, mf1, acc, bear_rec)
        print(
            '  Baseline K=257 F1:',
            {m: round(baseline_cache[m][2] * 100, 2) for m in MODELS},
            flush=True,
        )

        for method in METHODS:
            ranking = rankings[method]
            for k in K_LIST:
                if k == 257:
                    for model_name in MODELS:
                        pred, fit_sec, mf1, acc, bear_rec = baseline_cache[model_name]
                        fold_records.append(
                            dict(
                                method=method,
                                k=257,
                                model=model_name,
                                fold=year,
                                n_train=len(tr_ids),
                                n_test=len(eval_ids),
                                processed_dim=514,
                                macro_f1=mf1,
                                accuracy=acc,
                                bear_recall=bear_rec,
                                fit_seconds=fit_sec,
                            )
                        )
                        pred_store.setdefault((method, 257, model_name), []).append((y_ev, pred))
                    continue

                sel_idx = ranking[:k]
                x_tr_k, x_ev_k = slice_preprocessed(z_val_tr, z_val_ev, z_miss_tr, z_miss_ev, sel_idx)
                for model_name in MODELS:
                    pred, fit_sec = fit_and_eval_model(model_name, x_tr_k, y_tr, x_ev_k, y_ev)
                    mf1 = float(f1_score(y_ev, pred, labels=[0, 1, 2], average='macro', zero_division=0))
                    acc = float(accuracy_score(y_ev, pred))
                    creport = classification_report(y_ev, pred, labels=[0, 1, 2], output_dict=True, zero_division=0)
                    bear_rec = float(creport['0']['recall'])
                    fold_records.append(
                        dict(
                            method=method,
                            k=k,
                            model=model_name,
                            fold=year,
                            n_train=len(tr_ids),
                            n_test=len(eval_ids),
                            processed_dim=int(x_tr_k.shape[1]),
                            macro_f1=mf1,
                            accuracy=acc,
                            bear_recall=bear_rec,
                            fit_seconds=fit_sec,
                        )
                    )
                    pred_store.setdefault((method, k, model_name), []).append((y_ev, pred))
            print(f'  Done method={method} ({len(K_LIST)} K-levels x {len(MODELS)} models)', flush=True)

    fold_df = pd.DataFrame(fold_records)
    fold_df.to_csv(OUT_DIR / 'fold_metrics.csv', index=False)

    # Aggregate 5-year summary including Pooled Macro-F1 across all 1,179 evaluation days
    summary_rows = []
    for (method, k, model_name), grp in fold_df.groupby(['method', 'k', 'model']):
        pairs = pred_store[(method, int(k), model_name)]
        all_y_true = np.concatenate([p[0] for p in pairs])
        all_y_pred = np.concatenate([p[1] for p in pairs])
        assert len(all_y_true) == 1179
        pooled_f1 = float(f1_score(all_y_true, all_y_pred, labels=[0, 1, 2], average='macro', zero_division=0))
        pooled_acc = float(accuracy_score(all_y_true, all_y_pred))
        yr_map = {int(r.fold): float(r.macro_f1) for _, r in grp.iterrows()}
        summary_rows.append(
            dict(
                method=method,
                method_label=METHOD_LABELS[method],
                k=int(k),
                feature_reduction_pct=round((1.0 - int(k) / 257.0) * 100.0, 2),
                model=model_name,
                mean_macro_f1=float(grp.macro_f1.mean()),
                pooled_macro_f1=pooled_f1,
                std_year_macro_f1=float(grp.macro_f1.std()),
                worst_year_macro_f1=float(grp.macro_f1.min()),
                mean_accuracy=float(grp.accuracy.mean()),
                pooled_accuracy=pooled_acc,
                mean_bear_recall=float(grp.bear_recall.mean()),
                mean_fit_seconds=float(grp.fit_seconds.mean()),
                f1_2022=yr_map[2022],
                f1_2023=yr_map[2023],
                f1_2024=yr_map[2024],
                f1_2025=yr_map[2025],
                f1_2026=yr_map[2026],
            )
        )

    summary_df = pd.DataFrame(summary_rows).sort_values(['model', 'mean_macro_f1'], ascending=[True, False])
    summary_df.to_csv(OUT_DIR / 'summary_by_method_k.csv', index=False)

    stability_df = compute_stability(fold_rankings, cols)
    stability_df.to_csv(OUT_DIR / 'feature_stability.csv', index=False)

    consensus_df = build_consensus_table(fold_rankings, fold_scores, cols, group_map)
    consensus_df.to_csv(OUT_DIR / 'top_features_consensus.csv', index=False)

    dropped_df = pd.DataFrame(all_dropped)
    dropped_df.to_csv(OUT_DIR / 'redundant_pairs_dropped.csv', index=False)

    selector_timings_df = pd.DataFrame(selector_timings_rows)
    selector_timings_df.to_csv(OUT_DIR / 'selector_timings.csv', index=False)

    total_seconds = time.time() - t_start
    generate_markdown_report(
        OUT_DIR,
        summary_df,
        stability_df,
        consensus_df,
        dropped_df,
        selector_timings_df,
        total_seconds,
    )

    write_json(
        OUT_DIR / 'run_manifest.json',
        dict(
            dataset_sha256=sha256(DATA_PATH),
            groups_sha256=sha256(GROUPS_PATH),
            folds_sha256=sha256(FOLDS_PATH),
            raw_feature_count=len(cols),
            k_list=K_LIST,
            models=MODELS,
            methods=METHODS,
            total_fold_evals=len(fold_df),
            total_elapsed_seconds=round(total_seconds, 2),
            strict_zero_leakage=True,
            seed=SEED,
        ),
    )

    print(f'\nCOMPLETE in {total_seconds:.1f}s! Reports written to {OUT_DIR}', flush=True)


if __name__ == '__main__':
    main()

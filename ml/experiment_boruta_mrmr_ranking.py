"""Boruta + mRMR Feature Selection, Nested Walk-Forward Validation, and Ranked Charts.

Implements:
1. Exact Boruta all-relevant wrapper (Kursa & Rudnicki, 2010) with shadow features,
   two-sided binomial test + Benjamini-Hochberg FDR adjustment across 5 purged folds.
2. Combined Boruta + mRMR (Peng et al., 2005) ranking and unbiased Nested Walk-Forward
   selection of (selector, K) on purged inner validation (252 sessions) before outer testing.
3. Master top-down feature ranking (257 features) with Vietnamese financial descriptions,
   signed TreeSHAP Bull/Bear direction, and 4 publication-grade charts exported to both
   ml/reports/boruta_mrmr_20261119/charts/ and docs/bao_cao_nien_luan/assets/.
"""
from __future__ import annotations

import os

os.environ['OMP_NUM_THREADS'] = '4'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

import hashlib
import json
import shutil
import time
import warnings
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from scipy.stats import binom
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import mutual_info_classif
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.utils.class_weight import compute_class_weight
from xgboost import XGBClassifier

plt.rcParams['font.family'] = 'DejaVu Sans'
plt.rcParams['axes.unicode_minus'] = False

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / 'data/super_vnindex_2006_2026/super_dataset.parquet'
GROUPS_PATH = ROOT / 'data/super_vnindex_2006_2026/feature_groups.json'
FOLDS_PATH = ROOT / 'reports/team_trend_all_history_20261106/folds.json'
PREV_FS_DIR = ROOT / 'reports/feature_selection_d6_20261118'
OUT_DIR = ROOT / 'reports/boruta_mrmr_20261119'
CHARTS_DIR = OUT_DIR / 'charts'
THESIS_ASSETS_DIR = ROOT.parent / 'docs/bao_cao_nien_luan/assets'

SEED = 42
MODELS = ['lightgbm', 'xgboost', 'random_forest']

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
}

FEATURE_VI_MAP = {
    'shock_downside_hv60': 'Biến động giảm giá 60 phiên (Downside HV60)',
    'idx_vol20': 'Biến động chỉ số VN-Index 20 phiên (HV20)',
    'idx_vol60': 'Biến động chỉ số VN-Index 60 phiên (HV60)',
    'idx_atr14_pct': 'Biên độ dao động thực ATR14 (% giá)',
    'cs_put_through_share_ma20': 'Tỷ trọng giao dịch thỏa thuận TB 20 phiên',
    'shock_drawdown252': 'Mức sụt giảm từ đỉnh 1 năm (Drawdown 252p)',
    'idx_drawdown120': 'Mức sụt giảm từ đỉnh 120 phiên',
    'idx_drawdown60': 'Mức sụt giảm từ đỉnh 60 phiên',
    'ext_us10y_level': 'Lợi suất trái phiếu Chính phủ Mỹ 10 năm (US10Y)',
    'ext_us3m_level': 'Lợi suất tín phiếu Kho bạc Mỹ 3 tháng (US3M)',
    'ext_us3m_chg20': 'Biến động lợi suất Mỹ 3 tháng (20 phiên)',
    'ext_us_yield_curve_10y_3m': 'Độ dốc đường cong lợi suất Mỹ (10Y - 3M)',
    'ext_dxy_ret60': 'Xu hướng chỉ số đồng USD (DXY 60 phiên)',
    'ext_dxy_dist_ma50': 'Khoảng cách chỉ số DXY so với MA50',
    'vn30_vol20': 'Biến động rổ VN30 trong 20 phiên',
    'vn100_vol20': 'Biến động rổ VN100 trong 20 phiên',
    'shock_volatility20_60': 'Tỷ số biến động ngắn/dài (Vol20 / Vol60)',
    'shock_volatility5_20': 'Tỷ số biến động cực ngắn (Vol5 / Vol20)',
    'ext_cal_cos_doy': 'Tính chu kỳ mùa vụ trong năm (Cos DOY)',
    'ext_cal_sin_doy': 'Tính chu kỳ mùa vụ trong năm (Sin DOY)',
    'stocks_observed_count': 'Số cổ phiếu HOSE hoạt động trong rổ',
    'stocks_return_count': 'Số cổ phiếu có dữ liệu lợi suất hợp lệ',
    'ext_nikkei_dist_ma50': 'Xu hướng chứng khoán Nhật (Nikkei vs MA50)',
    'ext_shanghai_dist_ma50': 'Xu hướng chứng khoán Trung Quốc (Shanghai vs MA50)',
    'ext_hangseng_dist_ma50': 'Xu hướng chứng khoán Hồng Kông (Hang Seng vs MA50)',
    'idx_ma50_200': 'Tín hiệu xu hướng dài hạn MA50 / MA200',
    'idx_dist_ma200': 'Khoảng cách VN-Index so với MA200',
    'idx_dist_ma50': 'Khoảng cách VN-Index so với MA50',
    'idx_slope_ma50': 'Độ dốc đường xu hướng trung hạn MA50',
    'ext_vix_log_level': 'Chỉ số sợ hãi thị trường Mỹ (Log VIX)',
    'ext_vix_dist_ma60': 'Biến động VIX so với nền MA60',
    'ext_vix_z60': 'Z-score chỉ số sợ hãi VIX (60 phiên)',
    'ext_vix_stretch_interaction': 'Tương tác căng giá VN-Index x VIX',
    'ext_gold_ret60': 'Xu hướng giá Vàng thế giới 60 phiên',
    'ext_gold_dist_ma50': 'Khoảng cách giá Vàng so với MA50',
    'ext_oil_dist_ma50': 'Khoảng cách giá Dầu thô so với MA50',
    'ext_sp500_ret60': 'Lợi suất chỉ số S&P 500 trong 60 phiên',
    'ext_sp500_dist_ma50': 'Khoảng cách S&P 500 so với MA50',
    'ext_nasdaq_dist_ma50': 'Khoảng cách Nasdaq so với MA50',
    'ext_eem_ret60': 'Xu hướng ETF thị trường mới nổi (EEM 60p)',
    'ext_usdvnd_ret20': 'Biến động tỷ giá USD/VND 20 phiên',
    'ext_usdvnd_ret60': 'Biến động tỷ giá USD/VND 60 phiên',
    'ext_usdvnd_dist_ma50': 'Áp lực tỷ giá USD/VND so với MA50',
    'vn30_corr60': 'Tương quan 60 phiên VN30 với VN-Index',
    'vn30_spread20': 'Chênh lệch hiệu suất 20p (VN30 - VN-Index)',
    'vn100_ret60': 'Lợi suất rổ VN100 trong 60 phiên',
    'cs_limit_up_ma5': 'Tỷ lệ cổ phiếu tăng trần TB 5 phiên',
    'cs_limit_down_ma5': 'Tỷ lệ cổ phiếu giảm sàn TB 5 phiên',
    'cs_above_ma200': 'Tỷ lệ cổ phiếu nằm trên MA200 (Độ rộng dài)',
    'stocks_above_ma50': 'Tỷ lệ cổ phiếu nằm trên MA50',
    'stocks_above_ma20': 'Tỷ lệ cổ phiếu nằm trên MA20',
    'stocks_top5_subset_share': 'Mức tập trung vốn hóa Top 5 cổ phiếu lớn',
    'shock_amihud_illiquidity20': 'Chỉ số kém thanh khoản Amihud 20 phiên',
    'shock_amihud_ratio20_60': 'Tỷ số biến đổi thanh khoản Amihud 20/60',
    'cs_sec_bank_minus_re20': 'Sức mạnh tương đối Ngân hàng - BĐS (20p)',
    'cs_sec_industrial_consumer_rel20': 'Sức mạnh nhóm Công nghiệp & Tiêu dùng (20p)',
    'cs_sec_brokers_rel20': 'Sức mạnh nhóm Chứng khoán (20p)',
    'cs_sec_brokers_abv20': 'Tỷ lệ mã Chứng khoán trên MA20',
    'cs_sec_banks_abv20': 'Tỷ lệ mã Ngân hàng trên MA20',
    'cs_sec_realestate_abv20': 'Tỷ lệ mã Bất động sản trên MA20',
    'shock_skew20': 'Độ lệch phân phối lợi suất 20 phiên (Skew)',
    'shock_vol_log_ratio60': 'Đột biến thanh khoản VN-Index so với TB 60p',
    'etf_corr30': 'Tương quan 30p quỹ ETF E1VFVN30 với chỉ số',
    'etf_hv20': 'Biến động quỹ ETF E1VFVN30 (20 phiên)',
    'ext_news_net_mean_ma20': 'Điểm sắc thái tin tức TB 20 phiên',
    'ext_news_bull_ratio_ma20': 'Tỷ lệ tin tức tích cực TB 20 phiên',
    'ext_vnd_price_to_earnings': 'Định giá thị trường P/E VN-Index',
    'ext_vnd_price_to_book': 'Định giá thị trường P/B VN-Index',
    'ext_vnd_dividend_yield': 'Tỷ suất cổ tức thị trường (%)',
    'ext_vn_equity_risk_premium_proxy': 'Phần bù rủi ro cổ phiếu (1/P/E - US10Y)',
    'ext_vnd_over_ma200d_pct_cr': 'Tỷ lệ cổ phiếu thị trường trên MA200 (VNDirect)',
    'ext_vnd_nmvalue_avg_cr_1y': 'Giá trị giao dịch khớp lệnh TB 1 năm',
    'idx_log_volume': 'Logarit khối lượng khớp lệnh VN-Index',
    'idx_ret60': 'Lợi suất VN-Index 60 phiên',
    'shock_momentum_z60': 'Xung lượng chuẩn hóa 60 phiên',
}


def feature_domain(feat: str) -> str:
    if any(k in feat for k in ['vol', 'hv', 'atr', 'drawdown', 'shock_', 'skew', 'kurt', 'vix']):
        return 'Biến động & Rủi ro'
    if feat.startswith('ext_vnd_') or feat.startswith('ext_vn_equity') or feat.startswith('ext_news_'):
        return 'Định giá & Tin tức'
    if feat.startswith('ext_'):
        return 'Vĩ mô & Liên thị trường'
    if any(k in feat for k in ['stocks_', 'cs_', 'amihud', 'volume', 'put_through', 'limit_', 'dvol', 'etf_', 'vnmid', 'vnsml', 'vn30_', 'vn100_']):
        return 'Độ rộng & Thanh khoản'
    return 'Xu hướng & Kỹ thuật'


def feature_vi_label(feat: str) -> str:
    if feat in FEATURE_VI_MAP:
        return FEATURE_VI_MAP[feat]
    return feat


def origin_group_map(groups: dict[str, list[str]]) -> dict[str, str]:
    order = ['D0', 'D1', 'D2', 'D3_shock_cross', 'D4_omnibus', 'D6_ultra']
    mapping: dict[str, str] = {}
    for g in order:
        for col in groups[g]:
            mapping.setdefault(col, g)
    return mapping


def precompute_fold_standardized(
    raw: np.ndarray,
    train_ids: np.ndarray,
    eval_ids: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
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


def bh_adjust(p_vals: np.ndarray) -> np.ndarray:
    n = len(p_vals)
    if n == 0:
        return p_vals
    order = np.argsort(p_vals)
    ordered_p = p_vals[order]
    ranks = np.arange(1, n + 1, dtype=np.float64)
    adj = np.minimum.accumulate((ordered_p * n / ranks)[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    out = np.empty(n, dtype=np.float64)
    out[order] = adj
    return out


def run_boruta(
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    max_iter: int = 40,
    perc: int = 95,
    alpha: float = 0.01,
    seed: int = SEED,
) -> dict[str, object]:
    """Exact Boruta algorithm (Kursa & Rudnicki, 2010) on imputed/scaled training matrix."""
    n_rows, n_feat = x_tr.shape
    status = np.zeros(n_feat, dtype=int)  # 0=Tentative, 1=Confirmed, -1=Rejected
    hits = np.zeros(n_feat, dtype=int)
    iters_tested = np.zeros(n_feat, dtype=int)
    imp_history: list[list[float]] = [[] for _ in range(n_feat)]
    mzsa_history: list[float] = []
    max_shad_history: list[float] = []

    for it in range(1, max_iter + 1):
        tent_idx = np.flatnonzero(status == 0)
        if len(tent_idx) == 0:
            break
        active_idx = np.flatnonzero(status >= 0)
        if len(active_idx) == 0:
            break

        rng = np.random.default_rng(seed + it * 101)
        x_act = x_tr[:, active_idx]
        # Ensure at least 5 shadow features so percentile estimate is well-behaved
        shad_cols = []
        rep = 1 if len(active_idx) >= 5 else int(np.ceil(5 / len(active_idx)))
        for _ in range(rep):
            for c_i in range(len(active_idx)):
                perm = rng.permutation(n_rows)
                shad_cols.append(x_act[perm, c_i])
        x_shadow = np.column_stack(shad_cols)
        x_comb = np.hstack([x_act, x_shadow])

        rf = RandomForestClassifier(
            n_estimators=150,
            max_depth=7,
            min_samples_leaf=15,
            max_features='sqrt',
            class_weight='balanced',
            n_jobs=4,
            random_state=seed + it,
        )
        rf.fit(x_comb, y_tr)
        imps = rf.feature_importances_
        imp_real = imps[:len(active_idx)]
        imp_shad = imps[len(active_idx):]

        mzsa = float(np.percentile(imp_shad, perc))
        max_shad = float(np.max(imp_shad))
        mzsa_history.append(mzsa)
        max_shad_history.append(max_shad)

        for local_i, feat_i in enumerate(active_idx):
            val = float(imp_real[local_i])
            imp_history[feat_i].append(val)
            if status[feat_i] == 0:
                iters_tested[feat_i] += 1
                if val > mzsa:
                    hits[feat_i] += 1

        if it >= 10:
            tent_now = np.flatnonzero(status == 0)
            if len(tent_now) > 0:
                n_tests = iters_tested[tent_now]
                h_vals = hits[tent_now]
                p_conf = binom.sf(h_vals - 1, n_tests, 0.5)
                p_rej = binom.cdf(h_vals, n_tests, 0.5)
                p_conf_adj = bh_adjust(p_conf)
                p_rej_adj = bh_adjust(p_rej)
                for j, feat_j in enumerate(tent_now):
                    if p_conf_adj[j] <= alpha and p_rej_adj[j] > alpha:
                        status[feat_j] = 1
                    elif p_rej_adj[j] <= alpha and p_conf_adj[j] > alpha:
                        status[feat_j] = -1

    mzsa_mean = float(np.mean(mzsa_history))
    mzsa_std = float(np.std(mzsa_history)) + 1e-12
    max_shadow_mean = float(np.mean(max_shad_history))

    mean_imp = np.array([float(np.mean(h)) if h else 0.0 for h in imp_history], dtype=np.float64)
    boruta_z = (mean_imp - mzsa_mean) / mzsa_std
    hit_rate = np.array([hits[j] / max(1, iters_tested[j]) for j in range(n_feat)], dtype=np.float64)

    status_map = {1: 'Confirmed', 0: 'Tentative', -1: 'Rejected'}
    status_labels = [status_map[int(s)] for s in status]

    return dict(
        status=status,
        status_labels=status_labels,
        boruta_z=boruta_z,
        mean_imp=mean_imp,
        hits=hits,
        iters_tested=iters_tested,
        hit_rate=hit_rate,
        mzsa_mean=mzsa_mean,
        mzsa_std=mzsa_std,
        max_shadow_mean=max_shadow_mean,
        n_confirmed=int((status == 1).sum()),
        n_tentative=int((status == 0).sum()),
        n_rejected=int((status == -1).sum()),
        iterations_run=len(mzsa_history),
    )


def compute_mrmr_ranking(mi: np.ndarray, x_tr: np.ndarray, candidate_idx: np.ndarray | None = None) -> np.ndarray:
    """Greedy mRMR (Peng et al., 2005) over all features or a candidate pool."""
    n_feat = len(mi)
    corr = np.abs(np.corrcoef(x_tr, rowvar=False))
    corr = np.nan_to_num(corr, nan=0.0, posinf=0.0, neginf=0.0)
    np.fill_diagonal(corr, 1.0)
    rel = mi / (float(mi.max()) + 1e-12)

    pool = np.arange(n_feat, dtype=int) if candidate_idx is None else np.array(candidate_idx, dtype=int)
    if len(pool) == 0:
        return np.array([], dtype=int)

    selected: list[int] = []
    remaining = np.zeros(n_feat, dtype=bool)
    remaining[pool] = True
    cum_corr = np.zeros(n_feat, dtype=np.float64)

    first_local = int(np.argmax(rel[pool]))
    first = int(pool[first_local])
    selected.append(first)
    remaining[first] = False
    cum_corr += corr[:, first]

    for step in range(1, len(pool)):
        scores = np.full(n_feat, -np.inf, dtype=np.float64)
        scores[remaining] = rel[remaining] - (cum_corr[remaining] / step)
        nxt = int(np.argmax(scores))
        selected.append(nxt)
        remaining[nxt] = False
        cum_corr += corr[:, nxt]

    return np.array(selected, dtype=int)


def fit_selectors_for_split(
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    max_iter_boruta: int = 40,
    compute_shap: bool = True,
) -> dict[str, object]:
    """Fit Boruta, MI, mRMR, Boruta+mRMR, and optionally signed TreeSHAP on x_tr, y_tr."""
    t0 = time.perf_counter()
    boruta_res = run_boruta(x_tr, y_tr, max_iter=max_iter_boruta, perc=95, alpha=0.01, seed=SEED)
    t_boruta = time.perf_counter() - t0

    t1 = time.perf_counter()
    mi = mutual_info_classif(x_tr, y_tr, n_neighbors=5, random_state=SEED)
    rank_mi = np.argsort(-mi, kind='stable')
    rank_mrmr = compute_mrmr_ranking(mi, x_tr)
    t_mrmr = time.perf_counter() - t1

    # Combined Boruta + mRMR ranking
    conf_idx = np.flatnonzero(boruta_res['status'] == 1)
    tent_idx = np.flatnonzero(boruta_res['status'] == 0)
    rej_idx = np.flatnonzero(boruta_res['status'] == -1)

    pool_idx = conf_idx if len(conf_idx) >= 50 else np.concatenate([conf_idx, tent_idx])
    if len(pool_idx) == 0:
        pool_idx = np.argsort(-boruta_res['boruta_z'], kind='stable')[:50]
    pool_mrmr = compute_mrmr_ranking(mi, x_tr, candidate_idx=pool_idx)
    in_pool = set(pool_mrmr.tolist())
    rest_idx = [i for i in np.argsort(-boruta_res['boruta_z'], kind='stable') if int(i) not in in_pool]
    rank_boruta_mrmr = np.array(pool_mrmr.tolist() + rest_idx, dtype=int)

    # Auto Boruta-confirmed subset (fallback to top tentative if < 5 confirmed)
    if len(conf_idx) >= 5:
        boruta_auto_idx = pool_mrmr[:len(conf_idx)] if len(conf_idx) <= len(pool_mrmr) else conf_idx
    else:
        boruta_auto_idx = np.argsort(-boruta_res['boruta_z'], kind='stable')[:35]

    out: dict[str, object] = dict(
        boruta=boruta_res,
        mi=mi,
        rank_mi=rank_mi,
        rank_mrmr=rank_mrmr,
        rank_boruta_mrmr=rank_boruta_mrmr,
        boruta_auto_idx=boruta_auto_idx,
        t_boruta=t_boruta,
        t_mrmr=t_mrmr,
    )

    if compute_shap:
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
        n_rows, n_feat = x_tr.shape
        contrib = np.asarray(lgb_sel.predict(x_tr, pred_contrib=True), dtype=np.float64)
        contrib = contrib.reshape(n_rows, 3, n_feat + 1)[:, :, :n_feat]
        mean_abs_shap = np.abs(contrib).mean(axis=(0, 1))
        shap_class_mean = np.abs(contrib).mean(axis=0)  # (3, n_feat)

        # Signed directional correlation: higher feature value -> Bull (+) vs Bear (-)
        bull_bear = contrib[:, 2, :] - contrib[:, 0, :]
        bull_bear_corr = np.zeros(n_feat, dtype=np.float64)
        for j in range(n_feat):
            xj = x_tr[:, j]
            yj = bull_bear[:, j]
            if np.std(xj) > 1e-12 and np.std(yj) > 1e-12:
                bull_bear_corr[j] = float(np.corrcoef(xj, yj)[0, 1])

        out.update(
            mean_abs_shap=mean_abs_shap,
            shap_bear_mean=shap_class_mean[0],
            shap_side_mean=shap_class_mean[1],
            shap_bull_mean=shap_class_mean[2],
            bull_bear_corr=bull_bear_corr,
        )
    return out


def eval_model_subset(
    model_name: str,
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    x_ev: np.ndarray,
    y_ev: np.ndarray,
) -> tuple[np.ndarray, float, float, float, float]:
    tick = time.perf_counter()
    params = dict(CONFIG[model_name], random_state=SEED)
    cls_map = {
        'xgboost': XGBClassifier,
        'lightgbm': LGBMClassifier,
        'random_forest': RandomForestClassifier,
    }
    model = cls_map[model_name](**params)
    kwargs = {}
    if model_name == 'xgboost':
        cw = compute_class_weight('balanced', classes=np.arange(3), y=y_tr)
        kwargs['sample_weight'] = cw[y_tr]
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        model.fit(x_tr, y_tr, **kwargs)
    pred = model.predict_proba(x_ev).argmax(axis=1)
    fit_sec = time.perf_counter() - tick
    mf1 = float(f1_score(y_ev, pred, labels=[0, 1, 2], average='macro', zero_division=0))
    acc = float(accuracy_score(y_ev, pred))
    crep = classification_report(y_ev, pred, labels=[0, 1, 2], output_dict=True, zero_division=0)
    bear_rec = float(crep['0']['recall'])
    return pred, fit_sec, mf1, acc, bear_rec


def candidate_indices(sel_bundle: dict[str, object], cand_name: str) -> np.ndarray:
    if cand_name == 'baseline_257':
        return np.arange(len(sel_bundle['mi']), dtype=int)
    if cand_name == 'boruta_confirmed':
        return np.asarray(sel_bundle['boruta_auto_idx'], dtype=int)
    if cand_name == 'boruta_mrmr_K35':
        return np.asarray(sel_bundle['rank_boruta_mrmr'], dtype=int)[:35]
    if cand_name == 'boruta_mrmr_K50':
        return np.asarray(sel_bundle['rank_boruta_mrmr'], dtype=int)[:50]
    if cand_name == 'mrmr_K35':
        return np.asarray(sel_bundle['rank_mrmr'], dtype=int)[:35]
    if cand_name == 'mrmr_K50':
        return np.asarray(sel_bundle['rank_mrmr'], dtype=int)[:50]
    if cand_name == 'mi_K50':
        return np.asarray(sel_bundle['rank_mi'], dtype=int)[:50]
    raise ValueError(f'Unknown candidate: {cand_name}')


def generate_charts(
    master_df: pd.DataFrame,
    mzsa_mean_global: float,
    max_shadow_global: float,
    nested_summary: pd.DataFrame,
    frame: pd.DataFrame,
    cols: list[str],
) -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    THESIS_ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    def save_both(fig: plt.Figure, filename: str) -> None:
        p1 = CHARTS_DIR / filename
        p2 = THESIS_ASSETS_DIR / filename
        fig.savefig(p1, dpi=200, bbox_inches='tight')
        shutil.copy2(p1, p2)
        plt.close(fig)

    # --- Fig 1: Boruta Z-score Status (Top 25 Confirmed + 5 Rejected) ---
    top_conf = master_df[master_df.boruta_confirmed_folds >= 3].head(25)
    if len(top_conf) < 20:
        top_conf = master_df.sort_values('boruta_mean_z', ascending=False).head(25)
    bot_rej = master_df[master_df.boruta_rejected_folds >= 4].sort_values('boruta_mean_z', ascending=True).head(5)
    plot_df = pd.concat([top_conf, bot_rej], ignore_index=True).sort_values('boruta_mean_z', ascending=True)

    fig, ax = plt.subplots(figsize=(11.5, 9.2))
    colors = [
        '#0f766e' if r.boruta_confirmed_folds >= 4 else ('#f59e0b' if r.boruta_confirmed_folds >= 1 else '#94a3b8')
        for _, r in plot_df.iterrows()
    ]
    labels = [f"{r.vi_name} [{r.feature}]" for _, r in plot_df.iterrows()]
    y_pos = np.arange(len(plot_df))
    ax.barh(y_pos, plot_df['boruta_mean_z'], color=colors, height=0.72, edgecolor='none')
    ax.axvline(0.0, color='#dc2626', linestyle='--', linewidth=1.8, label='Ngưỡng Shadow 95% (Z = 0)')
    ax.set_yticks(y_pos, labels, fontsize=8.5)
    ax.set_xlabel('Boruta Mean Z-score (so với ngưỡng biến giả Shadow 95th-percentile)', fontsize=10)
    ax.set_title('Kết quả thuật toán Boruta trên 257 đặc trưng (Top Confirmed vs. Rejected tiêu biểu)', fontsize=11.5, fontweight='bold', pad=12)
    ax.grid(axis='x', alpha=0.3)
    p_conf = mpatches.Patch(color='#0f766e', label='Confirmed >= 4/5 folds')
    p_tent = mpatches.Patch(color='#f59e0b', label='Confirmed 1–3/5 folds / Tentative')
    p_rej = mpatches.Patch(color='#94a3b8', label='Rejected >= 4/5 folds (Nhiễu)')
    line_h = plt.Line2D([0], [0], color='#dc2626', linestyle='--', linewidth=1.8, label='Ngưỡng Shadow 95% (Z = 0)')
    ax.legend(handles=[p_conf, p_tent, p_rej, line_h], loc='lower right', fontsize=8.8)
    fig.tight_layout()
    save_both(fig, 'fig1_boruta_status.png')

    # --- Fig 2: Top 25 Ranked Features Top-Down (Boruta Z-score + TreeSHAP & Bull/Bear Direction) ---
    top25 = master_df.head(25).iloc[::-1]  # reversed so rank #1 is at top
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 9.4), sharey=True)
    y_pos = np.arange(len(top25))
    domain_colors = {
        'Biến động & Rủi ro': '#dc2626',
        'Vĩ mô & Liên thị trường': '#2563eb',
        'Độ rộng & Thanh khoản': '#0f766e',
        'Xu hướng & Kỹ thuật': '#d97706',
        'Định giá & Tin tức': '#7c3aed',
    }
    bar_cols_left = [domain_colors.get(d, '#475569') for d in top25['domain_group']]
    ax1.barh(y_pos, top25['boruta_mean_z'], color=bar_cols_left, height=0.72)
    ax1.set_yticks(
        y_pos,
        [f"#{int(r.master_rank)}  {r.vi_name}" for _, r in top25.iterrows()],
        fontsize=8.6,
    )
    ax1.set_xlabel('Boruta Mean Z-score (Độ vượt trội so với nhiễu)', fontsize=9.5)
    ax1.set_title('Xếp hạng từ trên xuống: Boruta Z-score & Thứ hạng mRMR', fontsize=10.5, fontweight='bold')
    ax1.grid(axis='x', alpha=0.3)
    for i, (_, r) in enumerate(top25.iterrows()):
        ax1.text(r.boruta_mean_z + 0.15, i, f"mRMR #{r.mrmr_mean_rank:.0f} ({int(r.boruta_confirmed_folds)}/5)", va='center', fontsize=7.6, color='#1e293b')
    ax1.set_xlim(0, top25['boruta_mean_z'].max() * 1.32)

    dir_colors = ['#059669' if c >= 0 else '#e11d48' for c in top25['mean_bull_bear_corr']]
    ax2.barh(y_pos, top25['mean_shap'], color=dir_colors, height=0.72)
    ax2.set_xlabel('Mean |TreeSHAP| (Đóng góp biên trung bình trên LightGBM)', fontsize=9.5)
    ax2.set_title('Độ quan trọng TreeSHAP & Chiều tác động (Bull + / Bear -)', fontsize=10.5, fontweight='bold')
    ax2.grid(axis='x', alpha=0.3)
    for i, (_, r) in enumerate(top25.iterrows()):
        tag = 'Bull (+)' if r.mean_bull_bear_corr >= 0 else 'Bear (-)'
        ax2.text(r.mean_shap + 0.002, i, f"{r.mean_shap:.4f} [{tag}]", va='center', fontsize=7.8, color='#1e293b')
    ax2.set_xlim(0, top25['mean_shap'].max() * 1.28)

    dom_handles = [mpatches.Patch(color=c, label=k) for k, c in domain_colors.items()]
    ax1.legend(handles=dom_handles, loc='lower right', fontsize=8.0, title='Nhóm đặc trưng', title_fontsize=8.5)
    dir_handles = [
        mpatches.Patch(color='#059669', label='Giá trị cao kéo về Bull (+)'),
        mpatches.Patch(color='#e11d48', label='Giá trị cao kéo về Bear (-)'),
    ]
    ax2.legend(handles=dir_handles, loc='lower right', fontsize=8.2)
    fig.suptitle('Top 25 Đặc trưng Cốt lõi Xếp từ trên xuống (Boruta + mRMR + TreeSHAP, 2006–2026)', fontsize=12.5, fontweight='bold', y=1.01)
    fig.tight_layout()
    save_both(fig, 'fig2_top25_ranked_importance.png')

    # --- Fig 3: Macro-F1 vs K Curve + Nested WF & Boruta Markers ---
    prev_sum = pd.read_csv(PREV_FS_DIR / 'summary_by_method_k.csv')
    k_vals = [20, 35, 50, 75, 100, 257]
    x_ticks = np.arange(len(k_vals))
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.2), sharey=False)
    for ax, model_name, title in zip(
        axes,
        ['lightgbm', 'xgboost', 'random_forest'],
        ['LightGBM', 'XGBoost', 'Random Forest'],
    ):
        for method, lbl, col, mk in [
            ('filter_mi', 'Filter MI', '#0284c7', 'o'),
            ('filter_mrmr', 'Filter mRMR', '#0f766e', 's'),
            ('xai_treeshap', 'TreeSHAP', '#d97706', '^'),
            ('wrapper_rfe', 'Wrapper RFE', '#9333ea', 'd'),
        ]:
            sub = prev_sum[(prev_sum.model == model_name) & (prev_sum.method == method)]
            ys = [float(sub[sub.k == k].iloc[0].mean_macro_f1) * 100.0 for k in k_vals]
            ax.plot(x_ticks, ys, marker=mk, linewidth=2.0, color=col, label=lbl)

        base_f1 = float(prev_sum[(prev_sum.model == model_name) & (prev_sum.k == 257)].iloc[0].mean_macro_f1) * 100.0
        ax.axhline(base_f1, color='#64748b', linestyle=':', linewidth=1.4, label=f'Baseline 257 ({base_f1:.2f}%)')

        bor_row = nested_summary[(nested_summary.model == model_name) & (nested_summary.strategy == 'boruta_confirmed')].iloc[0]
        nes_row = nested_summary[(nested_summary.model == model_name) & (nested_summary.strategy == 'nested_wf_auto')].iloc[0]
        ax.axhline(bor_row.mean_macro_f1 * 100.0, color='#dc2626', linestyle='--', linewidth=1.5,
                   label=f'Boruta Auto ~{bor_row.mean_k:.0f} ({bor_row.mean_macro_f1*100:.2f}%)')
        ax.axhline(nes_row.mean_macro_f1 * 100.0, color='#111827', linestyle='-.', linewidth=1.6,
                   label=f'Nested WF Auto ({nes_row.mean_macro_f1*100:.2f}%)')

        ax.set_xticks(x_ticks, [str(k) for k in k_vals])
        ax.set_xlabel('Số lượng đặc trưng K', fontsize=9.5)
        ax.set_ylabel('Mean 5Y Macro-F1 (%)', fontsize=9.5)
        ax.set_title(title, fontsize=11, fontweight='bold')
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7.6, loc='best')

    fig.suptitle('Đường cong Hiệu năng theo Số lượng Đặc trưng K vs. Boruta & Nested Walk-Forward (2022–2026)', fontsize=12.5, fontweight='bold', y=1.02)
    fig.tight_layout()
    save_both(fig, 'fig3_macro_f1_vs_k.png')

    # --- Fig 4: Collinearity Heatmap of Representative Redundant Pairs ---
    rep_pairs = [
        ('stocks_observed_count', 'stocks_return_count'),
        ('shock_downside_hv60', 'idx_vol60'),
        ('idx_vol20', 'idx_atr14_pct'),
        ('vn30_vol20', 'vn100_vol20'),
        ('shock_drawdown252', 'idx_drawdown120'),
        ('ext_cal_cos_doy', 'ext_cal_cos_month'),
        ('ext_nasdaq_dist_ma50', 'ext_sp500_dist_ma50'),
    ]
    sel_cols = [c for pair in rep_pairs for c in pair if c in frame.columns]
    corr_mat = frame[sel_cols].corr().abs()
    fig, ax = plt.subplots(figsize=(10.5, 8.8))
    im = ax.imshow(corr_mat.to_numpy(), cmap='YlOrRd', vmin=0.0, vmax=1.0)
    ax.set_xticks(np.arange(len(sel_cols)), sel_cols, rotation=45, ha='right', fontsize=8.2)
    ax.set_yticks(np.arange(len(sel_cols)), sel_cols, fontsize=8.2)
    for i in range(len(sel_cols)):
        for j in range(len(sel_cols)):
            v = corr_mat.iloc[i, j]
            txt_col = 'white' if v > 0.65 else '#1e293b'
            ax.text(j, i, f'{v:.2f}', ha='center', va='center', color=txt_col, fontsize=7.2)
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label('|Hệ số tương quan Pearson|', fontsize=9.5)
    ax.set_title('Ma trận Tương quan các cặp Đặc trưng Đa cộng tuyến tiêu biểu (|r| > 0,90)', fontsize=11.5, fontweight='bold', pad=12)
    fig.tight_layout()
    save_both(fig, 'fig4_collinearity_heatmap.png')


def main() -> None:
    t_start = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    THESIS_ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    frame = pd.read_parquet(DATA_PATH).sort_index()
    groups = json.loads(GROUPS_PATH.read_text(encoding='utf-8'))
    folds = json.loads(FOLDS_PATH.read_text(encoding='utf-8'))
    cols = groups['D6_ultra']
    assert len(cols) == 257 and len(frame) == 5187
    g_map = origin_group_map(groups)
    raw = frame[cols].to_numpy(dtype=np.float64)
    mature = frame.label.notna().to_numpy() & (np.arange(len(frame)) >= 59)

    boruta_fold_rows: list[dict[str, object]] = []
    outer_eval_rows: list[dict[str, object]] = []
    nested_choice_rows: list[dict[str, object]] = []
    pred_store: dict[tuple[str, str], list[tuple[np.ndarray, np.ndarray]]] = {}

    per_feat_stats = {
        c: {
            'boruta_z': [],
            'boruta_hit_rate': [],
            'boruta_status': [],
            'mrmr_rank': [],
            'mi': [],
            'shap': [],
            'bull_bear_corr': [],
        }
        for c in cols
    }
    mzsa_means: list[float] = []
    max_shadow_means: list[float] = []

    nested_candidates = ['boruta_confirmed', 'boruta_mrmr_K35', 'boruta_mrmr_K50', 'mrmr_K35', 'mrmr_K50', 'mi_K50']
    eval_strategies = ['baseline_257', 'boruta_confirmed', 'boruta_mrmr_K35', 'boruta_mrmr_K50', 'mrmr_K50', 'nested_wf_auto']

    for fold in folds:
        year = int(fold['year'])
        eval_ids = frame.index.get_indexer(pd.to_datetime(fold['evaluation_dates']))
        boundary = frame.index[eval_ids[0]]
        tr_ids = np.flatnonzero(mature & (frame.index < boundary) & (frame.label_end_date < boundary))
        assert len(tr_ids) == int(fold['train_rows'])
        assert frame.iloc[tr_ids].label_end_date.max() < boundary

        y_tr = frame.iloc[tr_ids].label.to_numpy(dtype=int)
        y_ev = frame.iloc[eval_ids].label.to_numpy(dtype=int)
        z_val_tr, z_val_ev, z_miss_tr, z_miss_ev = precompute_fold_standardized(raw, tr_ids, eval_ids)

        print(f'\n=== Fold {year}: train={len(tr_ids)}, test={len(eval_ids)} ===', flush=True)
        outer_sel = fit_selectors_for_split(z_val_tr, y_tr, max_iter_boruta=40, compute_shap=True)
        b_res = outer_sel['boruta']
        mzsa_means.append(b_res['mzsa_mean'])
        max_shadow_means.append(b_res['max_shadow_mean'])

        boruta_fold_rows.append(
            dict(
                fold=year,
                n_train=len(tr_ids),
                confirmed=b_res['n_confirmed'],
                tentative=b_res['n_tentative'],
                rejected=b_res['n_rejected'],
                mzsa_mean=b_res['mzsa_mean'],
                max_shadow_mean=b_res['max_shadow_mean'],
                iterations_run=b_res['iterations_run'],
                boruta_seconds=round(float(outer_sel['t_boruta']), 2),
                mrmr_seconds=round(float(outer_sel['t_mrmr']), 2),
            )
        )
        print(
            f"  Boruta: Confirmed={b_res['n_confirmed']}, Tentative={b_res['n_tentative']}, "
            f"Rejected={b_res['n_rejected']} (iters={b_res['iterations_run']}, {outer_sel['t_boruta']:.1f}s)",
            flush=True,
        )

        # Record per-feature fold stats
        mrmr_rank_arr = outer_sel['rank_mrmr']
        mrmr_pos = {int(feat_i): pos + 1 for pos, feat_i in enumerate(mrmr_rank_arr)}
        for j, feat in enumerate(cols):
            per_feat_stats[feat]['boruta_z'].append(float(b_res['boruta_z'][j]))
            per_feat_stats[feat]['boruta_hit_rate'].append(float(b_res['hit_rate'][j]))
            per_feat_stats[feat]['boruta_status'].append(b_res['status_labels'][j])
            per_feat_stats[feat]['mrmr_rank'].append(mrmr_pos[j])
            per_feat_stats[feat]['mi'].append(float(outer_sel['mi'][j]))
            per_feat_stats[feat]['shap'].append(float(outer_sel['mean_abs_shap'][j]))
            per_feat_stats[feat]['bull_bear_corr'].append(float(outer_sel['bull_bear_corr'][j]))

        # Inner Nested Walk-Forward split (hold out last 252 rows of tr_ids, purge inner_tr)
        inner_val_ids = tr_ids[-252:]
        inner_vb = frame.index[inner_val_ids[0]]
        inner_tr_ids = tr_ids[frame.iloc[tr_ids].label_end_date.to_numpy() < inner_vb.to_datetime64()]
        assert frame.iloc[inner_tr_ids].label_end_date.max() < inner_vb
        yi_tr = frame.iloc[inner_tr_ids].label.to_numpy(dtype=int)
        yi_val = frame.iloc[inner_val_ids].label.to_numpy(dtype=int)
        zi_tr, zi_val, zi_mtr, zi_mval = precompute_fold_standardized(raw, inner_tr_ids, inner_val_ids)
        inner_sel = fit_selectors_for_split(zi_tr, yi_tr, max_iter_boruta=35, compute_shap=False)

        best_inner_by_model: dict[str, tuple[str, float]] = {}
        for m in MODELS:
            best_cand = nested_candidates[0]
            best_val_f1 = -1.0
            for cand in nested_candidates:
                idx = candidate_indices(inner_sel, cand)
                xi_tr, xi_val = slice_preprocessed(zi_tr, zi_val, zi_mtr, zi_mval, idx)
                _, _, mf1, _, _ = eval_model_subset(m, xi_tr, yi_tr, xi_val, yi_val)
                if mf1 > best_val_f1 + 1e-8:
                    best_val_f1 = mf1
                    best_cand = cand
            best_inner_by_model[m] = (best_cand, best_val_f1)
            nested_choice_rows.append(
                dict(
                    fold=year,
                    model=m,
                    chosen_strategy=best_cand,
                    inner_val_f1=best_val_f1,
                    inner_train_rows=len(inner_tr_ids),
                    inner_val_rows=len(inner_val_ids),
                )
            )
        print(f"  Nested WF inner choices: { {m: (v[0], round(v[1]*100, 2)) for m, v in best_inner_by_model.items()} }", flush=True)

        # Evaluate all strategies on untouched outer fold
        outer_cache: dict[tuple[str, str], tuple[np.ndarray, float, float, float, float, int]] = {}
        for strat in eval_strategies:
            for m in MODELS:
                actual_rule = best_inner_by_model[m][0] if strat == 'nested_wf_auto' else strat
                if (actual_rule, m) in outer_cache:
                    pred, fit_sec, mf1, acc, bear_rec, k_used = outer_cache[(actual_rule, m)]
                else:
                    idx = candidate_indices(outer_sel, actual_rule)
                    x_tr_k, x_ev_k = slice_preprocessed(z_val_tr, z_val_ev, z_miss_tr, z_miss_ev, idx)
                    pred, fit_sec, mf1, acc, bear_rec = eval_model_subset(m, x_tr_k, y_tr, x_ev_k, y_ev)
                    k_used = len(idx)
                    outer_cache[(actual_rule, m)] = (pred, fit_sec, mf1, acc, bear_rec, k_used)

                outer_eval_rows.append(
                    dict(
                        strategy=strat,
                        actual_rule=actual_rule,
                        model=m,
                        fold=year,
                        k_used=k_used,
                        macro_f1=mf1,
                        accuracy=acc,
                        bear_recall=bear_rec,
                        fit_seconds=fit_sec,
                    )
                )
                pred_store.setdefault((strat, m), []).append((y_ev, pred))

    boruta_fold_df = pd.DataFrame(boruta_fold_rows)
    boruta_fold_df.to_csv(OUT_DIR / 'boruta_fold_summary.csv', index=False)

    nested_choices_df = pd.DataFrame(nested_choice_rows)
    nested_choices_df.to_csv(OUT_DIR / 'nested_wf_choices.csv', index=False)

    outer_df = pd.DataFrame(outer_eval_rows)
    outer_df.to_csv(OUT_DIR / 'nested_wf_fold_metrics.csv', index=False)

    summary_rows = []
    for (strat, m), grp in outer_df.groupby(['strategy', 'model']):
        pairs = pred_store[(strat, m)]
        all_yt = np.concatenate([p[0] for p in pairs])
        all_yp = np.concatenate([p[1] for p in pairs])
        assert len(all_yt) == 1179
        yr_map = {int(r.fold): float(r.macro_f1) for _, r in grp.iterrows()}
        summary_rows.append(
            dict(
                strategy=strat,
                model=m,
                mean_k=float(grp.k_used.mean()),
                mean_macro_f1=float(grp.macro_f1.mean()),
                pooled_macro_f1=float(f1_score(all_yt, all_yp, labels=[0, 1, 2], average='macro', zero_division=0)),
                worst_year_f1=float(grp.macro_f1.min()),
                mean_accuracy=float(grp.accuracy.mean()),
                mean_bear_recall=float(grp.bear_recall.mean()),
                mean_fit_seconds=float(grp.fit_seconds.mean()),
                f1_2022=yr_map[2022],
                f1_2023=yr_map[2023],
                f1_2024=yr_map[2024],
                f1_2025=yr_map[2025],
                f1_2026=yr_map[2026],
            )
        )
    nested_summary = pd.DataFrame(summary_rows).sort_values(['model', 'mean_macro_f1'], ascending=[True, False])
    nested_summary.to_csv(OUT_DIR / 'nested_wf_results.csv', index=False)

    # Master top-down ranked feature table across all 257 features
    master_rows = []
    for feat in cols:
        st = per_feat_stats[feat]
        conf_folds = sum(1 for x in st['boruta_status'] if x == 'Confirmed')
        tent_folds = sum(1 for x in st['boruta_status'] if x == 'Tentative')
        rej_folds = sum(1 for x in st['boruta_status'] if x == 'Rejected')
        master_rows.append(
            dict(
                feature=feat,
                vi_name=feature_vi_label(feat),
                domain_group=feature_domain(feat),
                origin_group=g_map.get(feat, 'D6_ultra'),
                boruta_confirmed_folds=conf_folds,
                boruta_tentative_folds=tent_folds,
                boruta_rejected_folds=rej_folds,
                boruta_mean_z=float(np.mean(st['boruta_z'])),
                boruta_mean_hit_rate=float(np.mean(st['boruta_hit_rate'])),
                mrmr_mean_rank=float(np.mean(st['mrmr_rank'])),
                mean_mi=float(np.mean(st['mi'])),
                mean_shap=float(np.mean(st['shap'])),
                mean_bull_bear_corr=float(np.mean(st['bull_bear_corr'])),
            )
        )
    master_df = pd.DataFrame(master_rows)

    # Normalized composite consensus score (0..1) combining Boruta, mRMR, and TreeSHAP
    z_pos = np.maximum(master_df['boruta_mean_z'].to_numpy(), 0.0)
    norm_boruta = z_pos / (z_pos.max() + 1e-12)
    norm_mrmr = 1.0 - (master_df['mrmr_mean_rank'].to_numpy() - 1.0) / (len(master_df) - 1.0)
    norm_shap = master_df['mean_shap'].to_numpy() / (master_df['mean_shap'].max() + 1e-12)
    norm_conf = master_df['boruta_confirmed_folds'].to_numpy() / 5.0
    master_df['consensus_score'] = 0.35 * norm_boruta + 0.25 * norm_conf + 0.20 * norm_mrmr + 0.20 * norm_shap

    master_df = master_df.sort_values(
        ['consensus_score', 'boruta_confirmed_folds', 'boruta_mean_z'],
        ascending=[False, False, False],
    ).reset_index(drop=True)
    master_df.insert(0, 'master_rank', np.arange(1, len(master_df) + 1))
    master_df.to_csv(OUT_DIR / 'ranked_features_master.csv', index=False)

    core_top35 = []
    for _, r in master_df.head(35).iterrows():
        core_top35.append(
            dict(
                master_rank=int(r.master_rank),
                feature=r.feature,
                vi_name=r.vi_name,
                domain_group=r.domain_group,
                origin_group=r.origin_group,
                boruta_confirmed_folds=int(r.boruta_confirmed_folds),
                boruta_mean_z=round(float(r.boruta_mean_z), 3),
                mrmr_mean_rank=round(float(r.mrmr_mean_rank), 1),
                mean_shap=round(float(r.mean_shap), 5),
                bull_bear_corr=round(float(r.mean_bull_bear_corr), 4),
                direction='Bull (+)' if r.mean_bull_bear_corr >= 0 else 'Bear (-)',
                consensus_score=round(float(r.consensus_score), 4),
            )
        )
    (OUT_DIR / 'selected_core_features.json').write_text(
        json.dumps(core_top35, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )

    generate_charts(
        master_df,
        float(np.mean(mzsa_means)),
        float(np.mean(max_shadow_means)),
        nested_summary,
        frame,
        cols,
    )

    # Write concise Markdown report
    elapsed = time.time() - t_start
    rep_lines = [
        '# Báo cáo Boruta + mRMR, Xếp hạng Đặc trưng & Nested Walk-Forward',
        '',
        f'- **Thời gian hoàn tất:** {elapsed:.1f} giây ({elapsed / 60.0:.2f} phút)',
        '- **Thuật toán:** Exact Boruta (40 vòng, shadow percentile 95%, Benjamini-Hochberg FDR alpha=0.01) + Greedy mRMR + Nested Walk-Forward (inner validation 252 phiên có purge).',
        '',
        '## 1. Thống kê Boruta qua 5 Folds (257 đặc trưng ban đầu)',
        '',
        '| Fold | Train rows | Confirmed | Tentative | Rejected | Số vòng chạy | Thời gian (s) |',
        '|---|---:|---:|---:|---:|---:|---:|',
    ]
    for _, r in boruta_fold_df.iterrows():
        rep_lines.append(
            f"| {int(r.fold)} | {int(r.n_train)} | **{int(r.confirmed)}** | {int(r.tentative)} | {int(r.rejected)} | {int(r.iterations_run)} | {r.boruta_seconds:.1f}s |"
        )

    rep_lines += [
        '',
        '## 2. Kết quả Đánh giá Khách quan: Boruta Auto & Nested Walk-Forward (2022–2026)',
        '',
        '| Mô hình | Chiến lược chọn biến | Số cột TB ($K$) | Mean 5Y Macro-F1 | Pooled Macro-F1 | Worst-Year F1 | Accuracy TB | Fit TB (s) |',
        '|---|---|---:|---:|---:|---:|---:|---:|',
    ]
    for _, r in nested_summary.iterrows():
        rep_lines.append(
            f"| `{r.model}` | `{r.strategy}` | {r.mean_k:.1f} | **{r.mean_macro_f1*100:.2f}%** | "
            f"**{r.pooled_macro_f1*100:.2f}%** | {r.worst_year_f1*100:.2f}% | {r.mean_accuracy*100:.2f}% | {r.mean_fit_seconds:.2f}s |"
        )

    rep_lines += [
        '',
        '### Lựa chọn tự động của `nested_wf_auto` trên Inner Validation (không đụng tập Test)',
        '',
        '| Fold | LightGBM chọn | Inner Val F1 | XGBoost chọn | Inner Val F1 | Random Forest chọn | Inner Val F1 |',
        '|---|---|---:|---|---:|---|---:|',
    ]
    for yr in sorted(nested_choices_df.fold.unique()):
        row_cells = [str(yr)]
        for m in MODELS:
            cr = nested_choices_df[(nested_choices_df.fold == yr) & (nested_choices_df.model == m)].iloc[0]
            row_cells.append(f"`{cr.chosen_strategy}`")
            row_cells.append(f"{cr.inner_val_f1*100:.2f}%")
        rep_lines.append('| ' + ' | '.join(row_cells) + ' |')

    rep_lines += [
        '',
        '## 3. Top 25 Đặc trưng Quan trọng Xếp từ trên xuống (Boruta + mRMR + TreeSHAP)',
        '',
        '| Hạng | Đặc trưng (`code`) | Tên nghiệp vụ | Nhóm | Boruta (Folds / Z) | Hạng mRMR | Mean TreeSHAP | Chiều tác động |',
        '|---:|---|---|---|---:|---:|---:|---|',
    ]
    for _, r in master_df.head(25).iterrows():
        dir_str = 'Bull (+)' if r.mean_bull_bear_corr >= 0 else 'Bear (-)'
        rep_lines.append(
            f"| {int(r.master_rank)} | `{r.feature}` | {r.vi_name} | {r.domain_group} | "
            f"{int(r.boruta_confirmed_folds)}/5 ({r.boruta_mean_z:.2f}) | {r.mrmr_mean_rank:.1f} | "
            f"{r.mean_shap:.5f} | {dir_str} ({r.mean_bull_bear_corr:+.2f}) |"
        )

    (OUT_DIR / 'REPORT.md').write_text('\n'.join(rep_lines), encoding='utf-8')
    print(f'\nCOMPLETE Boruta+mRMR+Charts in {elapsed:.1f}s -> {OUT_DIR}', flush=True)


if __name__ == '__main__':
    main()

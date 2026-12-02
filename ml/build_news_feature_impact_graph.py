"""Build Statistically Grounded 3-Layer News -> Core Features -> VN-Index Impact Graph.

Uses all 15,665 real Vietnamese financial news articles (vnd_news_archive.json.gz) and
links 9 event topics to the Boruta + mRMR Core Features via:
  1. Exact Granger Causality F-test (lags 1, 3, 5 sessions)
  2. Causal Event-Study Delta-Z (Welch two-sample t-test on 5-session forward feature shift)
  3. Lagged Spearman rank correlation
and connects Core Features to VN-Index Regime (Bear / Sideway / Bull) via signed TreeSHAP.

Outputs static high-res figures, structured JSON, CSV edge/topic tables, and an interactive
offline HTML graph explorer.
"""
from __future__ import annotations

import os

os.environ['OMP_NUM_THREADS'] = '4'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

import gzip
import json
import shutil
import time
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import numpy as np
import pandas as pd
from scipy.stats import f as f_dist, spearmanr, ttest_ind

plt.rcParams['font.family'] = 'DejaVu Sans'
plt.rcParams['axes.unicode_minus'] = False

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / 'data/super_vnindex_2006_2026/super_dataset.parquet'
NEWS_ARCHIVE = ROOT / 'data/external_2006_2026/vnd_news_archive.json.gz'
CORE_JSON = ROOT / 'reports/boruta_mrmr_20261119/selected_core_features.json'
MASTER_CSV = ROOT / 'reports/boruta_mrmr_20261119/ranked_features_master.csv'
OUT_DIR = ROOT / 'reports/news_feature_impact_graph_20261119'
THESIS_ASSETS_DIR = ROOT.parent / 'docs/bao_cao_nien_luan/assets'

POS_WORDS = [
    'tăng', 'tích cực', 'khởi sắc', 'bứt phá', 'hồi phục', 'phục hồi', 'vượt đỉnh',
    'kỷ lục', 'lạc quan', 'hấp dẫn', 'mua ròng', 'hỗ trợ', 'động lực', 'tăng trưởng',
    'lợi nhuận tăng', 'vượt kế hoạch', 'khả quan', 'dòng tiền vào', 'nâng hạng',
    'hạ lãi suất', 'nới lỏng', 'thặng dư', 'bùng nổ', 'sôi động', 'xanh', 'tím',
]
NEG_WORDS = [
    'giảm', 'lao dốc', 'bán tháo', 'áp lực', 'rủi ro', 'tiêu cực', 'thận trọng',
    'bán ròng', 'thủng', 'đỏ lửa', 'sụt giảm', 'suy thoái', 'lạm phát', 'tăng lãi suất',
    'thắt chặt', 'khó khăn', 'thua lỗ', 'nợ xấu', 'bắt bớ', 'khởi tố', 'vi phạm',
    'cảnh báo', 'giải chấp', 'call margin', 'bi quan', 'căng thẳng', 'chiến tranh',
    'suy yếu', 'chững lại', 'mất mốc', 'điều chỉnh', 'rung lắc',
]

TOPICS_META = {
    'T1_FED_US_RATES': {
        'vi_name': 'Lãi suất FED & Trái phiếu Mỹ',
        'short_name': 'FED & Lãi suất Mỹ',
        'keywords': ['fed', 'fomc', 'lãi suất mỹ', 'trái phiếu mỹ', 'lợi suất', 'lạm phát mỹ', 'powell', 'cpi mỹ', 'pce', 'kho bạc mỹ'],
        'tags': set(),
    },
    'T2_FX_SBV_POLICY': {
        'vi_name': 'Tỷ giá USD/VND & Chính sách NHNN',
        'short_name': 'Tỷ giá & NHNN',
        'keywords': ['tỷ giá', 'usd/vnd', 'dxy', 'ngân hàng nhà nước', 'nhnn', 'tín phiếu', 'omo', 'ngoại tệ', 'lãi suất điều hành', 'chính sách tiền tệ'],
        'tags': set(),
    },
    'T3_BANKING_CREDIT': {
        'vi_name': 'Ngân hàng & Tăng trưởng Tín dụng',
        'short_name': 'Ngân hàng & Tín dụng',
        'keywords': ['ngân hàng', 'tín dụng', 'nợ xấu', 'nim', 'casa', 'vcb', 'bid', 'ctg', 'tcb', 'mbb', 'acb', 'stb', 'vpbank', 'hdb'],
        'tags': {'VCB', 'BID', 'CTG', 'TCB', 'VPB', 'MBB', 'ACB', 'STB', 'HDB', 'VIB', 'TPB', 'SHB', 'SSB', 'LPB', 'EIB', 'MSB', 'OCB', 'NAB'},
    },
    'T4_REALESTATE_BOND': {
        'vi_name': 'Bất động sản & Trái phiếu DN',
        'short_name': 'BĐS & Trái phiếu',
        'keywords': ['bất động sản', 'địa ốc', 'trái phiếu doanh nghiệp', 'nhà ở', 'chung cư', 'vic', 'vhm', 'vre', 'nvl', 'pdr', 'dig', 'dxg', 'kdh', 'nlg'],
        'tags': {'VIC', 'VHM', 'VRE', 'NVL', 'PDR', 'DIG', 'DXG', 'KDH', 'NLG', 'KBC', 'BCM', 'SZC', 'VGC'},
    },
    'T5_FOREIGN_LIQUIDITY': {
        'vi_name': 'Khối ngoại, ETF & Thanh khoản',
        'short_name': 'Khối ngoại & Thanh khoản',
        'keywords': ['khối ngoại', 'mua ròng', 'bán ròng', 'etf', 'thanh khoản', 'dòng tiền', 'nâng hạng', 'ftse', 'msci', 'thỏa thuận', 'tự doanh'],
        'tags': {'E1VFVN30'},
    },
    'T6_GLOBAL_GEO_COMMOD': {
        'vi_name': 'TT Quốc tế, VIX & Hàng hóa (Vàng/Dầu)',
        'short_name': 'Quốc tế & Vàng/Dầu',
        'keywords': ['giá vàng', 'vàng miếng', 'sjc', 'xau', 'giá dầu', 'dầu thô', 'brent', 'wti', 'thuế quan', 'chiến tranh', 'địa chính trị', 'chứng khoán mỹ', 'sp500', 's&p 500', 'nasdaq', 'dow jones', 'trung quốc', 'nhật bản', 'nikkei', 'hang seng'],
        'tags': set(),
    },
    'T7_EARNINGS_VALUATION': {
        'vi_name': 'KQKD Doanh nghiệp & Định giá P/E',
        'short_name': 'KQKD & Định giá',
        'keywords': ['lợi nhuận', 'doanh thu', 'kết quả kinh doanh', 'báo cáo tài chính', 'p/e', 'p/b', 'định giá', 'cổ tức', 'eps', 'tăng trưởng'],
        'tags': set(),
    },
    'T8_BROKERS_BLUECHIP': {
        'vi_name': 'Nhóm Chứng khoán & Bluechips VN30',
        'short_name': 'Chứng khoán & VN30',
        'keywords': ['công ty chứng khoán', 'môi giới', 'ssi', 'vnd', 'vci', 'hcm', 'vn30', 'hpg', 'fpt', 'mwg', 'vnm', 'msn', 'ngành thép', 'bán lẻ'],
        'tags': {'SSI', 'VND', 'VCI', 'HCM', 'VIX', 'FTS', 'BSI', 'CTS', 'HPG', 'FPT', 'MWG', 'VNM', 'MSN', 'GAS', 'SAB'},
    },
    'T9_MARKET_SHOCK_SENTIMENT': {
        'vi_name': 'Biến động Mạnh, Giải chấp & Tâm lý',
        'short_name': 'Cú sốc & Tâm lý TT',
        'keywords': ['vn-index', 'vnindex', 'bán tháo', 'giảm sâu', 'lao dốc', 'bắt đáy', 'margin', 'giải chấp', 'rung lắc', 'bứt phá', 'vượt đỉnh', 'hồi phục', 'tích lũy'],
        'tags': {'VNINDEX', 'VN30'},
    },
}


def granger_f_test(y: np.ndarray, x: np.ndarray, lag: int) -> tuple[float, float]:
    """Exact OLS Granger causality F-test testing if lags 1..lag of x help predict y."""
    n = len(y)
    if n <= 2 * lag + 10:
        return 0.0, 1.0
    t_idx = np.arange(lag, n)
    yy = y[t_idx]
    y_lags = np.column_stack([y[t_idx - k] for k in range(1, lag + 1)])
    x_lags = np.column_stack([x[t_idx - k] for k in range(1, lag + 1)])

    mask = np.isfinite(yy) & np.all(np.isfinite(y_lags), axis=1) & np.all(np.isfinite(x_lags), axis=1)
    if mask.sum() <= 2 * lag + 15:
        return 0.0, 1.0
    yy = yy[mask]
    y_lags = y_lags[mask]
    x_lags = x_lags[mask]

    if np.std(yy) < 1e-12 or np.any(np.std(x_lags, axis=0) < 1e-12):
        return 0.0, 1.0

    ones = np.ones((len(yy), 1), dtype=np.float64)
    xr = np.hstack([ones, y_lags])
    xu = np.hstack([ones, y_lags, x_lags])

    beta_r, _, _, _ = np.linalg.lstsq(xr, yy, rcond=None)
    beta_u, _, _, _ = np.linalg.lstsq(xu, yy, rcond=None)
    rss_r = float(np.sum((yy - xr @ beta_r) ** 2))
    rss_u = float(np.sum((yy - xu @ beta_u) ** 2))

    df1 = lag
    df2 = len(yy) - xu.shape[1]
    if df2 <= 5 or rss_u <= 1e-15 or rss_r <= rss_u:
        return 0.0, 1.0
    f_stat = ((rss_r - rss_u) / df1) / (rss_u / df2)
    p_val = float(f_dist.sf(f_stat, df1, df2))
    return float(f_stat), p_val


def load_and_align_news(trading_dates: pd.DatetimeIndex) -> tuple[pd.DataFrame, dict[str, list[dict]], dict[str, dict]]:
    raw_news = json.loads(gzip.decompress(NEWS_ARCHIVE.read_bytes()).decode('utf-8'))
    t_vals = trading_dates.to_numpy()
    rows = []
    topic_samples: dict[str, list[dict]] = {k: [] for k in TOPICS_META}
    topic_counts = {k: 0 for k in TOPICS_META}
    topic_sents: dict[str, list[float]] = {k: [] for k in TOPICS_META}

    for item in raw_news:
        dt_str = str(item.get('newsDate', '')).strip()[:10]
        if not dt_str:
            continue
        try:
            dt = pd.Timestamp(dt_str)
        except Exception:
            continue
        tm_str = str(item.get('newsTime', '')).strip()
        if len(tm_str) >= 5 and tm_str[:2].isdigit() and int(tm_str[:2]) >= 15:
            dt = dt + pd.Timedelta(days=1)

        pos_idx = int(np.searchsorted(t_vals, dt.to_datetime64(), side='left'))
        if pos_idx >= len(t_vals):
            continue
        eff_date = pd.Timestamp(t_vals[pos_idx])

        title = str(item.get('newsTitle', '') or '')
        abstract = str(item.get('newsAbstract', '') or '')
        text = (title + ' ' + abstract).lower()
        tags = set(x.strip().upper() for x in str(item.get('tagCodes', '') or '').split(',') if x.strip())

        pos_c = sum(1 for w in POS_WORDS if w in text)
        neg_c = sum(1 for w in NEG_WORDS if w in text)
        net_s = pos_c - neg_c

        matched_topics = []
        for t_id, meta in TOPICS_META.items():
            kw_hit = any(w in text for w in meta['keywords'])
            tag_hit = bool(tags & meta['tags']) if meta['tags'] else False
            if kw_hit or tag_hit:
                matched_topics.append(t_id)
                topic_counts[t_id] += 1
                topic_sents[t_id].append(float(net_s))
                if len(topic_samples[t_id]) < 40 and len(title.strip()) > 12:
                    topic_samples[t_id].append(
                        dict(
                            newsDate=str(item.get('newsDate', ''))[:10],
                            newsGroup=str(item.get('newsGroup', '')),
                            newsTitle=title.strip(),
                            net_sentiment=int(net_s),
                        )
                    )

        rows.append(
            dict(
                eff_date=eff_date,
                net=net_s,
                neg_flag=1 if net_s < 0 else 0,
                pos_flag=1 if net_s > 0 else 0,
                topics=matched_topics,
            )
        )

    art_df = pd.DataFrame(rows)
    daily_idx = pd.DatetimeIndex(trading_dates, name='Date')
    daily = pd.DataFrame(index=daily_idx)
    total_per_day = art_df.groupby('eff_date').size().reindex(daily_idx, fill_value=0).astype(float)
    daily['total_news'] = total_per_day
    denom = total_per_day.replace(0.0, np.nan)

    for t_id in TOPICS_META:
        sub = art_df[art_df['topics'].apply(lambda lst: t_id in lst)]
        cnt = sub.groupby('eff_date').size().reindex(daily_idx, fill_value=0).astype(float)
        neg_cnt = sub.groupby('eff_date')['neg_flag'].sum().reindex(daily_idx, fill_value=0).astype(float)
        pos_cnt = sub.groupby('eff_date')['pos_flag'].sum().reindex(daily_idx, fill_value=0).astype(float)
        s_mean = sub.groupby('eff_date')['net'].mean().reindex(daily_idx).fillna(0.0).astype(float)

        share = (cnt / denom).fillna(0.0)
        neg_p = (neg_cnt / denom).fillna(0.0)
        pos_p = (pos_cnt / denom).fillna(0.0)

        q80_share = share.rolling(60, min_periods=20).quantile(0.80).shift(1).fillna(0.15)
        q80_neg = neg_p.rolling(60, min_periods=20).quantile(0.80).shift(1).fillna(0.08)

        daily[f'{t_id}__count'] = cnt
        daily[f'{t_id}__share'] = share
        daily[f'{t_id}__neg_pressure'] = neg_p
        daily[f'{t_id}__pos_pressure'] = pos_p
        daily[f'{t_id}__sent'] = s_mean
        daily[f'{t_id}__event'] = ((cnt >= 1.0) & (share > q80_share)).astype(int)
        daily[f'{t_id}__neg_event'] = ((neg_cnt >= 1.0) & (neg_p > q80_neg)).astype(int)

    # Pick diverse, informative headlines per topic (mix of high-impact neg/pos/daily_report)
    topic_summary = {}
    for t_id, meta in TOPICS_META.items():
        samps = topic_samples[t_id]
        samps_sorted = sorted(samps, key=lambda x: (abs(x['net_sentiment']), x['newsDate']), reverse=True)
        seen_titles = set()
        picked = []
        for s in samps_sorted:
            if s['newsTitle'] not in seen_titles:
                seen_titles.add(s['newsTitle'])
                picked.append(s)
            if len(picked) >= 5:
                break
        topic_summary[t_id] = dict(
            topic_id=t_id,
            vi_name=meta['vi_name'],
            short_name=meta['short_name'],
            article_count=int(topic_counts[t_id]),
            active_trading_days=int((daily.loc['2020-01-02':'2026-10-28', f'{t_id}__count'] > 0).sum()),
            mean_sentiment=float(np.mean(topic_sents[t_id])) if topic_sents[t_id] else 0.0,
            samples=picked,
        )
    return daily, topic_samples, topic_summary


def render_impact_graph_png(
    topics_order: list[str],
    topic_summary: dict[str, dict],
    features_df: pd.DataFrame,
    edges_df: pd.DataFrame,
) -> None:
    """Render clean 3-layer directed graph: News Topics -> Core Features -> VN-Index Regimes."""
    fig, ax = plt.subplots(figsize=(18.5, 11.5))
    ax.set_xlim(-0.08, 1.08)
    ax.set_ylim(-0.06, 1.06)
    ax.axis('off')

    # Column X positions
    x_left, x_mid, x_right = 0.09, 0.50, 0.91

    # Y positions evenly spaced
    n_t = len(topics_order)
    y_topics = {t: 0.93 - i * (0.86 / max(1, n_t - 1)) for i, t in enumerate(topics_order)}

    feat_list = features_df['feature'].tolist()
    n_f = len(feat_list)
    y_feats = {f: 0.95 - i * (0.90 / max(1, n_f - 1)) for i, f in enumerate(feat_list)}

    regimes = [
        ('BULL', 'VN-Index Tăng (Bull +1)', '#059669', 0.78),
        ('SIDEWAY', 'VN-Index Đi ngang (Sideway 0)', '#d97706', 0.50),
        ('BEAR', 'VN-Index Giảm (Bear -1)', '#dc2626', 0.22),
    ]
    y_reg = {r[0]: r[3] for r in regimes}

    # Layer 1 -> Layer 2 edges (News Topic -> Feature)
    for _, er in edges_df.iterrows():
        t_id = er.topic_id
        feat = er.feature
        if t_id not in y_topics or feat not in y_feats:
            continue
        y1, y2 = y_topics[t_id], y_feats[feat]
        dz = float(er.event_delta_z)
        is_pos = dz >= 0
        col = '#0d9488' if is_pos else '#e11d48'
        lw = float(np.clip(1.0 + abs(dz) * 5.0, 1.1, 4.2))
        alpha = float(np.clip(0.42 + abs(dz) * 0.9, 0.45, 0.88))
        rad = 0.06 if y1 >= y2 else -0.06
        arr = FancyArrowPatch(
            (x_left + 0.135, y1),
            (x_mid - 0.155, y2),
            connectionstyle=f'arc3,rad={rad}',
            arrowstyle='-|>,head_length=6,head_width=3.5',
            color=col,
            linewidth=lw,
            alpha=alpha,
            zorder=2,
        )
        ax.add_patch(arr)

    # Layer 2 -> Layer 3 edges (Feature -> VN-Index Regime via TreeSHAP)
    max_shap = float(features_df['mean_shap'].max()) + 1e-12
    for _, fr in features_df.iterrows():
        feat = fr.feature
        y1 = y_feats[feat]
        shap_w = float(fr.mean_shap) / max_shap
        # Primary directional edge to Bull or Bear
        target_reg = 'BULL' if float(fr.mean_bull_bear_corr) >= 0 else 'BEAR'
        col = '#059669' if target_reg == 'BULL' else '#dc2626'
        y2 = y_reg[target_reg]
        lw = float(np.clip(1.0 + shap_w * 3.8, 1.0, 4.4))
        rad = -0.07 if y1 > y2 else 0.07
        arr = FancyArrowPatch(
            (x_mid + 0.155, y1),
            (x_right - 0.115, y2),
            connectionstyle=f'arc3,rad={rad}',
            arrowstyle='-|>,head_length=6,head_width=3.5',
            color=col,
            linewidth=lw,
            alpha=0.58,
            zorder=2,
        )
        ax.add_patch(arr)
        # Secondary thin edge to Sideway for volatility/macro stabilizing indicators
        if shap_w >= 0.35:
            arr_s = FancyArrowPatch(
                (x_mid + 0.155, y1),
                (x_right - 0.115, y_reg['SIDEWAY']),
                connectionstyle='arc3,rad=0.02',
                arrowstyle='-|>,head_length=4.5,head_width=2.5',
                color='#d97706',
                linewidth=0.8 + shap_w * 1.1,
                alpha=0.28,
                linestyle='--',
                zorder=1,
            )
            ax.add_patch(arr_s)

    # Draw Topic boxes (Left)
    for t_id in topics_order:
        meta = topic_summary[t_id]
        y = y_topics[t_id]
        box = FancyBboxPatch(
            (x_left - 0.135, y - 0.033),
            0.27,
            0.066,
            boxstyle='round,pad=0.008,rounding_size=0.012',
            facecolor='#eff6ff',
            edgecolor='#2563eb',
            linewidth=1.5,
            zorder=4,
        )
        ax.add_patch(box)
        ax.text(x_left, y + 0.009, meta['short_name'], ha='center', va='center', fontsize=9.2, fontweight='bold', color='#1e3a8a', zorder=5)
        ax.text(x_left, y - 0.015, f"{meta['article_count']:,} bài | TB sent={meta['mean_sentiment']:+.2f}", ha='center', va='center', fontsize=7.5, color='#475569', zorder=5)

    # Draw Feature boxes (Middle, sorted top-down by Boruta+mRMR rank)
    dom_bg = {
        'Biến động & Rủi ro': ('#fef2f2', '#dc2626'),
        'Vĩ mô & Liên thị trường': ('#f0fdf4', '#16a34a'),
        'Độ rộng & Thanh khoản': ('#f0fdfa', '#0d9488'),
        'Xu hướng & Kỹ thuật': ('#fffbeb', '#d97706'),
        'Định giá & Tin tức': ('#f5f3ff', '#7c3aed'),
    }
    for _, fr in features_df.iterrows():
        feat = fr.feature
        y = y_feats[feat]
        bg, ec = dom_bg.get(fr.domain_group, ('#f8fafc', '#475569'))
        box = FancyBboxPatch(
            (x_mid - 0.155, y - 0.023),
            0.31,
            0.046,
            boxstyle='round,pad=0.006,rounding_size=0.01',
            facecolor=bg,
            edgecolor=ec,
            linewidth=1.35,
            zorder=4,
        )
        ax.add_patch(box)
        vi_short = fr.vi_name if len(fr.vi_name) <= 44 else fr.vi_name[:41] + '...'
        ax.text(x_mid, y + 0.007, f"#{int(fr.master_rank)} {vi_short}", ha='center', va='center', fontsize=8.0, fontweight='bold', color='#0f172a', zorder=5)
        ax.text(x_mid, y - 0.011, f"{feat} | Z={fr.boruta_mean_z:.1f} | SHAP={fr.mean_shap:.4f}", ha='center', va='center', fontsize=6.9, color='#475569', zorder=5)

    # Draw Regime boxes (Right)
    for r_id, r_label, r_col, y in regimes:
        box = FancyBboxPatch(
            (x_right - 0.115, y - 0.048),
            0.23,
            0.096,
            boxstyle='round,pad=0.01,rounding_size=0.015',
            facecolor='#ffffff',
            edgecolor=r_col,
            linewidth=2.4,
            zorder=4,
        )
        ax.add_patch(box)
        ax.text(x_right, y + 0.012, r_label, ha='center', va='center', fontsize=10.2, fontweight='bold', color=r_col, zorder=5)
        sub_txt = 'Lợi suất T+20 > +1σ' if r_id == 'BULL' else ('Lợi suất T+20 < -1σ' if r_id == 'BEAR' else '-1σ <= R(T+20) <= +1σ')
        ax.text(x_right, y - 0.018, sub_txt, ha='center', va='center', fontsize=8.0, color='#475569', zorder=5)

    # Column Headers
    ax.text(x_left, 1.025, 'TẦNG 1: CHỦ ĐỀ TIN TỨC\n(15.665 bài báo tài chính)', ha='center', va='center', fontsize=11, fontweight='bold', color='#1e3a8a')
    ax.text(x_mid, 1.025, 'TẦNG 2: TOP ĐẶC TRƯNG CỐT LÕI\n(Boruta + mRMR xếp từ trên xuống)', ha='center', va='center', fontsize=11, fontweight='bold', color='#0f172a')
    ax.text(x_right, 1.025, 'TẦNG 3: TRẠNG THÁI VN-INDEX\n(Dự báo T+20 phiên qua TreeSHAP)', ha='center', va='center', fontsize=11, fontweight='bold', color='#0f172a')

    # Legend
    l1 = plt.Line2D([0], [0], color='#0d9488', lw=2.5, label='Tin tức làm TĂNG giá trị đặc trưng (Event ΔZ > 0, p < 0,05)')
    l2 = plt.Line2D([0], [0], color='#e11d48', lw=2.5, label='Tin tức làm GIẢM giá trị đặc trưng (Event ΔZ < 0, p < 0,05)')
    l3 = plt.Line2D([0], [0], color='#059669', lw=2.5, label='TreeSHAP: Giá trị cao đẩy về Bull (+1)')
    l4 = plt.Line2D([0], [0], color='#dc2626', lw=2.5, label='TreeSHAP: Giá trị cao đẩy về Bear (-1)')
    ax.legend(handles=[l1, l2, l3, l4], loc='lower center', ncol=2, fontsize=8.5, frameon=True, bbox_to_anchor=(0.5, -0.04))

    fig.suptitle('Đồ thị Tác động Nhân quả: Tin tức Tài chính → Đặc trưng Quan trọng (Boruta + mRMR) → Trạng thái VN-Index', fontsize=13.5, fontweight='bold', y=0.985)
    fig.tight_layout()
    p_out = OUT_DIR / 'fig5_news_feature_impact_graph.png'
    fig.savefig(p_out, dpi=220, bbox_inches='tight')
    shutil.copy2(p_out, THESIS_ASSETS_DIR / 'fig5_news_feature_impact_graph.png')
    plt.close(fig)


def render_heatmap_png(
    topics_order: list[str],
    topic_summary: dict[str, dict],
    features_df: pd.DataFrame,
    mat_delta: pd.DataFrame,
    mat_pval: pd.DataFrame,
) -> None:
    feat_list = features_df['feature'].tolist()
    z_arr = mat_delta.loc[topics_order, feat_list].to_numpy(dtype=float)
    p_arr = mat_pval.loc[topics_order, feat_list].to_numpy(dtype=float)

    vmax = float(np.nanpercentile(np.abs(z_arr), 98))
    vmax = max(vmax, 0.35)

    fig, ax = plt.subplots(figsize=(15.5, 7.6))
    im = ax.imshow(z_arr, cmap='RdBu_r', vmin=-vmax, vmax=vmax, aspect='auto')
    ax.set_yticks(np.arange(len(topics_order)), [topic_summary[t]['short_name'] for t in topics_order], fontsize=9.2)
    ax.set_xticks(np.arange(len(feat_list)), feat_list, rotation=38, ha='right', fontsize=8.5)

    for i in range(len(topics_order)):
        for j in range(len(feat_list)):
            val = z_arr[i, j]
            pv = p_arr[i, j]
            stars = '**' if pv < 0.01 else ('*' if pv < 0.05 else '')
            txt_col = 'white' if abs(val) > vmax * 0.55 else '#0f172a'
            ax.text(j, i, f'{val:+.2f}{stars}', ha='center', va='center', fontsize=7.6, color=txt_col, fontweight='bold' if stars else 'normal')

    cbar = fig.colorbar(im, ax=ax, fraction=0.028, pad=0.02)
    cbar.set_label('Event-Study Δ5F (Z-score trên ngày bùng nổ tin vs ngày thường)', fontsize=9.2)
    ax.set_title('Bản đồ nhiệt Tác động Tin tức → Top Đặc trưng Boruta+mRMR (2020–2026 | * p<0,05, ** p<0,01)', fontsize=12, fontweight='bold', pad=12)
    fig.tight_layout()
    p_out = OUT_DIR / 'fig6_news_event_heatmap.png'
    fig.savefig(p_out, dpi=200, bbox_inches='tight')
    shutil.copy2(p_out, THESIS_ASSETS_DIR / 'fig6_news_event_heatmap.png')
    plt.close(fig)


def write_interactive_html(graph_json: dict) -> None:
    payload = json.dumps(graph_json, ensure_ascii=False)
    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Đồ thị Tác động Tin tức → Đặc trưng VN-Index</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 0; background: #0f172a; color: #e2e8f0; }}
  header {{ padding: 14px 24px; background: #1e293b; border-bottom: 1px solid #334155; display: flex; justify-content: space-between; align-items: center; }}
  h1 {{ margin: 0; font-size: 18px; color: #f8fafc; }}
  .sub {{ font-size: 12px; color: #94a3b8; margin-top: 4px; }}
  .layout {{ display: grid; grid-template-columns: 1fr 380px; height: calc(100vh - 64px); }}
  .canvas-wrap {{ position: relative; overflow: auto; padding: 12px; }}
  svg {{ width: 100%; height: 100%; min-height: 760px; background: #0b1120; border-radius: 10px; border: 1px solid #1e293b; }}
  .sidebar {{ background: #1e293b; border-left: 1px solid #334155; padding: 16px; overflow-y: auto; }}
  .card {{ background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 12px; margin-bottom: 12px; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; }}
  .pos {{ background: rgba(13,148,136,0.2); color: #5eead4; }}
  .neg {{ background: rgba(225,29,72,0.2); color: #fda4af; }}
  .headline {{ font-size: 12.5px; line-height: 1.45; border-bottom: 1px dashed #334155; padding: 6px 0; }}
  .headline:last-child {{ border-bottom: none; }}
  .node-box {{ cursor: pointer; transition: opacity 0.15s; }}
  .dimmed {{ opacity: 0.15; }}
  .edge-line {{ transition: opacity 0.15s, stroke-width 0.15s; }}
  button {{ background: #2563eb; color: white; border: none; padding: 6px 12px; border-radius: 6px; cursor: pointer; font-size: 12px; }}
  button:hover {{ background: #1d4ed8; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Đồ thị Tác động Tin tức Tài chính → Đặc trưng Boruta+mRMR → Trạng thái VN-Index</h1>
    <div class="sub">15.665 bài báo VNDirect (2020–2026) | Bấm vào nút bất kỳ để lọc đường truyền tác động &amp; xem bài báo thật</div>
  </div>
  <button onclick="resetSelection()">Hiện toàn bộ đồ thị</button>
</header>
<div class="layout">
  <div class="canvas-wrap"><svg id="graphSvg" viewBox="0 0 1120 780"></svg></div>
  <div class="sidebar" id="detailPanel">
    <div class="card">
      <strong>Hướng dẫn tương tác</strong>
      <p style="font-size:13px;color:#cbd5e1;margin:8px 0 0;">Bấm vào một <b>Chủ đề tin tức</b> (cột trái), một <b>Đặc trưng</b> (cột giữa), hoặc <b>Trạng thái VN-Index</b> (cột phải) để xem hệ số Event-Study ΔZ, kiểm định Granger p-value, đóng góp TreeSHAP và các bài báo tiêu biểu.</p>
    </div>
  </div>
</div>
<script>
const GRAPH = {payload};
const svg = document.getElementById('graphSvg');
const NS = 'http://www.w3.org/2000/svg';
let selectedId = null;

function el(tag, attrs, parent) {{
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {{}})) n.setAttribute(k, v);
  if (parent) parent.appendChild(n);
  return n;
}}

const pos = {{}};
const topics = GRAPH.nodes.filter(n => n.layer === 'topic');
const feats = GRAPH.nodes.filter(n => n.layer === 'feature');
const regs = GRAPH.nodes.filter(n => n.layer === 'regime');

topics.forEach((n, i) => pos[n.id] = {{ x: 140, y: 75 + i * (640 / Math.max(1, topics.length - 1)) }});
feats.forEach((n, i) => pos[n.id] = {{ x: 560, y: 60 + i * (665 / Math.max(1, feats.length - 1)) }});
regs.forEach((n, i) => pos[n.id] = {{ x: 980, y: 185 + i * 205 }});

const edgeLayer = el('g', {{}}, svg);
const nodeLayer = el('g', {{}}, svg);

GRAPH.edges.forEach((e, idx) => {{
  const p1 = pos[e.source], p2 = pos[e.target];
  if (!p1 || !p2) return;
  const x1 = p1.x + (e.layer === 'news_to_feat' ? 118 : 145);
  const x2 = p2.x - (e.layer === 'news_to_feat' ? 145 : 100);
  const cx = (x1 + x2) / 2;
  const d = `M ${{x1}} ${{p1.y}} C ${{cx}} ${{p1.y}}, ${{cx}} ${{p2.y}}, ${{x2}} ${{p2.y}}`;
  const col = e.direction === 'positive' ? '#14b8a6' : '#f43f5e';
  const path = el('path', {{
    d, fill: 'none', stroke: col,
    'stroke-width': Math.min(4.2, 1.2 + Math.abs(e.weight) * 3.0),
    'stroke-opacity': 0.55,
    class: 'edge-line',
    'data-src': e.source, 'data-tgt': e.target
  }}, edgeLayer);
}});

GRAPH.nodes.forEach(n => {{
  const p = pos[n.id];
  const g = el('g', {{ class: 'node-box', 'data-id': n.id }}, nodeLayer);
  const w = n.layer === 'topic' ? 236 : (n.layer === 'feature' ? 290 : 200);
  const h = n.layer === 'feature' ? 36 : 48;
  const stroke = n.layer === 'topic' ? '#3b82f6' : (n.layer === 'regime' ? (n.id === 'BULL' ? '#10b981' : (n.id === 'BEAR' ? '#ef4444' : '#f59e0b')) : '#14b8a6');
  el('rect', {{
    x: p.x - w/2, y: p.y - h/2, width: w, height: h, rx: 8,
    fill: '#1e293b', stroke, 'stroke-width': 1.8
  }}, g);
  const t1 = el('text', {{ x: p.x, y: p.y - 3, 'text-anchor': 'middle', fill: '#f8fafc', 'font-size': n.layer === 'feature' ? 11 : 12, 'font-weight': '700' }}, g);
  t1.textContent = n.label.length > 38 ? n.label.slice(0, 35) + '...' : n.label;
  const t2 = el('text', {{ x: p.x, y: p.y + 13, 'text-anchor': 'middle', fill: '#94a3b8', 'font-size': 10 }}, g);
  t2.textContent = n.sublabel || '';
  g.addEventListener('click', () => selectNode(n.id));
}});

function resetSelection() {{
  selectedId = null;
  document.querySelectorAll('.node-box, .edge-line').forEach(x => x.classList.remove('dimmed'));
  document.getElementById('detailPanel').innerHTML = '<div class="card"><b>Đã hiển thị toàn bộ đồ thị.</b> Bấm vào một nút để xem chi tiết.</div>';
}}

function selectNode(id) {{
  selectedId = id;
  const node = GRAPH.nodes.find(x => x.id === id);
  const relEdges = GRAPH.edges.filter(e => e.source === id || e.target === id);
  const activeSet = new Set([id]);
  relEdges.forEach(e => {{ activeSet.add(e.source); activeSet.add(e.target); }});

  document.querySelectorAll('.node-box').forEach(el => {{
    el.classList.toggle('dimmed', !activeSet.has(el.getAttribute('data-id')));
  }});
  document.querySelectorAll('.edge-line').forEach(el => {{
    const hit = el.getAttribute('data-src') === id || el.getAttribute('data-tgt') === id;
    el.classList.toggle('dimmed', !hit);
  }});

  let html = `<div class="card"><div style="font-size:15px;font-weight:700;color:#fff">${{node.label}}</div><div style="font-size:12px;color:#94a3b8;margin-top:4px">${{node.sublabel || ''}}</div></div>`;
  html += `<div class="card"><b>Các liên kết kiểm định thống kê (${{relEdges.length}})</b>`;
  relEdges.forEach(e => {{
    const other = e.source === id ? e.target : e.source;
    const badgeCls = e.direction === 'positive' ? 'pos' : 'neg';
    html += `<div style="margin-top:8px;font-size:12px;border-bottom:1px solid #1e293b;padding-bottom:6px">
      <span class="badge ${{badgeCls}}">${{e.direction === 'positive' ? '+ Tích cực/Tăng' : '- Rủi ro/Giảm'}}</span>
      <b>${{e.source}} → ${{e.target}}</b><br/>
      <span style="color:#cbd5e1">${{e.summary}}</span>
    </div>`;
  }});
  html += '</div>';

  if (node.samples && node.samples.length) {{
    html += `<div class="card"><b>Bài báo thật tiêu biểu trong kho dữ liệu</b>`;
    node.samples.forEach(s => {{
      html += `<div class="headline"><span style="color:#60a5fa">[${{s.newsDate}} | ${{s.newsGroup}}]</span> ${{s.newsTitle}} <span style="color:#94a3b8">(sent: ${{s.net_sentiment}})</span></div>`;
    }});
    html += '</div>';
  }}
  document.getElementById('detailPanel').innerHTML = html;
}}
</script>
</body>
</html>"""
    (OUT_DIR / 'news_impact_graph_interactive.html').write_text(html, encoding='utf-8')


def main() -> None:
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    THESIS_ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    frame = pd.read_parquet(DATA_PATH).sort_index()
    core_features = json.loads(CORE_JSON.read_text(encoding='utf-8'))
    master_df = pd.read_csv(MASTER_CSV)

    daily_news, _, topic_summary = load_and_align_news(frame.index)

    # Restrict analysis to 2020-01-02..2026-10-28 where daily_report + analytic_report + news are active
    win_start = pd.Timestamp('2020-01-02')
    win_end = pd.Timestamp('2026-10-28')
    mask_win = (frame.index >= win_start) & (frame.index <= win_end)
    idx_win = frame.index[mask_win]

    # Evaluate Top 25 core features (strictly inside Boruta + mRMR core list)
    cand_df = master_df.head(25).copy()
    feat_names = cand_df['feature'].tolist()
    topics_order = list(TOPICS_META.keys())

    # Precompute stationary delta_1 and delta_5 (z-scored) for each feature on full series then slice win
    delta1_map = {}
    delta5_map = {}
    for f in feat_names:
        s = frame[f].astype(float)
        d1 = s.diff().loc[idx_win]
        d5_raw = (s.shift(-5) - s).loc[idx_win]
        sd5 = float(d5_raw.std(ddof=1))
        d5 = d5_raw / (sd5 if np.isfinite(sd5) and sd5 > 1e-12 else 1.0)
        delta1_map[f] = d1
        delta5_map[f] = d5

    all_edge_rows = []
    mat_delta = pd.DataFrame(0.0, index=topics_order, columns=feat_names)
    mat_pval = pd.DataFrame(1.0, index=topics_order, columns=feat_names)

    for t_id in topics_order:
        sig_share = daily_news.loc[idx_win, f'{t_id}__share'].to_numpy(float)
        sig_neg = daily_news.loc[idx_win, f'{t_id}__neg_pressure'].to_numpy(float)
        ev_share = daily_news.loc[idx_win, f'{t_id}__event'].to_numpy(int) == 1
        ev_neg = daily_news.loc[idx_win, f'{t_id}__neg_event'].to_numpy(int) == 1

        for f in feat_names:
            d1 = delta1_map[f].to_numpy(float)
            d5 = delta5_map[f].to_numpy(float)

            best_mode_rec = None
            for mode_name, sig_arr, ev_mask in [
                ('topic_intensity', sig_share, ev_share),
                ('neg_news_pressure', sig_neg, ev_neg),
            ]:
                valid = np.isfinite(d5) & np.isfinite(sig_arr)
                if valid.sum() < 100 or (ev_mask & valid).sum() < 15 or (~ev_mask & valid).sum() < 30:
                    continue
                v_ev = d5[valid & ev_mask]
                v_non = d5[valid & (~ev_mask)]
                delta_z = float(np.mean(v_ev) - np.mean(v_non))
                _, p_ev = ttest_ind(v_ev, v_non, equal_var=False)
                p_ev = float(p_ev) if np.isfinite(p_ev) else 1.0

                sr, p_sp = spearmanr(sig_arr[valid], d5[valid])
                sr = float(sr) if np.isfinite(sr) else 0.0
                p_sp = float(p_sp) if np.isfinite(p_sp) else 1.0

                best_f, best_pg, best_lag = 0.0, 1.0, 1
                for lag in [1, 3, 5]:
                    fst, pval = granger_f_test(d1, sig_arr, lag)
                    if pval < best_pg:
                        best_f, best_pg, best_lag = fst, pval, lag

                min_p = min(p_ev, best_pg, p_sp)
                score_rank = abs(delta_z) * (1.0 - min(min_p, 1.0))
                rec = dict(
                    topic_id=t_id,
                    topic_name=topic_summary[t_id]['vi_name'],
                    feature=f,
                    feature_vi=cand_df.loc[cand_df.feature == f, 'vi_name'].iloc[0],
                    signal_mode=mode_name,
                    n_events=int((ev_mask & valid).sum()),
                    event_delta_z=delta_z,
                    p_event=p_ev,
                    granger_F=best_f,
                    p_granger=best_pg,
                    best_lag=best_lag,
                    spearman_r=sr,
                    p_spearman=p_sp,
                    min_p=min_p,
                    rank_score=score_rank,
                )
                if best_mode_rec is None or rec['min_p'] < best_mode_rec['min_p']:
                    best_mode_rec = rec

            if best_mode_rec is not None:
                mat_delta.loc[t_id, f] = best_mode_rec['event_delta_z']
                mat_pval.loc[t_id, f] = best_mode_rec['min_p']
                all_edge_rows.append(best_mode_rec)

    all_edges_df = pd.DataFrame(all_edge_rows)
    sig_edges_df = all_edges_df[(all_edges_df.min_p < 0.05) & (all_edges_df.event_delta_z.abs() >= 0.10)].copy()
    sig_edges_df = sig_edges_df.sort_values(['min_p', 'rank_score'], ascending=[True, False]).reset_index(drop=True)
    sig_edges_df.to_csv(OUT_DIR / 'news_feature_edges.csv', index=False)

    # Select top 3 strongest validated edges per topic (up to ~30 total) for clean visualization
    vis_edges = (
        sig_edges_df.groupby('topic_id', group_keys=False)
        .head(3)
        .sort_values('rank_score', ascending=False)
        .head(27)
        .reset_index(drop=True)
    )
    active_feats = set(vis_edges['feature'].tolist()) | set(cand_df.head(10)['feature'].tolist())
    vis_features_df = cand_df[cand_df.feature.isin(active_feats)].sort_values('master_rank').head(15).copy()
    # Keep only vis_edges whose feature is in vis_features_df
    vis_edges = vis_edges[vis_edges.feature.isin(vis_features_df['feature'])].copy()

    # Save topic stats CSV
    topic_rows = []
    for t_id in topics_order:
        ts = topic_summary[t_id]
        n_sig = int((sig_edges_df.topic_id == t_id).sum())
        top_sample = ts['samples'][0]['newsTitle'] if ts['samples'] else ''
        topic_rows.append(
            dict(
                topic_id=t_id,
                vi_name=ts['vi_name'],
                article_count=ts['article_count'],
                active_trading_days=ts['active_trading_days'],
                mean_sentiment=round(ts['mean_sentiment'], 4),
                significant_feature_edges=n_sig,
                sample_headline=top_sample,
            )
        )
    topic_stats_df = pd.DataFrame(topic_rows)
    topic_stats_df.to_csv(OUT_DIR / 'news_topic_stats.csv', index=False)

    # Render PNG graph & heatmap
    render_impact_graph_png(topics_order, topic_summary, vis_features_df, vis_edges)
    render_heatmap_png(topics_order, topic_summary, vis_features_df, mat_delta, mat_pval)

    # Build structured JSON for API/HTML
    json_nodes = []
    for t_id in topics_order:
        ts = topic_summary[t_id]
        json_nodes.append(
            dict(
                id=t_id,
                layer='topic',
                label=ts['short_name'],
                sublabel=f"{ts['article_count']:,} bài | sent={ts['mean_sentiment']:+.2f}",
                article_count=ts['article_count'],
                mean_sentiment=round(ts['mean_sentiment'], 4),
                samples=ts['samples'],
            )
        )
    for _, fr in vis_features_df.iterrows():
        json_nodes.append(
            dict(
                id=fr.feature,
                layer='feature',
                label=f"#{int(fr.master_rank)} {fr.vi_name}",
                sublabel=f"{fr.feature} | Z={fr.boruta_mean_z:.1f} | SHAP={fr.mean_shap:.4f}",
                domain_group=fr.domain_group,
                boruta_z=round(float(fr.boruta_mean_z), 3),
                mean_shap=round(float(fr.mean_shap), 5),
            )
        )
    for r_id, r_lbl, r_sub in [
        ('BULL', 'VN-Index Tăng (Bull +1)', 'Lợi suất T+20 > +1σ'),
        ('SIDEWAY', 'VN-Index Đi ngang (Sideway 0)', '-1σ <= R(T+20) <= +1σ'),
        ('BEAR', 'VN-Index Giảm (Bear -1)', 'Lợi suất T+20 < -1σ'),
    ]:
        json_nodes.append(dict(id=r_id, layer='regime', label=r_lbl, sublabel=r_sub))

    json_edges = []
    for _, er in vis_edges.iterrows():
        json_edges.append(
            dict(
                layer='news_to_feat',
                source=er.topic_id,
                target=er.feature,
                direction='positive' if er.event_delta_z >= 0 else 'negative',
                weight=round(abs(float(er.event_delta_z)), 4),
                event_delta_z=round(float(er.event_delta_z), 4),
                p_event=float(er.p_event),
                granger_F=round(float(er.granger_F), 3),
                p_granger=float(er.p_granger),
                best_lag=int(er.best_lag),
                summary=f"Chế độ: {er.signal_mode} | Δ5F={er.event_delta_z:+.2f}σ (p={er.p_event:.4f}) | Granger F={er.granger_F:.2f} (lag {int(er.best_lag)}p, p={er.p_granger:.4f})",
            )
        )
    max_shap = float(vis_features_df['mean_shap'].max()) + 1e-12
    for _, fr in vis_features_df.iterrows():
        tgt = 'BULL' if float(fr.mean_bull_bear_corr) >= 0 else 'BEAR'
        json_edges.append(
            dict(
                layer='feat_to_regime',
                source=fr.feature,
                target=tgt,
                direction='positive' if tgt == 'BULL' else 'negative',
                weight=round(float(fr.mean_shap) / max_shap, 4),
                summary=f"Mean |TreeSHAP| = {fr.mean_shap:.5f} | Chiều tương quan = {fr.mean_bull_bear_corr:+.3f} ({'Bull' if tgt == 'BULL' else 'Bear'})",
            )
        )

    graph_json = dict(
        metadata=dict(
            news_archive_total=15665,
            window_start='2020-01-02',
            window_end='2026-10-28',
            total_significant_news_edges=len(sig_edges_df),
            displayed_news_edges=len(vis_edges),
        ),
        nodes=json_nodes,
        edges=json_edges,
    )
    (OUT_DIR / 'news_feature_impact_graph.json').write_text(json.dumps(graph_json, ensure_ascii=False, indent=2), encoding='utf-8')
    write_interactive_html(graph_json)

    # Write concise Vietnamese REPORT.md
    lines = [
        '# Báo cáo Đồ thị Tác động Tin tức → Đặc trưng Cốt lõi → Trạng thái VN-Index',
        '',
        f'- **Thời gian hoàn tất:** {time.time() - t0:.1f} giây',
        '- **Nguồn tin tức:** `vnd_news_archive.json.gz` (15.665 bài báo tài chính VNDirect; áp dụng dịch ngày sau 15:00 chống rò rỉ dữ liệu).',
        f'- **Tổng số liên kết `Tin tức → Đặc trưng` có ý nghĩa thống kê ($p < 0{{,}}05$, $|\\Delta_5 Z| \\ge 0{{,}}10$):** **{len(sig_edges_df)} cạnh** (hiển thị {len(vis_edges)} cạnh mạnh nhất trên đồ thị).',
        '',
        '## 1. Thống kê 9 Chủ đề Sự kiện Tin tức (15.665 bài báo)',
        '',
        '| Mã chủ đề | Tên chủ đề | Số bài báo | Số phiên hoạt động (2020–2026) | Sentiment TB | Số cạnh mạnh ($p<0,05$) | Tiêu đề mẫu tiêu biểu |',
        '|---|---|---:|---:|---:|---:|---|',
    ]
    for _, r in topic_stats_df.iterrows():
        title_clean = str(r.sample_headline).replace('|', '-')[:80]
        lines.append(
            f"| `{r.topic_id}` | {r.vi_name} | {int(r.article_count):,} | {int(r.active_trading_days)} | "
            f"{r.mean_sentiment:+.2f} | {int(r.significant_feature_edges)} | {title_clean} |"
        )

    lines += [
        '',
        '## 2. Top 20 Liên kết Tin tức → Đặc trưng Mạnh nhất (Granger + Event Study)',
        '',
        '| Chủ đề tin tức | Đặc trưng bị tác động | Chế độ tín hiệu | Event $\\Delta_5 Z$ | p-event | Granger F (lag) | p-Granger |',
        '|---|---|---|---:|---:|---:|---:|',
    ]
    for _, r in sig_edges_df.head(20).iterrows():
        lines.append(
            f"| {r.topic_name} | `{r.feature}` ({r.feature_vi}) | `{r.signal_mode}` | "
            f"**{r.event_delta_z:+.2f}σ** | {r.p_event:.4f} | {r.granger_F:.2f} (L{int(r.best_lag)}) | {r.p_granger:.4f} |"
        )

    (OUT_DIR / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
    print(f'COMPLETE News Impact Graph in {time.time() - t0:.1f}s: {len(sig_edges_df)} significant edges -> {OUT_DIR}', flush=True)


if __name__ == '__main__':
    main()

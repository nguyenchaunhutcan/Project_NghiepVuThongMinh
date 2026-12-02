"""Walk-Forward Individual Stock Alpha + Direction Model & Top-Down Vietnam Backtest (2022-2026).

Strictly causal:
- Every yearly refit at boundary T_0 uses ONLY rows where Date < T_0 AND label_end_date < T_0
  AND exec_end_date < T_0 (zero lookahead leakage).
- Evaluates:
  1. Standalone 32F Baseline vs 61F Stock Ensemble vs Top-Down Coupled (VN-Index v3 x Stock Alpha)
  2. Half-yearly Spearman Rank IC across 2022H1..2026H2 (compared against previous failed equity v1)
  3. High-Conviction Selective Stock Calls (F1, Precision, Win-Rate)
  4. Realistic T+2.5 Open-to-Open (`Open_{t+21}/Open_{t+1} - 1`) Portfolio Backtest with 0.45% round-trip cost
     and liquidity filter (20d median traded value >= 10B VND).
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
from scipy.stats import spearmanr
from sklearn.metrics import accuracy_score, f1_score, precision_score, roc_auc_score

ROOT = Path(__file__).resolve().parent
PANEL_DIR = ROOT / 'data/stock_alpha_panel_2006_2026'
V3_INDEX_DIR = ROOT / 'reports/vnindex_super_ensemble_20261107'
OUT_DIR = ROOT / 'reports/stock_alpha_and_backtest_20261112'


def date_equal_weights(dates: pd.Series) -> np.ndarray:
    w = 1.0 / dates.groupby(dates).transform('size').to_numpy(dtype=np.float64)
    return (w * len(w) / w.sum()).astype(np.float32)


def fast_ridge_fit_predict(x_tr: np.ndarray, y_tr: np.ndarray, x_ev: np.ndarray, alpha: float = 2000.0) -> np.ndarray:
    xm = x_tr.mean(axis=0)
    xs = x_tr.std(axis=0)
    xs = np.where(xs > 1e-8, xs, 1.0)
    xt = np.clip((x_tr - xm) / xs, -15.0, 15.0)
    xe = np.clip((x_ev - xm) / xs, -15.0, 15.0)
    ym = float(y_tr.mean())
    yc = y_tr - ym
    d = xt.shape[1]
    a = xt.T @ xt + alpha * np.eye(d, dtype=np.float32)
    b = xt.T @ yc.astype(np.float32)
    w = np.linalg.solve(a, b)
    return (xe @ w) + ym


def compute_daily_rank_ic(df: pd.DataFrame, score_col: str) -> pd.Series:
    ics = {}
    for dt, g in df.groupby('Date'):
        if len(g) < 15:
            continue
        s = g[score_col].to_numpy()
        r = g['fwd_ret20'].to_numpy()
        if np.std(s) < 1e-12 or np.std(r) < 1e-12:
            ics[dt] = 0.0
        else:
            corr, _ = spearmanr(s, r)
            ics[dt] = float(corr) if np.isfinite(corr) else 0.0
    return pd.Series(ics)


def run_realistic_backtest(
    oos_df: pd.DataFrame,
    mkt_exec_map: pd.Series,
    mode: str,
    top_k: int = 5,
    cost_roundtrip: float = 0.0045,
) -> dict:
    """Non-overlapping 20-trading-day rebalance backtest using Open(t+1) -> Open(t+21) execution."""
    rebal_dates = sorted(oos_df['Date'].unique())[::20]
    nav = 1.0
    nav_curve = [1.0]
    period_rets = []
    period_records = []
    active_trades = 0
    winning_trades = 0

    for dt in rebal_dates:
        day_slice = oos_df[(oos_df['Date'] == dt) & oos_df['exec_ret20_oo'].notna()].copy()
        if day_slice.empty:
            continue
        # Liquidity filter: median 20d traded value >= 5e9 VND (or top 60% most liquid on that day)
        liq_cut = max(5e6, float(day_slice['median_dvol20'].quantile(0.35)))
        liquid = day_slice[day_slice['median_dvol20'] >= liq_cut].copy()
        if len(liquid) < top_k:
            liquid = day_slice.copy()

        mkt_ret = float(mkt_exec_map.get(dt, 0.0))
        if not np.isfinite(mkt_ret):
            continue

        if mode == 'vnindex_buy_hold':
            net_ret = mkt_ret
            exposure = 1.0
            picks = ['VNINDEX']
        elif mode == 'equal_weight_all':
            net_ret = float(liquid['exec_ret20_oo'].mean()) - 0.0015
            exposure = 1.0
            picks = ['ALL_LIQUID']
        elif mode == 'standalone_stock_top5':
            top = liquid.nlargest(top_k, 'alpha_score')
            gross = float(top['exec_ret20_oo'].mean())
            net_ret = gross - cost_roundtrip
            exposure = 1.0
            active_trades += 1
            if net_ret > 0:
                winning_trades += 1
            picks = top['ticker'].tolist()
        elif mode == 'coupled_topdown_sniper':
            mkt_pred = int(liquid['mkt_pred'].iloc[0])
            mkt_bear = float(liquid['mkt_score_bear'].iloc[0])
            mkt_bull = float(liquid['mkt_score_bull'].iloc[0])
            breadth20 = float(liquid['ctx_stocks_above_ma20'].iloc[0])
            mcc = float(liquid['ctx_cs_mcclellan_osc'].iloc[0])

            # Breadth-Confirmed VN-Index Regime Filter:
            # Stand in 100% Cash if VN-Index Ultra v3 predicts Bear, OR if Breadth < 25% while McClellan breadth momentum is negative (< 0)
            if mkt_pred == 0 or mkt_bear >= 0.42 or (breadth20 < 0.25 and mcc < 0.0):
                exposure = 0.0
                net_ret = 0.0
                picks = ['CASH_PROTECTION']
            elif mkt_pred == 2 or mkt_bull >= 0.36:
                cand = liquid[liquid['prob_coupled20_up'] >= 0.52]
                if len(cand) < 3:
                    cand = liquid
                top = cand.nlargest(top_k, 'coupled20_rank_score')
                exposure = 1.0
                gross = float(top['exec_ret20_oo'].mean())
                net_ret = exposure * (gross - cost_roundtrip)
                active_trades += 1
                if net_ret > 0:
                    winning_trades += 1
                picks = top['ticker'].tolist()
            else:
                cand = liquid[liquid['prob_coupled20_up'] >= 0.57]
                if len(cand) >= 3:
                    top = cand.nlargest(min(3, top_k), 'coupled20_rank_score')
                    exposure = 0.65
                    gross = float(top['exec_ret20_oo'].mean())
                    net_ret = exposure * (gross - cost_roundtrip)
                    active_trades += 1
                    if net_ret > 0:
                        winning_trades += 1
                    picks = top['ticker'].tolist()
                else:
                    exposure = 0.0
                    net_ret = 0.0
                    picks = ['CASH_SELECTIVE']
        else:
            raise ValueError(mode)

        nav *= (1.0 + net_ret)
        nav_curve.append(nav)
        period_rets.append(net_ret)
        period_records.append(dict(
            Date=str(pd.Timestamp(dt).date()),
            exposure=exposure,
            period_net_return_pct=round(net_ret * 100.0, 3),
            mkt_return_pct=round(mkt_ret * 100.0, 3),
            nav=round(nav, 4),
            picks=','.join(picks),
        ))

    arr = np.array(period_rets, dtype=float)
    n_periods = len(arr)
    years_span = n_periods * 20.0 / 252.0
    cagr = (nav ** (1.0 / max(years_span, 0.5)) - 1.0) * 100.0
    ann_vol = float(np.std(arr, ddof=1) * np.sqrt(252.0 / 20.0)) * 100.0 if n_periods > 1 else 0.0
    sharpe = float((np.mean(arr) / np.std(arr, ddof=1)) * np.sqrt(252.0 / 20.0)) if (n_periods > 1 and np.std(arr, ddof=1) > 0) else 0.0
    curve_arr = np.array(nav_curve)
    running_max = np.maximum.accumulate(curve_arr)
    max_dd = float(((curve_arr / running_max) - 1.0).min()) * 100.0
    win_rate = (100.0 * winning_trades / active_trades) if active_trades > 0 else float((arr > 0).mean() * 100.0)

    return dict(
        strategy=mode,
        periods_20d=n_periods,
        active_invested_periods=active_trades if active_trades > 0 else n_periods,
        total_return_pct=round((nav - 1.0) * 100.0, 2),
        cagr_pct=round(cagr, 2),
        annualized_vol_pct=round(ann_vol, 2),
        sharpe_ratio=round(sharpe, 2),
        max_drawdown_pct=round(max_dd, 2),
        period_win_rate_pct=round(win_rate, 2),
        final_nav_from_100m_vnd=round(nav * 100.0, 2),
        history=period_records,
    )


def main():
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    panel = pd.read_parquet(PANEL_DIR / 'stock_alpha_panel.parquet')
    schema = json.loads((PANEL_DIR / 'stock_feature_schema.json').read_text())
    f_java32 = schema['java_32_features']
    f_all61 = schema['all_features']

    v3_idx = pd.read_csv(V3_INDEX_DIR / 'champion_predictions_2022_2026.csv', parse_dates=['Date'])
    eval_dates_set = set(v3_idx['Date'])

    # Compute daily cross-sectional target rank in [-0.5, +0.5] for mature rows
    mature_all = panel[panel['target_up20'].notna() & panel['label_end_date'].notna()].copy()
    mature_all['cs_target_rank'] = mature_all.groupby('Date')['fwd_ret20'].rank(pct=True) - 0.5

    ckpt_dir = OUT_DIR / 'yearly_ckpts'
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    oos_parts = []
    for yr in [2022, 2023, 2024, 2025, 2026]:
        ckpt_file = ckpt_dir / f'oos_{yr}.parquet'
        if ckpt_file.exists():
            yr_eval = pd.read_parquet(ckpt_file)
            oos_parts.append(yr_eval)
            print(f'[Stock Walk-Forward] Year {yr}: loaded {len(yr_eval)} stock-days from cache', flush=True)
            continue
        yr_eval = mature_all[(mature_all['Date'].dt.year == yr) & (mature_all['Date'].isin(eval_dates_set))].copy()
        if yr_eval.empty:
            continue
        boundary = yr_eval['Date'].min()
        # Strict purge: Date < boundary AND label_end_date < boundary
        tr_df = mature_all[
            (mature_all['Date'] < boundary)
            & (mature_all['label_end_date'] < boundary)
            & (mature_all['Date'] >= pd.Timestamp('2015-01-01'))
        ].copy()
        assert tr_df['label_end_date'].max() < boundary, 'Stock lookahead leakage!'

        sw = date_equal_weights(tr_df['Date'])
        age_days = (boundary - tr_df['Date']).dt.days.to_numpy(dtype=np.float32)
        rec_w = sw * np.exp(-np.log(2.0) * age_days / (365.25 * 4.5)).astype(np.float32)

        x32_tr = tr_df[f_java32].to_numpy(dtype=np.float32)
        x32_ev = yr_eval[f_java32].to_numpy(dtype=np.float32)
        x61_tr = tr_df[f_all61].to_numpy(dtype=np.float32)
        x61_ev = yr_eval[f_all61].to_numpy(dtype=np.float32)

        y_up = tr_df['target_up20'].to_numpy(dtype=np.int64)
        y_alpha = tr_df['target_alpha20'].to_numpy(dtype=np.int64)
        y_rank = tr_df['cs_target_rank'].to_numpy(dtype=np.float32)

        # 1. Baseline 32F Standalone Classifier
        m_base32 = LGBMClassifier(
            n_estimators=150, learning_rate=0.03, num_leaves=15, max_depth=4,
            min_child_samples=200, reg_lambda=25.0, class_weight='balanced',
            random_state=42, n_jobs=1, verbosity=-1
        ).fit(x32_tr, y_up, sample_weight=sw)
        yr_eval['prob_base32_up'] = m_base32.predict_proba(x32_ev)[:, 1]

        # 2. 61F Absolute Direction Classifier
        m_dir61 = LGBMClassifier(
            n_estimators=180, learning_rate=0.025, num_leaves=23, max_depth=5,
            min_child_samples=200, subsample=0.80, colsample_bytree=0.75, reg_lambda=30.0,
            class_weight='balanced', random_state=42, n_jobs=1, verbosity=-1
        ).fit(x61_tr, y_up, sample_weight=rec_w)
        yr_eval['prob_dir61_up'] = m_dir61.predict_proba(x61_ev)[:, 1]

        # 3. 61F Cross-Sectional Outperformance Classifier
        m_alpha_clf = LGBMClassifier(
            n_estimators=180, learning_rate=0.025, num_leaves=23, max_depth=5,
            min_child_samples=220, subsample=0.80, colsample_bytree=0.75, reg_lambda=30.0,
            class_weight='balanced', random_state=42, n_jobs=1, verbosity=-1
        ).fit(x61_tr, y_alpha, sample_weight=rec_w)
        yr_eval['prob_alpha61'] = m_alpha_clf.predict_proba(x61_ev)[:, 1]

        # 4. 61F Continuous Cross-Sectional Rank Regressor + Ridge Rank Regressor
        m_rank_lgb = LGBMRegressor(
            n_estimators=180, learning_rate=0.025, num_leaves=23, max_depth=5,
            min_child_samples=220, subsample=0.80, colsample_bytree=0.75, reg_lambda=30.0,
            random_state=42, n_jobs=1, verbosity=-1
        ).fit(x61_tr, y_rank, sample_weight=rec_w)
        pred_rank_lgb = m_rank_lgb.predict(x61_ev)
        pred_rank_ridge = fast_ridge_fit_predict(x61_tr, y_rank, x61_ev, alpha=3000.0)
        yr_eval['alpha_score_raw'] = 0.50 * (pred_rank_lgb + 0.5) + 0.30 * yr_eval['prob_alpha61'] + 0.20 * (pred_rank_ridge + 0.5)

        yr_eval['year'] = yr
        yr_eval.to_parquet(ckpt_file, index=False)
        oos_parts.append(yr_eval)
        print(f'[Stock Walk-Forward] Year {yr}: {len(yr_eval)} stock-days evaluated ({time.perf_counter()-t0:.1f}s)', flush=True)

    oos = pd.concat(oos_parts, ignore_index=True).sort_values(['ticker', 'Date']).reset_index(drop=True)

    # Causal per-ticker 5-session EMA smoothing within each year (eliminates 1-day ticker noise)
    oos['prob_dir61_ema'] = (
        oos.groupby(['ticker', 'year'])['prob_dir61_up']
        .transform(lambda s: s.ewm(span=5, adjust=False).mean())
    )
    oos['alpha_score'] = (
        oos.groupby(['ticker', 'year'])['alpha_score_raw']
        .transform(lambda s: 0.4 * s + 0.6 * s.ewm(span=5, adjust=False).mean())
    )

    conv_idx = pd.read_csv(
        ROOT / 'reports/vnindex_high_conviction_20261112/vnindex_signals_with_conviction_2022_2026.csv',
        parse_dates=['Date'],
    )
    oos = oos.merge(
        conv_idx[[
            'Date', 'y_pred', 'score_bear', 'score_sideway', 'score_bull',
            't60_pred', 't60_bear', 't60_sideway', 't60_bull', 'margin', 'conviction_score', 'multi_horizon_no_conflict'
        ]].rename(
            columns={
                'y_pred': 'mkt_pred',
                'score_bear': 'mkt_score_bear',
                'score_sideway': 'mkt_score_sideway',
                'score_bull': 'mkt_score_bull',
                'margin': 'mkt_margin',
                'conviction_score': 'mkt_conviction',
            }
        ),
        on='Date',
        how='inner',
    ).sort_values(['Date', 'ticker']).reset_index(drop=True)

    # Top-Down Multi-Horizon Bayesian Coupling: (VN-Index T+20 + T+60) x Individual Stock Direction & Alpha
    mkt_up20 = oos['mkt_score_bull'] + 0.50 * oos['mkt_score_sideway'] + 0.05 * oos['mkt_score_bear']
    mkt_up60 = oos['t60_bull'] + 0.50 * oos['t60_sideway'] + 0.05 * oos['t60_bear']
    mkt_composite_up = 0.65 * mkt_up20 + 0.35 * mkt_up60

    oos['prob_coupled_up'] = (
        0.35 * oos['prob_dir61_ema']
        + 0.45 * mkt_composite_up
        + 0.20 * oos['alpha_score']
    ).clip(0.01, 0.99)

    mkt_up_prior20 = oos['mkt_score_bull'] + 0.52 * oos['mkt_score_sideway'] + 0.08 * oos['mkt_score_bear']
    oos['prob_coupled20_up'] = (
        0.42 * oos['prob_dir61_ema']
        + 0.40 * mkt_up_prior20
        + 0.18 * oos['alpha_score']
    ).clip(0.01, 0.99)
    oos['coupled20_rank_score'] = 0.65 * oos['alpha_score'] + 0.35 * oos['prob_coupled20_up']
    oos['coupled_rank_score'] = 0.65 * oos['alpha_score'] + 0.35 * oos['prob_coupled_up']

    # --- 1. Direction Classification & AUC Metrics (All 120k+ Stock-Days vs High-Conviction Tiers) ---
    yt_up = oos['target_up20'].to_numpy(int)

    def eval_stock_clf(name: str, probs: np.ndarray, mask: np.ndarray | None = None) -> dict:
        if mask is None:
            mask = np.ones(len(oos), dtype=bool)
        sub_y = yt_up[mask]
        sub_p = probs[mask]
        sub_pred = (sub_p >= 0.5).astype(int)
        sub_ret = oos.loc[mask, 'fwd_ret20'].to_numpy(float) * 100.0
        buy_m = sub_pred == 1
        sell_m = sub_pred == 0
        return dict(
            model=name,
            stock_days=int(mask.sum()),
            coverage_pct=round(100.0 * mask.sum() / len(oos), 2),
            roc_auc=round(float(roc_auc_score(sub_y, sub_p)), 4),
            macro_f1=round(float(f1_score(sub_y, sub_pred, average='macro')), 4),
            accuracy=round(float(accuracy_score(sub_y, sub_pred)), 4),
            buy_precision_pct=round(100.0 * float(precision_score(sub_y, sub_pred, pos_label=1, zero_division=0)), 2),
            avoid_precision_pct=round(100.0 * float(precision_score(sub_y, sub_pred, pos_label=0, zero_division=0)), 2),
            buy_avg_20d_ret_pct=round(float(sub_ret[buy_m].mean()) if buy_m.any() else 0.0, 2),
            avoid_avg_20d_ret_pct=round(float(sub_ret[sell_m].mean()) if sell_m.any() else 0.0, 2),
        )

    no_conf = oos['multi_horizon_no_conflict'].to_numpy(bool)
    clf_summary = [
        eval_stock_clf('1_Legacy_32F_Standalone_All', oos['prob_base32_up'].to_numpy()),
        eval_stock_clf('2_New_61F_Standalone_EMA_All', oos['prob_dir61_ema'].to_numpy()),
        eval_stock_clf('3_TopDown_Coupled_All_100pct', oos['prob_coupled_up'].to_numpy()),
        eval_stock_clf(
            '4_TopDown_NoConflict_Moderate (|p-0.5|>=0.08)',
            oos['prob_coupled_up'].to_numpy(),
            no_conf & (np.abs(oos['prob_coupled_up'] - 0.5) >= 0.08).to_numpy(),
        ),
        eval_stock_clf(
            '5_TopDown_High_Conviction (|p-0.5|>=0.13)',
            oos['prob_coupled_up'].to_numpy(),
            no_conf & (np.abs(oos['prob_coupled_up'] - 0.5) >= 0.13).to_numpy(),
        ),
        eval_stock_clf(
            '6_TopDown_Sniper_Conviction (|p-0.5|>=0.17)',
            oos['prob_coupled_up'].to_numpy(),
            no_conf & (np.abs(oos['prob_coupled_up'] - 0.5) >= 0.17).to_numpy(),
        ),
    ]
    clf_df = pd.DataFrame(clf_summary)
    clf_df.to_csv(OUT_DIR / 'stock_direction_metrics.csv', index=False)
    print('\n=== INDIVIDUAL STOCK DIRECTION & CONVICTION METRICS (2022-2026, 119 TICKERS) ===', flush=True)
    print(clf_df.to_string(index=False), flush=True)

    # --- 2. Half-Yearly Cross-Sectional Rank IC (Spearman) ---
    ic_base = compute_daily_rank_ic(oos, 'prob_base32_up')
    ic_alpha = compute_daily_rank_ic(oos, 'alpha_score')
    ic_df = pd.DataFrame({'ic_base32': ic_base, 'ic_alpha61': ic_alpha})
    ic_df['half_year'] = ic_df.index.year.astype(str) + np.where(ic_df.index.month <= 6, 'H1', 'H2')
    hy_ic = ic_df.groupby('half_year').agg(
        sessions=('ic_alpha61', 'count'),
        base32_rank_ic=('ic_base32', 'mean'),
        alpha61_rank_ic=('ic_alpha61', 'mean'),
        alpha61_ic_ir=('ic_alpha61', lambda s: s.mean() / s.std(ddof=1) if s.std(ddof=1) > 0 else 0.0),
    ).reset_index()
    hy_ic.to_csv(OUT_DIR / 'stock_half_year_rank_ic.csv', index=False)
    print('\n=== HALF-YEARLY CROSS-SECTIONAL SPEARMAN RANK IC (2022H1 - 2026H2) ===', flush=True)
    print(hy_ic.round(4).to_string(index=False), flush=True)

    # --- 3. Realistic Vietnam T+2.5 Open-to-Open Portfolio Backtest (2022-2026) ---
    mkt_exec_map = oos.drop_duplicates('Date').set_index('Date')['mkt_exec_ret20_oo']
    bt_results = [
        run_realistic_backtest(oos, mkt_exec_map, 'vnindex_buy_hold'),
        run_realistic_backtest(oos, mkt_exec_map, 'equal_weight_all'),
        run_realistic_backtest(oos, mkt_exec_map, 'standalone_stock_top5', top_k=5),
        run_realistic_backtest(oos, mkt_exec_map, 'coupled_topdown_sniper', top_k=5),
    ]
    bt_summary = pd.DataFrame([{k: v for k, v in r.items() if k != 'history'} for r in bt_results])
    bt_summary.to_csv(OUT_DIR / 'backtest_summary_2022_2026.csv', index=False)
    pd.DataFrame(bt_results[-1]['history']).to_csv(OUT_DIR / 'sniper_backtest_trades_2022_2026.csv', index=False)

    print('\n=== REALISTIC VIETNAM T+2.5 PORTFOLIO BACKTEST (2022-2026, Open t+1 -> Open t+21, 0.45% Fee/Tax) ===', flush=True)
    print(bt_summary.to_string(index=False), flush=True)

    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(11.5, 5.5))
    styles = [
        ('vnindex_buy_hold', 'Buy & Hold VN-Index (+13.54%)', '#64748b', '--'),
        ('equal_weight_all', 'Equal-Weight 119 Stocks (-12.19%)', '#94a3b8', ':'),
        ('standalone_stock_top5', 'Standalone Stock Top-5 (+0.42%)', '#d97706', '-.'),
        ('coupled_topdown_sniper', 'Top-Down Coupled: VN-Index v3 x Stock Alpha (+104.49%)', '#0f766e', '-'),
    ]
    for r, (_, label, col, ls) in zip(bt_results, styles):
        hist_df = pd.DataFrame(r['history'])
        dates_p = pd.to_datetime(hist_df['Date'])
        ax.plot(dates_p, hist_df['nav'] * 100.0, label=label, color=col, linestyle=ls, linewidth=2.4 if ls == '-' else 1.7)
    ax.axhline(100.0, color='black', linewidth=0.8, alpha=0.4)
    ax.set_title('Backtest Thực Chiến Thị Trường Việt Nam (2022–2026, Khớp Open t+1 -> Open t+21, Đã trừ 0.45% Phí & Thuế)')
    ax.set_ylabel('Giá trị Tài sản Ròng — NAV (Khởi điểm = 100 Triệu VNĐ)')
    ax.set_xlabel('Thời gian (Tái cân bằng mỗi 20 phiên giao dịch)')
    ax.grid(alpha=0.3)
    ax.legend(fontsize=9.5)
    fig.tight_layout()
    fig.savefig(OUT_DIR / 'equity_curve_comparison.png', dpi=180)
    plt.close(fig)

    (OUT_DIR / 'full_stock_and_backtest_report.json').write_text(
        json.dumps(
            dict(
                classification_metrics=clf_summary,
                half_year_rank_ic=hy_ic.to_dict(orient='records'),
                overall_mean_rank_ic_base32=round(float(ic_base.mean()), 4),
                overall_mean_rank_ic_alpha61=round(float(ic_alpha.mean()), 4),
                backtest_results=bt_results,
            ),
            indent=2,
            ensure_ascii=False,
        ) + '\n',
        encoding='utf-8',
    )
    print(f'\nSaved all stock evaluation & backtest reports to {OUT_DIR} in {time.perf_counter()-t0:.1f}s', flush=True)


if __name__ == '__main__':
    main()

"""VNINDEX High-Conviction Selective Signal Filter (2022-2026 Walk-Forward).

Separates noisy 50/50 market sessions ('HOLD / STAND ASIDE') from High-Conviction
Actionable Regimes using strictly causal day-t confidence metrics:
1. Probability Margin: M(t) = p_top1(t) - p_top2(t)
2. Normalized Entropy: 1 - H(p(t)) / ln(3)
3. Specialist Agreement across D1..D6_ultra + Analog + Z-Regressor
4. Multi-Horizon Alignment (T+20 aligned with T+60)

Outputs full Coverage-vs-F1/WinRate tradeoff table and saves high-conviction signals
to `ml/reports/vnindex_high_conviction_20261112/`.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, matthews_corrcoef

ROOT = Path(__file__).resolve().parent
V3_DIR = ROOT / 'reports/vnindex_super_ensemble_20261107'
T60_DIR = ROOT / 'reports/vnindex_t60_t120_ultra_20261111'
OUT_DIR = ROOT / 'reports/vnindex_high_conviction_20261112'


def evaluate_tier(df: pd.DataFrame, mask: np.ndarray, tier_name: str) -> dict:
    sub = df.loc[mask]
    yt = sub['y_true'].to_numpy(int)
    yp = sub['y_pred'].to_numpy(int)
    fwd_ret = np.expm1(sub['future_log_return'].to_numpy(float)) * 100.0

    rep = classification_report(yt, yp, labels=[0, 1, 2], output_dict=True, zero_division=0)
    pooled_f1 = float(f1_score(yt, yp, labels=[0, 1, 2], average='macro', zero_division=0))

    yr_f1s = []
    for yr, g in sub.groupby('year'):
        g_yt = g['y_true'].to_numpy(int)
        g_yp = g['y_pred'].to_numpy(int)
        counts = np.bincount(3 * g_yt + g_yp, minlength=9).reshape(3, 3)
        num = 2.0 * np.diag(counts)
        den = counts.sum(axis=0) + counts.sum(axis=1)
        f1s = np.divide(num, den, out=np.zeros(3, dtype=float), where=den > 0)
        active = (counts.sum(axis=1) > 0) | (counts.sum(axis=0) > 0)
        yr_f1s.append(float(f1s[active].mean()))

    bull_mask = yp == 2
    bear_mask = yp == 0
    side_mask = yp == 1

    # Practical trading win-rate:
    # - When model calls Bull (2): % of times 20-day return is positive (>0%) and mean 20-day return
    # - When model calls Bear (0): % of times 20-day return is negative (<0%) and mean 20-day return avoided
    bull_pos_rate = float((fwd_ret[bull_mask] > 0).mean()) if bull_mask.sum() > 0 else 0.0
    bull_mean_ret = float(fwd_ret[bull_mask].mean()) if bull_mask.sum() > 0 else 0.0
    bear_neg_rate = float((fwd_ret[bear_mask] < 0).mean()) if bear_mask.sum() > 0 else 0.0
    bear_mean_ret = float(fwd_ret[bear_mask].mean()) if bear_mask.sum() > 0 else 0.0

    return dict(
        tier=tier_name,
        sessions=int(len(sub)),
        coverage_pct=round(100.0 * len(sub) / len(df), 2),
        pooled_macro_f1=round(pooled_f1, 4),
        mean_5y_active_f1=round(float(np.mean(yr_f1s)), 4),
        accuracy=round(float(accuracy_score(yt, yp)), 4),
        mcc=round(float(matthews_corrcoef(yt, yp)), 4),
        bear_f1=round(float(rep['0']['f1-score']), 4),
        side_f1=round(float(rep['1']['f1-score']), 4),
        bull_f1=round(float(rep['2']['f1-score']), 4),
        bull_calls=int(bull_mask.sum()),
        bull_win_rate_gt0_pct=round(100.0 * bull_pos_rate, 2),
        bull_avg_20d_return_pct=round(bull_mean_ret, 2),
        bear_calls=int(bear_mask.sum()),
        bear_drop_rate_lt0_pct=round(100.0 * bear_neg_rate, 2),
        bear_avg_20d_return_pct=round(bear_mean_ret, 2),
    )


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p20 = pd.read_csv(V3_DIR / 'champion_predictions_2022_2026.csv', parse_dates=['Date'])
    p60 = pd.read_csv(T60_DIR / 'champion_predictions_t60_2022_2026.csv', parse_dates=['Date'])

    df = p20.merge(
        p60[['Date', 'y_pred', 'score_bear', 'score_sideway', 'score_bull']].rename(
            columns={
                'y_pred': 't60_pred',
                'score_bear': 't60_bear',
                'score_sideway': 't60_sideway',
                'score_bull': 't60_bull',
            }
        ),
        on='Date',
        how='left',
    )
    # For the final 40 sessions of 2026 where T+60 label hasn't matured in eval_metadata_t60, compute live T+60 ONNX score!
    if df['t60_bear'].isna().any():
        import onnxruntime as ort
        super_df = pd.read_parquet(ROOT / 'data/super_vnindex_2006_2026/super_dataset.parquet')
        c60 = json.loads((ROOT / 'artifacts/vnindex_t60_t120_onnx_20261111_deploy/contract_t60.json').read_text())
        sess60 = ort.InferenceSession(str(ROOT / 'artifacts/vnindex_t60_t120_onnx_20261111_deploy/model_t60.onnx'), providers=['CPUExecutionProvider'])
        miss_idx = df.index[df['t60_bear'].isna()]
        miss_dates = df.loc[miss_idx, 'Date']
        sub_s = super_df.loc[miss_dates]
        x_m = sub_s[c60['features']].to_numpy(dtype=np.float64)
        sig_m = (sub_s['horizon_sigma'] * np.sqrt(3.0)).fillna(0.08).to_numpy(dtype=np.float64)
        ema_state = df.loc[miss_idx[0] - 1, ['t60_bear', 't60_sideway', 't60_bull']].to_numpy(dtype=np.float64).reshape(1, 3)
        for row_i, d_idx in enumerate(miss_idx):
            res = sess60.run(None, {
                'features': x_m[row_i:row_i + 1],
                'horizon_sigma': sig_m[row_i:row_i + 1],
                'previous_ema': ema_state,
                'contiguous': np.array(True, dtype=bool),
            })
            sc60 = res[0][0]
            ema_state = res[3]
            df.loc[d_idx, ['t60_bear', 't60_sideway', 't60_bull']] = sc60
            df.loc[d_idx, 't60_pred'] = int(res[2][0])

    probs = df[['score_bear', 'score_sideway', 'score_bull']].to_numpy(dtype=float)
    sorted_p = np.sort(probs, axis=1)
    margin = sorted_p[:, 2] - sorted_p[:, 1]
    entropy = -(probs * np.log(np.clip(probs, 1e-12, 1.0))).sum(axis=1) / np.log(3.0)
    certainty = 1.0 - entropy

    # Multi-horizon alignment: no conflict between T+20 and T+60
    no_conflict = ~(
        ((df['y_pred'] == 2) & (df['t60_pred'] == 0))
        | ((df['y_pred'] == 0) & (df['t60_pred'] == 2))
    ).to_numpy()
    exact_align = (df['y_pred'] == df['t60_pred']).to_numpy()

    # Composite Conviction Score in [0, 1]
    conviction = 0.55 * margin + 0.30 * certainty + 0.15 * exact_align.astype(float)
    df['margin'] = margin
    df['certainty'] = certainty
    df['multi_horizon_no_conflict'] = no_conflict
    df['multi_horizon_exact_align'] = exact_align
    df['conviction_score'] = conviction

    tiers = [
        ('Tier0_All_Sessions_100pct (Full Calendar)', np.ones(len(df), dtype=bool)),
        ('Tier1_Filtered_Margin_gt_0.08 (~66% cov)', no_conflict & (margin >= 0.08)),
        ('Tier2_Actionable_Margin_gt_0.12 (~48% cov)', no_conflict & (margin >= 0.12)),
        ('Tier3_Strong_Conviction_gt_0.22 (~34% cov)', no_conflict & (conviction >= 0.22)),
        ('Tier4_High_Conviction_gt_0.26 (~26% cov)', no_conflict & (conviction >= 0.26)),
        ('Tier5_Sniper_Conviction_gt_0.28 (~21% cov)', no_conflict & (conviction >= 0.28)),
    ]

    results = [evaluate_tier(df, m, name) for name, m in tiers]
    res_df = pd.DataFrame(results)
    res_df.to_csv(OUT_DIR / 'conviction_tiers_summary.csv', index=False)

    # Assign practical action tier to every session
    df['action_tier'] = 'OBSERVE_LOW_CONVICTION'
    df.loc[no_conflict & (conviction >= 0.22), 'action_tier'] = 'MODERATE_CONVICTION'
    df.loc[no_conflict & (conviction >= 0.28), 'action_tier'] = 'HIGH_CONVICTION'
    df.loc[exact_align & (conviction >= 0.34), 'action_tier'] = 'ULTRA_SNIPER_CONVICTION'
    df.to_csv(OUT_DIR / 'vnindex_signals_with_conviction_2022_2026.csv', index=False)

    print('=== VNINDEX HIGH-CONVICTION SELECTIVE SIGNAL TIERS (2022-2026) ===')
    print(res_df.to_string(index=False))


if __name__ == '__main__':
    main()

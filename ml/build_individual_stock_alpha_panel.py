"""Build Comprehensive 119-Stock Cross-Sectional Alpha & Direction Panel (2006-2026).

Includes:
- Exact 32 features compatible with Java `stock-forecast-universal` / `stock-forecast-pro`
- 24 Cross-Sectional Percentile Ranks, Volume-Price Accumulation, Sector Rotation,
  and Macro/Breadth Context features (56 total features)
- Both Close-to-Close evaluation targets AND Next-Open-to-Open (`Open_{t+21}/Open_{t+1} - 1`)
  execution returns for realistic Vietnam T+2.5 backtesting.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
TEAM_DATA = ROOT / 'data/team_vnindex_2006_20261029'
SUPER_DIR = ROOT / 'data/super_vnindex_2006_2026'
OUT_DIR = ROOT / 'data/stock_alpha_panel_2006_2026'

JAVA_32_FEATURES = [
    'ret5', 'ret20', 'ret60', 'vol20', 'drawdown60', 'market20', 'relative20', 'ma20',
    'ret1', 'ret10', 'ret120', 'ret250', 'ma60', 'ma200', 'vol5', 'vol60', 'vol_ratio',
    'rsi14', 'drawdown20', 'market60', 'market120', 'marketvol20', 'relative60', 'relative120',
    'vn30ret20', 'vn30ret60', 'vn30vol20', 'relative_vn30', 'has120', 'has250', 'has200', 'vn30_available',
]

SECTOR_MAP = {}
for sec, syms in {
    'BANKS': ['VCB', 'BID', 'CTG', 'TCB', 'VPB', 'MBB', 'ACB', 'STB', 'HDB', 'VIB', 'TPB', 'SHB', 'SSB', 'LPB', 'EIB', 'MSB', 'OCB', 'NAB'],
    'BROKERS': ['SSI', 'VND', 'VCI', 'HCM', 'VIX', 'FTS', 'BSI', 'CTS'],
    'REALESTATE': ['VIC', 'VHM', 'VRE', 'NVL', 'KDH', 'NLG', 'PDR', 'DIG', 'DXG', 'KBC', 'BCM', 'IJC', 'HDG', 'SJS', 'TCH', 'VGC', 'SZC'],
    'STEEL_IND': ['HPG', 'HSG', 'NKG', 'CII', 'HHV', 'PC1', 'REE', 'GEX', 'PTB'],
    'TECH_RETAIL': ['FPT', 'MWG', 'DGW', 'FRT', 'PNJ', 'VNM', 'MSN', 'SAB', 'KDC', 'SBT', 'VHC', 'ANV', 'DBC'],
    'ENERGY_CHEM': ['GAS', 'PLX', 'PVD', 'PVT', 'POW', 'NT2', 'GVR', 'DGC', 'DPM', 'DCM', 'CSV', 'BMP', 'PHR'],
}.items():
    for s in syms:
        SECTOR_MAP[s] = sec


def optional(series: pd.Series, ready: pd.Series) -> pd.Series:
    return series.where(ready, 0.0).fillna(0.0)


def main():
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    mkt_df = pd.read_csv(TEAM_DATA / 'prices/VNINDEX.csv', parse_dates=['Date']).set_index('Date').sort_index()
    vn30_df = pd.read_csv(TEAM_DATA / 'prices/VN30.csv', parse_dates=['Date']).set_index('Date').sort_index()
    super_df = pd.read_parquet(SUPER_DIR / 'super_dataset.parquet')
    calendar = mkt_df.index

    m_close = mkt_df['Close'].astype(float)
    m_open = mkt_df['Open'].astype(float)
    mr = m_close.pct_change(fill_method=None)
    mkt_valid = m_close.gt(0) & np.isfinite(m_close)
    mkt_short = mkt_valid.rolling(61, min_periods=61).sum().eq(61)
    mkt_h120 = mkt_valid.rolling(121, min_periods=121).sum().eq(121)

    v_re = vn30_df.reindex(calendar)
    v_valid = v_re['Close'].notna() & (v_re['Close'] > 0)
    v_close = v_re['Close'].where(v_valid)
    vr = v_close.pct_change(fill_method=None)
    v_ready = v_valid.rolling(61, min_periods=61).sum().eq(61)

    mkt_fwd20_cc = m_close.shift(-20) / m_close - 1.0
    mkt_exec20_oo = m_open.shift(-21) / m_open.shift(-1) - 1.0
    label_end_series = pd.Series(calendar, index=calendar).shift(-20)
    exec_end_series = pd.Series(calendar, index=calendar).shift(-21)

    rows = []
    stock_files = sorted(p for p in (TEAM_DATA / 'prices').glob('*.csv') if p.stem not in {'VNINDEX', 'VN30', 'VN100'})

    for path in stock_files:
        ticker = path.stem
        raw = pd.read_csv(path, parse_dates=['Date']).set_index('Date').sort_index()
        f = raw.reindex(calendar)
        c_raw = pd.to_numeric(f['Close'], errors='coerce')
        o_raw = pd.to_numeric(f['Open'], errors='coerce')
        h_raw = pd.to_numeric(f['High'], errors='coerce')
        l_raw = pd.to_numeric(f['Low'], errors='coerce')
        v_raw = pd.to_numeric(f['Volume'], errors='coerce')

        # Quarantine unadjusted corporate-action >20% jumps or zero/invalid volume
        pct1 = c_raw.pct_change(fill_method=None)
        valid = c_raw.gt(0) & v_raw.gt(0) & np.isfinite(c_raw) & (~pct1.abs().gt(0.20))
        c = c_raw.where(valid)
        o = o_raw.where(valid & o_raw.gt(0), c)
        h = h_raw.where(valid & h_raw.gt(0), c)
        l = l_raw.where(valid & l_raw.gt(0), c)
        v = v_raw.where(valid)
        r = c.pct_change(fill_method=None)

        short = valid.rolling(61, min_periods=61).sum().eq(61)
        h120 = valid.rolling(121, min_periods=121).sum().eq(121)
        h200 = valid.rolling(200, min_periods=200).sum().eq(200)
        h250 = valid.rolling(251, min_periods=251).sum().eq(251)

        a = pd.DataFrame(index=calendar)
        for lag in [1, 5, 10, 20, 60]:
            a[f'ret{lag}'] = c / c.shift(lag) - 1.0
        a['ret120'] = optional(c / c.shift(120) - 1.0, h120)
        a['ret250'] = optional(c / c.shift(250) - 1.0, h250)
        for w in [20, 60]:
            a[f'ma{w}'] = c / c.rolling(w).mean() - 1.0
        a['ma200'] = optional(c / c.rolling(200).mean() - 1.0, h200)
        for w in [5, 20, 60]:
            a[f'vol{w}'] = r.rolling(w).std()
        a['vol_ratio'] = a['vol5'] / a['vol60'].clip(lower=1e-5)
        gains = r.clip(lower=0.0).rolling(14).mean()
        losses = (-r.clip(upper=0.0)).rolling(14).mean()
        a['rsi14'] = gains / (gains + losses).clip(lower=1e-10)
        for w in [20, 60]:
            a[f'drawdown{w}'] = c / c.rolling(w).max() - 1.0
        for w in [20, 60]:
            a[f'market{w}'] = m_close / m_close.shift(w) - 1.0
        a['market120'] = optional(m_close / m_close.shift(120) - 1.0, mkt_h120)
        a['marketvol20'] = mr.rolling(20).std()
        for w in [20, 60]:
            a[f'relative{w}'] = a[f'ret{w}'] - a[f'market{w}']
        a['relative120'] = optional(a['ret120'] - a['market120'], h120 & mkt_h120)
        for w in [20, 60]:
            a[f'vn30ret{w}'] = optional(v_close / v_close.shift(w) - 1.0, v_ready)
        a['vn30vol20'] = optional(vr.rolling(20).std(), v_ready)
        a['relative_vn30'] = optional(a['ret20'] - a['vn30ret20'], v_ready)
        a['has120'] = h120.astype(float)
        a['has250'] = h250.astype(float)
        a['has200'] = h200.astype(float)
        a['vn30_available'] = v_ready.astype(float)

        # Extra Alpha & Microstructure Features
        dvol = c * v
        a['log_dvol20'] = np.log1p(dvol.rolling(20, min_periods=10).median()).fillna(0.0)
        a['vol_surge_5_20'] = (v.rolling(5).mean() / v.rolling(20).mean().replace(0, np.nan)).fillna(1.0).clip(0.1, 10.0)
        a['sharpe20'] = (a['ret20'] / (a['vol20'] * np.sqrt(20)).clip(lower=1e-4)).clip(-10.0, 10.0)
        a['sharpe60'] = (a['ret60'] / (a['vol60'] * np.sqrt(60)).clip(lower=1e-4)).clip(-10.0, 10.0)
        a['rebound_low60'] = (c / c.rolling(60).min() - 1.0).clip(0.0, 5.0)
        spread = (h - l).replace(0, np.nan)
        a['close_loc_ma5'] = ((c - l) / spread).fillna(0.5).rolling(5, min_periods=2).mean()
        signed_vol = np.sign(r.fillna(0.0)) * v.fillna(0.0)
        a['obv_z20'] = (signed_vol.rolling(20).sum() / v.rolling(20).sum().replace(0, np.nan)).fillna(0.0)
        amihud = (r.abs() / dvol.replace(0, np.nan)).rolling(20, min_periods=10).mean()
        a['amihud_log'] = np.log1p(amihud * 1e9).fillna(0.0)
        # Downside beta / idiosyncratic volatility proxy
        down_r = r.clip(upper=0.0).rolling(20).std()
        a['downside_vol_ratio'] = (down_r / a['vol20'].clip(lower=1e-5)).fillna(0.7)
        a['sector'] = SECTOR_MAP.get(ticker, 'OTHER')

        # Forward targets (strictly requiring valid path without >20% unadjusted split jump!)
        valid_fwd20 = valid.iloc[::-1].rolling(21, min_periods=21).sum().iloc[::-1].eq(21)
        valid_exec21 = valid.iloc[::-1].rolling(22, min_periods=22).sum().iloc[::-1].eq(22)

        fwd20_cc = (c.shift(-20) / c - 1.0).where(valid_fwd20)
        exec20_oo = (o.shift(-21) / o.shift(-1) - 1.0).where(valid_exec21)

        a['fwd_ret20'] = fwd20_cc
        a['mkt_fwd_ret20'] = mkt_fwd20_cc
        a['excess_ret20'] = fwd20_cc - mkt_fwd20_cc
        a['exec_ret20_oo'] = exec20_oo
        a['mkt_exec_ret20_oo'] = mkt_exec20_oo
        a['target_up20'] = (fwd20_cc > 0.0).astype(float).where(fwd20_cc.notna())
        a['target_alpha20'] = (a['excess_ret20'] > 0.0).astype(float).where(a['excess_ret20'].notna())
        a['median_dvol20'] = dvol.rolling(20, min_periods=10).median()

        a['Date'] = calendar
        a['label_end_date'] = label_end_series
        a['exec_end_date'] = exec_end_series
        a['ticker'] = ticker

        ready = short & mkt_short & np.isfinite(a[JAVA_32_FEATURES]).all(axis=1)
        rows.append(a.loc[ready].copy())

    panel = pd.concat(rows, ignore_index=True).sort_values(['Date', 'ticker']).reset_index(drop=True)

    # Compute Daily Cross-Sectional Percentile Ranks & Sector Relative Strength (strictly within day t!)
    cs_base_cols = ['ret5', 'ret20', 'ret60', 'vol20', 'rsi14', 'vol_surge_5_20', 'log_dvol20', 'sharpe20', 'obv_z20', 'drawdown60']
    for col in cs_base_cols:
        panel[f'cs_rank_{col}'] = panel.groupby('Date')[col].rank(pct=True)

    sec_mean20 = panel.groupby(['Date', 'sector'])['ret20'].transform('mean')
    panel['sector_rel20'] = panel['ret20'] - sec_mean20
    panel['sector_lead_mkt20'] = sec_mean20 - panel['market20']
    panel['cs_rank_sector_lead'] = panel.groupby('Date')['sector_lead_mkt20'].rank(pct=True)

    # Join Causal Market & Global Macro Context from super_dataset.parquet at day t
    ctx_cols = [
        'stocks_above_ma20', 'cs_mcclellan_osc', 'shock_downside_energy_share20',
        'ext_vix_log_level', 'ext_us10y_level', 'ext_vnd_price_to_book', 'ext_usdvnd_ret20',
    ]
    ctx_df = super_df[ctx_cols].copy()
    ctx_df.columns = [f'ctx_{c}' for c in ctx_cols]
    for c in ctx_df.columns:
        ctx_df[c] = ctx_df[c].fillna(ctx_df[c].median())
    panel = panel.merge(ctx_df, left_on='Date', right_index=True, how='left')

    alpha_extra_cols = [
        'log_dvol20', 'vol_surge_5_20', 'sharpe20', 'sharpe60', 'rebound_low60',
        'close_loc_ma5', 'obv_z20', 'amihud_log', 'downside_vol_ratio',
        *[f'cs_rank_{c}' for c in cs_base_cols],
        'sector_rel20', 'sector_lead_mkt20', 'cs_rank_sector_lead',
        *[f'ctx_{c}' for c in ctx_cols],
    ]
    all_56_features = JAVA_32_FEATURES + alpha_extra_cols

    panel = panel.drop(columns=['sector'])
    panel.to_parquet(OUT_DIR / 'stock_alpha_panel.parquet', index=False)
    (OUT_DIR / 'stock_feature_schema.json').write_text(
        json.dumps(
            dict(
                java_32_features=JAVA_32_FEATURES,
                alpha_extra_29_features=alpha_extra_cols,
                all_features=all_56_features,
                total_rows=len(panel),
                unique_tickers=int(panel['ticker'].nunique()),
                date_range=[str(panel['Date'].min().date()), str(panel['Date'].max().date())],
            ),
            indent=2,
        ) + '\n',
        encoding='utf-8',
    )
    print(f'Saved stock_alpha_panel.parquet: {panel.shape} ({panel["ticker"].nunique()} tickers, {len(all_56_features)} features) in {time.perf_counter()-t0:.1f}s', flush=True)


if __name__ == '__main__':
    main()

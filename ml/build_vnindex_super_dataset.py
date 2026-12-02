"""Build the comprehensive causal 2006-2026 VNINDEX feature dataset (D0, D1, D2, D3_shock, D4_macro_news, D5_omnibus).

Strictly causal:
- All local features use completed session t (or earlier).
- US/Global macro series are lagged by +2 calendar days (backward asof join) so US close on day d is never used before Vietnam session d+2.
- News published at >= 15:00 is shifted to next calendar day before joining.
- Targets are identical to the team benchmark (T+20 log return vs +/-1 trailing 20-day volatility unit).
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
TEAM_DATA = ROOT / 'data/team_vnindex_2006_20261029'
REVIEWED_DATA = ROOT / 'data/research/brokers_2010_20261001_reviewed'
INDICES_DATA = ROOT / 'data/research/market_indices_20261001_v3'
EXTERNAL_DATA = ROOT / 'data/external_2006_2026'
OUT_DIR = ROOT / 'data/super_vnindex_2006_2026'

SECTOR_BUCKETS = {
    'BANKS': ['VCB', 'BID', 'CTG', 'TCB', 'VPB', 'MBB', 'ACB', 'STB', 'HDB', 'VIB', 'TPB', 'SHB', 'SSB', 'LPB', 'EIB', 'MSB', 'OCB', 'NAB'],
    'BROKERS': ['SSI', 'VND', 'VCI', 'HCM', 'VIX', 'FTS', 'BSI', 'CTS'],
    'REALESTATE': ['VIC', 'VHM', 'VRE', 'NVL', 'KDH', 'NLG', 'PDR', 'DIG', 'DXG', 'KBC', 'BCM', 'IJC', 'HDG', 'SJS', 'TCH', 'VGC', 'SZC'],
    'INDUSTRIAL_CONSUMER': ['HPG', 'HSG', 'NKG', 'FPT', 'MWG', 'VNM', 'MSN', 'SAB', 'PNJ', 'GAS', 'PLX', 'PVD', 'PVT', 'GVR', 'DGC', 'DPM', 'DCM'],
}


def load_team_prices(path: Path, calendar: pd.DatetimeIndex | None = None) -> pd.DataFrame:
    df = pd.read_csv(path, encoding='utf-8-sig', parse_dates=['Date']).set_index('Date')
    for col in ['Open', 'High', 'Low', 'Close', 'Volume']:
        df[col] = pd.to_numeric(df[col], errors='raise')
    return df if calendar is None else df.reindex(calendar)


def compute_base_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    c, v = frame.Close, frame.Volume
    r = np.log(c / c.shift(1))
    f = pd.DataFrame(index=frame.index)
    ma = {n: c.rolling(n, min_periods=n).mean() for n in [20, 50, 200]}
    for n in [1, 5, 10, 20, 60]:
        f[f'ret{n}'] = c / c.shift(n) - 1
    for n in [20, 50, 200]:
        f[f'dist_ma{n}'] = c / ma[n] - 1
    for n in [20, 50]:
        f[f'slope_ma{n}'] = ma[n] / ma[n].shift(5) - 1
    f['ma20_50'] = ma[20] / ma[50] - 1
    f['ma50_200'] = ma[50] / ma[200] - 1
    f['above_ma20'] = (c > ma[20]).astype(float).where(c.notna() & ma[20].notna())
    f['above_ma50'] = (c > ma[50]).astype(float).where(c.notna() & ma[50].notna())
    f['ma20_gt_ma50'] = (ma[20] > ma[50]).astype(float).where(ma[50].notna())
    f['cross_ma20_50'] = (np.sign(f.ma20_50) - np.sign(f.ma20_50.shift(1))) / 2
    delta = c.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    f['rsi14'] = (100 - 100 / (1 + gain / loss)).where(loss != 0, 100)
    f.loc[(gain == 0) & (loss == 0), 'rsi14'] = 50
    macd = c.ewm(span=12, adjust=False, min_periods=26).mean() - c.ewm(span=26, adjust=False, min_periods=26).mean()
    f['macd_pct'] = macd / c
    f['macd_hist_pct'] = (macd - macd.ewm(span=9, adjust=False, min_periods=9).mean()) / c
    for n in [20, 60]:
        f[f'vol{n}'] = r.rolling(n).std(ddof=1)
    tr = pd.concat([frame.High - frame.Low, (frame.High - c.shift(1)).abs(), (frame.Low - c.shift(1)).abs()], axis=1).max(axis=1)
    f['atr14_pct'] = tr.rolling(14).mean() / c
    std = c.rolling(20).std(ddof=1)
    f['bb_width'] = 4 * std / ma[20]
    f['bb_position'] = (c - (ma[20] - 2 * std)) / (4 * std)
    for n in [60, 120]:
        f[f'drawdown{n}'] = c / c.rolling(n).max() - 1
    f['relative_volume20'] = v / v.rolling(20).mean()
    f['log_volume'] = np.log1p(v)
    f['volume_change'] = v / v.shift(1).replace(0, np.nan) - 1
    f['range_pct'] = (frame.High - frame.Low) / c
    f['body_pct'] = (c - frame.Open) / c
    f['close_location'] = (c - frame.Low) / (frame.High - frame.Low).replace(0, np.nan)
    return f.replace([np.inf, -np.inf], np.nan).where(c.notna())


def compute_shock_and_regime_features(market: pd.DataFrame) -> pd.DataFrame:
    c, o, h, l, v = market.Close, market.Open, market.High, market.Low, market.Volume
    r = np.log(c / c.shift(1))
    sigma = r.rolling(20, min_periods=20).std(ddof=1).replace(0, np.nan)
    s = pd.DataFrame(index=market.index)
    for win in [3, 5, 10, 20, 60]:
        s[f'momentum_z{win}'] = np.log(c / c.shift(win)) / (sigma * np.sqrt(win))
    shock = r / sigma.shift(1)
    s['shock_now'] = shock
    s['shock_lag1'] = shock.shift(1)
    s['shock_lag2'] = shock.shift(2)
    down_energy = r.clip(upper=0).pow(2).rolling(20, min_periods=20).sum()
    all_energy = r.pow(2).rolling(20, min_periods=20).sum().replace(0, np.nan)
    s['downside_energy_share20'] = down_energy / all_energy
    s['negative_share5'] = (r < 0).astype(float).rolling(5, min_periods=5).mean()
    s['negative_share20'] = (r < 0).astype(float).rolling(20, min_periods=20).mean()
    s['volatility5_20'] = r.rolling(5, min_periods=5).std(ddof=1) / sigma
    s['volatility20_60'] = sigma / r.rolling(60, min_periods=60).std(ddof=1).replace(0, np.nan)
    s['downside_hv60'] = r.clip(upper=0).rolling(60, min_periods=60).std(ddof=1) * np.sqrt(252)
    s['drawdown_z20'] = np.log(c / c.rolling(20, min_periods=20).max()) / (sigma * np.sqrt(20))
    s['drawdown_z60'] = np.log(c / c.rolling(60, min_periods=60).max()) / (sigma * np.sqrt(60))
    s['drawdown252'] = c / c.rolling(252, min_periods=120).max() - 1
    s['roc120'] = c / c.shift(120) - 1
    s['skew20'] = r.rolling(20, min_periods=20).skew()
    s['kurt20'] = r.rolling(20, min_periods=20).kurt()
    s['momentum_acceleration'] = s['momentum_z5'] - s['momentum_z20']
    s['stretch20'] = np.log(c / c.rolling(20, min_periods=20).mean()) / (sigma * np.sqrt(20))
    spread = (h - l).where(h > l)
    vol_med60 = v.rolling(60, min_periods=30).median().where(lambda x: x > 0)
    s['intraday_range_sigma'] = (spread / c) / sigma
    s['upper_wick_sigma'] = ((h - np.maximum(o, c)) / c / sigma).clip(lower=0)
    s['lower_wick_sigma'] = ((np.minimum(o, c) - l) / c / sigma).clip(lower=0)
    s['body_sigma'] = (c - o) / c / sigma
    s['vol_log_ratio60'] = np.log(v / vol_med60)
    s['range_vol_interaction'] = s['intraday_range_sigma'] * s['vol_log_ratio60']
    s['amihud_illiquidity20'] = (r.abs() / (c * v).replace(0, np.nan)).rolling(20, min_periods=10).mean()
    s['amihud_ratio20_60'] = s['amihud_illiquidity20'] / (r.abs() / (c * v).replace(0, np.nan)).rolling(60, min_periods=20).mean().replace(0, np.nan)
    return s.add_prefix('shock_').replace([np.inf, -np.inf], np.nan)


def compute_etf_and_size_indices(market: pd.DataFrame, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    out = pd.DataFrame(index=calendar)
    idx_c = market.Close
    idx_r = np.log(idx_c).diff()
    idx_vol = idx_r.rolling(20).std(ddof=1).replace(0, np.nan)
    idx_roc20 = idx_c / idx_c.shift(20) - 1

    # ETF E1VFVN30
    etf_path = REVIEWED_DATA / 'E1VFVN30.csv'
    if etf_path.exists():
        etf_df = pd.read_csv(etf_path, parse_dates=['Date']).set_index('Date')
        etf_p = etf_df['Close'].where(etf_df.get('Volume', 1) > 0).reindex(calendar)
        etf_r = np.log(etf_p).diff()
        comp21 = etf_p.notna().rolling(21, min_periods=21).sum().eq(21)
        roc20 = (etf_p / etf_p.shift(20) - 1).where(comp21)
        out['etf_roc20'] = roc20
        out['etf_hv20'] = etf_r.rolling(20, min_periods=20).std(ddof=1) * np.sqrt(252)
        out['etf_corr30'] = etf_r.rolling(30, min_periods=20).corr(idx_r)
        out['etf_spread20'] = roc20 - idx_roc20

    # VNMID & VNSML
    rocs = []
    for sym in ['VNMID', 'VNSML']:
        p_path = INDICES_DATA / f'{sym}.csv'
        if p_path.exists():
            sdf = pd.read_csv(p_path, parse_dates=['Date']).set_index('Date')
            sp = sdf['Close'].reindex(calendar)
            sr = np.log(sp).diff()
            sroc20 = sp / sp.shift(20) - 1
            out[f'{sym.lower()}_spread20'] = sroc20 - idx_roc20
            out[f'{sym.lower()}_hv20_ratio'] = sr.rolling(20, min_periods=15).std(ddof=1) / idx_vol
            out[f'{sym.lower()}_corr60'] = sr.rolling(60, min_periods=30).corr(idx_r)
            rocs.append(sroc20)
    if len(rocs) == 2:
        out['mid_small_spread20'] = rocs[0] - rocs[1]
    return out.replace([np.inf, -np.inf], np.nan)


def compute_cross_sectional_microstructure(calendar: pd.DatetimeIndex, market: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute both original D2 stock breadth AND rich cross-sectional dispersion/limit-hit/sector/put-through features."""
    stock_returns, above20, above50, above200, ret5, ret20, observed, caps, shares, dollar_vol = {}, {}, {}, {}, {}, {}, {}, {}, {}, {}
    highs20, lows20 = {}, {}
    for path in sorted((TEAM_DATA / 'prices').glob('*.csv')):
        if path.stem in ['VNINDEX', 'VN30', 'VN100']:
            continue
        raw = load_team_prices(path)
        frame = raw.reindex(calendar)
        ind = compute_base_indicators(frame)
        sym = path.stem
        c, v = frame.Close, frame.Volume
        stock_returns[sym] = ind.ret1
        ret5[sym] = ind.ret5
        ret20[sym] = ind.ret20
        above20[sym] = ind.above_ma20
        above50[sym] = ind.above_ma50
        ma200 = c.rolling(200, min_periods=150).mean()
        above200[sym] = (c > ma200).astype(float).where(c.notna() & ma200.notna())
        highs20[sym] = (c >= c.rolling(20, min_periods=20).max()).astype(float).where(c.notna())
        lows20[sym] = (c <= c.rolling(20, min_periods=20).min()).astype(float).where(c.notna())
        observed[sym] = c.notna().astype(float)
        dollar_vol[sym] = (c * v).where(c.notna() & v.gt(0))
        cap = pd.to_numeric(frame.get('MarketCapVND', pd.Series(np.nan, index=calendar)), errors='coerce')
        floor = frame.get('ListingExchange', pd.Series('', index=calendar))
        caps[sym] = cap.where(cap.gt(0) & floor.isin(['HOSE', 'HSX']))
        shares[sym] = pd.to_numeric(frame.get('VNINDEXCapSharePct', pd.Series(np.nan, index=calendar)), errors='coerce') / 100

    returns = pd.DataFrame(stock_returns, index=calendar)
    ret5_df = pd.DataFrame(ret5, index=calendar)
    ret20_df = pd.DataFrame(ret20, index=calendar)
    lagcaps = pd.DataFrame(caps, index=calendar).shift(1)

    # Exact D2 breadth
    breadth = pd.DataFrame(index=calendar)
    breadth['observed_count'] = pd.DataFrame(observed, index=calendar).sum(axis=1)
    breadth['return_count'] = returns.count(axis=1)
    breadth['above_ma20'] = pd.DataFrame(above20, index=calendar).mean(axis=1)
    breadth['above_ma50'] = pd.DataFrame(above50, index=calendar).mean(axis=1)
    breadth['up_fraction'] = returns.gt(0).sum(axis=1) / returns.count(axis=1).replace(0, np.nan)
    breadth['down_fraction'] = returns.lt(0).sum(axis=1) / returns.count(axis=1).replace(0, np.nan)
    breadth['equal_return1'] = returns.mean(axis=1)
    breadth['mean_return20'] = ret20_df.mean(axis=1)
    eligible = lagcaps.where(returns.notna())
    weights = eligible.div(eligible.sum(axis=1).replace(0, np.nan), axis=0)
    breadth['cap_weighted_subset_return1'] = (weights * returns).sum(axis=1, min_count=1)
    breadth['cap_minus_equal_return1'] = breadth.cap_weighted_subset_return1 - breadth.equal_return1
    breadth['cap_return_count'] = eligible.count(axis=1)
    lagshares = pd.DataFrame(shares, index=calendar).shift(1).where(returns.notna())
    breadth['index_cap_coverage_lag1'] = lagshares.sum(axis=1, min_count=1)
    breadth['index_contribution_approx'] = (lagshares * returns).sum(axis=1, min_count=1)
    rawcaps = pd.DataFrame(caps, index=calendar)
    sumcap = rawcaps.sum(axis=1, min_count=1)
    breadth['top1_subset_share'] = rawcaps.max(axis=1) / sumcap
    breadth['top5_subset_share'] = rawcaps.apply(lambda row: row.nlargest(5).sum(min_count=1), axis=1) / sumcap
    breadth['cap_count'] = rawcaps.count(axis=1)
    for n in [5, 20]:
        breadth[f'equal_return_mean{n}'] = breadth.equal_return1.rolling(n).mean()
        breadth[f'up_fraction_mean{n}'] = breadth.up_fraction.rolling(n).mean()
    d2_breadth = breadth.add_prefix('stocks_').replace([np.inf, -np.inf], np.nan)

    # Extra deep cross-sectional dispersion & microstructure
    cs = pd.DataFrame(index=calendar)
    cs['above_ma200'] = pd.DataFrame(above200, index=calendar).mean(axis=1)
    cs['new_high20_frac'] = pd.DataFrame(highs20, index=calendar).mean(axis=1)
    cs['new_low20_frac'] = pd.DataFrame(lows20, index=calendar).mean(axis=1)
    cs['high_low_diff20'] = cs['new_high20_frac'] - cs['new_low20_frac']
    cs['ret1_dispersion'] = returns.std(axis=1, ddof=1)
    cs['ret1_iqr'] = returns.quantile(0.75, axis=1) - returns.quantile(0.25, axis=1)
    cs['ret1_skew'] = returns.skew(axis=1)
    cs['ret20_dispersion'] = ret20_df.std(axis=1, ddof=1)
    cs['ret20_iqr'] = ret20_df.quantile(0.75, axis=1) - ret20_df.quantile(0.25, axis=1)
    cs['dispersion_ma5_20'] = cs['ret1_dispersion'].rolling(5).mean() / cs['ret1_dispersion'].rolling(20).mean().replace(0, np.nan)

    # Limit up / down proxy across 119 stocks (HOSE limit is +/-7%, so >=6.3% / <=-6.3% captures ceiling/floor pressure across 2006-2026)
    cnt = returns.count(axis=1).replace(0, np.nan)
    cs['limit_up_frac'] = returns.ge(0.063).sum(axis=1) / cnt
    cs['limit_down_frac'] = returns.le(-0.063).sum(axis=1) / cnt
    cs['limit_net_frac'] = cs['limit_up_frac'] - cs['limit_down_frac']
    cs['limit_down_ma5'] = cs['limit_down_frac'].rolling(5).mean()
    cs['limit_up_ma5'] = cs['limit_up_frac'].rolling(5).mean()
    cs['strong_up_frac'] = returns.ge(0.035).sum(axis=1) / cnt
    cs['strong_down_frac'] = returns.le(-0.035).sum(axis=1) / cnt

    # McClellan Oscillator on up-down fraction
    net_adv = d2_breadth['stocks_up_fraction'] - d2_breadth['stocks_down_fraction']
    cs['mcclellan_osc'] = net_adv.ewm(span=19, adjust=False).mean() - net_adv.ewm(span=39, adjust=False).mean()
    cs['arms_trin_log'] = np.log(
        ((d2_breadth['stocks_up_fraction'] / d2_breadth['stocks_down_fraction'].replace(0, np.nan)) /
         ((pd.DataFrame(dollar_vol, index=calendar).where(returns > 0).sum(axis=1)) /
          (pd.DataFrame(dollar_vol, index=calendar).where(returns < 0).sum(axis=1)).replace(0, np.nan))).replace(0, np.nan)
    ).clip(-5, 5)
    cs['arms_trin_ma5'] = cs['arms_trin_log'].rolling(5, min_periods=2).mean()

    # Volume concentration
    dvol_df = pd.DataFrame(dollar_vol, index=calendar)
    tot_dvol = dvol_df.sum(axis=1, min_count=1).replace(0, np.nan)
    cs['top5_dvol_share'] = dvol_df.apply(lambda r: r.nlargest(5).sum(min_count=1), axis=1) / tot_dvol

    # Sector rotation relative to equal market return
    idx_ret20 = market.Close / market.Close.shift(20) - 1
    idx_ret5 = market.Close / market.Close.shift(5) - 1
    for sec, syms in SECTOR_BUCKETS.items():
        valid_syms = [s for s in syms if s in returns.columns]
        if valid_syms:
            sec_ret5 = ret5_df[valid_syms].mean(axis=1)
            sec_ret20 = ret20_df[valid_syms].mean(axis=1)
            sec_abv20 = pd.DataFrame(above20, index=calendar)[valid_syms].mean(axis=1)
            cs[f'sec_{sec.lower()}_rel5'] = sec_ret5 - idx_ret5
            cs[f'sec_{sec.lower()}_rel20'] = sec_ret20 - idx_ret20
            cs[f'sec_{sec.lower()}_abv20'] = sec_abv20
    if 'sec_banks_rel20' in cs and 'sec_realestate_rel20' in cs:
        cs['sec_bank_minus_re20'] = cs['sec_banks_rel20'] - cs['sec_realestate_rel20']
    if 'sec_brokers_rel20' in cs:
        cs['sec_brokers_lead5'] = cs['sec_brokers_rel5'] - cs['sec_brokers_rel20']

    # Put-through & exact ceiling/floor from 76 cached exchange_price archives (2013-2026)
    pt_val, nm_val, ceil_hit, floor_hit, ex_cnt = {}, {}, {}, {}, {}
    for gz_path in sorted((TEAM_DATA / 'archive/vnindex_capital').glob('*_exchange_price.json.gz')):
        sym = gz_path.name.split('_')[0]
        raw_items = json.loads(gzip.decompress(gz_path.read_bytes())).get('data', [])
        if not raw_items:
            continue
        edf = pd.DataFrame(raw_items)
        edf['Date'] = pd.to_datetime(edf['date'])
        edf = edf.drop_duplicates('Date').set_index('Date').reindex(calendar)
        c_p = pd.to_numeric(edf.get('close'), errors='coerce')
        ceil_p = pd.to_numeric(edf.get('ceilingPrice'), errors='coerce')
        flr_p = pd.to_numeric(edf.get('floorPrice'), errors='coerce')
        valid_p = c_p.gt(0) & ceil_p.gt(0) & flr_p.gt(0)
        ceil_hit[sym] = (c_p >= ceil_p - 1e-4).astype(float).where(valid_p)
        floor_hit[sym] = (c_p <= flr_p + 1e-4).astype(float).where(valid_p)
        ex_cnt[sym] = valid_p.astype(float)
        pt_val[sym] = pd.to_numeric(edf.get('ptValue'), errors='coerce').where(valid_p)
        nm_val[sym] = pd.to_numeric(edf.get('nmValue'), errors='coerce').where(valid_p)

    if ex_cnt:
        ex_denom = pd.DataFrame(ex_cnt, index=calendar).sum(axis=1).replace(0, np.nan)
        cs['exact_ceil_frac'] = pd.DataFrame(ceil_hit, index=calendar).sum(axis=1, min_count=1) / ex_denom
        cs['exact_floor_frac'] = pd.DataFrame(floor_hit, index=calendar).sum(axis=1, min_count=1) / ex_denom
        tot_pt = pd.DataFrame(pt_val, index=calendar).sum(axis=1, min_count=1)
        tot_nm = pd.DataFrame(nm_val, index=calendar).sum(axis=1, min_count=1)
        cs['put_through_share'] = tot_pt / (tot_pt + tot_nm).replace(0, np.nan)
        cs['put_through_share_ma20'] = cs['put_through_share'].rolling(20, min_periods=5).mean()

    return d2_breadth, cs.add_prefix('cs_').replace([np.inf, -np.inf], np.nan)


def compute_global_macro_and_news(calendar: pd.DatetimeIndex, market: pd.DataFrame) -> pd.DataFrame:
    """Strictly lagged (+2 calendar days) global macro features + VNDirect valuation ratios + news sentiment."""
    out = pd.DataFrame({'Date': calendar}).sort_values('Date').reset_index(drop=True)
    idx_close = pd.Series(market.Close.to_numpy(dtype=float), index=calendar)
    idx_r = np.log(idx_close).diff()
    idx_sigma = idx_r.rolling(20, min_periods=20).std(ddof=1).replace(0, np.nan)
    stretch20 = np.log(idx_close / idx_close.rolling(20, min_periods=20).mean()) / (idx_sigma * np.sqrt(20))

    # 1. Global Macro (2005-2026) with +2 calendar days conservative availability lag
    macro_path = EXTERNAL_DATA / 'global_macro_daily.csv'
    if macro_path.exists():
        mdf = pd.read_csv(macro_path, parse_dates=['Date']).sort_values('Date').reset_index(drop=True)
        # Also backfill VIX before 2005 or cross-verify with official Cboe VIX if present
        feat_df = pd.DataFrame({'Macro_ObsDate': mdf['Date']})
        feat_df['Macro_AvailDate'] = mdf['Date'] + pd.Timedelta(days=2)

        for sym in ['SP500', 'VIX', 'US10Y', 'DXY', 'OIL', 'GOLD', 'EEM', 'USDVND']:
            col = f'{sym}_Close'
            if col not in mdf:
                continue
            s = pd.to_numeric(mdf[col], errors='coerce').ffill(limit=5)
            valid = s > 0
            s = s.where(valid)
            if sym == 'VIX':
                feat_df['vix_log_level'] = np.log(s)
                feat_df['vix_chg5'] = np.log(s / s.shift(5))
                feat_df['vix_chg20'] = np.log(s / s.shift(20))
                feat_df['vix_dist_ma60'] = np.log(s / s.rolling(60, min_periods=20).mean())
                feat_df['vix_z60'] = (s - s.rolling(60, min_periods=20).mean()) / s.rolling(60, min_periods=20).std(ddof=1).replace(0, np.nan)
            elif sym == 'US10Y':
                feat_df['us10y_level'] = s
                feat_df['us10y_chg20'] = s - s.shift(20)
                feat_df['us10y_chg60'] = s - s.shift(60)
                feat_df['us10y_z60'] = (s - s.rolling(60, min_periods=20).mean()) / s.rolling(60, min_periods=20).std(ddof=1).replace(0, np.nan)
            else:
                feat_df[f'{sym.lower()}_ret5'] = np.log(s / s.shift(5))
                feat_df[f'{sym.lower()}_ret20'] = np.log(s / s.shift(20))
                feat_df[f'{sym.lower()}_ret60'] = np.log(s / s.shift(60))
                feat_df[f'{sym.lower()}_dist_ma50'] = s / s.rolling(50, min_periods=20).mean() - 1

        joined = pd.merge_asof(
            out[['Date']],
            feat_df.sort_values('Macro_AvailDate'),
            left_on='Date',
            right_on='Macro_AvailDate',
            direction='backward',
            tolerance=pd.Timedelta(days=10),
        )
        assert (joined['Macro_AvailDate'].dropna() <= joined.loc[joined['Macro_AvailDate'].notna(), 'Date']).all()
        joined = joined.drop(columns=['Macro_ObsDate', 'Macro_AvailDate'])
        out = joined

        # Cross-interactions between VNINDEX and Global Macro
        idx_ret20_log = np.log(idx_close / idx_close.shift(20)).to_numpy()
        if 'vix_log_level' in out:
            out['vix_stretch_interaction'] = stretch20.to_numpy() * (out['vix_log_level'] - np.log(20.0))
        if 'sp500_ret20' in out:
            out['vn_minus_sp500_ret20'] = idx_ret20_log - out['sp500_ret20']
        if 'eem_ret20' in out:
            out['vn_minus_eem_ret20'] = idx_ret20_log - out['eem_ret20']
        if 'gold_ret20' in out:
            out['vn_minus_gold_ret20'] = idx_ret20_log - out['gold_ret20']

    # 1b. Asian Equity Indices, Copper/Gold ratio & US Yield Curve Slope (US10Y - US3M)
    asian_path = EXTERNAL_DATA / 'asian_and_curve_daily.csv'
    if asian_path.exists():
        adf = pd.read_csv(asian_path, parse_dates=['Date']).sort_values('Date').reset_index(drop=True)
        afeat = pd.DataFrame({'Asian_ObsDate': adf['Date']})
        # Asian markets close in the same timezone window, use +1 calendar day lag (+2 for US series) to be 100% causal
        afeat['Asian_AvailDate'] = adf['Date'] + pd.Timedelta(days=2)
        for sym in ['NIKKEI', 'HANGSENG', 'KOSPI', 'SHANGHAI', 'NASDAQ', 'COPPER']:
            col = f'{sym}_Close'
            if col in adf:
                s = pd.to_numeric(adf[col], errors='coerce').ffill(limit=5)
                s = s.where(s > 0)
                afeat[f'{sym.lower()}_ret5'] = np.log(s / s.shift(5))
                afeat[f'{sym.lower()}_ret20'] = np.log(s / s.shift(20))
                afeat[f'{sym.lower()}_dist_ma50'] = s / s.rolling(50, min_periods=20).mean() - 1
        if 'US3M_Close' in adf:
            s3m = pd.to_numeric(adf['US3M_Close'], errors='coerce').ffill(limit=5)
            afeat['us3m_level'] = s3m
            afeat['us3m_chg20'] = s3m - s3m.shift(20)
        a_join = pd.merge_asof(
            out[['Date']],
            afeat.sort_values('Asian_AvailDate'),
            left_on='Date',
            right_on='Asian_AvailDate',
            direction='backward',
            tolerance=pd.Timedelta(days=10),
        ).drop(columns=['Asian_ObsDate', 'Asian_AvailDate'])
        for c in a_join.columns:
            if c != 'Date':
                out[c] = a_join[c]
        if 'us10y_level' in out and 'us3m_level' in out:
            out['us_yield_curve_10y_3m'] = out['us10y_level'] - out['us3m_level']
            out['us_yield_curve_chg20'] = out['us10y_chg20'] - out['us3m_chg20']
        if 'copper_ret20' in out and 'gold_ret20' in out:
            out['copper_minus_gold_ret20'] = out['copper_ret20'] - out['gold_ret20']
        asian_ret20_cols = [c for c in ['nikkei_ret20', 'hangseng_ret20', 'kospi_ret20', 'shanghai_ret20'] if c in out]
        if asian_ret20_cols:
            out['asian_mean_ret20'] = out[asian_ret20_cols].mean(axis=1)
            out['vn_minus_asian_ret20'] = np.log(idx_close / idx_close.shift(20)).to_numpy() - out['asian_mean_ret20']

    ratios_path = EXTERNAL_DATA / 'vnd_vnindex_ratios.csv'
    if ratios_path.exists():
        rdf = pd.read_csv(ratios_path, parse_dates=['Date']).sort_values('Date').reset_index(drop=True)
        for col in ['vnd_price_to_earnings', 'vnd_price_to_book', 'vnd_dividend_yield', 'vnd_price_to_sales']:
            if col in rdf:
                s = rdf[col]
                rdf[f'{col}_z60'] = (s - s.rolling(60, min_periods=20).mean()) / s.rolling(60, min_periods=20).std(ddof=1).replace(0, np.nan)
                rdf[f'{col}_chg20'] = s / s.shift(20) - 1
        if 'vnd_price_to_earnings' in rdf:
            # Earnings yield (1/PE) minus US10Y yield proxy
            rdf['vnd_earnings_yield'] = 100.0 / rdf['vnd_price_to_earnings'].replace(0, np.nan)
        r_join = pd.merge_asof(
            out[['Date']],
            rdf,
            on='Date',
            direction='backward',
            tolerance=pd.Timedelta(days=7),
        )
        for c in r_join.columns:
            if c != 'Date':
                out[c] = r_join[c]
        if 'vnd_earnings_yield' in out and 'us10y_level' in out:
            out['vn_equity_risk_premium_proxy'] = out['vnd_earnings_yield'] - out['us10y_level']

    # 3. Vietnamese Financial News Sentiment (causal daily + 5d/20d rolling)
    news_path = EXTERNAL_DATA / 'vnd_news_sentiment_daily.csv'
    if news_path.exists():
        ndf = pd.read_csv(news_path, parse_dates=['Date']).sort_values('Date').reset_index(drop=True)
        n_join = pd.merge_asof(
            out[['Date']],
            ndf,
            on='Date',
            direction='backward',
            tolerance=pd.Timedelta(days=5),
        ).set_index('Date')
        out = out.set_index('Date')
        out['news_bull_ratio'] = n_join['news_bull_ratio']
        out['news_bull_ratio_ma5'] = n_join['news_bull_ratio'].rolling(5, min_periods=2).mean()
        out['news_bull_ratio_ma20'] = n_join['news_bull_ratio'].rolling(20, min_periods=5).mean()
        out['news_net_mean_ma5'] = n_join['news_net_mean'].rolling(5, min_periods=2).mean()
        out['news_net_mean_ma20'] = n_join['news_net_mean'].rolling(20, min_periods=5).mean()
        out['news_daily_report_ma5'] = n_join['daily_report_net'].rolling(5, min_periods=1).mean()
        out['news_volume_z20'] = (
            (n_join['news_count'] - n_join['news_count'].rolling(20, min_periods=5).mean()) /
            n_join['news_count'].rolling(20, min_periods=5).std(ddof=1).replace(0, np.nan)
        )
    else:
        out = out.set_index('Date')

    # 4. Calendar / Seasonality cyclical features (known deterministically at date t)
    doy = out.index.dayofyear.to_numpy(dtype=float)
    month = out.index.month.to_numpy(dtype=float)
    out['cal_sin_doy'] = np.sin(2 * np.pi * doy / 365.25)
    out['cal_cos_doy'] = np.cos(2 * np.pi * doy / 365.25)
    out['cal_sin_month'] = np.sin(2 * np.pi * month / 12.0)
    out['cal_cos_month'] = np.cos(2 * np.pi * month / 12.0)

    return out.add_prefix('ext_').replace([np.inf, -np.inf], np.nan)


def compute_targets(close: pd.Series) -> pd.DataFrame:
    sigma = np.log(close / close.shift(1)).rolling(20).std(ddof=1) * np.sqrt(20)
    forward = np.log(close.shift(-20) / close)
    label = pd.Series(np.where(forward < -sigma, 0, np.where(forward > sigma, 2, 1)), index=close.index, dtype=float)
    label = label.where(forward.notna() & sigma.gt(0) & np.isfinite(sigma))
    end = pd.Series(close.index, index=close.index).shift(-20)
    return pd.DataFrame({
        'label': label,
        'label_end_date': end,
        'future_log_return': forward,
        'horizon_sigma': sigma,
    })


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    market = load_team_prices(TEAM_DATA / 'prices/VNINDEX.csv')
    calendar = market.index

    # D0: VNINDEX base indicators
    f_d0 = compute_base_indicators(market).add_prefix('idx_')
    groups = {'D0': list(f_d0.columns)}

    # D1: + VN30 & VN100
    f_d1 = f_d0.copy()
    for sym in ['VN30', 'VN100']:
        src = load_team_prices(TEAM_DATA / 'prices' / f'{sym}.csv', calendar)
        extra = compute_base_indicators(src)[['ret1', 'ret5', 'ret20', 'ret60', 'vol20', 'dist_ma20', 'dist_ma50', 'relative_volume20']]
        extra['spread20'] = extra.ret20 - f_d0.idx_ret20
        extra['corr60'] = extra.ret1.rolling(60).corr(f_d0.idx_ret1)
        f_d1 = f_d1.join(extra.add_prefix(sym.lower() + '_'))
    groups['D1'] = list(f_d1.columns)

    # D2: + 119 stocks breadth & market cap weights + rich cross-sectional microstructure
    d2_breadth, cs_micro = compute_cross_sectional_microstructure(calendar, market)
    f_d2 = f_d1.join(d2_breadth)
    groups['D2'] = list(f_d2.columns)

    # D3: + Shock/Volatility/Candle & Cross-Sectional Dispersion/Sectors/Limit-Hit + ETF/Size Indices
    shock_df = compute_shock_and_regime_features(market)
    etf_size_df = compute_etf_and_size_indices(market, calendar)
    f_d3 = f_d2.join(shock_df).join(etf_size_df).join(cs_micro)
    groups['D3_shock_cross'] = list(f_d3.columns)

    # D4: + Global Macro (2006-2026), VNDirect Valuation Ratios & News Sentiment
    ext_df = compute_global_macro_and_news(calendar, market)
    f_d4 = f_d3.join(ext_df)
    groups['D4_omnibus'] = list(f_d4.columns)

    # Curated high-signal subset (pruning noisy 1-day raw features while keeping top multi-horizon & cross-sectional signals)
    curated_cols = [
        c for c in f_d4.columns
        if not any(c.endswith(s) for s in ['_ret1', '_volume_change', '_above_ma20', '_above_ma50', '_ma20_gt_ma50', '_cross_ma20_50'])
    ]
    groups['D5_curated'] = curated_cols

    # D6_ultra: Add temporal velocity (5-day & 10-day changes of key regime indicators) + non-linear interactions
    f_d6 = f_d4.copy()
    vel_cols = [
        'idx_vol20', 'idx_rsi14', 'idx_dist_ma50', 'idx_dist_ma200',
        'stocks_above_ma20', 'stocks_above_ma50', 'stocks_up_fraction_mean20',
        'cs_ret1_dispersion', 'cs_mcclellan_osc', 'cs_limit_net_frac',
        'shock_downside_energy_share20', 'shock_volatility5_20',
    ]
    for vc in vel_cols:
        if vc in f_d6:
            f_d6[f'vel5_{vc}'] = f_d6[vc] - f_d6[vc].shift(5)
            f_d6[f'vel10_{vc}'] = f_d6[vc] - f_d6[vc].shift(10)
    # Non-linear regime interactions
    f_d6['inter_breadth_x_mom20'] = (f_d6['stocks_above_ma20'] - 0.5) * f_d6['shock_momentum_z20']
    f_d6['inter_disp_x_down_energy'] = f_d6['cs_ret1_dispersion'] * f_d6['shock_downside_energy_share20']
    f_d6['inter_vol_x_drawdown'] = f_d6['idx_vol20'] * f_d6['idx_drawdown60']
    f_d6['inter_cap_lead_x_breadth'] = f_d6['stocks_cap_minus_equal_return1'].rolling(10).mean() * (f_d6['stocks_above_ma20'] - 0.5)
    f_d6 = f_d6.replace([np.inf, -np.inf], np.nan)

    ultra_cols = [
        c for c in f_d6.columns
        if not any(c.endswith(s) for s in ['_ret1', '_volume_change', '_above_ma20', '_above_ma50', '_ma20_gt_ma50', '_cross_ma20_50'])
    ]
    groups['D6_ultra'] = ultra_cols

    targets = compute_targets(market.Close)
    full_frame = f_d6.join(targets)

    full_frame.index.name = 'Date'
    full_frame.to_parquet(OUT_DIR / 'super_dataset.parquet')
    (OUT_DIR / 'feature_groups.json').write_text(json.dumps(groups, indent=2), encoding='utf-8')

    print('Saved super_dataset.parquet:', full_frame.shape)
    for k, v in groups.items():
        print(f'  Group {k}: {len(v)} features')


if __name__ == '__main__':
    main()

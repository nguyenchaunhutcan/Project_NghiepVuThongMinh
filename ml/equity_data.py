"""Immutable, auditable equity snapshots. Never writes production or old raw data."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from prepare_regime_data import download_broker

ROOT = Path(__file__).resolve().parent
STOCKS = 'ACB BCM BID BVH CTG FPT GAS GVR HDB HPG MBB MSN MWG PLX POW SAB SHB SSB SSI STB TCB TPB VCB VHM VIB VIC VJC VNM VPB VRE'.split()
ETFS = ['E1VFVN30', 'FUEVFVND', 'FUEVN100']
UNIVERSE = STOCKS + ETFS


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')


def audit_frame(frame):
    """Report defects without filling prices or inferring corporate-action adjustments."""
    values = frame[['Open', 'High', 'Low', 'Close', 'Volume']]
    bounds = (frame.High < frame[['Open', 'Low', 'Close']].max(axis=1)) | (frame.Low > frame[['Open', 'High', 'Close']].min(axis=1))
    returns = frame.Close.pct_change(fill_method=None)
    return dict(rows=len(frame), first=str(frame.Date.min().date()), last=str(frame.Date.max().date()),
                duplicate_dates=int(frame.Date.duplicated().sum()), nonfinite_rows=int((~np.isfinite(values)).any(axis=1).sum()),
                invalid_price_rows=int((values.iloc[:, :4] <= 0).any(axis=1).sum()),
                ohlc_conflicts=int(bounds.sum()), zero_volume_rows=int((frame.Volume <= 0).sum()),
                weekend_rows=int((frame.Date.dt.dayofweek >= 5).sum()),
                jumps_over_20pct=[str(d.date()) for d in frame.loc[returns.abs() > .20, 'Date']],
                adjustment_status='UNVERIFIED_PROVIDER_REPORTED_PRICE', survivor_bias='fixed_current_application_universe')


def collect(output, start, end):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    (output / 'sources').mkdir()
    manifest = dict(schema_version=1, created_at=datetime.now(timezone.utc).isoformat(), start=start, end=end,
                    sources={}, errors={}, audits={}, cross_source={}, csv_sha256={}, production_eligible=False,
                    limitations=['Corporate-action methodology not verified', 'Fixed universe, no delisted constituents'])
    jobs = [(p, t) for t in UNIVERSE + ['VNINDEX'] for p in ['vci', 'kbs']]

    def fetch(job):
        provider, ticker = job
        try:
            frame, meta = download_broker(provider, ticker, start, end, output / 'sources', timeout=20)
            return provider, ticker, frame, meta, None
        except Exception as error:
            return provider, ticker, None, None, str(error)

    frames = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for provider, ticker, frame, meta, error in pool.map(fetch, jobs):
            key = f'{provider}_{ticker}'
            if error:
                manifest['errors'][key] = error
            else:
                frames[key] = frame
                manifest['sources'][key] = meta
            print(key, error or f'{len(frame)} rows', flush=True)
            save_json(output / 'manifest.json', manifest)
    for ticker in UNIVERSE + ['VNINDEX']:
        first, second = frames.get(f'vci_{ticker}'), frames.get(f'kbs_{ticker}')
        if first is None:
            continue  # No silent primary-provider substitution.
        manifest['audits'][ticker] = audit_frame(first)
        if second is not None:
            overlap = first.set_index('Date').join(second.set_index('Date'), how='inner', lsuffix='_a', rsuffix='_b')
            # Same declared provider price units. No automatically fitted rescaling.
            conflict = ~np.isclose(overlap.Close_a, overlap.Close_b, rtol=.001, atol=.011)
            manifest['cross_source'][ticker] = dict(overlap=len(overlap), conflicting_closes=int(conflict.sum()),
                relative_tolerance=.001, absolute_tolerance=.011,
                conflict_dates=[str(d.date()) for d in overlap.index[conflict]])
        first.to_csv(output / f'{ticker}.csv', index=False)
        manifest['csv_sha256'][ticker] = digest(output / f'{ticker}.csv')
    save_json(output / 'manifest.json', manifest)
    return manifest


def load_snapshot(folder):
    folder = Path(folder)
    manifest = json.loads((folder / 'manifest.json').read_text())
    frames = {}
    for ticker, expected in manifest['csv_sha256'].items():
        path = folder / f'{ticker}.csv'
        if digest(path) != expected:
            raise ValueError(f'Snapshot checksum mismatch: {ticker}')
        frame = pd.read_csv(path, parse_dates=['Date']).sort_values('Date').set_index('Date')
        if frame.index.has_duplicates:
            raise ValueError(f'Duplicate session: {ticker}')
        frames[ticker] = frame
    return frames, manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--start', default='2021-01-04')
    parser.add_argument('--end', required=True)
    args = parser.parse_args()
    today = pd.Timestamp.now(tz='Asia/Ho_Chi_Minh').date()
    if pd.Timestamp(args.end).date() >= today:
        raise ValueError('Only completed days before today may be collected')
    collect(args.output, args.start, args.end)

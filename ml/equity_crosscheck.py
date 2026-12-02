"""Cross-source evidence for equity research only; never modifies canonical inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import urllib.parse
import urllib.request
import numpy as np
import pandas as pd
from equity_data import UNIVERSE, load_snapshot, save_json, digest


def crosscheck(snapshot, output):
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    (output / 'sources').mkdir()
    frames, original = load_snapshot(snapshot)
    start, end = pd.Timestamp(original['start']), pd.Timestamp(original['end'])
    def fetch(job):
        provider, ticker = job
        base = ('https://services.entrade.com.vn/chart-api/v2/ohlcs/stock' if provider == 'dnse'
                else 'https://dchart-api.vndirect.com.vn/dchart/history')
        params = {'symbol': ticker, 'resolution': '1D' if provider == 'dnse' else 'D',
            'from': int(start.tz_localize('Asia/Ho_Chi_Minh').timestamp()),
            'to': int((end + pd.Timedelta(days=1)).tz_localize('Asia/Ho_Chi_Minh').timestamp()) - 1}
        url = base + '?' + urllib.parse.urlencode(params)
        key = f'{provider}_{ticker}'
        try:
            response = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20).read()
            (output/'sources'/f'{key}.json').write_bytes(response)
            x = json.loads(response)
            frame = pd.DataFrame({c: x[k] for c, k in [('Date','t'),('Open','o'),('High','h'),('Low','l'),('Close','c'),('Volume','v')]})
            frame.Date = pd.to_datetime(frame.Date, unit='s', utc=True).dt.tz_convert('Asia/Ho_Chi_Minh').dt.tz_localize(None).dt.normalize()
            frame = frame.loc[frame.Date.between(start, end)].sort_values('Date')
            if frame.empty or frame.Date.duplicated().any(): raise ValueError('Empty or duplicate broker data')
            # Explicit feed unit, not an inferred/fitted adjustment ratio.
            frame[['Open','High','Low','Close']] = frame[['Open','High','Low','Close']].astype(float) * 1000.
            frame.to_csv(output/'sources'/f'{key}.csv', index=False)
            pair = frames[ticker][['Close']].join(frame.set_index('Date')[['Close']], how='inner', lsuffix='_kbs', rsuffix='_secondary')
            relative = (pair.Close_kbs / pair.Close_secondary - 1).abs()
            check = dict(provider=provider, ticker=ticker, url=url, fetched_at=datetime.now(timezone.utc).isoformat(),
                response_sha256=digest(output/'sources'/f'{key}.json'), price_unit_multiplier=1000., overlap=len(pair),
                within_0_3pct=int((relative <= .003).sum()), within_1pct=int((relative <= .01).sum()),
                max_relative_difference=float(relative.max()), median_relative_difference=float(relative.median()),
                conflicts_over_1pct=[str(d.date()) for d in pair.index[relative > .01]],
                corporate_action_verification='NOT_PROVEN_BY_FEED_AGREEMENT')
            return key, check
        except Exception as e:
            return key, dict(error=str(e), url=url)
    results = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for key, result in pool.map(fetch, [(p, t) for t in UNIVERSE for p in ['dnse','vnd']]):
            results[key] = result
            print(key, result.get('error') or f"overlap={result['overlap']} within0.3%={result['within_0_3pct']}", flush=True)
    save_json(output/'report.json', dict(snapshot_sha256=digest(Path(snapshot)/'manifest.json'), comparisons=results,
        canonical_changed=False, production_approved=False, tolerance_note='0.3% diagnostic, 1% conflict flag; no averaging or source substitution'))


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--snapshot',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();crosscheck(a.snapshot,a.output)

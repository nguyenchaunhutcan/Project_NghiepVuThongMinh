"""Download capital and historical exchange evidence; does not modify price CSVs.

Requires requests. Uses cached responses unless --refresh is provided.
Example: python3 ml/collect_team_capital_sources.py --kind index
"""
import argparse
import gzip
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import requests

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--kind', choices=['index', 'stocks', 'exchange', 'all'], default='all')
parser.add_argument('--refresh', action='store_true')
args = parser.parse_args()
root = Path(__file__).resolve().parent / 'data/team_vnindex_2006_20261029'
archive = root / 'archive'
symbols = json.loads((archive / 'vn30_capital/universe.json').read_text())['symbols']
jobs = []
if args.kind in ['index', 'all']:
    jobs.append(('VNINDEX', archive / 'vnindex_capital/VNINDEX_MARKETCAP.json.gz',
                 'ratios', {'q': 'code:VNINDEX~ratioCode:MARKETCAP', 'size': 10000}))
if args.kind in ['stocks', 'all']:
    jobs += [(s, archive / 'vn30_capital' / f'{s}.json.gz', 'ratios',
              {'q': f'code:{s}~ratioCode:MARKETCAP', 'size': 10000}) for s in symbols]
if args.kind in ['exchange', 'all']:
    jobs += [(s, archive / 'vnindex_capital' / f'{s}_exchange_price.json.gz',
              'stock_prices', {'q': f'code:{s}', 'size': 10000}) for s in symbols]
records = []
for offset in range(0, len(jobs), 3):
    batch = jobs[offset:offset + 3]
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending = {}
        for symbol, path, endpoint, params in batch:
            if not args.refresh and path.exists():
                raw = gzip.decompress(path.read_bytes())
                payload = json.loads(raw)
                assert payload['totalElements'] == len(payload['data'])
                records.append(dict(symbol=symbol, file=str(path.relative_to(root)), state='CACHED',
                    raw_sha256=hashlib.sha256(raw).hexdigest()))
                continue
            url = 'https://api-finfo.vndirect.com.vn/v4/' + endpoint
            pending[symbol, endpoint] = (path, url, params, pool.submit(requests.get, url,
                params=params, headers={'User-Agent': 'Mozilla/5.0'}, timeout=30))
        for (symbol, endpoint), (path, url, params, future) in pending.items():
            for attempt in range(3):
                try:
                    response = future.result() if attempt == 0 else requests.get(url, params=params,
                        headers={'User-Agent': 'Mozilla/5.0'}, timeout=30)
                    response.raise_for_status()
                    payload = response.json()
                    assert payload['totalElements'] == len(payload['data']), 'Truncated response; add pagination'
                    assert all(r['code'] == symbol for r in payload['data'])
                    if endpoint == 'ratios':
                        assert all(r['ratioCode'] == 'MARKETCAP' for r in payload['data'])
                    path.parent.mkdir(parents=True, exist_ok=True)
                    temporary = path.with_suffix('.tmp')
                    temporary.write_bytes(gzip.compress(response.content, mtime=0))
                    temporary.replace(path)
                    records.append(dict(symbol=symbol, file=str(path.relative_to(root)), url=response.url,
                        rows=len(payload['data']), downloaded_at=datetime.now(timezone.utc).isoformat(),
                        raw_sha256=hashlib.sha256(response.content).hexdigest(), state='DOWNLOADED'))
                    print(symbol, endpoint, len(payload['data']), flush=True)
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(attempt + 1)
target = archive / 'vnindex_capital' / f'collector_{args.kind}_manifest.json'
target.parent.mkdir(exist_ok=True)
target.write_text(json.dumps(records, ensure_ascii=False, indent=2))
print('Evidence files:', len(records), '; manifest:', target)

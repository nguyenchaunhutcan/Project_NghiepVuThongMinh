"""Rebuild base per-ticker CSVs into a NEW directory from archived evidence.

No network requests. Enrichment columns are added separately by the capital scripts.
"""
import argparse
import csv
import gzip
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True, help='Must not already exist')
args = parser.parse_args()
root = Path(__file__).resolve().parent / 'data/team_vnindex_2006_20261029'
manifest = json.loads((root / 'archive/manifest.json').read_text())
selection = json.loads((root / 'archive/vn30_capital/universe.json').read_text())
symbols = sorted(set(manifest['symbols']) | set(selection['symbols']) | {'VN100'})
args.output.mkdir(parents=True, exist_ok=False)
fields = ['Date', 'Open', 'High', 'Low', 'Close', 'Volume', 'Source', 'PriceUnit',
          'DataStart', 'DataEnd', 'UniverseBasis', 'HistoricalMarketCapAvailable']
raw = (root / 'archive/vn100_full/tradingview_raw.txt').read_text()
position = 0
tv = {}
complete = False
while position < len(raw):
    match = re.match(r'~m~(\d+)~m~', raw[position:])
    assert match
    start = position + match.end()
    end = start + int(match.group(1))
    body = raw[start:end]
    position = end
    if not body.startswith('{'):
        continue
    frame = json.loads(body)
    if frame.get('m') == 'series_completed':
        complete = True
    if frame.get('m') == 'timescale_update':
        for item in frame['p'][1]['s1'].get('s', []):
            timestamp, *numbers = item['v']
            day = datetime.fromtimestamp(timestamp, timezone.utc).date().isoformat()
            if '2006-01-01' <= day <= '2026-10-28':
                assert day not in tv or tv[day] == numbers
                tv[day] = numbers
assert complete
row_count = 0
for symbol in symbols:
    source = 'nmquan'
    if symbol == 'VN100':
        rows = [dict(zip(fields[:6], [day, *numbers])) for day, numbers in sorted(tv.items())]
        source = 'TradingView HOSE:VN100'
    elif symbol in manifest['symbols']:
        with gzip.open(root / 'archive/symbols' / symbol / 'ohlcv.csv.gz', 'rt') as stream:
            rows = list(csv.DictReader(stream))
    elif (root / 'archive/vn30_capital' / f'{symbol}_price.csv').exists():
        with (root / 'archive/vn30_capital' / f'{symbol}_price.csv').open() as stream:
            rows = list(csv.DictReader(stream))
    else:
        payload = json.loads(gzip.decompress((root / 'archive/vn30_capital' / f'{symbol}_vnd_prices_raw.json.gz').read_bytes()))
        assert payload['totalElements'] == len(payload['data'])
        source = 'VNDIRECT stock_prices (unadjusted OHLC x1000)'
        rows = []
        for item in payload['data']:
            assert item['code'] == symbol
            day = item['date']
            if not '2006-01-01' <= day <= '2026-10-28':
                continue
            numbers = [float(item[k]) * 1000 for k in ['open', 'high', 'low', 'close']] + [float(item['nmVolume'])]
            o, h, l, c, volume = numbers
            if (datetime.fromisoformat(day).weekday() > 4 or not all(math.isfinite(n) for n in numbers)
                    or min(numbers[:4]) <= 0 or volume < 0 or h < max(o,l,c) or l > min(o,h,c)):
                continue
            rows.append(dict(zip(fields[:6], [day, *numbers])))
    rows.sort(key=lambda r: r['Date'])
    assert rows and len({r['Date'] for r in rows}) == len(rows)
    with (args.output / f'{symbol}.csv').open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            assert '2006-01-01' <= row['Date'] <= '2026-10-28'
            numbers = [float(row[k]) for k in fields[1:6]]
            o, h, l, c, volume = numbers
            assert all(math.isfinite(n) for n in numbers)
            assert min(numbers[:4]) > 0 and volume >= 0 and h >= max(o,l,c) and l <= min(o,h,c)
            writer.writerow(dict(row, Source=source, PriceUnit='index points' if symbol in ['VNINDEX','VN30','VN100'] else 'VND (provider adjustment unverified)',
                DataStart=rows[0]['Date'], DataEnd=rows[-1]['Date'],
                UniverseBasis='index series' if symbol in ['VNINDEX','VN30','VN100'] else 'retained research universe; see universe provenance',
                HistoricalMarketCapAvailable=False))
    row_count += len(rows)
print(json.dumps(dict(files=len(symbols), rows=row_count, output=str(args.output))))

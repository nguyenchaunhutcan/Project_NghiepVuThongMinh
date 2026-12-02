"""Verify exported data against archived capital and exchange evidence; no network."""
import csv
import gzip
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

root = Path(__file__).resolve().parent / 'data/team_vnindex_2006_20261029'
archive = root / 'archive/vnindex_capital'
symbols = json.loads((root / 'archive/vn30_capital/universe.json').read_text())['symbols']
capital = json.loads(gzip.decompress((archive / 'VNINDEX_MARKETCAP.json.gz').read_bytes()))['data']
totals = {r['reportDate']: float(r['value']) for r in capital}
with (root / 'prices/VNINDEX.csv').open(encoding='utf-8-sig') as stream:
    benchmark = list(csv.DictReader(stream))
calendar = sorted(r['Date'] for r in benchmark)
previous = dict(zip(calendar[1:], calendar[:-1]))
with (root / 'coverage.csv').open(encoding='utf-8-sig') as stream:
    coverage = {r['Ticker']: r for r in csv.DictReader(stream)}
assert len(coverage) == len(list((root / 'prices').glob('*.csv'))) == 122
row_count = 0
estimate_count = 0
zero_count = 0
daily_share = defaultdict(float)
examples = {}
for path in sorted((root / 'prices').glob('*.csv')):
    with path.open(encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    symbol = path.stem
    assert rows and len(rows) == int(coverage[symbol]['Rows'])
    assert len({r['Date'] for r in rows}) == len(rows)
    assert [r['Date'] for r in rows] == sorted(r['Date'] for r in rows)
    row_count += len(rows)
    weights = {r['Date']: r.get('VNINDEXCapSharePct', '') for r in rows}
    if symbol in symbols:
        raw = json.loads(gzip.decompress((root / 'archive/vn30_capital' / f'{symbol}.json.gz').read_bytes()))['data']
        raw_cap = {r['reportDate']: float(r['value']) for r in raw}
        floors = json.loads(gzip.decompress((archive / f'{symbol}_exchange_price.json.gz').read_bytes()))['data']
        raw_floor = {r['date']: r['floor'].upper() for r in floors}
    for row in rows:
        day = row['Date']
        assert '2006-01-01' <= day <= '2026-10-28'
        o,h,l,c,v = [float(row[k]) for k in ['Open','High','Low','Close','Volume']]
        assert all(math.isfinite(n) for n in [o,h,l,c,v]) and min(o,h,l,c)>0 and v>=0
        assert h>=max(o,l,c) and l<=min(o,h,c)
        if symbol not in symbols:
            continue
        cap = row['MarketCapVND']
        if cap:
            assert float(cap) == raw_cap[day] and float(cap)>0
        if row['ListingExchange']:
            assert row['ListingExchange'] == raw_floor[day]
        total = row['VNINDEXMarketCapVND']
        if total:
            assert float(total) == totals[day]
        percent = row['VNINDEXCapSharePct']
        status = row['VNINDEXCapShareStatus']
        if status == 'ESTIMATE_PROVIDER_MARKETCAP_NOT_OFFICIAL_WEIGHT':
            assert row['ListingExchange'] in ['HOSE','HSX']
            assert total and cap and 0<float(percent)<=100
            assert math.isclose(float(percent), float(cap)/float(total)*100, rel_tol=1e-13)
            estimate_count += 1
            daily_share[day] += float(percent)
        elif status == 'EXCLUDED_NON_HOSE':
            assert row['ListingExchange'] in ['HNX','UPCOM'] and float(percent)==0
            zero_count += 1
        else:
            assert percent == ''
        if day < '2019-07-19':
            assert not percent and not total
        lag = row['VNINDEXCapShareLag1Pct']
        expected = weights.get(previous.get(day), '')
        assert (not lag and not expected) or (lag and expected and float(lag)==float(expected))
    if symbol in ['VIC','ACB','BSR']:
        examples[symbol] = {k: rows[-1][k] for k in ['Date','MarketCapVND','ListingExchange','VNINDEXMarketCapVND','VNINDEXCapSharePct','VNINDEXCapShareLag1Pct','VNINDEXCapShareStatus']}
assert all(s<=100+1e-8 for s in daily_share.values()), 'Tracked HOSE subset exceeds total market capitalization'
assert row_count==415167 and estimate_count==122785
for line in (root/'SHA256SUMS.txt').read_text().splitlines():
    expected, name = line.split('  ',1)
    assert hashlib.sha256((root/name).read_bytes()).hexdigest()==expected, name
result = dict(status='PASS', files=len(coverage), price_rows=row_count, estimated_share_rows=estimate_count,
    excluded_non_hose_rows=zero_count, largest_tracked_share_sum_pct=max(daily_share.values()), examples=examples,
    checks=['unique sorted dates','OHLCV validity','raw capital equality','historical exchange equality',
            'same-day denominator','percentage formula','non-HOSE exclusion','missing denominator left blank',
            'exact previous observed VNINDEX session lag','tracked subset share <= 100%','SHA256 checksums'])
(archive/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps(result,ensure_ascii=False,indent=2))

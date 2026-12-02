"""Add same-day VNINDEX market-cap share estimates to the tracked VN30 union.

Uses frozen VNDIRECT capital and exchange evidence. No interpolation or model training.
"""
import csv
import gzip
import hashlib
import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path

root = Path(__file__).resolve().parent / 'data/team_vnindex_2006_20261029'
archive = root / 'archive/vnindex_capital'
symbols = json.loads((root / 'archive/vn30_capital/universe.json').read_text())['symbols']
payload = json.loads(gzip.decompress((archive / 'VNINDEX_MARKETCAP.json.gz').read_bytes()))
assert payload['totalElements'] == len(payload['data'])
by_day = defaultdict(set)
for item in payload['data']:
    assert item['code'] == 'VNINDEX' and item['group'] == 'MARKET' and item['ratioCode'] == 'MARKETCAP'
    day, value = item['reportDate'], float(item['value'])
    if '2006-01-01' <= day <= '2026-10-28' and date.fromisoformat(day).weekday() < 5 and math.isfinite(value) and value > 0:
        by_day[day].add(value)
denominator = {day: next(iter(values)) for day, values in by_day.items() if len(values) == 1}
assert denominator and min(denominator) == '2019-07-19'
with (root / 'prices/VNINDEX.csv').open(encoding='utf-8-sig') as stream:
    index_rows = list(csv.DictReader(stream))
calendar = sorted(r['Date'] for r in index_rows)
previous = dict(zip(calendar[1:], calendar[:-1]))
additions = ['ListingExchange', 'ListingExchangeSource', 'VNINDEXMarketCapVND', 'VNINDEXMarketCapSource',
             'VNINDEXCapSharePct', 'VNINDEXCapShareLag1Pct', 'VNINDEXCapShareStatus']
audit = {'method': 'stock MARKETCAP / VNINDEX MARKETCAP * 100; same provider and date; gated by historical HOSE floor',
         'classification': 'ESTIMATE_NOT_CERTIFIED_OFFICIAL_INDEX_WEIGHT', 'denominator_first': min(denominator),
         'denominator_last': max(denominator), 'denominator_rows': len(denominator),
         'denominator_conflict_dates': [d for d,v in by_day.items() if len(v)>1], 'symbols': {}}
for symbol in symbols:
    path = root / 'prices' / f'{symbol}.csv'
    with path.open(encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    price_payload = json.loads(gzip.decompress((archive / f'{symbol}_exchange_price.json.gz').read_bytes()))
    assert price_payload['totalElements'] == len(price_payload['data'])
    floors = defaultdict(set)
    for item in price_payload['data']:
        assert item['code'] == symbol and item['type'] == 'STOCK'
        if item['floor']:
            floors[item['date']].add(item['floor'].upper())
    exchange = {day: next(iter(values)) for day,values in floors.items() if len(values)==1}
    weights = {}
    statuses = {}
    for row in rows:
        day = row['Date']
        floor = exchange.get(day)
        total = denominator.get(day)
        cap = float(row['MarketCapVND']) if row.get('MarketCapVND') else None
        if total is None:
            status, weight = 'MISSING_INDEX_CAPITAL', ''
        elif floor in ['HNX', 'UPCOM']:
            status, weight = 'EXCLUDED_NON_HOSE', 0.0
        elif floor not in ['HOSE', 'HSX']:
            status, weight = 'UNKNOWN_HISTORICAL_EXCHANGE', ''
        elif cap is None:
            status, weight = 'MISSING_STOCK_CAPITAL', ''
        elif not 0 < cap <= total:
            status, weight = 'INVALID_CAPITAL_RATIO', ''
        else:
            status, weight = 'ESTIMATE_PROVIDER_MARKETCAP_NOT_OFFICIAL_WEIGHT', cap / total * 100
        weights[day] = weight
        statuses[day] = status
    fields = list(dict.fromkeys([*rows[0].keys(), *additions]))
    counters = defaultdict(int)
    weighted_dates = []
    for row in rows:
        day = row['Date']
        row.update(ListingExchange=exchange.get(day, ''),
            ListingExchangeSource='VNDIRECT stock_prices.floor (exact date)' if day in exchange else '',
            VNINDEXMarketCapVND=denominator.get(day, ''),
            VNINDEXMarketCapSource='VNDIRECT ratios VNINDEX MARKETCAP; VND; provider-reported' if day in denominator else '',
            VNINDEXCapSharePct=weights[day], VNINDEXCapShareLag1Pct=weights.get(previous.get(day), ''),
            VNINDEXCapShareStatus=statuses[day])
        counters[statuses[day]] += 1
        if statuses[day] == 'ESTIMATE_PROVIDER_MARKETCAP_NOT_OFFICIAL_WEIGHT':
            weighted_dates.append(day)
    temporary = path.with_suffix('.tmp')
    with temporary.open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)
    audit['symbols'][symbol] = dict(status_counts=dict(counters), first_estimate=min(weighted_dates) if weighted_dates else None,
        last_estimate=max(weighted_dates) if weighted_dates else None,
        exchange_conflict_dates=[d for d,v in floors.items() if len(v)>1])

# Benchmark file holds the denominator, not an additional per-provider CSV.
index_extra = ['MarketCapVND', 'MarketCapSource', 'MarketCapDataStart', 'MarketCapDataEnd']
index_fields = list(dict.fromkeys([*index_rows[0].keys(), *index_extra]))
for row in index_rows:
    value = denominator.get(row['Date'])
    row.update(MarketCapVND=value if value is not None else '',
        MarketCapSource='VNDIRECT ratios VNINDEX MARKETCAP; group MARKET; VND' if value is not None else '',
        MarketCapDataStart=min(denominator), MarketCapDataEnd=max(denominator), HistoricalMarketCapAvailable=value is not None)
path = root / 'prices/VNINDEX.csv'
temporary = path.with_suffix('.tmp')
with temporary.open('w', newline='', encoding='utf-8-sig') as stream:
    writer = csv.DictWriter(stream, fieldnames=index_fields)
    writer.writeheader()
    writer.writerows(index_rows)
temporary.replace(path)
(archive / 'merge_audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))
with (root / 'coverage.csv').open(encoding='utf-8-sig') as stream:
    coverage = list(csv.DictReader(stream))
coverage_fields = list(dict.fromkeys([*coverage[0].keys(), 'VNINDEXShareFirstDate', 'VNINDEXShareLastDate', 'VNINDEXShareEstimatedRows']))
for row in coverage:
    symbol = row['Ticker']
    item = audit['symbols'].get(symbol, {})
    row.update(VNINDEXShareFirstDate=item.get('first_estimate') or '', VNINDEXShareLastDate=item.get('last_estimate') or '',
        VNINDEXShareEstimatedRows=item.get('status_counts', {}).get('ESTIMATE_PROVIDER_MARKETCAP_NOT_OFFICIAL_WEIGHT', 0))
    if symbol == 'VNINDEX':
        row.update(CapitalFirstDate=min(denominator), CapitalLastDate=max(denominator),
            CapitalRows=sum(r['Date'] in denominator for r in index_rows))
with (root / 'coverage.csv').open('w', newline='', encoding='utf-8-sig') as stream:
    writer = csv.DictWriter(stream, fieldnames=coverage_fields)
    writer.writeheader()
    writer.writerows(coverage)
readme = (root / 'README.md').read_text()
marker = '\n## Tỷ trọng so với vốn hóa VNINDEX\n'
if marker in readme:
    readme = readme[:readme.index(marker)]
readme += '''
## Tỷ trọng so với vốn hóa VNINDEX

Đã thêm VNINDEXCapSharePct = MarketCapVND / VNINDEXMarketCapVND × 100, đồng ngày và cùng nguồn VNDIRECT. Mẫu số do API ratios code=VNINDEX, group=MARKET, ratioCode=MARKETCAP báo cáo, phủ 2019-07-19 đến 2026-10-28. Không lấy điểm chỉ số làm mẫu số; không thay mẫu số bằng tổng 76 mã.

Đây là ƯỚC LƯỢNG tỷ trọng vốn hóa theo số liệu nhà cung cấp, chưa chứng nhận bằng trọng số chỉ số HOSE chính thức. Chưa xác minh độc lập cơ sở số cổ phiếu niêm yết/lưu hành, lịch sử sửa số liệu và lịch thành phần VNINDEX.

ListingExchange là sàn theo stock_prices.floor đúng ngày. Chỉ tính tỷ trọng dương nếu floor=HOSE/HSX và có đủ tử/mẫu. Nếu HNX/UPCOM, ghi 0 với trạng thái EXCLUDED_NON_HOSE khi có mẫu số. Nếu thiếu sàn, tử số hoặc mẫu số thì để trống và ghi lý do trong VNINDEXCapShareStatus. Không mặc định mã hiện ở HOSE đã luôn ở HOSE. Lịch sử sàn là bằng chứng đại diện, chưa chứng nhận đủ điều kiện thành phần chỉ số từng ngày.

VNINDEXCapShareLag1Pct lấy tỷ trọng ở phiên quan sát VNINDEX liền trước trong bộ dữ liệu; không lấy ngày có dữ liệu gần nhất của riêng cổ phiếu để lấp ngày thiếu. Cột này phù hợp hơn cho dự báo trước phiên kế tiếp. Không có tỷ trọng cho giai đoạn thiếu mẫu số trước 2019-07-19.

VNINDEX.csv giữ vốn hóa tổng trong MarketCapVND. archive/vnindex_capital/ giữ dữ liệu nguồn và merge_audit.json. Báo cáo đầy đủ: BAO_CAO_PHUONG_PHAP.md.
'''
(root / 'README.md').write_text(readme)
paths = sorted(p for p in root.rglob('*') if p.is_file() and p.name not in ['SHA256SUMS.txt', '.lock'])
(root / 'SHA256SUMS.txt').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(root).as_posix()+'\n' for p in paths))
print(json.dumps(dict(denominator_rows=len(denominator), estimated_rows=sum(v['status_counts'].get('ESTIMATE_PROVIDER_MARKETCAP_NOT_OFFICIAL_WEIGHT',0) for v in audit['symbols'].values()), VIC=audit['symbols']['VIC']), indent=2))

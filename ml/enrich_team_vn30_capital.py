"""Merge downloaded VN30-union capital observations into one CSV per ticker.

Stdlib only. Reads frozen raw responses; never extrapolates capital or trains models.
"""
import bisect
import csv
import gzip
import hashlib
import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path

root = Path(__file__).resolve().parent / 'data/team_vnindex_2006_20261029'
archive = root / 'archive/vn30_capital'
selection = json.loads((archive / 'universe.json').read_text())
symbols = selection['symbols']
snapshots = json.loads((archive / 'membership_2019_2026_secondary.json').read_text())
current = json.loads((root.parents[2] / 'backend/src/main/resources/market-universe/vn30-20261026.json').read_text())
snapshots[current['effective_from']] = [m['ticker'] for m in current['members']]
assert all(len(members) == len(set(members)) == 30 for members in snapshots.values())
snapshot_dates = sorted(snapshots)
downloaded = json.loads((archive / 'download_manifest.json').read_text())
assert set(downloaded) == set(symbols) and all('error' not in m for m in downloaded.values())
price_meta = json.loads((archive / 'additional_prices_manifest.json').read_text())
frames = {}
capitals = {}
audits = {}
fields_price = ['Date', 'Open', 'High', 'Low', 'Close', 'Volume']
with (root / 'prices/VNINDEX.csv').open(encoding='utf-8-sig') as stream:
    calendar = sorted(r['Date'] for r in csv.DictReader(stream))
previous_session = dict(zip(calendar[1:], calendar[:-1]))
for symbol in symbols:
    target = root / 'prices' / f'{symbol}.csv'
    if target.exists():
        with target.open(encoding='utf-8-sig') as stream:
            rows = list(csv.DictReader(stream))
    elif (archive / f'{symbol}_price.csv').exists():
        with (archive / f'{symbol}_price.csv').open() as stream:
            rows = list(csv.DictReader(stream))
        for row in rows:
            row.update(Source='nmquan', PriceUnit='VND (provider adjustment unverified)')
    else:
        payload = json.loads(gzip.decompress((archive / f'{symbol}_vnd_prices_raw.json.gz').read_bytes()))
        assert payload['totalElements'] == len(payload['data'])
        rows = []
        bad = []
        for item in payload['data']:
            assert item['code'] == symbol
            day = item['date']
            if not '2006-01-01' <= day <= '2026-10-28':
                continue
            values = [float(item[k]) * 1000 for k in ['open', 'high', 'low', 'close']] + [float(item['nmVolume'])]
            o, h, l, c, volume = values
            if (date.fromisoformat(day).weekday() > 4 or not all(math.isfinite(v) for v in values)
                    or min(values[:4]) <= 0 or volume < 0 or h < max(o, l, c) or l > min(o, h, c)):
                bad.append(day)
                continue
            rows.append(dict(zip(fields_price, [day, *values]), Source='VNDIRECT stock_prices (unadjusted OHLC x1000)', PriceUnit='VND'))
        rows.sort(key=lambda r: r['Date'])
        (archive / f'{symbol}_vnd_price_audit.json').write_text(json.dumps({'quarantined_dates': bad, 'unit_conversion': 'OHLC in thousand VND multiplied by 1000; nmVolume in shares; not adjusted fields'}))
    assert rows and len({r['Date'] for r in rows}) == len(rows)
    rows.sort(key=lambda r: r['Date'])
    frames[symbol] = rows
    dates = {r['Date'] for r in rows}
    payload = json.loads(gzip.decompress((archive / f'{symbol}.json.gz').read_bytes()))
    by_day = defaultdict(set)
    for item in payload['data']:
        assert item['code'] == symbol and item['ratioCode'] == 'MARKETCAP'
        value = float(item['value'])
        day = item['reportDate']
        if day in dates and math.isfinite(value) and value > 0:
            by_day[day].add(value)
    conflicts = [day for day, values in by_day.items() if len(values) > 1]
    capitals[symbol] = {day: next(iter(values)) for day, values in by_day.items() if len(values) == 1}
    valid_dates = sorted(capitals[symbol])
    audits[symbol] = dict(price_rows=len(rows), first_price=rows[0]['Date'], last_price=rows[-1]['Date'],
        provider_capital_rows=len(payload['data']), matched_capital_rows=len(valid_dates),
        first_capital=valid_dates[0] if valid_dates else None, last_capital=valid_dates[-1] if valid_dates else None,
        conflicting_capital_dates=conflicts, capital_observations_not_on_valid_price_date=len(payload['data'])-len(by_day),
        missing_price_capital_days=len(rows)-len(valid_dates))

# Denominator is explicitly the observed tracked union, never the official index weight.
by_date = defaultdict(dict)
for symbol, values in capitals.items():
    for day, value in values.items():
        by_date[day][symbol] = value
stats = {}
for day, values in by_date.items():
    ranked = sorted(values, key=lambda s: (-values[s], s))
    total = sum(values.values())
    for symbol in ranked:
        stats[day, symbol] = (values[symbol] / total, 1 + sum(v > values[symbol] for v in values.values()), len(values))
extra = ['MarketCapVND', 'MarketCapSource', 'MarketCapDataStart', 'MarketCapDataEnd', 'MarketCapLag1VND',
         'TrackedUnionCapShare', 'TrackedUnionCapRank', 'TrackedUnionObservedCount', 'TrackedUnionCapShareLag1',
         'VN30MemberOnDate', 'VN30MembershipEvidence', 'VN30RawCapShare']
for symbol, rows in frames.items():
    fields = list(dict.fromkeys([*rows[0].keys(), *extra]))
    for name in ['DataStart', 'DataEnd', 'UniverseBasis', 'HistoricalMarketCapAvailable']:
        if name not in fields:
            fields.append(name)
    for row in rows:
        day = row['Date']
        cap = capitals[symbol].get(day)
        lag = previous_session.get(day)
        share, rank, count = stats.get((day, symbol), ('', '', ''))
        index = bisect.bisect_right(snapshot_dates, day) - 1
        member, evidence, index_share = '', 'UNKNOWN (historical roster not verified)', ''
        if day < '2012-02-06':
            member, evidence = False, 'INDEX_NOT_LAUNCHED'
        elif index >= 0:
            members = snapshots[snapshot_dates[index]]
            member = symbol in members
            evidence = 'SECONDARY_RECONSTRUCTION' if snapshot_dates[index] != current['effective_from'] else 'CURRENT_SOURCE_CORROBORATED'
            if member and cap is not None and all(s in by_date.get(day, {}) for s in members):
                index_share = cap / sum(by_date[day][s] for s in members)
        row.update(MarketCapVND=cap if cap is not None else '',
            MarketCapSource='VNDIRECT ratios MARKETCAP; provider-reported, unverified methodology' if cap is not None else '',
            MarketCapDataStart=audits[symbol]['first_capital'] or '', MarketCapDataEnd=audits[symbol]['last_capital'] or '',
            MarketCapLag1VND=capitals[symbol].get(lag, ''), TrackedUnionCapShare=share,
            TrackedUnionCapRank=rank, TrackedUnionObservedCount=count,
            TrackedUnionCapShareLag1=stats.get((lag, symbol), ('', '', ''))[0],
            VN30MemberOnDate=member, VN30MembershipEvidence=evidence, VN30RawCapShare=index_share,
            DataStart=rows[0]['Date'], DataEnd=rows[-1]['Date'],
            UniverseBasis='identified former/current VN30 member; keep history after exit; union completeness unverified',
            HistoricalMarketCapAvailable=cap is not None)
    path = root / 'prices' / f'{symbol}.csv'
    temporary = path.with_suffix('.tmp')
    with temporary.open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)
(archive / 'merge_audit.json').write_text(json.dumps(audits, indent=2))
coverage = []
for path in sorted((root / 'prices').glob('*.csv')):
    with path.open(encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    audit = audits.get(path.stem, {})
    coverage.append(dict(Ticker=path.stem, Source=rows[0]['Source'], FirstDate=rows[0]['Date'], LastDate=rows[-1]['Date'],
        Rows=len(rows), PriceUnit=rows[0]['PriceUnit'], File='prices/'+path.name,
        VN30CapitalScope=path.stem in symbols, CapitalFirstDate=audit.get('first_capital') or '',
        CapitalLastDate=audit.get('last_capital') or '', CapitalRows=audit.get('matched_capital_rows', 0)))
with (root / 'coverage.csv').open('w', newline='', encoding='utf-8-sig') as stream:
    writer = csv.DictWriter(stream, fieldnames=coverage[0].keys())
    writer.writeheader()
    writer.writerows(coverage)
readme = (root / 'README.md').read_text()
intro_end = readme.index('\n\n- VNINDEX.csv:')
intro_start = readme.index('Mở trực tiếp')
readme = readme[:intro_start] + f'Mở trực tiếp thư mục `prices/`: {len(coverage)} file CSV, mỗi mã một file. Giữ bộ giá VN100 đã tải và bổ sung các mã VN30 lịch sử. Tổng {sum(r["Rows"] for r in coverage):,} dòng. Vốn hóa chỉ bổ sung cho nhóm {len(symbols)} mã đã xác định từng thuộc VN30; chưa chứng nhận danh sách này bao trùm mọi thay đổi lịch sử.' + readme[intro_end:]
readme = readme.replace('HistoricalMarketCapAvailable=False nghĩa là chưa có vốn hóa lịch sử.', 'HistoricalMarketCapAvailable cho biết dòng đó có quan sát vốn hóa hay không.')
readme = readme.replace('Chưa có vốn hóa, số cổ phiếu lưu hành và free-float lịch sử, nên chưa có trọng số vốn hóa theo giai đoạn.', 'Đã bổ sung vốn hóa nhà cung cấp cho nhóm VN30 lịch sử theo phạm vi ở dưới. Chưa có số cổ phiếu lưu hành và free-float lịch sử để tái lập độc lập trọng số chỉ số.')
marker = '\n## Vốn hóa nhóm VN30 lịch sử\n'
if marker in readme:
    readme = readme[:readme.index(marker)]
readme += '''
## Vốn hóa nhóm VN30 lịch sử

Quy tắc: giữ mọi mã từng thuộc VN30 đã xác định; khi ra rổ vẫn giữ dữ liệu, mã mới vào bổ sung khi thu thập. 76 mã trong archive/vn30_capital/universe.json; nguồn đối chiếu ghi trong file đó. Danh sách chưa chứng nhận hoàn chỉnh, không tự động suy đoán các thay đổi tương lai.

- MarketCapVND: vốn hóa theo ngày do VNDIRECT báo cáo, đơn vị VND, API https://api-finfo.vndirect.com.vn/v4/ratios?q=code:{Ticker}~ratioCode:MARKETCAP&size=10000 . Không tính lại bằng số cổ phiếu hiện tại. Dữ liệu nhiều mã bắt đầu 2017-12-15, không đủ từ 2006. Trống nghĩa là không có quan sát hợp lệ tại ngày đó.
- MarketCapDataStart/End: phạm vi vốn hóa thực tế sau khi ghép theo ngày có giá hợp lệ. Không ghép các bản ghi vốn hóa sau khi lịch giá của một mã đã kết thúc; ví dụ PVF có bản ghi ratio 2017–2024 nhưng lịch giá tải được kết thúc 2013, nên vốn hóa PVF để trống. Phương pháp và danh tính doanh nghiệp qua sáp nhập/niêm yết lại chưa được xác minh độc lập.
- TrackedUnionCapShare/Rank/ObservedCount: tỷ trọng (0–1), hạng vốn hóa, và số mã có quan sát trong nhóm theo dõi ngày đó. Mẫu số chỉ gồm các mã có vốn hóa hợp lệ; thiếu mã làm mẫu số thay đổi. KHÔNG phải tỷ trọng toàn HOSE hay trọng số chính thức VNINDEX/VN30.
- MarketCapLag1VND và TrackedUnionCapShareLag1: lấy đúng phiên VNINDEX trước đó, không forward-fill qua các phiên thiếu. Dự báo trước phiên t nên dùng dữ liệu trễ thay vì vốn hóa cuối phiên t.
- VN30MemberOnDate: trước khi VN30 ra mắt=False; 2012–trước 2019-02-11 để trống vì chưa xác minh rổ theo từng đợt. Từ 2019-02-11 dùng tái dựng của nguồn thứ cấp và snapshot mới nhất có hiệu lực, không phải dữ liệu HOSE lịch sử đã chứng nhận. VN30MembershipEvidence ghi mức xác minh. Blank KHÔNG đồng nghĩa False. Chưa có ngày công bố cho mọi sự kiện nên chưa chứng nhận point-in-time cho backtest.
- VN30RawCapShare: chỉ tính cho thành viên theo snapshot khi đủ vốn hóa của 30 mã. Tỷ trọng vốn hóa THÔ, chưa điều chỉnh free-float/giới hạn tỷ trọng/ngành; không phải trọng số VN30 chính thức.
- Một số mã cũ (FLC/HVG/PVF/ROS) dùng lịch giá VNDIRECT stock_prices khi nmquan không có; dùng OHLC gốc x1000 sang VND, Volume=nmVolume. Không nối nguồn giá khác nhau trong một mã. Nguồn này có thể thiếu lịch sử đầu niêm yết; xem DataStart và coverage.csv. Có phiên volume=0, không mặc định là giao dịch thực hiện được.
- Nguồn vốn hóa là số liệu lịch sử do nhà cung cấp hiện trả về, chưa xác minh lịch sử sửa đổi/publication time. Chưa chứng nhận là dữ liệu point-in-time.

archive/vn30_capital/ giữ phản hồi gốc nén, manifest tải, danh sách nguồn, và merge_audit.json. File giá mỗi mã vẫn duy nhất trong prices/; dữ liệu gốc là bằng chứng để kiểm tra, không phải bản CSV train thứ hai.
'''
(root / 'README.md').write_text(readme)
paths = sorted(p for p in root.rglob('*') if p.is_file() and p.name not in ['SHA256SUMS.txt', '.lock'])
(root / 'SHA256SUMS.txt').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(root).as_posix()+'\n' for p in paths))
print(json.dumps(dict(price_files=len(coverage), capital_scope=len(symbols), symbols_with_capital=sum(bool(a['matched_capital_rows']) for a in audits.values()), capital_rows=sum(a['matched_capital_rows'] for a in audits.values()), VIC=audits['VIC'], unavailable_capital=[s for s,a in audits.items() if not a['matched_capital_rows']]), indent=2))

"""Create an offline presentation snapshot from repository data and model evidence."""
import ast
import hashlib
import gzip
import json
from pathlib import Path
import numpy as np
import pandas as pd
import onnxruntime as ort

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
OUTPUT = Path(__file__).parent / 'snapshot.json.gz'
reports = {
    20: PROJECT / 'ml/reports/vnindex_super_ensemble_20261107/champion_predictions_2022_2026.csv',
    60: PROJECT / 'ml/reports/vnindex_t60_t120_ultra_20261111/champion_predictions_t60_2022_2026.csv',
    120: PROJECT / 'ml/reports/vnindex_t60_t120_ultra_20261111/champion_predictions_t120_2022_2026.csv',
}
evidence = {h: pd.read_csv(p).set_index('Date') for h, p in reports.items()}
common = set.intersection(*(set(frame.index) for frame in evidence.values()))
session = max(common)
frames = {}
history = {}
prices = []
for path in sorted((PROJECT / 'ml/data/prepared_market_20261031/prices').glob('*.csv')):
    frame = pd.read_csv(path, parse_dates=['Date']).set_index('Date').sort_index().loc[:session]
    if frame.empty:
        continue
    frame['valid'] = (frame.Close > 0) & (frame.Volume > 0) & (frame.Close.pct_change(fill_method=None).abs().fillna(0) <= .2)
    frames[path.stem] = frame
    tail = frame.tail(700)
    history[path.stem] = [dict(date=str(day.date()), open=float(row.Open), high=float(row.High), low=float(row.Low), close=float(row.Close), volume=float(row.Volume), volumeM=float(row.Volume)/1e6) for day, row in tail.iterrows()]
    if frame.iloc[-1].AssetType == 'STOCK':
        last, previous = frame.iloc[-1], frame.iloc[-2] if len(frame) > 1 else frame.iloc[-1]
        prices.append(dict(ticker=path.stem, name=path.stem, assetClass='STOCK', price=float(last.Close), tradeDate=str(frame.index[-1].date()), updatedAt=str(frame.index[-1].date()), changeRatio=float((last.Close/previous.Close-1)*100), simulationAvailable=False))

market = frames['VNINDEX']
last = market.iloc[-1]
summary = dict(latestDate=session, currentPoints=float(last.Close), changePoints=float(last.Close-market.Close.iloc[-2]), changePercent=float((last.Close/market.Close.iloc[-2]-1)*100), high52w=float(market.High.tail(252).max()), low52w=float(market.Low.tail(252).min()), avgVolume20=float(market.Volume.tail(20).mean()), latestVolume=float(last.Volume), ma20=float(market.Close.tail(20).mean()), ma50=float(market.Close.tail(50).mean()), history=history['VNINDEX'], source='LOCAL_HISTORICAL_DEMO')
predictions = {}
for horizon, frame in evidence.items():
    row = frame.loc[session]
    scores = [float(row[key]) for key in ['score_bear', 'score_sideway', 'score_bull']]
    predictions[str(horizon)] = dict(available=True, status='READY', session=session, modelId=f'historical_champion_t{horizon}', classScores=scores, netScore=scores[2]-scores[0], emaReset=False, bundleSha256=hashlib.sha256(reports[horizon].read_bytes()).hexdigest())

# Reuse the exact feature function without importing training-only dependencies.
source = ast.parse((PROJECT / 'ml/train_stock_direction_v2.py').read_text(encoding='utf8'))
selected = [node for node in source.body if isinstance(node, ast.FunctionDef) and node.name in ['optional', 'panel_from']]
contract_dir = PROJECT / 'backend/src/main/resources/stock-forecast-universal'
contract = json.loads((contract_dir / 'contract.json').read_text(encoding='utf8'))
scope = dict(np=np, pd=pd, FEATURES=contract['features'])
exec(compile(ast.Module(body=selected, type_ignores=[]), '<repository feature functions>', 'exec'), scope)
panel, _ = scope['panel_from'](frames, [p['ticker'] for p in prices])
latest = panel.loc[panel.date.eq(pd.Timestamp(session))]
models = []
stock_forecasts = {}
for model in contract['models']:
    identifier = model['id']
    name = {'logistic':'Logistic', 'catboost':'CatBoost', 'rbf':'RBF xấp xỉ'}[identifier]
    runtime = ort.InferenceSession(str(contract_dir / model['file']), providers=['CPUExecutionProvider'])
    outputs = runtime.run(None, {runtime.get_inputs()[0].name: latest[contract['features']].to_numpy(np.float32)})
    scores = next(value for value in outputs if isinstance(value, np.ndarray) and value.ndim == 2 and value.shape[1] == 2)[:, 1]
    models.append(dict(id=identifier, name=name, horizon='20 phiên', available=True, asOf=session, dataMode='Snapshot lịch sử demo'))
    for (_, row), score in zip(latest.iterrows(), scores):
        ticker = row.ticker
        stock_forecasts[f'{identifier}:{ticker}'] = dict(ticker=ticker, modelId=identifier, modelName=name, direction='UP' if score >= .55 else 'DOWN' if score <= .45 else 'UNCLEAR', upScore=float(score), asOf=session, horizonSessions=20, coverage='TRAINING_UNIVERSE' if ticker in model.get('trainingTickers', []) else 'UNSEEN_SYMBOL', historySessions=len(frames[ticker]), evaluation=model['evaluation'], dataSource='Snapshot CSV trong repo', notice='Kết quả suy luận ONNX trên dữ liệu mẫu lịch sử dùng trình diễn giao diện.')
universes = {}
for group in ['VN100','VN30']:
    raw = json.loads((PROJECT / f'backend/src/main/resources/market-universe/{group.lower()}-20261026.json').read_text(encoding='utf8'))
    tickers = raw.get('tickers', raw.get('members', []))
    universes[group] = [dict(universe=group, ticker=value if isinstance(value,str) else value['ticker'], as_of=raw['as_of'], source_url=raw['source_url'], verification=raw['verification'], latest_date=session) for value in tickers]
payload = dict(session=session, summary=summary, prices=prices, history=history, predictions=predictions, models=models, stockForecasts=stock_forecasts, universes=universes,
               provenance=dict(priceSource='ml/data/prepared_market_20261031/prices', indexForecastSources={str(h):str(p.relative_to(PROJECT)) for h,p in reports.items()}, stockModelSource='backend/src/main/resources/stock-forecast-universal', membershipNote='Snapshot danh mục 26/10/2026 được giữ làm danh sách trình diễn, chưa chứng nhận thành viên tại ngày lịch sử.'))
OUTPUT.write_bytes(gzip.compress(json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(',',':')).encode('utf8'), mtime=0))
print(json.dumps(dict(session=session, stocks=len(prices), stockForecasts=len(stock_forecasts), universeSizes={k:len(v) for k,v in universes.items()}, bytes=OUTPUT.stat().st_size)))

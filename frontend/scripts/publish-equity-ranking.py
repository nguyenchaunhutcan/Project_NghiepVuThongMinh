"""Publish an immutable paper forecast for UI reference; never export private portfolio data."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
source = root / 'ml/artifacts/equity_paper_20261023_v3/forecast.json'
raw = source.read_bytes()
forecast = json.loads(raw)
assert forecast['status'] == 'PAPER_RESEARCH_NOT_APPROVED'
assert forecast['production_eligible'] is False
assert forecast['order_creation_allowed'] is False
assert forecast['market_regime_changed'] is False
assert hashlib.sha256((source.parent / 'ranking.onnx').read_bytes()).hexdigest() == forecast['model_sha256']
etfs = {'E1VFVN30', 'FUEVFVND', 'FUEVN100'}
output = {key: forecast[key] for key in (
    'schema_version', 'status', 'issued_at', 'feature_date', 'horizon',
    'model_sha256', 'snapshot_sha256', 'production_eligible', 'order_creation_allowed', 'score_semantics')}
output['forecast_sha256'] = hashlib.sha256(raw).hexdigest()
output['predictions'] = [dict(p, asset_type='ETF' if p['ticker'] in etfs else 'STOCK') for p in forecast['predictions']]
target = root / 'frontend/public/data/equity-ranking.json'
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(f'Published {len(output["predictions"])} reference scores dated {output["feature_date"]}')

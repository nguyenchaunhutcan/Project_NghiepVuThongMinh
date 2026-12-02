"""Checksum-verified OFFLINE research preview. Never writes orders or live model paths."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import numpy as np
import onnxruntime as ort
from equity_data import ETFS, digest, load_snapshot, save_json
from equity_research import FEATURES, make_panel


def preview(candidate, snapshot, output):
    candidate, output = Path(candidate), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    contract = json.loads((candidate / 'contract.json').read_text())
    if contract['features'] != FEATURES or contract['horizon'] != 20:
        raise ValueError('Unsupported feature contract')
    frames, _ = load_snapshot(snapshot)
    panel, _, _ = make_panel(frames)
    latest = panel.date.max()
    latest_rows = panel.loc[panel.date.eq(latest)].copy()
    predictions = []
    for item in contract['models']:
        group = item['group']
        if group not in ['pooled', 'stocks', 'etf']:
            raise ValueError('Invalid model group')
        path = candidate / f'{group}.onnx'
        if digest(path) != item['sha256']:
            raise ValueError(f'Model checksum mismatch: {group}')
        rows = latest_rows if group == 'pooled' else latest_rows.loc[latest_rows.is_etf.eq(float(group == 'etf'))]
        if rows.empty:
            continue
        session = ort.InferenceSession(str(path), providers=['CPUExecutionProvider'])
        values = np.asarray(session.run(None, {item['input_name']: rows[FEATURES].to_numpy(dtype=np.float32)})[0]).reshape(-1)
        if not np.isfinite(values).all():
            raise ValueError('Nonfinite prediction')
        for ticker, value in zip(rows.ticker, values):
            predictions.append(dict(ticker=ticker, asset_type='ETF' if ticker in ETFS else 'STOCK',
                                    research_excess_return_score=float(value)))
    record = dict(mode='OFFLINE_RESEARCH_PREVIEW_NOT_A_LIVE_RECOMMENDATION', production_eligible=False,
        issued_at=datetime.now(timezone.utc).isoformat(), feature_date=str(latest.date()), horizon=20,
        snapshot_sha256=digest(Path(snapshot) / 'manifest.json'), contract_sha256=digest(candidate / 'contract.json'),
        probability_output=False, order_creation_allowed=False,
        notes=['Feature date does not imply a prediction was published on that date',
               'No independent quality approval; do not interpret as reliable expected profit'],
        predictions=sorted(predictions, key=lambda x: -x['research_excess_return_score']))
    save_json(output / 'preview.json', record)
    print('Offline preview:', len(predictions), 'securities, feature date', record['feature_date'])


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--candidate', type=Path, required=True)
    p.add_argument('--snapshot', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    preview(a.candidate, a.snapshot, a.output)

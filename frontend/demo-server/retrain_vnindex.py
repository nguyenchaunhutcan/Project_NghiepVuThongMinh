"""Train and run the local VNINDEX Logistic model using closed market sessions."""
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = Path(__file__).resolve().parent / '.trained'
SEED = ROOT / 'backend/src/main/resources/models/shock/market_seed.json'


def market_series(summary):
    seed = json.loads(SEED.read_text(encoding='utf-8'))['index']
    updated = summary.get('history') or []
    session = pd.Timestamp(summary['latestDate'])
    prices = pd.DataFrame(seed + updated)
    prices['date'] = pd.to_datetime(prices['date'], errors='raise')
    prices['close'] = pd.to_numeric(prices['close'], errors='raise')
    close = prices.drop_duplicates('date', keep='last').set_index('date')['close'].sort_index().loc[:session]
    if close.empty or close.index[-1] != session:
        raise ValueError('Lịch sử VNINDEX chưa có giá đóng cửa của phiên mới nhất.')
    if not np.isfinite(close).all() or (close <= 0).any():
        raise ValueError('Lịch sử VNINDEX có giá đóng cửa không hợp lệ.')
    return close


def input_features(log_close):
    returns = log_close.diff()
    features = {}
    for period in (5, 20, 60):
        features[f'return_{period}'] = log_close.diff(period)
        features[f'volatility_{period}'] = returns.rolling(period).std()
        features[f'trend_{period}'] = log_close - log_close.rolling(period).mean()
    return pd.DataFrame(features)


def train_model(close, horizon, path):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    log_close = np.log(close)
    features = input_features(log_close)
    future = log_close.shift(-horizon) - log_close
    band = log_close.diff().rolling(20).std() * np.sqrt(horizon)
    labels = pd.Series(np.select([future < -band, future > band], [0, 2], default=1), index=close.index)
    ready = future.notna() & band.notna() & features.notna().all(axis=1)
    if ready.sum() < 120 or labels[ready].nunique() != 3:
        raise ValueError('Chưa đủ mẫu đã có kết quả thực tế và đủ cả ba lớp để huấn luyện.')
    x = features.loc[ready].to_numpy()
    scaler = StandardScaler().fit(x)
    model = LogisticRegression(max_iter=1000).fit(scaler.transform(x), labels[ready])
    if max(model.n_iter_) >= model.max_iter:
        raise ValueError('Huấn luyện chưa hội tụ. Mô hình trước đó vẫn được giữ.')

    info = {
        'trainedAt': datetime.now(timezone.utc).isoformat(),
        'dataSession': close.index[-1].date().isoformat(),
        'samples': len(x),
        'modelId': f'local_logistic_t{horizon}',
    }
    artifact = {
        'info': info, 'mean': scaler.mean_.tolist(), 'scale': scaler.scale_.tolist(),
        'weights': model.coef_.tolist(), 'bias': model.intercept_.tolist(),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, encoding='utf-8', delete=False) as temp:
        temporary = Path(temp.name)
        json.dump(artifact, temp, allow_nan=False)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return info


def predict(close, path):
    artifact = json.loads(path.read_text(encoding='utf-8'))
    info = artifact['info']
    session = close.index[-1].date().isoformat()
    if session < info['dataSession']:
        raise ValueError('Nguồn giá đang trả phiên cũ hơn phiên dùng để huấn luyện.')
    features = input_features(np.log(close)).iloc[-1].to_numpy()
    values = (features - artifact['mean']) / artifact['scale']
    logits = np.asarray(artifact['weights']) @ values + artifact['bias']
    scores = np.exp(logits - np.max(logits))
    scores /= scores.sum()
    return {
        'available': True, 'status': 'READY', 'session': session,
        'modelId': info['modelId'], 'classScores': scores.tolist(),
        'netScore': float(scores[2] - scores[0]), 'emaReset': False,
        'bundleSha256': None, 'trainedAt': info['trainedAt'],
    }


if __name__ == '__main__':
    try:
        payload = json.load(sys.stdin)
        horizon = payload['horizon']
        if horizon not in (20, 60, 120):
            raise ValueError('Kỳ hạn không hợp lệ.')
        path = MODEL_DIR / f'vnindex-t{horizon}.json'
        close = market_series(payload['summary'])
        operation = train_model(close, horizon, path) if payload['train'] else predict(close, path)
        print(json.dumps({'data': operation}, allow_nan=False))
    except Exception as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False))
        sys.exit(1)

"""Local inference using the packaged web models and current public market bars."""
import ast
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
import onnxruntime as ort

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / 'backend/src/main/resources/models/shock'
SOURCE = ROOT / 'backend/src/main/java/com/equifolio/optimizer'


def stock_prediction(payload):
    contract_dir = ROOT / 'backend/src/main/resources/stock-forecast-universal'
    contract = json.loads((contract_dir / 'contract.json').read_text(encoding='utf8'))
    frames = {}
    for ticker, bars in [(payload['ticker'], payload['stock']), ('VNINDEX', payload['summary']['history']), ('VN30', payload.get('vn30', []))]:
        frame = pd.DataFrame(bars)
        if frame.empty:
            frame = pd.DataFrame(columns=['date', 'close', 'volume'])
        frame['Date'] = pd.to_datetime(frame['date'])
        frame['Close'] = pd.to_numeric(frame['close'])
        volume = frame['volume'] if 'volume' in frame else pd.to_numeric(frame.get('volumeM', 0)) * 1e6
        frame['Volume'] = pd.to_numeric(volume)
        frame = frame.set_index('Date').sort_index()
        frame['valid'] = (frame.Close > 0) & (frame.Volume > 0) & (frame.Close.pct_change(fill_method=None).abs().fillna(0) <= .2)
        frames[ticker] = frame
    tree = ast.parse((ROOT / 'ml/train_stock_direction_v2.py').read_text(encoding='utf8'))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in ['optional', 'panel_from']]
    scope = dict(np=np, pd=pd, FEATURES=contract['features'])
    exec(compile(ast.Module(body=functions, type_ignores=[]), '<repository features>', 'exec'), scope)
    panel, _ = scope['panel_from'](frames, [payload['ticker']])
    latest = panel.loc[panel.date.eq(pd.Timestamp(payload['summary']['latestDate']))]
    if latest.empty:
        raise ValueError('Chưa đủ 61 phiên liên tiếp hợp lệ tại phiên hiện tại.')
    meta = next(model for model in contract['models'] if model['id'] == payload['model'])
    session = ort.InferenceSession(str(contract_dir / meta['file']), providers=['CPUExecutionProvider'])
    outputs = session.run(None, {session.get_inputs()[0].name: latest[contract['features']].to_numpy(np.float32)})
    score = float(next(value for value in outputs if isinstance(value, np.ndarray) and value.ndim == 2 and value.shape[1] == 2)[0, 1])
    ticker = payload['ticker']
    return dict(ticker=ticker, modelId=meta['id'], modelName={'logistic':'Logistic','catboost':'CatBoost','rbf':'RBF xấp xỉ'}[meta['id']], direction='UP' if score>=.55 else 'DOWN' if score<=.45 else 'UNCLEAR', upScore=score, asOf=payload['summary']['latestDate'], horizonSessions=20, coverage='TRAINING_UNIVERSE' if ticker in meta.get('trainingTickers',[]) else 'UNSEEN_SYMBOL', historySessions=len(frames[ticker]), evaluation=meta['evaluation'], dataSource='Dữ liệu theo phiên từ website, suy luận ONNX local', notice='Model ONNX trong repo chạy trên lịch sử vừa cập nhật. Điểm model chưa hiệu chuẩn thành xác suất.')


def index_prediction(payload):
    horizon = payload['horizon']
    model_file = 'shock_regime.onnx' if horizon == 20 else f'regime_t{horizon}.onnx'
    contract_file = 'contract.json' if horizon == 20 else f'regime_t{horizon}.json'
    contract = json.loads((BUNDLE / contract_file).read_text(encoding='utf8'))
    seed = json.loads((BUNDLE / 'market_seed.json').read_text(encoding='utf8'))
    histories = {}
    for key, incoming in [('index', payload['summary']['history']), ('etf', payload['etf'])]:
        original = seed[key]
        cutoff = original[-1]['date']
        rows = original + [dict(row, volume=row.get('volume', row.get('volumeM',0)*1e6)) for row in incoming if row['date'] > cutoff]
        histories[key] = sorted(rows, key=lambda row: row['date'])
    current = payload['summary']['latestDate']
    if histories['index'][-1]['date'] != current or histories['etf'][-1]['date'] != current:
        raise ValueError('Chưa đủ dữ liệu cùng phiên cho VNINDEX và ETF.')
    if sum(row['date'] > contract['boundary'] for row in histories['index']) >= 63:
        raise ValueError('Model đã vượt cửa sổ 63 phiên sau refit. Cần cập nhật model.')
    java_files = [SOURCE/'CloseFeatures.java', SOURCE/'ShockFeatures.java', Path(__file__).with_name('DemoFeatureBridge.java')]
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in java_files)).hexdigest()[:16]
    classes = Path(tempfile.gettempdir()) / ('vnx-demo-java-' + digest)
    if not (classes/'com/equifolio/optimizer/DemoFeatureBridge.class').exists():
        classes.mkdir(exist_ok=True)
        subprocess.run(['javac','-encoding','UTF-8','-d',str(classes),*[str(path.relative_to(ROOT)) for path in java_files]],cwd=ROOT,check=True,capture_output=True)
    with tempfile.TemporaryDirectory(prefix='vnx-live-input-') as directory:
        paths = []
        for key in ['index','etf']:
            path = Path(directory)/(key+'.csv')
            path.write_text('\n'.join(','.join(str(row[name]) if row.get(name) is not None else 'NaN' for name in ['date','close','open','high','low','volume']) for row in histories[key]),encoding='utf8')
            paths.append(str(path))
        result = subprocess.run(['java','-cp',str(classes),'com.equifolio.optimizer.DemoFeatureBridge',*paths,','.join(contract['features'])],check=True,capture_output=True,text=True)
    features = json.loads(result.stdout)
    runtime = ort.InferenceSession(str(BUNDLE/model_file),providers=['CPUExecutionProvider'])
    bundle_hash = hashlib.sha256((BUNDLE/model_file).read_bytes()+(BUNDLE/contract_file).read_bytes()).hexdigest()
    if horizon == 20:
        cache_path = classes / 'last-ema.json'
        prior = json.loads(cache_path.read_text()) if cache_path.exists() else {}
        contiguous = prior.get('session') == features['previousSession'] and prior.get('hash') == bundle_hash
        inputs = dict(features=np.array([features['features']],np.float64),horizon_sigma=np.array([features['sigma']],np.float64),parameters=np.array(contract['parameters'],np.float64),previous_ema=np.array([prior['ema'] if contiguous else [0.,0.,0.]],np.float64),contiguous=np.array(contiguous))
        scores, ema = runtime.run(['class_scores','ema'], inputs)
        scores = scores[0].tolist()
        cache_path.write_text(json.dumps(dict(session=current,hash=bundle_hash,ema=ema[0].tolist())))
    else:
        outputs = runtime.run(None, {'input':np.array([features['features']],np.float32)})
        scores = next(value for value in outputs if isinstance(value,np.ndarray) and value.ndim == 2 and value.shape[1] == 3)[0].astype(float)
        scores = (scores/scores.sum()).tolist()
    return dict(available=True,status='READY',session=current,modelId=f'local_web_onnx_t{horizon}',classScores=scores,netScore=scores[2]-scores[0],emaReset=horizon==20 and not contiguous,bundleSha256=bundle_hash)


try:
    payload = json.load(sys.stdin)
    result = stock_prediction(payload) if 'ticker' in payload else index_prediction(payload)
    print(json.dumps(dict(data=result),allow_nan=False))
except Exception as error:
    message = 'Chưa tính được đặc trưng. Kiểm tra Java và dữ liệu đầu vào.' if isinstance(error,subprocess.CalledProcessError) else str(error)
    print(json.dumps(dict(error=message),ensure_ascii=True))
    sys.exit(1)

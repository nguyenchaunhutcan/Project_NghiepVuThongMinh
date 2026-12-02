"""ONNX-only inference; no pandas, sklearn or training data required on server."""
from __future__ import annotations
import argparse
from datetime import date
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import onnxruntime as ort


class Forecaster:
    def __init__(self, horizon: int, root=None):
        if horizon not in (20, 60, 120):
            raise ValueError('horizon must be 20, 60 or 120 trading sessions')
        root = Path(root) if root else Path(__file__).resolve().parent
        folder = root / 'models' / f'T{horizon}'
        self.contract = json.loads((folder/'contract.json').read_text(encoding='utf-8'))
        self.sha = hashlib.sha256((folder/'model.onnx').read_bytes()).hexdigest()
        if self.sha != self.contract['model_sha256']:
            raise ValueError('ONNX checksum does not match contract')
        self.horizon = horizon
        self.columns = self.contract['inputs']['features']['order']
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(folder/'model.onnx'), sess_options=options, providers=['CPUExecutionProvider'])

    def predict(self, payload, state=None):
        """Return (result, next_state). Persist state separately for each horizon.

        Caller supplies the immediately preceding VNINDEX trading session date.
        Repeated identical requests are idempotent; serialize updates per model.
        """
        current = date.fromisoformat(payload['date']).isoformat()
        previous = payload.get('previous_trading_date')
        if previous is not None:
            previous = date.fromisoformat(previous).isoformat()
            if previous >= current:
                raise ValueError('previous_trading_date must precede date')
        features = payload['features']
        if set(features) != set(self.columns):
            raise ValueError(f'feature keys mismatch: missing={sorted(set(self.columns)-set(features))}, extra={sorted(set(features)-set(self.columns))}')
        values = []
        for name in self.columns:
            value = features[name]
            if value is None:
                values.append(float('nan'))
            elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f'feature {name} must be a finite number or null')
            else:
                values.append(float(value))
        sigma = payload['horizon_sigma']
        if isinstance(sigma, bool) or not isinstance(sigma,(int,float)) or not math.isfinite(sigma) or sigma <= 0:
            raise ValueError('horizon_sigma must be finite and positive')
        if all(math.isnan(v) for v in values):
            raise ValueError('all input features are missing')
        payload_sha = hashlib.sha256(json.dumps(payload,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()
        ema = np.full((1,3),1/3,dtype=np.float64)
        contiguous = False
        if state is not None:
            if state['model_sha256'] != self.sha or state['horizon_sessions'] != self.horizon:
                raise ValueError('state belongs to another model version or horizon; reset explicitly')
            if state['date'] > current:
                raise ValueError('out-of-order session')
            if state['date'] == current:
                if state['payload_sha256'] != payload_sha:
                    raise ValueError('same session has different inputs; use explicit cold replay')
                return state['result'], state
            ema = np.asarray(state['ema'],dtype=np.float64).reshape(1,3)
            if not np.isfinite(ema).all() or np.any(ema < 0) or not np.isclose(ema.sum(),1):
                raise ValueError('invalid EMA state')
            contiguous = state['date'] == previous
        outputs = self.session.run(None,dict(features=np.asarray([values],dtype=np.float64),horizon_sigma=np.asarray([sigma],dtype=np.float64),previous_ema=ema,contiguous=np.array(contiguous,dtype=bool)))
        out = dict(zip([v.name for v in self.session.get_outputs()],outputs))
        scores = out['class_scores'][0]
        if not np.isfinite(scores).all() or not np.isclose(scores.sum(),1):
            raise RuntimeError('invalid ONNX output')
        result = dict(date=current,horizon_sessions=self.horizon,prediction=int(out['prediction'][0]),signal=int(out['signal'][0]),class_scores=dict(zip(['bear','sideway','bull'],scores.tolist())),cold_start=not contiguous,model_sha256=self.sha)
        next_state = dict(model_sha256=self.sha,horizon_sessions=self.horizon,date=current,ema=out['ema'][0].tolist(),payload_sha256=payload_sha,result=result)
        return result,next_state


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--horizon',type=int,required=True,choices=[20,60,120])
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--state',type=Path,help='Persistent state JSON; use a different path per horizon')
    args = parser.parse_args()
    model = Forecaster(args.horizon)
    payload = json.loads(args.input.read_text(encoding='utf-8'))
    state = json.loads(args.state.read_text(encoding='utf-8')) if args.state and args.state.exists() else None
    result,next_state = model.predict(payload,state)
    if args.state:
        args.state.parent.mkdir(parents=True,exist_ok=True)
        temporary = args.state.with_suffix(args.state.suffix+'.tmp')
        temporary.write_text(json.dumps(next_state,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        temporary.replace(args.state)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()

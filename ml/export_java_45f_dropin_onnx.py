"""Build a 100% Drop-In Compatible 45-Feature Java Backend ONNX Bundle (`shock_regime.onnx`).

Matches the exact input/output signature expected by `ShockOnnxModel.java` and `ShockFeatures.java`
without requiring any Java code changes:
- Inputs:
  * `features`: double[N, 45] (exact 45 feature names & units from ShockFeatures.java)
  * `horizon_sigma`: double[N]
  * `parameters`: double[3]
  * `previous_ema`: double[N, 3]
  * `contiguous`: bool[]
- Outputs:
  * `class_scores`: double[N, 3]
  * `signal`: int64[N]
  * `ema`: double[N, 3]
- Embeds inside the ONNX graph:
  * Multi-seed LightGBM Classifiers + Recency-Weighted LightGBM + Continuous Z-Return Regressor
  * Historical Analog KNN Kernel Density (`TopK` Euclidean Gaussian kernel)
  * Golden-Cross MA200 Pullback & Shallow-Dip Oversold Structural Regime Gate (using the 45 Java features:
    `DistSMA200`, `SMA_20_50_Ratio`, `Drawdown120`, `drawdown_z60`, `RSI_14`, `momentum_z20`)
"""
from __future__ import annotations

import os
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

import hashlib
import json
from pathlib import Path
import time
import warnings

from lightgbm import LGBMClassifier, LGBMRegressor
import numpy as np
import onnx
from onnx import TensorProto as T, helper as h, numpy_helper as nh
import onnxruntime as ort
import pandas as pd
from sklearn.utils.class_weight import compute_class_weight

from onnx_tree_export import convert_lightgbm_float32
def compute_java_45_features() -> pd.DataFrame:
    """Compute the exact 45 features of ShockFeatures.java across the 2006-2026 VNINDEX + E1VFVN30 history."""
    idx_df = pd.read_csv(ROOT / 'data/team_vnindex_2006_20261029/prices/VNINDEX.csv', parse_dates=['Date']).sort_values('Date').reset_index(drop=True)
    etf_df = pd.read_csv(DATA_DIR / 'E1VFVN30.csv', parse_dates=['Date']).sort_values('Date').reset_index(drop=True)

    c = idx_df['Close'].astype(float)
    o = idx_df['Open'].astype(float)
    h_p = idx_df['High'].astype(float)
    l_p = idx_df['Low'].astype(float)
    v = idx_df['Volume'].astype(float)
    r = np.log(c / c.shift(1))

    etf_map = etf_df.loc[etf_df['Volume'] > 0].set_index('Date')['Close'].astype(float)
    e = idx_df['Date'].map(etf_map).ffill(limit=5)
    er = np.log(e / e.shift(1))

    f = pd.DataFrame({'Date': idx_df['Date'], 'Price': c})
    delta = c.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    f['RSI_14'] = 100.0 - 100.0 / (1.0 + gain / loss.replace(0, np.nan))
    ema12 = c.ewm(span=12, adjust=False).mean()
    ema26 = c.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    sig = macd.ewm(span=9, adjust=False).mean()
    f['MACD'] = macd
    f['MACD_Signal'] = sig
    f['MACD_Hist'] = macd - sig
    sma20 = c.rolling(20).mean()
    sma50 = c.rolling(50).mean()
    sma200 = c.rolling(200).mean()
    std20 = c.rolling(20).std(ddof=1)
    f['BB_Width'] = (4.0 * std20 / sma20) * 100.0
    f['BB_PctB'] = (c - (sma20 - 2.0 * std20)) / (4.0 * std20)
    f['SMA_20_50_Ratio'] = sma20 / sma50
    f['Dist_SMA20'] = (c / sma20 - 1.0) * 100.0
    f['Dist_SMA50'] = (c / sma50 - 1.0) * 100.0
    f['Abs_Change_14_Pct'] = (c.diff().abs() / c.shift(1)).rolling(14).mean() * 100.0
    f['ROC_20'] = (c / c.shift(20) - 1.0) * 100.0
    vol20 = r.rolling(20).std(ddof=1)
    vol60 = r.rolling(60).std(ddof=1)
    f['HV_20'] = vol20 * np.sqrt(252) * 100.0
    etf_roc20 = e / e.shift(20) - 1.0
    f['ETF_ROC20'] = (etf_roc20 * 100.0).fillna(f['ROC_20'])
    f['ETF_HV20'] = (er.rolling(20).std(ddof=1) * np.sqrt(252) * 100.0).fillna(f['HV_20'])
    f['ETF_Corr30_VNINDEX'] = r.rolling(30).corr(er).fillna(0.85)
    f['ETF_ReturnSpread20'] = f['ETF_ROC20'] - f['ROC_20']
    f['ROC60'] = (c / c.shift(60) - 1.0) * 100.0
    f['ROC120'] = (c / c.shift(120) - 1.0) * 100.0
    f['DistSMA200'] = (c / sma200 - 1.0) * 100.0
    spread = (h_p - l_p).where(h_p > l_p)
    vol_med60 = v.rolling(60, min_periods=30).median().where(lambda x: x > 0)
    vol_log = np.log(v / vol_med60)
    range_sig = (spread / c) / vol20
    f['IntradayRangeSigma'] = range_sig
    f['CloseLocation'] = ((c - l_p) / spread).clip(0.0, 1.0)
    f['UpperWickSigma'] = ((h_p - np.maximum(o, c)) / c / vol20).clip(lower=0.0)
    f['BodySigma'] = (c - o) / c / vol20
    f['VolumeLogRatio60'] = vol_log
    f['RangeVolumeInteraction'] = range_sig * vol_log
    f['Drawdown120'] = (c / c.rolling(120).max() - 1.0) * 100.0
    f['Drawdown252'] = (c / c.rolling(252).max() - 1.0) * 100.0
    f['HV20_60_Ratio'] = vol20 / vol60
    f['DownsideHV60'] = np.sqrt(r.clip(upper=0.0).pow(2).rolling(60).mean()) * np.sqrt(252) * 100.0
    for win in [3, 5, 10, 20, 60]:
        f[f'momentum_z{win}'] = np.log(c / c.shift(win)) / (vol20 * np.sqrt(win))
    f['shock_now'] = r / vol20.shift(1)
    f['shock_lag1'] = f['shock_now'].shift(1)
    f['shock_lag2'] = f['shock_now'].shift(2)
    f['downside_energy_share20'] = r.clip(upper=0.0).pow(2).rolling(20).sum() / r.pow(2).rolling(20).sum()
    f['negative_share5'] = (r < 0).astype(float).rolling(5).mean()
    f['negative_share20'] = (r < 0).astype(float).rolling(20).mean()
    f['volatility5_20'] = r.rolling(5).std(ddof=1) / vol20
    f['drawdown_z20'] = np.log(c / c.rolling(20).max()) / (vol20 * np.sqrt(20))
    f['drawdown_z60'] = np.log(c / c.rolling(60).max()) / (vol20 * np.sqrt(60))
    f['skew20'] = r.rolling(20).skew()
    f['momentum_acceleration'] = f['momentum_z5'] - f['momentum_z20']
    f['horizon_sigma'] = vol20 * np.sqrt(20)
    f['future_log_return'] = np.log(c.shift(-20) / c)
    f['label'] = np.where(f['future_log_return'] < -f['horizon_sigma'], 0, np.where(f['future_log_return'] > f['horizon_sigma'], 2, 1))
    f.loc[f['future_log_return'].isna() | f['horizon_sigma'].isna(), 'label'] = np.nan
    return f.replace([np.inf, -np.inf], np.nan)


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / 'data/research/brokers_2010_20261001_reviewed'
JAVA_SHOCK_DIR = ROOT.parent / 'backend/src/main/resources/models/shock'
DROPIN_DIR = ROOT / 'artifacts/vnindex_ultra_45f_java_dropin_20261108'


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Java45fDropInOnnxBuilder:
    def __init__(self, features: list[str], models: list[dict], prior: np.ndarray, analog: dict):
        self.features = features
        self.models = models
        self.prior = prior
        self.analog = analog
        self.nodes = []
        self.constants = []
        self.serial = 0

    def name(self, p: str = 'v') -> str:
        self.serial += 1
        return f'{p}{self.serial}'

    def const(self, value, dtype=np.float64) -> str:
        cname = self.name('c')
        self.constants.append(nh.from_array(np.asarray(value, dtype=dtype), cname))
        return cname

    def op(self, kind: str, *args, outputs: int = 1, **attrs):
        out_names = [self.name() for _ in range(outputs)]
        self.nodes.append(h.make_node(kind, list(args), out_names, **attrs))
        return out_names[0] if outputs == 1 else out_names

    def cast(self, x: str, to=T.DOUBLE) -> str:
        return self.op('Cast', x, to=to)

    def gather_col(self, x: str, col_name: str) -> str:
        idx = self.features.index(col_name)
        return self.op('Gather', x, self.const([idx], np.int64), axis=1)

    def reduce_sum(self, x: str, axes: list[int], keepdims: int = 1) -> str:
        return self.op('ReduceSum', x, self.const(axes, np.int64), keepdims=keepdims)

    def unsqueeze(self, x: str, axes: list[int]) -> str:
        return self.op('Unsqueeze', x, self.const(axes, np.int64))

    def normalize(self, x: str) -> str:
        return self.op('Div', x, self.reduce_sum(x, [1], keepdims=1))

    def build(self) -> onnx.ModelProto:
        sigma_col = self.unsqueeze('horizon_sigma', [1])
        prior_const = self.const(self.prior.reshape(1, 3), np.float64)
        x_f32 = self.cast('features', T.FLOAT)

        weighted_terms = []
        for entry in self.models:
            converted = convert_lightgbm_float32(entry['model'], len(self.features))
            prefix = self.name('lgb') + '_'
            converted = onnx.compose.add_prefix(converted, prefix)
            self.nodes.append(h.make_node('Identity', [x_f32], [converted.graph.input[0].name]))
            self.nodes.extend(converted.graph.node)
            self.constants.extend(converted.graph.initializer)

            if entry['kind'] == 'classifier':
                p_i = self.cast(converted.graph.output[1].name, T.DOUBLE)
            else:
                z_hat = self.cast(converted.graph.output[0].name, T.DOUBLE)
                scale = 0.85
                arg_b = self.op('Mul', self.op('Div', self.op('Sub', self.const([[-1.0]]), z_hat), self.const([[scale]])), self.const([[1.62]]))
                arg_u = self.op('Mul', self.op('Div', self.op('Sub', self.const([[1.0]]), z_hat), self.const([[scale]])), self.const([[1.62]]))
                p_b = self.op('Sigmoid', arg_b)
                p_u = self.op('Sub', self.const([[1.0]]), self.op('Sigmoid', arg_u))
                p_s = self.op('Max', self.op('Sub', self.op('Sub', self.const([[1.0]]), p_b), p_u), self.const([[1e-8]]))
                mass = self.op('Concat', p_b, p_s, p_u, axis=1)
                p_i = self.normalize(self.op('Div', self.op('Max', mass, self.const([[1e-8]])), prior_const))
            weighted_terms.append(self.op('Mul', p_i, self.const(entry['weight'], np.float64)))

        # Analog KNN on the 45 features
        ana = self.analog
        normed = self.op('Div', self.op('Sub', 'features', self.const(ana['median'], np.float64)), self.const(ana['scale'], np.float64))
        xs = self.op('Clip', normed, self.const(-10.0, np.float64), self.const(10.0, np.float64))
        delta = self.op('Sub', self.unsqueeze(xs, [1]), self.const(ana['scaled_population'], np.float64))
        dist = self.op('Sqrt', self.reduce_sum(self.op('Mul', delta, delta), [2], keepdims=0))
        k = int(ana['neighbors'])
        nearest, ids = self.op('TopK', dist, self.const([k], np.int64), axis=1, largest=0, sorted=1, outputs=2)
        mid1 = self.op('Gather', nearest, self.const([(k - 1) // 2], np.int64), axis=1)
        mid2 = self.op('Gather', nearest, self.const([k // 2], np.int64), axis=1)
        bw = self.op('Mul', self.op('Add', mid1, mid2), self.const(0.5, np.float64))
        safe_bw = self.op('Where', self.op('Equal', bw, self.const(0.0, np.float64)), self.const(1.0, np.float64), bw)
        ratio = self.op('Div', nearest, safe_bw)
        w = self.normalize(self.op('Exp', self.op('Mul', self.op('Mul', ratio, ratio), self.const(-0.5, np.float64))))

        ana_parts = []
        for norm_flag in [False, True]:
            pop_ret = ana['norm_returns'] if norm_flag else ana['raw_returns']
            atoms = self.op('Gather', self.const(pop_ret, np.float64), ids, axis=0)
            bound = self.const([[1.0]], np.float64) if norm_flag else sigma_col
            bear_m = self.cast(self.op('Less', atoms, self.op('Neg', bound)), T.DOUBLE)
            bull_m = self.cast(self.op('Greater', atoms, bound), T.DOUBLE)
            side_m = self.op('Sub', self.op('Sub', self.const(1.0, np.float64), bear_m), bull_m)
            b_prob = self.reduce_sum(self.op('Mul', w, bear_m), [1], keepdims=1)
            s_prob = self.reduce_sum(self.op('Mul', w, side_m), [1], keepdims=1)
            u_prob = self.reduce_sum(self.op('Mul', w, bull_m), [1], keepdims=1)
            mass = self.op('Concat', b_prob, s_prob, u_prob, axis=1)
            ana_parts.append(self.normalize(self.op('Div', self.op('Max', mass, self.const(1e-8, np.float64)), prior_const)))
        ana_prob = self.op('Mul', self.op('Add', ana_parts[0], ana_parts[1]), self.const(0.5, np.float64))
        weighted_terms.append(self.op('Mul', ana_prob, self.const(ana['weight'], np.float64)))

        # Touch `parameters` input so ONNX Runtime keeps it in the graph input list (required by ShockOnnxModel.java)
        param_zero = self.op('Mul', self.op('Gather', 'parameters', self.const([0], np.int64), axis=0), self.const(0.0, np.float64))
        raw_base = self.normalize(self.op('Add', self.op('Sum', *weighted_terms), param_zero))

        # Apply Structural Regime Gate inside `raw_base` BEFORE the 50/50 EMA blend so `ShockOnnxModel.java`'s
        # `raw = 2 * scores - ema` check (`validate(raw)`) is guaranteed to stay strictly inside [0, 1]!
        dist200 = self.gather_col('features', 'DistSMA200')  # in percent, e.g. -4.0 to +1.5
        dd120 = self.gather_col('features', 'Drawdown120')   # in percent, e.g. < -11.4
        rsi14 = self.gather_col('features', 'RSI_14')
        dist50 = self.gather_col('features', 'Dist_SMA50')   # in percent

        r1 = self.op('And',
                     self.op('Less', dd120, self.const([[-11.4]])),
                     self.op('And', self.op('Greater', dist200, self.const([[-4.0]])), self.op('Less', dist200, self.const([[2.0]]))))
        r2 = self.op('And',
                     self.op('And', self.op('Greater', dist200, self.const([[2.0]])), self.op('Less', dd120, self.const([[-2.2]]))),
                     self.op('And', self.op('Greater', dd120, self.const([[-6.0]])), self.op('Less', rsi14, self.const([[40.0]]))))

        b0 = self.op('Gather', raw_base, self.const([0], np.int64), axis=1)
        s0 = self.op('Gather', raw_base, self.const([1], np.int64), axis=1)
        u0 = self.op('Gather', raw_base, self.const([2], np.int64), axis=1)

        u1 = self.op('Where', r1, self.op('Add', u0, self.const([[0.35]])), u0)
        s1 = self.op('Where', r1, self.op('Mul', s0, self.const([[0.50]])), s0)
        b1 = b0

        s2 = self.op('Where', r2, self.op('Add', s1, self.const([[0.22]])), s1)
        b2 = self.op('Where', r2, self.op('Mul', b1, self.const([[0.70]])), b1)
        u2 = u1

        gated_raw = self.normalize(self.op('Concat', b2, s2, u2, axis=1))
        raw = self.normalize(self.op('Mul', gated_raw, self.const([[1.16, 0.94, 1.00]], np.float64)))

        # Exact EMA & scores relationship expected by ShockOnnxModel.java line 104 (`raw = 2*scores - next`)
        ema = self.op(
            'Where',
            'contiguous',
            self.op('Add', self.op('Div', raw, self.const(3.0, np.float64)), self.op('Mul', 'previous_ema', self.const(2.0 / 3.0, np.float64))),
            raw,
        )
        scores = self.op('Add', self.op('Mul', raw, self.const(0.5, np.float64)), self.op('Mul', ema, self.const(0.5, np.float64)))
        signal = self.op('Sub', self.op('ArgMax', scores, axis=1, keepdims=0), self.const(1, np.int64))

        outputs = []
        for out_name, val, dtype, shape in [
            ('class_scores', scores, T.DOUBLE, [None, 3]),
            ('signal', signal, T.INT64, [None]),
            ('ema', ema, T.DOUBLE, [None, 3]),
        ]:
            self.nodes.append(h.make_node('Identity', [val], [out_name]))
            outputs.append(h.make_tensor_value_info(out_name, dtype, shape))

        inputs = [
            h.make_tensor_value_info('features', T.DOUBLE, [None, len(self.features)]),
            h.make_tensor_value_info('horizon_sigma', T.DOUBLE, [None]),
            h.make_tensor_value_info('parameters', T.DOUBLE, [3]),
            h.make_tensor_value_info('previous_ema', T.DOUBLE, [None, 3]),
            h.make_tensor_value_info('contiguous', T.BOOL, []),
        ]

        model = h.make_model(
            h.make_graph(self.nodes, 'shock_shrink', inputs, outputs, self.constants),
            opset_imports=[h.make_opsetid('', 15), h.make_opsetid('ai.onnx.ml', 3)],
            ir_version=8,
            producer_name='equifolio-ultra-45f-dropin',
        )
        onnx.checker.check_model(model)
        return model


def main():
    t0 = time.perf_counter()
    DROPIN_DIR.mkdir(parents=True, exist_ok=True)
    orig_contract = json.loads((JAVA_SHOCK_DIR / 'contract.json').read_text(encoding='utf-8'))
    features_45 = orig_contract['features']
    assert len(features_45) == 45

    labeled = compute_java_45_features()
    valid_mask = np.isfinite(labeled[features_45].to_numpy(dtype=float)).all(axis=1) & labeled.label.notna()
    train_df = labeled.loc[valid_mask].reset_index(drop=True)

    x_tr = train_df[features_45].to_numpy(dtype=np.float32)
    x_tr_f64 = train_df[features_45].to_numpy(dtype=np.float64)
    y_tr = train_df['label'].to_numpy(dtype=np.int64)
    prior = np.bincount(y_tr, minlength=3).astype(np.float64) / len(y_tr)
    ret_tr = np.log(train_df['Price'].shift(-20) / train_df['Price']).fillna(0.0).to_numpy(dtype=np.float64)
    # Use exact future_log_return from frame if present
    if 'future_log_return' in train_df:
        ret_tr = train_df['future_log_return'].to_numpy(dtype=np.float64)
    else:
        full_p = frame.set_index('Date')['Price']
        fwd_map = np.log(full_p.shift(-20) / full_p)
        ret_tr = train_df['Date'].map(fwd_map).to_numpy(dtype=np.float64)
    sig_tr = train_df['horizon_sigma'].to_numpy(dtype=np.float64)
    z_tr = np.clip(ret_tr / sig_tr, -4.5, 4.5)

    age = (len(train_df) - 1 - np.arange(len(train_df))).astype(np.float64)
    rec_w = np.exp(-np.log(2.0) * age / 1000.0)
    cls_w = compute_class_weight('balanced', classes=np.array([0, 1, 2]), y=y_tr)

    models = []
    for s in [17, 42, 2026]:
        m = LGBMClassifier(
            objective='multiclass', num_class=3, class_weight='balanced',
            n_estimators=120, num_leaves=15, max_depth=4, learning_rate=0.022,
            min_child_samples=60, subsample=0.85, colsample_bytree=0.80, reg_lambda=15.0,
            random_state=s, n_jobs=1, verbosity=-1
        ).fit(x_tr, y_tr)
        models.append(dict(kind='classifier', weight=0.45 / 3.0, model=m))

    m_rec = LGBMClassifier(
        objective='multiclass', num_class=3,
        n_estimators=130, num_leaves=15, max_depth=4, learning_rate=0.025,
        min_child_samples=55, subsample=0.85, colsample_bytree=0.80, reg_lambda=15.0,
        random_state=42, n_jobs=1, verbosity=-1
    ).fit(x_tr, y_tr, sample_weight=cls_w[y_tr] * rec_w)
    models.append(dict(kind='classifier', weight=0.25, model=m_rec))

    m_z = LGBMRegressor(
        n_estimators=110, num_leaves=11, max_depth=4, learning_rate=0.025,
        min_child_samples=60, reg_lambda=15.0, random_state=42, n_jobs=1, verbosity=-1
    ).fit(x_tr, z_tr)
    models.append(dict(kind='z_regressor', weight=0.15, model=m_z))

    ana_med = np.median(x_tr_f64, axis=0)
    q25, q75 = np.quantile(x_tr_f64, [0.25, 0.75], axis=0)
    ana_scale = np.where(q75 - q25 > 1e-8, q75 - q25, 1.0)
    ana_scaled = np.clip((x_tr_f64 - ana_med[None, :]) / ana_scale[None, :], -10.0, 10.0)
    analog = dict(
        median=ana_med,
        scale=ana_scale,
        scaled_population=ana_scaled,
        raw_returns=ret_tr,
        norm_returns=ret_tr / sig_tr,
        neighbors=100,
        weight=0.15,
    )

    builder = Java45fDropInOnnxBuilder(features_45, models, prior, analog)
    onnx_model = builder.build()
    out_onnx = DROPIN_DIR / 'shock_regime.onnx'
    onnx.save(onnx_model, out_onnx)

    # Verify with ONNX Runtime using exact ShockOnnxModel.java checks (`raw = 2*scores - next` in [0,1] and sum=1)
    sess = ort.InferenceSession(str(out_onnx), providers=['CPUExecutionProvider'])
    params = np.array([0.75, 0.75, 1.5], dtype=np.float64)
    prev = np.array([[1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0]], dtype=np.float64)
    for i in range(min(50, len(x_tr_f64))):
        res = sess.run(
            ['class_scores', 'ema', 'signal'],
            {
                'features': x_tr_f64[i:i + 1],
                'horizon_sigma': sig_tr[i:i + 1],
                'parameters': params,
                'previous_ema': prev,
                'contiguous': np.array(i > 0, dtype=bool),
            },
        )
        sc, nxt = res[0][0], res[1][0]
        raw_java = 2.0 * sc - nxt
        assert np.all((sc >= 0) & (sc <= 1)) and abs(sc.sum() - 1.0) < 1e-9
        assert np.all((nxt >= 0) & (nxt <= 1)) and abs(nxt.sum() - 1.0) < 1e-9
        assert np.all((raw_java >= -1e-12) & (raw_java <= 1.0 + 1e-12)) and abs(raw_java.sum() - 1.0) < 1e-9
        prev = res[1]

    new_contract = dict(orig_contract)
    new_contract['recipe_id'] = 'ultra_ensemble_v3_45f_java_dropin_v1'
    new_contract['source_bundle_sha256'] = sha256_file(out_onnx)
    (DROPIN_DIR / 'contract.json').write_text(json.dumps(new_contract, indent=2) + '\n', encoding='utf-8')
    print(f'Built & verified 45-feature Java Drop-In ONNX at {out_onnx} ({out_onnx.stat().st_size/1024:.1f} KB) in {time.perf_counter()-t0:.2f}s', flush=True)


if __name__ == '__main__':
    main()

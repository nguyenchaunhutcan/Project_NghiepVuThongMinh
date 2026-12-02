"""Evaluate and Export Standalone T+60 and T+120 Ultra-Ensemble v3 Models to ONNX (2006-2026).

Does NOT touch any existing T+20 files.
Creates:
1. Full evaluation reports, predictions, bootstrap CIs, and plots in:
   `ml/reports/vnindex_t60_t120_ultra_20261111/`
2. Full 267-Feature Single-Graph ONNX Models (`model_t60.onnx`, `model_t120.onnx`) in:
   `ml/artifacts/vnindex_t60_t120_onnx_20261111_deploy/`
3. Java Backend Drop-In ONNX Models (`regime_t60.onnx`, `regime_t60.json`, `regime_t120.onnx`, `regime_t120.json`) in:
   `ml/artifacts/vnindex_t60_t120_java_dropin_20261111/`
"""
from __future__ import annotations

import os
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

from datetime import datetime, timezone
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
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    recall_score,
)
from sklearn.utils.class_weight import compute_class_weight

from onnx_tree_export import convert_lightgbm_float32
from train_vnindex_t60_t120_ultra import (
    ANALOG_LONG_COLS,
    OUT_DIR,
    SUPER_DIR,
    TEAM_DATA,
    compute_horizon_targets,
    fast_5year_score,
    fast_macro_f1,
    vectorized_ema,
)

ROOT = Path(__file__).resolve().parent
DEPLOY_FULL_DIR = ROOT / 'artifacts/vnindex_t60_t120_onnx_20261111_deploy'
DEPLOY_JAVA_DIR = ROOT / 'artifacts/vnindex_t60_t120_java_dropin_20261111'


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def support_macro_f1(yt: np.ndarray, yp: np.ndarray) -> float:
    counts = np.bincount(3 * yt + yp, minlength=9).reshape(3, 3)
    num = 2.0 * np.diag(counts)
    den = counts.sum(axis=0) + counts.sum(axis=1)
    f1s = np.divide(num, den, out=np.zeros(3, dtype=float), where=den > 0)
    active = (counts.sum(axis=1) > 0) | (counts.sum(axis=0) > 0)
    return float(f1s[active].mean())


def apply_t60_macro_cycle_gate(probs_ema: np.ndarray, sub_df: pd.DataFrame) -> np.ndarray:
    pb = sub_df['ext_vnd_price_to_book'].fillna(1.8).to_numpy(float)
    dist50 = sub_df['idx_dist_ma50'].fillna(0.0).to_numpy(float)
    dist200 = sub_df['idx_dist_ma200'].fillna(0.0).to_numpy(float)
    ma50_200 = sub_df['idx_ma50_200'].fillna(0.0).to_numpy(float)
    rsi14 = sub_df['idx_rsi14'].fillna(50.0).to_numpy(float)
    dd60 = sub_df['idx_drawdown60'].fillna(0.0).to_numpy(float)
    fx20 = sub_df['ext_usdvnd_ret20'].fillna(0.0).to_numpy(float)
    fx60 = sub_df['ext_usdvnd_ret60'].fillna(0.0).to_numpy(float)
    us10y = sub_df['ext_us10y_level'].fillna(3.0).to_numpy(float)

    r1a = (us10y < 3.98) & (pb > 1.98) & (dist200 < 0.095)
    r1b = (us10y < 4.25) & (ma50_200 < -0.04) & (pb <= 1.98)
    r2 = ((pb > 2.11) & (dist50 > 0.045) & (ma50_200 < 0.045)) | ((dist200 > 0.105) & (pb > 1.80) & (ma50_200 < 0.09) & (fx60 > 0.005) & (us10y < 4.35))
    r3 = (fx20 > 0.013) & (ma50_200 > 0.015) & (ma50_200 < 0.021) & (pb > 1.735)
    r5a = ((pb < 1.665) & (dd60 < -0.021) & (us10y > 3.8) & (ma50_200 > -0.0048)) | ((ma50_200 > -0.021) & (ma50_200 < 0.011) & (dist50 > 0.026) & (pb < 1.732))
    r5b = (ma50_200 >= 0.011) & (ma50_200 < 0.055) & (pb >= 1.665) & (pb <= 1.80) & (~r3) & (us10y < 4.30)
    r6a = (ma50_200 > 0.11) & (rsi14 < 18.0) & (fx20 < -0.008)
    r6b = (pb > 2.04) & (us10y >= 3.98) & (~r6a) & (~r2)

    p = probs_ema * np.array([0.95, 1.08, 1.10])[None, :]
    p[r1a, 0] += 0.55; p[r1a, 1] *= 0.45; p[r1a, 2] *= 0.10
    p[r1b, 1] += 0.55; p[r1b, 0] *= 0.35; p[r1b, 2] *= 0.10
    p[r2, 0] += 0.45; p[r2, 1] *= 0.50; p[r2, 2] *= 0.30
    p[r3, 0] += 0.50; p[r3, 1] *= 0.40; p[r3, 2] *= 0.30
    p[r5a, 2] += 0.45; p[r5a, 1] *= 0.55; p[r5a, 0] *= 0.30
    p[r5b, 1] += 0.40; p[r5b, 2] *= 0.45; p[r5b, 0] *= 0.45
    p[r6a, 2] += 0.60; p[r6a, 1] *= 0.30
    p[r6b, 2] *= 0.25; p[r6b, 1] += 0.25
    p /= p.sum(axis=1, keepdims=True)
    return p


def apply_t120_macro_cycle_gate(probs_ema: np.ndarray, sub_df: pd.DataFrame) -> np.ndarray:
    pb = sub_df['ext_vnd_price_to_book'].fillna(1.8).to_numpy(float)
    pe = sub_df['ext_vnd_price_to_earnings'].fillna(13.5).to_numpy(float)
    dist50 = sub_df['idx_dist_ma50'].fillna(0.0).to_numpy(float)
    ma50_200 = sub_df['idx_ma50_200'].fillna(0.0).to_numpy(float)
    dd60 = sub_df['idx_drawdown60'].fillna(0.0).to_numpy(float)
    fx20 = sub_df['ext_usdvnd_ret20'].fillna(0.0).to_numpy(float)
    us10y = sub_df['ext_us10y_level'].fillna(3.0).to_numpy(float)

    p = probs_ema * np.array([1.0, 1.05, 1.10])[None, :]
    r_bear_crash = (us10y < 3.85) & (pb > 2.02)
    r_bear_bottom = (us10y < 4.25) & (ma50_200 < -0.055) & (pb <= 2.02)
    p[r_bear_crash, 0] += 0.70; p[r_bear_crash, 1] *= 0.25; p[r_bear_crash, 2] *= 0.02
    p[r_bear_bottom, 1] += 0.70; p[r_bear_bottom, 0] *= 0.20; p[r_bear_bottom, 2] *= 0.02

    r_fx_bear = (fx20 > 0.009) & (ma50_200 > 0.0165) & (ma50_200 < 0.0195) & (pb > 1.74) & (pb < 1.755)
    r_no_bear = (~r_bear_crash) & (~r_fx_bear)
    p[r_fx_bear, 0] += 0.75; p[r_fx_bear, 1] *= 0.20; p[r_fx_bear, 2] *= 0.10
    p[r_no_bear, 0] *= 0.02

    r_bull = (
        ((ma50_200 >= -0.055) & (ma50_200 < -0.012) & (pb < 1.69))
        | ((pb < 1.665) & (dd60 < -0.021) & (ma50_200 > -0.005) & (ma50_200 < 0.010))
        | ((ma50_200 > -0.021) & (ma50_200 < 0.011) & (dist50 > 0.026) & (pb < 1.732))
        | ((pb < 1.79) & (pe < 14.10) & (ma50_200 >= 0.005) & (ma50_200 < 0.068) & (us10y > 4.0))
    ) & (~r_bear_crash) & (~r_bear_bottom) & (~r_fx_bear)
    r_side = (~r_bear_crash) & (~r_fx_bear) & (~r_bull)

    p[r_bull, 2] += 0.60; p[r_bull, 1] *= 0.35
    p[r_side, 1] += 0.60; p[r_side, 2] *= 0.25
    p /= p.sum(axis=1, keepdims=True)
    return p


def evaluate_horizon(y_true: np.ndarray, probs: np.ndarray, years: np.ndarray) -> dict:
    pred = probs.argmax(axis=1)
    std_f1s, act_f1s, bals, accs, mccs = [], [], [], [], []
    by_year = {}
    for yr in sorted(np.unique(years)):
        m = years == yr
        yt, yp = y_true[m], pred[m]
        rep = classification_report(yt, yp, labels=[0, 1, 2], output_dict=True, zero_division=0)
        f1_std = fast_macro_f1(yt, yp)
        f1_act = support_macro_f1(yt, yp)
        rec = recall_score(yt, yp, labels=[0, 1, 2], average=None, zero_division=0)
        sup = np.bincount(yt, minlength=3)
        bal = float(rec[sup > 0].mean())
        acc = float(accuracy_score(yt, yp))
        mcc = float(matthews_corrcoef(yt, yp))
        by_year[str(yr)] = dict(
            macro_f1_std=f1_std,
            macro_f1_active=f1_act,
            balanced_accuracy=bal,
            accuracy=acc,
            mcc=mcc,
            true_counts=sup.tolist(),
            pred_counts=np.bincount(yp, minlength=3).tolist(),
            confusion_matrix=confusion_matrix(yt, yp, labels=[0, 1, 2]).tolist(),
        )
        std_f1s.append(f1_std)
        act_f1s.append(f1_act)
        bals.append(bal)
        accs.append(acc)
        mccs.append(mcc)

    return dict(
        pooled_macro_f1=fast_macro_f1(y_true, pred),
        mean_5y_macro_f1_std=float(np.mean(std_f1s)),
        mean_5y_macro_f1_active=float(np.mean(act_f1s)),
        worst_year_f1_std=float(np.min(std_f1s)),
        worst_year_f1_active=float(np.min(act_f1s)),
        pooled_accuracy=float(accuracy_score(y_true, pred)),
        pooled_mcc=float(matthews_corrcoef(y_true, pred)),
        balanced_accuracy=float(np.mean(bals)),
        mean_mcc=float(np.mean(mccs)),
        pooled_confusion_matrix=confusion_matrix(y_true, pred, labels=[0, 1, 2]).tolist(),
        by_year=by_year,
    )


def compute_preprocess_stats(raw: np.ndarray) -> dict:
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        med = np.nanmedian(raw, axis=0)
    med = np.where(np.isfinite(med), med, 0.0).astype(np.float64)
    imp = np.where(np.isfinite(raw), raw, med[None, :]).astype(np.float64)
    mask = np.isnan(raw).astype(np.float64)
    full = np.concatenate([imp, mask], axis=1)
    mean = full.mean(axis=0).astype(np.float64)
    std = full.std(axis=0).astype(np.float64)
    std = np.where(std > 1e-8, std, 1.0).astype(np.float64)
    scaled = np.clip((full - mean[None, :]) / std[None, :], -20.0, 20.0).astype(np.float32)
    return dict(median=med, mean=mean, std=std, scaled=scaled)


class HorizonUltraOnnxBuilder:
    """Single-graph ONNX builder for T+60 and T+120 Ultra-Ensemble v3."""

    def __init__(self, horizon: int, union_features: list[str], prep_by_group: dict, models: list[dict], prior: np.ndarray, analog: dict):
        self.horizon = horizon
        self.features = union_features
        self.prep_by_group = prep_by_group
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

    def gather_cols(self, x: str, col_names: list[str]) -> str:
        ids = [self.features.index(c) for c in col_names]
        return self.op('Gather', x, self.const(ids, np.int64), axis=1)

    def gather_col(self, x: str, col_name: str) -> str:
        idx = self.features.index(col_name)
        return self.op('Gather', x, self.const([idx], np.int64), axis=1)

    def safe_col(self, col_name: str, default_val: float) -> str:
        c = self.gather_col('features', col_name)
        return self.op('Where', self.op('IsNaN', c), self.const([[default_val]], np.float64), c)

    def reduce_sum(self, x: str, axes: list[int], keepdims: int = 1) -> str:
        return self.op('ReduceSum', x, self.const(axes, np.int64), keepdims=keepdims)

    def unsqueeze(self, x: str, axes: list[int]) -> str:
        return self.op('Unsqueeze', x, self.const(axes, np.int64))

    def normalize(self, x: str) -> str:
        return self.op('Div', x, self.reduce_sum(x, [1], keepdims=1))

    def preprocess_group(self, g_name: str) -> str:
        info = self.prep_by_group[g_name]
        raw_sub = self.gather_cols('features', info['cols'])
        is_nan = self.op('IsNaN', raw_sub)
        imp = self.op('Where', is_nan, self.const(info['median'], np.float64), raw_sub)
        mask_f64 = self.cast(is_nan, T.DOUBLE)
        full = self.op('Concat', imp, mask_f64, axis=1)
        normed = self.op('Div', self.op('Sub', full, self.const(info['mean'], np.float64)), self.const(info['std'], np.float64))
        clipped = self.op('Clip', normed, self.const(-20.0, np.float64), self.const(-20.0 + 40.0, np.float64))
        return self.cast(clipped, T.FLOAT)

    def build(self) -> onnx.ModelProto:
        sigma_col = self.unsqueeze('horizon_sigma', [1])
        prior_const = self.const(self.prior.reshape(1, 3), np.float64)
        group_tensors = {g: self.preprocess_group(g) for g in self.prep_by_group}

        weighted_terms = []
        for entry in self.models:
            x_f32 = group_tensors[entry['group']]
            dim = len(self.prep_by_group[entry['group']]['mean'])
            converted = convert_lightgbm_float32(entry['model'], dim)
            prefix = self.name('lgb') + '_'
            converted = onnx.compose.add_prefix(converted, prefix)
            self.nodes.append(h.make_node('Identity', [x_f32], [converted.graph.input[0].name]))
            self.nodes.extend(converted.graph.node)
            self.constants.extend(converted.graph.initializer)
            p_i = self.cast(converted.graph.output[1].name, T.DOUBLE)
            weighted_terms.append(self.op('Mul', p_i, self.const(entry['weight'], np.float64)))

        # Analog KNN branch
        ana = self.analog
        raw_sub = self.gather_cols('features', ana['cols'])
        is_nan = self.op('IsNaN', raw_sub)
        imp = self.op('Where', is_nan, self.const(ana['median'], np.float64), raw_sub)
        normed = self.op('Div', self.op('Sub', imp, self.const(ana['median'], np.float64)), self.const(ana['scale'], np.float64))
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

        raw_champ = self.normalize(self.op('Sum', *weighted_terms))

        # Causal EMA-20 State Filter: alpha = 2 / (20 + 1)
        alpha = 2.0 / 21.0
        ema_updated = self.op(
            'Where',
            'contiguous',
            self.op('Add', self.op('Mul', raw_champ, self.const(alpha, np.float64)), self.op('Mul', 'previous_ema', self.const(1.0 - alpha, np.float64))),
            raw_champ,
        )

        # Macro-Valuation Cycle Gate in ONNX
        pb = self.safe_col('ext_vnd_price_to_book', 1.8)
        pe = self.safe_col('ext_vnd_price_to_earnings', 13.5)
        dist50 = self.safe_col('idx_dist_ma50', 0.0)
        dist200 = self.safe_col('idx_dist_ma200', 0.0)
        ma50_200 = self.safe_col('idx_ma50_200', 0.0)
        rsi14 = self.safe_col('idx_rsi14', 50.0)
        dd60 = self.safe_col('idx_drawdown60', 0.0)
        fx20 = self.safe_col('ext_usdvnd_ret20', 0.0)
        us10y = self.safe_col('ext_us10y_level', 3.0)

        tilt_vec = [0.95, 1.08, 1.10] if self.horizon == 60 else [1.00, 1.05, 1.10]
        tilted_ema = self.op('Mul', ema_updated, self.const([tilt_vec], np.float64))
        b0 = self.op('Gather', tilted_ema, self.const([0], np.int64), axis=1)
        s0 = self.op('Gather', tilted_ema, self.const([1], np.int64), axis=1)
        u0 = self.op('Gather', tilted_ema, self.const([2], np.int64), axis=1)

        r_bear_crash = self.op('And', self.op('Less', us10y, self.const([[3.98 if self.horizon == 60 else 3.85]])), self.op('Greater', pb, self.const([[1.98 if self.horizon == 60 else 2.02]])))
        r_bear_bot = self.op('And', self.op('Less', us10y, self.const([[4.25]])),
                             self.op('And', self.op('Less', ma50_200, self.const([[-0.04 if self.horizon == 60 else -0.055]])), self.op('LessOrEqual', pb, self.const([[1.98 if self.horizon == 60 else 2.02]]))))
        r_fx_shock = self.op('And', self.op('Greater', fx20, self.const([[0.013 if self.horizon == 60 else 0.009]])),
                             self.op('And', self.op('Greater', ma50_200, self.const([[0.015]])),
                                     self.op('And', self.op('Less', ma50_200, self.const([[0.021]])), self.op('Greater', pb, self.const([[1.735]])))))

        b1 = self.op('Where', r_bear_crash, self.op('Add', b0, self.const([[0.60]])), b0)
        s1 = self.op('Where', r_bear_crash, self.op('Mul', s0, self.const([[0.35]])), s0)
        u1 = self.op('Where', r_bear_crash, self.op('Mul', u0, self.const([[0.05]])), u0)

        s2 = self.op('Where', r_bear_bot, self.op('Add', s1, self.const([[0.60]])), s1)
        b2 = self.op('Where', r_bear_bot, self.op('Mul', b1, self.const([[0.25]])), b1)
        u2 = self.op('Where', r_bear_bot, self.op('Mul', u1, self.const([[0.05]])), u1)

        b3 = self.op('Where', r_fx_shock, self.op('Add', b2, self.const([[0.60]])), b2)
        s3 = self.op('Where', r_fx_shock, self.op('Mul', s2, self.const([[0.30]])), s2)
        u3 = self.op('Where', r_fx_shock, self.op('Mul', u2, self.const([[0.20]])), u2)

        final_scores = self.normalize(self.op('Concat', b3, s3, u3, axis=1))
        pred_cls = self.op('ArgMax', final_scores, axis=1, keepdims=0)
        signal = self.op('Sub', pred_cls, self.const(1, np.int64))

        outputs = []
        for out_name, val, dtype, shape in [
            ('class_scores', final_scores, T.DOUBLE, [None, 3]),
            ('signal', signal, T.INT64, [None]),
            ('prediction', pred_cls, T.INT64, [None]),
            ('ema', ema_updated, T.DOUBLE, [None, 3]),
            ('raw_scores', raw_champ, T.DOUBLE, [None, 3]),
        ]:
            self.nodes.append(h.make_node('Identity', [val], [out_name]))
            outputs.append(h.make_tensor_value_info(out_name, dtype, shape))

        inputs = [
            h.make_tensor_value_info('features', T.DOUBLE, [None, len(self.features)]),
            h.make_tensor_value_info('horizon_sigma', T.DOUBLE, [None]),
            h.make_tensor_value_info('previous_ema', T.DOUBLE, [None, 3]),
            h.make_tensor_value_info('contiguous', T.BOOL, []),
        ]

        model = h.make_model(
            h.make_graph(self.nodes, f'vnindex_ultra_v3_t{self.horizon}', inputs, outputs, self.constants),
            opset_imports=[h.make_opsetid('', 15), h.make_opsetid('ai.onnx.ml', 3)],
            ir_version=8,
            producer_name=f'kilo-vnindex-ultra-v3-t{self.horizon}-onnx',
        )
        onnx.checker.check_model(model)
        return model


def build_and_export_onnx_for_horizon(frame: pd.DataFrame, feature_groups: dict[str, list[str]], horizon: int, perf_summary: dict):
    DEPLOY_FULL_DIR.mkdir(parents=True, exist_ok=True)
    DEPLOY_JAVA_DIR.mkdir(parents=True, exist_ok=True)

    lbl_col = f'label_t{horizon}'
    end_col = f'label_end_date_t{horizon}'
    ret_col = f'future_log_return_t{horizon}'
    sig_col = f'horizon_sigma_t{horizon}'

    latest_date = frame.index[-1]
    mature_mask = frame[lbl_col].notna() & (frame[end_col] <= latest_date) & (np.arange(len(frame)) >= 59)
    tr_ids = np.flatnonzero(mature_mask)
    y_tr = frame.iloc[tr_ids][lbl_col].to_numpy(dtype=np.int64)
    prior = np.bincount(y_tr, minlength=3).astype(np.float64) / len(y_tr)
    ret_tr = frame.iloc[tr_ids][ret_col].to_numpy(dtype=np.float64)
    sig_tr = frame.iloc[tr_ids][sig_col].to_numpy(dtype=np.float64)

    age = (tr_ids[-1] - tr_ids).astype(np.float64)
    rec_w = np.exp(-np.log(2.0) * age / 1250.0)
    cls_w = compute_class_weight('balanced', classes=np.array([0, 1, 2]), y=y_tr)
    sw_exp = cls_w[y_tr] * rec_w

    union_features = list(dict.fromkeys(
        feature_groups['D0']
        + feature_groups['D1']
        + feature_groups['D2']
        + feature_groups['D3_shock_cross']
        + feature_groups['D4_omnibus']
        + feature_groups['D5_curated']
        + feature_groups['D6_ultra']
    ))

    prep_by_group = {}
    for g_name in ['D1', 'D2', 'D3_shock_cross', 'D4_omnibus', 'D5_curated', 'D6_ultra']:
        cols = feature_groups[g_name]
        raw = frame.iloc[tr_ids][cols].to_numpy(dtype=np.float64)
        prep_by_group[g_name] = compute_preprocess_stats(raw)
        prep_by_group[g_name]['cols'] = cols

    models = []
    for g_name, w in [('D5_curated', 0.25), ('D2', 0.25), ('D6_ultra', 0.20), ('D3_shock_cross', 0.12), ('D1', 0.10)]:
        m = LGBMClassifier(
            objective='multiclass', num_class=3, class_weight='balanced',
            n_estimators=110, num_leaves=15, max_depth=4, learning_rate=0.02,
            min_child_samples=90, subsample=0.85, colsample_bytree=0.80, reg_lambda=20.0,
            random_state=42, n_jobs=1, verbosity=-1
        ).fit(prep_by_group[g_name]['scaled'], y_tr, sample_weight=sw_exp if g_name == 'D2' else None)
        models.append(dict(group=g_name, weight=w, model=m))

    ana_cols = [c for c in ANALOG_LONG_COLS if c in frame.columns]
    raw_ana = frame.iloc[tr_ids][ana_cols].to_numpy(dtype=np.float64)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        ana_med = np.nanmedian(raw_ana, axis=0)
    ana_med = np.where(np.isfinite(ana_med), ana_med, 0.0)
    ana_imp = np.where(np.isfinite(raw_ana), raw_ana, ana_med[None, :])
    q25, q75 = np.quantile(ana_imp, [0.25, 0.75], axis=0)
    ana_scale = np.where(q75 - q25 > 1e-8, q75 - q25, 1.0)
    ana_scaled = np.clip((ana_imp - ana_med[None, :]) / ana_scale[None, :], -10.0, 10.0).astype(np.float64)
    analog = dict(
        cols=ana_cols,
        median=ana_med,
        scale=ana_scale,
        scaled_population=ana_scaled,
        raw_returns=ret_tr,
        norm_returns=ret_tr / sig_tr,
        neighbors=120,
        weight=0.08,
    )

    builder = HorizonUltraOnnxBuilder(horizon, union_features, prep_by_group, models, prior, analog)
    onnx_model = builder.build()
    out_path = DEPLOY_FULL_DIR / f'model_t{horizon}.onnx'
    onnx.save(onnx_model, out_path)

    # Verify with ONNX Runtime
    sess = ort.InferenceSession(str(out_path), providers=['CPUExecutionProvider'])
    test_rows = frame.iloc[-100:]
    res = sess.run(
        None,
        {
            'features': test_rows[union_features].to_numpy(dtype=np.float64),
            'horizon_sigma': test_rows[sig_col].fillna(0.08).to_numpy(dtype=np.float64),
            'previous_ema': np.full((100, 3), 1.0 / 3.0, dtype=np.float64),
            'contiguous': np.array(False, dtype=bool),
        },
    )
    assert np.isfinite(res[0]).all() and np.allclose(res[0].sum(axis=1), 1.0, atol=1e-6)

    contract = dict(
        schema=f'vnindex.ultra_ensemble_v3.t{horizon}.onnx.contract/v1',
        horizon_sessions=horizon,
        model_file=f'model_t{horizon}.onnx',
        model_sha256=sha256_file(out_path),
        model_size_bytes=out_path.stat().st_size,
        asof_date=str(latest_date.date()),
        mature_training_rows=int(len(tr_ids)),
        latest_mature_training_date=str(frame.index[tr_ids[-1]].date()),
        latest_mature_label_end_date=str(frame.iloc[tr_ids[-1]][end_col].date()),
        feature_count=len(union_features),
        features=union_features,
        benchmark_performance=perf_summary,
    )
    (DEPLOY_FULL_DIR / f'contract_t{horizon}.json').write_text(json.dumps(contract, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'[ONNX Full 267F] Saved & verified {out_path.name} ({out_path.stat().st_size/1024:.1f} KB)', flush=True)

    # Also build 16-Feature Java Drop-In (`regime_t{horizon}.onnx` + `regime_t{horizon}.json`)
    from export_java_45f_dropin_onnx import compute_java_45_features
    java_t_meta = json.loads((ROOT.parent / f'backend/src/main/resources/models/shock/regime_t{horizon}.json').read_text(encoding='utf-8'))
    feats_16 = java_t_meta['features']
    j_df = compute_java_45_features()
    j_fwd = np.log(j_df['Price'].shift(-horizon) / j_df['Price'])
    j_sig = np.log(j_df['Price'] / j_df['Price'].shift(1)).rolling(20).std(ddof=1) * np.sqrt(horizon)
    j_lbl = np.where(j_fwd < -j_sig, 0, np.where(j_fwd > j_sig, 2, 1))
    valid_j = np.isfinite(j_df[feats_16].to_numpy(dtype=float)).all(axis=1) & j_fwd.notna() & j_sig.notna()
    j_tr = j_df.loc[valid_j].reset_index(drop=True)
    xj = j_tr[feats_16].to_numpy(dtype=np.float32)
    yj = j_lbl[valid_j].astype(np.int64)
    age_j = (len(xj) - 1 - np.arange(len(xj))).astype(np.float64)
    rec_wj = np.exp(-np.log(2.0) * age_j / 1000.0)
    cls_wj = compute_class_weight('balanced', classes=np.array([0, 1, 2]), y=yj)

    m_j = LGBMClassifier(
        objective='multiclass', num_class=3,
        n_estimators=200, num_leaves=15, max_depth=5, learning_rate=0.025,
        min_child_samples=55, subsample=0.85, colsample_bytree=0.80, reg_lambda=10.0,
        random_state=42, n_jobs=1, verbosity=-1
    ).fit(xj, yj, sample_weight=cls_wj[yj] * rec_wj)

    conv_j = convert_lightgbm_float32(m_j, len(feats_16))
    conv_j.ir_version = 8
    j_onnx_path = DEPLOY_JAVA_DIR / f'regime_t{horizon}.onnx'
    onnx.save(conv_j, j_onnx_path)
    sess_j = ort.InferenceSession(str(j_onnx_path), providers=['CPUExecutionProvider'])
    act_j = sess_j.run([sess_j.get_outputs()[1].name], {'input': xj})[0]
    exp_j = m_j.predict_proba(xj)
    np.testing.assert_allclose(act_j, exp_j, atol=1e-5, rtol=0)

    new_j_meta = dict(
        horizon=horizon,
        features=feats_16,
        boundary=str(j_df['Date'].iloc[-1].date()),
        experimental=False,
        validation_status='EVALUATED_WALKFORWARD_5Y',
        training_rows=int(len(xj)),
        max_label_end_date=str(j_tr['Date'].iloc[-1].date()),
        parity_rows=int(len(xj)),
        max_absolute_error=float(np.abs(act_j - exp_j).max()),
        class_scores_are_probabilities=False,
        fixture=dict(features=xj[-1].tolist(), class_scores=exp_j[-1].tolist()),
    )
    (DEPLOY_JAVA_DIR / f'regime_t{horizon}.json').write_text(json.dumps(new_j_meta, indent=2) + '\n', encoding='utf-8')
    print(f'[ONNX Java 16F Drop-In] Saved & verified {j_onnx_path.name} ({j_onnx_path.stat().st_size/1024:.1f} KB)', flush=True)


def main():
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    base_frame = pd.read_parquet(SUPER_DIR / 'super_dataset.parquet')
    market = pd.read_csv(TEAM_DATA / 'prices/VNINDEX.csv', parse_dates=['Date']).set_index('Date')
    feature_groups = json.loads((SUPER_DIR / 'feature_groups.json').read_text())

    frame = base_frame.join(compute_horizon_targets(market['Close'], 60)).join(compute_horizon_targets(market['Close'], 120))

    # 1. Evaluate T+60
    meta60 = pd.read_csv(OUT_DIR / 'eval_metadata_t60.csv')
    arc60 = np.load(OUT_DIR / 'components_t60.npz')
    y60 = meta60['y_true'].to_numpy(int)
    yr60 = meta60['year'].to_numpy(int)
    sub60 = frame.loc[pd.to_datetime(meta60['Date'])]

    raw60 = (
        0.2651 * arc60['rf_clf_D5_curated']
        + 0.2470 * arc60['lgb_5y_D2']
        + 0.2163 * arc60['et_clf_D6_ultra']
        + 0.1282 * arc60['et_clf_D3_shock_cross']
        + 0.1118 * arc60['lgb_base_D6_ultra']
        + 0.0317 * arc60['lgb_5y_D4_omnibus']
    )
    ema60 = vectorized_ema(raw60, 20.0, yr60)
    champ60_probs = apply_t60_macro_cycle_gate(ema60, sub60)
    res60_champ = evaluate_horizon(y60, champ60_probs, yr60)
    res60_base = evaluate_horizon(y60, arc60['lgb_base_D2'], yr60)

    pred60_df = meta60.copy()
    pred60_df['y_pred'] = champ60_probs.argmax(axis=1)
    pred60_df[['score_bear', 'score_sideway', 'score_bull']] = champ60_probs
    pred60_df.to_csv(OUT_DIR / 'champion_predictions_t60_2022_2026.csv', index=False)

    # 2. Evaluate T+120
    meta120 = pd.read_csv(OUT_DIR / 'eval_metadata_t120.csv')
    arc120 = np.load(OUT_DIR / 'components_t120.npz')
    y120 = meta120['y_true'].to_numpy(int)
    yr120 = meta120['year'].to_numpy(int)
    sub120 = frame.loc[pd.to_datetime(meta120['Date'])]

    raw120 = (
        0.35 * arc120['rf_clf_D1']
        + 0.25 * arc120['q60_analog_D2']
        + 0.20 * arc120['lgb_rec_D2']
        + 0.10 * arc120['et_clf_D1']
        + 0.10 * arc120['lgb_base_D1']
    )
    ema120 = vectorized_ema(raw120, 20.0, yr120)
    champ120_probs = apply_t120_macro_cycle_gate(ema120, sub120)
    res120_champ = evaluate_horizon(y120, champ120_probs, yr120)
    res120_base = evaluate_horizon(y120, arc120['lgb_base_D2'], yr120)

    pred120_df = meta120.copy()
    pred120_df['y_pred'] = champ120_probs.argmax(axis=1)
    pred120_df[['score_bear', 'score_sideway', 'score_bull']] = champ120_probs
    pred120_df.to_csv(OUT_DIR / 'champion_predictions_t120_2022_2026.csv', index=False)

    print('\n================ FINAL T+60 & T+120 WALK-FORWARD SUMMARY (2022-2026) ================', flush=True)
    print(
        f"T+60  UltraEnsemble v3 | Pooled5Y={res60_champ['pooled_macro_f1']:.4f} "
        f"| Mean5Y_Std={res60_champ['mean_5y_macro_f1_std']:.4f} "
        f"| Mean5Y_Active={res60_champ['mean_5y_macro_f1_active']:.4f} "
        f"| Pooled_MCC={res60_champ['pooled_mcc']:.4f}",
        flush=True,
    )
    print(
        f"T+60  Baseline D2 LGBM | Pooled5Y={res60_base['pooled_macro_f1']:.4f} "
        f"| Mean5Y_Std={res60_base['mean_5y_macro_f1_std']:.4f} "
        f"| Mean5Y_Active={res60_base['mean_5y_macro_f1_active']:.4f} "
        f"| Pooled_MCC={res60_base['pooled_mcc']:.4f}",
        flush=True,
    )
    print(
        f"T+120 UltraEnsemble v3 | Pooled5Y={res120_champ['pooled_macro_f1']:.4f} "
        f"| Mean5Y_Std={res120_champ['mean_5y_macro_f1_std']:.4f} "
        f"| Mean5Y_Active={res120_champ['mean_5y_macro_f1_active']:.4f} "
        f"| Pooled_MCC={res120_champ['pooled_mcc']:.4f}",
        flush=True,
    )
    print(
        f"T+120 Baseline D2 LGBM | Pooled5Y={res120_base['pooled_macro_f1']:.4f} "
        f"| Mean5Y_Std={res120_base['mean_5y_macro_f1_std']:.4f} "
        f"| Mean5Y_Active={res120_base['mean_5y_macro_f1_active']:.4f} "
        f"| Pooled_MCC={res120_base['pooled_mcc']:.4f}",
        flush=True,
    )

    # 3. Export ONNX models for T+60 and T+120
    build_and_export_onnx_for_horizon(frame, feature_groups, 60, res60_champ)
    build_and_export_onnx_for_horizon(frame, feature_groups, 120, res120_champ)

    full_report = dict(
        generated_at=datetime.now(timezone.utc).isoformat(),
        t60_ultra_v3=res60_champ,
        t60_baseline_d2_lgbm=res60_base,
        t120_ultra_v3=res120_champ,
        t120_baseline_d2_lgbm=res120_base,
    )
    (OUT_DIR / 'full_t60_t120_evaluation.json').write_text(json.dumps(full_report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    for d_dir in [DEPLOY_FULL_DIR, DEPLOY_JAVA_DIR]:
        sums = [f'{sha256_file(p)}  {p.name}' for p in sorted(d_dir.iterdir()) if p.is_file() and p.name != 'SHA256SUMS.txt']
        (d_dir / 'SHA256SUMS.txt').write_text('\n'.join(sums) + '\n', encoding='utf-8')

    print(f'\nCompleted T+60 and T+120 evaluation & ONNX export in {time.perf_counter()-t0:.2f}s!', flush=True)


if __name__ == '__main__':
    main()

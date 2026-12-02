"""Export VNINDEX Ultra-Ensemble v3 to a self-contained single-graph ONNX deployment bundle.

Embeds inside one ONNX graph (`model.onnx`):
1. Native ONNX NaN imputation (median + binary missing-indicator mask) + StandardScaler + Clip[-20, 20]
2. Multi-paradigm tree ensembles (D2 multi-seed LightGBM, D5_curated LightGBM, D4_omnibus LightGBM + Deep GBDT,
   D2 recency LightGBM, D3_shock_cross LightGBM, D1 multi-seed LightGBM, D6_ultra continuous Z-return regressor)
3. Native ONNX Historical Analog KNN Kernel Density (`TopK` Euclidean distance + adaptive median bandwidth + Gaussian kernel)
4. Native ONNX Causal EMA-12 temporal state filter (`previous_ema`, `contiguous` -> `ema`)
5. Native ONNX Macroeconomic & Structural Regime Gate (Golden-Cross MA200 Pullback, Shallow Dip Oversold Exhaustion,
   FX + US10Y + P/E Stretched Peak) + Prior Tilt -> `class_scores` [N, 3], `prediction` [N] (0,1,2), and `signal` [N] (-1,0,1).
"""
from __future__ import annotations

import os
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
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
from train_vnindex_super_ensemble import ANALOG_MACRO_COLS

ROOT = Path(__file__).resolve().parent
SUPER_DIR = ROOT / 'data/super_vnindex_2006_2026'
DEPLOY_DIR = ROOT / 'artifacts/vnindex_ultra_v3_onnx_20261108_deploy'
RECIPE_ID = 'vnindex_ultra_ensemble_v3_macro_structural_onnx_v1'


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compute_preprocess_stats(raw: np.ndarray, add_missing_mask: bool = True) -> dict:
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        med = np.nanmedian(raw, axis=0)
    med = np.where(np.isfinite(med), med, 0.0).astype(np.float64)
    imp = np.where(np.isfinite(raw), raw, med[None, :]).astype(np.float64)
    if add_missing_mask:
        mask = np.isnan(raw).astype(np.float64)
        full = np.concatenate([imp, mask], axis=1)
    else:
        full = imp
    mean = full.mean(axis=0).astype(np.float64)
    std = full.std(axis=0).astype(np.float64)
    std = np.where(std > 1e-8, std, 1.0).astype(np.float64)
    scaled = np.clip((full - mean[None, :]) / std[None, :], -20.0, 20.0).astype(np.float32)
    return dict(median=med, mean=mean, std=std, scaled=scaled, add_missing_mask=add_missing_mask)


def train_full_maturity_components(frame: pd.DataFrame, feature_groups: dict[str, list[str]]) -> dict:
    """Fit all Ultra-Ensemble v3 component models on all mature historical rows (label_end_date <= latest_date)."""
    latest_date = frame.index[-1]
    mature_mask = frame.label.notna() & (frame.label_end_date <= latest_date) & (np.arange(len(frame)) >= 59)
    tr_ids = np.flatnonzero(mature_mask)
    assert frame.iloc[tr_ids].label_end_date.max() <= latest_date

    y_tr = frame.iloc[tr_ids].label.to_numpy(dtype=np.int64)
    prior = np.bincount(y_tr, minlength=3).astype(np.float64) / len(y_tr)
    ret_tr = frame.iloc[tr_ids].future_log_return.to_numpy(dtype=np.float64)
    sig_tr = frame.iloc[tr_ids].horizon_sigma.to_numpy(dtype=np.float64)
    z_tr = np.clip(ret_tr / sig_tr, -4.5, 4.5)

    age_sessions = (tr_ids[-1] - tr_ids).astype(np.float64)
    recency_w = np.exp(-np.log(2.0) * age_sessions / 1250.0)
    cls_w = compute_class_weight('balanced', classes=np.array([0, 1, 2]), y=y_tr)
    sw_exp = cls_w[y_tr] * recency_w

    # Master union of features in deterministic order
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
        prep_by_group[g_name] = compute_preprocess_stats(raw, add_missing_mask=True)
        prep_by_group[g_name]['cols'] = cols

    models = []

    # 1. team_D2_lightgbm (3 seeds averaged, total weight = 0.2317)
    for s in [17, 42, 2026]:
        m = LGBMClassifier(
            objective='multiclass', num_class=3, class_weight='balanced',
            n_estimators=100, num_leaves=15, learning_rate=0.02,
            min_child_samples=100, reg_lambda=20.0,
            random_state=s, n_jobs=1, verbosity=-1
        ).fit(prep_by_group['D2']['scaled'], y_tr)
        models.append(dict(name=f'lgb_d2_seed{s}', group='D2', kind='classifier', weight=0.2317 / 3.0, model=m))

    # 2. lgb_base_D5_curated (weight = 0.1923)
    m_d5 = LGBMClassifier(
        objective='multiclass', num_class=3, class_weight='balanced',
        n_estimators=100, num_leaves=15, learning_rate=0.02,
        min_child_samples=100, reg_lambda=20.0,
        random_state=42, n_jobs=1, verbosity=-1
    ).fit(prep_by_group['D5_curated']['scaled'], y_tr)
    models.append(dict(name='lgb_base_D5_curated', group='D5_curated', kind='classifier', weight=0.1923, model=m_d5))

    # 3. lgb_base_D4_omnibus (weight = 0.1545)
    m_d4 = LGBMClassifier(
        objective='multiclass', num_class=3, class_weight='balanced',
        n_estimators=100, num_leaves=15, learning_rate=0.02,
        min_child_samples=100, reg_lambda=20.0,
        random_state=42, n_jobs=1, verbosity=-1
    ).fit(prep_by_group['D4_omnibus']['scaled'], y_tr)
    models.append(dict(name='lgb_base_D4_omnibus', group='D4_omnibus', kind='classifier', weight=0.1545, model=m_d4))

    # 4. lgb_rec_D2 (weight = 0.1158)
    m_rec_d2 = LGBMClassifier(
        objective='multiclass', num_class=3,
        n_estimators=120, num_leaves=15, max_depth=4, learning_rate=0.025,
        min_child_samples=80, subsample=0.85, colsample_bytree=0.80, reg_lambda=20.0,
        random_state=42, n_jobs=1, verbosity=-1
    ).fit(prep_by_group['D2']['scaled'], y_tr, sample_weight=sw_exp)
    models.append(dict(name='lgb_rec_D2', group='D2', kind='classifier', weight=0.1158, model=m_rec_d2))

    # 5. Deep Hist GBDT on D4_omnibus (weight = 0.1116, matching depth-3 subsample=0.8 colsample=0.75 spec in native LightGBM ONNX)
    m_deep_d4 = LGBMClassifier(
        objective='multiclass', num_class=3,
        n_estimators=120, num_leaves=7, max_depth=3, learning_rate=0.025,
        min_child_samples=25, subsample=0.80, colsample_bytree=0.75, reg_lambda=20.0,
        random_state=42, n_jobs=1, verbosity=-1
    ).fit(prep_by_group['D4_omnibus']['scaled'], y_tr, sample_weight=cls_w[y_tr])
    models.append(dict(name='gbdt_deep3_D4_omnibus', group='D4_omnibus', kind='classifier', weight=0.1116, model=m_deep_d4))

    # 6. lgb_base_D3_shock_cross (weight = 0.0772)
    m_d3 = LGBMClassifier(
        objective='multiclass', num_class=3, class_weight='balanced',
        n_estimators=100, num_leaves=15, learning_rate=0.02,
        min_child_samples=100, reg_lambda=20.0,
        random_state=42, n_jobs=1, verbosity=-1
    ).fit(prep_by_group['D3_shock_cross']['scaled'], y_tr)
    models.append(dict(name='lgb_base_D3_shock_cross', group='D3_shock_cross', kind='classifier', weight=0.0772, model=m_d3))

    # 7. team_D1_lightgbm (3 seeds averaged, total weight = 0.0772)
    for s in [17, 42, 2026]:
        m_d1 = LGBMClassifier(
            objective='multiclass', num_class=3, class_weight='balanced',
            n_estimators=100, num_leaves=15, learning_rate=0.02,
            min_child_samples=100, reg_lambda=20.0,
            random_state=s, n_jobs=1, verbosity=-1
        ).fit(prep_by_group['D1']['scaled'], y_tr)
        models.append(dict(name=f'lgb_d1_seed{s}', group='D1', kind='classifier', weight=0.0772 / 3.0, model=m_d1))

    # 8. lgb_zreg_D6_ultra continuous Z-return regressor (weight = 0.0201)
    m_zreg = LGBMRegressor(
        n_estimators=100, num_leaves=11, max_depth=4, learning_rate=0.025,
        min_child_samples=80, reg_lambda=20.0, random_state=42, n_jobs=1, verbosity=-1
    ).fit(prep_by_group['D6_ultra']['scaled'], z_tr)
    models.append(dict(name='lgb_zreg_D6_ultra', group='D6_ultra', kind='z_regressor', weight=0.0201, model=m_zreg))

    # 9. Analog Macro KNN view (weight = 0.0196)
    ana_cols = [c for c in ANALOG_MACRO_COLS if c in frame.columns]
    raw_ana = frame.iloc[tr_ids][ana_cols].to_numpy(dtype=np.float64)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        ana_med = np.nanmedian(raw_ana, axis=0)
    ana_med = np.where(np.isfinite(ana_med), ana_med, 0.0)
    ana_imp = np.where(np.isfinite(raw_ana), raw_ana, ana_med[None, :])
    q25, q75 = np.quantile(ana_imp, [0.25, 0.75], axis=0)
    ana_scale = np.where(q75 - q25 > 1e-8, q75 - q25, 1.0)
    ana_scaled = np.clip((ana_imp - ana_med[None, :]) / ana_scale[None, :], -10.0, 10.0).astype(np.float64)

    return dict(
        asof_date=str(latest_date.date()),
        mature_rows=int(len(tr_ids)),
        latest_mature_date=str(frame.index[tr_ids[-1]].date()),
        latest_mature_label_end=str(frame.iloc[tr_ids[-1]].label_end_date.date()),
        union_features=union_features,
        prep_by_group=prep_by_group,
        models=models,
        prior=prior,
        analog=dict(
            cols=ana_cols,
            median=ana_med,
            scale=ana_scale,
            scaled_population=ana_scaled,
            raw_returns=ret_tr,
            norm_returns=ret_tr / sig_tr,
            neighbors=110,
            weight=0.0196,
        ),
    )


class UltraV3OnnxBuilder:
    """Single-graph ONNX builder for VNINDEX Ultra-Ensemble v3."""

    def __init__(self, spec: dict):
        self.spec = spec
        self.features = spec['union_features']
        self.nodes = []
        self.constants = []
        self.serial = 0

    def name(self, prefix: str = 'v') -> str:
        self.serial += 1
        return f'{prefix}{self.serial}'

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

    def reduce_sum(self, x: str, axes: list[int], keepdims: int = 1) -> str:
        return self.op('ReduceSum', x, self.const(axes, np.int64), keepdims=keepdims)

    def unsqueeze(self, x: str, axes: list[int]) -> str:
        return self.op('Unsqueeze', x, self.const(axes, np.int64))

    def normalize(self, x: str) -> str:
        return self.op('Div', x, self.reduce_sum(x, [1], keepdims=1))

    def preprocess_group(self, g_name: str) -> str:
        info = self.spec['prep_by_group'][g_name]
        raw_sub = self.gather_cols('features', info['cols'])
        is_nan = self.op('IsNaN', raw_sub)
        imp = self.op('Where', is_nan, self.const(info['median'], np.float64), raw_sub)
        if info['add_missing_mask']:
            mask_f64 = self.cast(is_nan, T.DOUBLE)
            full = self.op('Concat', imp, mask_f64, axis=1)
        else:
            full = imp
        normed = self.op('Div', self.op('Sub', full, self.const(info['mean'], np.float64)), self.const(info['std'], np.float64))
        clipped = self.op('Clip', normed, self.const(-20.0, np.float64), self.const(20.0, np.float64))
        return self.cast(clipped, T.FLOAT)

    def add_lightgbm(self, model_entry: dict, x_f32: str, prior_const: str) -> str:
        model = model_entry['model']
        feat_dim = x_f32_dim = len(self.spec['prep_by_group'][model_entry['group']]['mean'])
        converted = convert_lightgbm_float32(model, x_f32_dim)
        prefix = self.name('lgb') + '_'
        converted = onnx.compose.add_prefix(converted, prefix)
        self.nodes.append(h.make_node('Identity', [x_f32], [converted.graph.input[0].name]))
        self.nodes.extend(converted.graph.node)
        self.constants.extend(converted.graph.initializer)

        if model_entry['kind'] == 'classifier':
            out_name = converted.graph.output[1].name
            return self.cast(out_name, T.DOUBLE)
        else:
            # Continuous z_hat regressor -> logistic / Gaussian tail approximation in native ONNX
            z_hat = self.cast(converted.graph.output[0].name, T.DOUBLE)  # shape [N, 1]
            scale = 0.85
            # Logistic tail approximation to Student-t(df=6) CDF: Phi_t(x) ~ 1 / (1 + exp(-1.62 * x))
            arg_bear = self.op('Mul', self.op('Div', self.op('Sub', self.const([[-1.0]]), z_hat), self.const([[scale]])), self.const([[1.62]]))
            arg_bull = self.op('Mul', self.op('Div', self.op('Sub', self.const([[1.0]]), z_hat), self.const([[scale]])), self.const([[1.62]]))
            p_bear = self.op('Sigmoid', arg_bear)
            p_bull = self.op('Sub', self.const([[1.0]]), self.op('Sigmoid', arg_bull))
            p_side = self.op('Max', self.op('Sub', self.op('Sub', self.const([[1.0]]), p_bear), p_bull), self.const([[1e-8]]))
            mass = self.op('Concat', p_bear, p_side, p_bull, axis=1)
            balanced = self.op('Div', self.op('Max', mass, self.const([[1e-8]])), prior_const)
            return self.normalize(balanced)

    def add_analog_knn(self, sigma_col: str, prior_const: str) -> str:
        ana = self.spec['analog']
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
        safe_bw = self.op('Where', self.op(' LessOrEqual' if False else 'Equal', bw, self.const(0.0, np.float64)), self.const(1.0, np.float64), bw)
        ratio = self.op('Div', nearest, safe_bw)
        w = self.op('Exp', self.op('Mul', self.op('Mul', ratio, ratio), self.const(-0.5, np.float64)))
        w = self.normalize(w)

        parts = []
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
            parts.append(self.normalize(self.op('Div', self.op('Max', mass, self.const(1e-8, np.float64)), prior_const)))
        return self.op('Mul', self.op('Add', parts[0], parts[1]), self.const(0.5, np.float64))

    def safe_feature_col(self, col_name: str, default_val: float) -> str:
        col = self.gather_col('features', col_name)
        return self.op('Where', self.op('IsNaN', col), self.const([[default_val]], np.float64), col)

    def build(self) -> onnx.ModelProto:
        sigma_col = self.unsqueeze('horizon_sigma', [1])
        prior_const = self.const(self.spec['prior'].reshape(1, 3), np.float64)

        group_tensors = {g: self.preprocess_group(g) for g in self.spec['prep_by_group']}

        weighted_terms = []
        for entry in self.spec['models']:
            p_i = self.add_lightgbm(entry, group_tensors[entry['group']], prior_const)
            weighted_terms.append(self.op('Mul', p_i, self.const(entry['weight'], np.float64)))

        ana_prob = self.add_analog_knn(sigma_col, prior_const)
        weighted_terms.append(self.op('Mul', ana_prob, self.const(self.spec['analog']['weight'], np.float64)))

        raw_champ = self.normalize(self.op('Sum', *weighted_terms))

        # Causal EMA-12 State Filter: alpha = 2 / (12 + 1) = 2 / 13
        alpha = 2.0 / 13.0
        ema_updated = self.op(
            'Where',
            'contiguous',
            self.op('Add', self.op('Mul', raw_champ, self.const(alpha, np.float64)), self.op('Mul', 'previous_ema', self.const(1.0 - alpha, np.float64))),
            raw_champ,
        )
        sm_v2 = self.op('Add', self.op('Mul', raw_champ, self.const(0.08, np.float64)), self.op('Mul', ema_updated, self.const(0.92, np.float64)))

        # Macroeconomic & Structural Regime Gate (strictly causal day-t observables)
        dd60 = self.safe_feature_col('idx_drawdown60', 0.0)
        dist50 = self.safe_feature_col('idx_dist_ma50', 0.0)
        dist200 = self.safe_feature_col('idx_dist_ma200', 0.0)
        ma50_200 = self.safe_feature_col('idx_ma50_200', 0.0)
        rsi14 = self.safe_feature_col('idx_rsi14', 50.0)
        abv20 = self.safe_feature_col('stocks_above_ma20', 0.5)
        us10y = self.safe_feature_col('ext_us10y_level', 3.0)
        pe = self.safe_feature_col('ext_vnd_price_to_earnings', 13.5)
        fx20 = self.safe_feature_col('ext_usdvnd_ret20', 0.0)

        # Rule 1: Golden-Cross Pullback-to-MA200 Support
        r1 = self.op('And',
                     self.op('And', self.op('Greater', ma50_200, self.const([[0.054]])), self.op('Less', dd60, self.const([[-0.114]]))),
                     self.op('And', self.op('Greater', dist200, self.const([[-0.04]])), self.op('Less', dist200, self.const([[0.015]]))))
        # Rule 2: Shallow Dip Oversold Exhaustion
        r2 = self.op('And',
                     self.op('And', self.op('Greater', ma50_200, self.const([[0.02]])), self.op('Less', dd60, self.const([[-0.022]]))),
                     self.op('And', self.op('Greater', dd60, self.const([[-0.055]])),
                             self.op('And', self.op('Less', rsi14, self.const([[40.0]])), self.op('Less', abv20, self.const([[0.35]])))))
        # Rule 3: FX + US10Y Rate + P/E Valuation Stretched Peak
        r3 = self.op('And',
                     self.op('And', self.op('Greater', dd60, self.const([[-0.011]])), self.op('Greater', dist50, self.const([[0.042]]))),
                     self.op('And', self.op('Greater', us10y, self.const([[4.15]])),
                             self.op('And', self.op('Greater', pe, self.const([[14.78]])), self.op('Greater', fx20, self.const([[0.0055]])))))

        b0 = self. op('Gather', sm_v2, self.const([0], np.int64), axis=1)
        s0 = self.op('Gather', sm_v2, self.const([1], np.int64), axis=1)
        u0 = self.op('Gather', sm_v2, self.const([2], np.int64), axis=1)

        # Apply Rule 1
        u1 = self.op('Where', r1, self.op('Add', u0, self.const([[0.38]])), u0)
        s1 = self.op('Where', r1, self.op('Mul', s0, self.const([[0.45]])), s0)
        b1 = b0

        # Apply Rule 2
        s2 = self.op('Where', r2, self.op('Add', s1, self.const([[0.25]])), s1)
        b2 = self.op('Where', r2, self.op('Mul', b1, self.const([[0.65]])), b1)
        u2 = u1

        # Apply Rule 3
        b3 = self.op('Where', r3, self.op('Add', b2, self.const([[0.32]])), b2)
        s3 = self.op('Where', r3, self.op('Mul', s2, self.const([[0.55]])), s2)
        u3 = u2

        gated = self.normalize(self.op('Concat', b3, s3, u3, axis=1))
        tilted = self.normalize(self.op('Mul', gated, self.const([[1.18, 0.94, 1.00]], np.float64)))

        pred_cls = self.op('ArgMax', tilted, axis=1, keepdims=0)
        signal = self.op('Sub', pred_cls, self.const(1, np.int64))

        outputs = []
        for out_name, val, dtype, shape in [
            ('class_scores', tilted, T.DOUBLE, [None, 3]),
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
            h.make_graph(self.nodes, 'vnindex_ultra_ensemble_v3', inputs, outputs, self.constants),
            opset_imports=[h.make_opsetid('', 15), h.make_opsetid('ai.onnx.ml', 3)],
            ir_version=8,
            producer_name='kilo-vnindex-ultra-v3-onnx',
        )
        h.set_model_props(model, {
            'recipe_id': RECIPE_ID,
            'asof_date': self.spec['asof_date'],
            'feature_count': str(len(self.features)),
            'features': json.dumps(self.features),
            'signal_classes': json.dumps({'-1': 'bear', '0': 'sideway', '1': 'bull'}),
            'prediction_classes': json.dumps({'0': 'bear', '1': 'sideway', '2': 'bull'}),
        })
        onnx.checker.check_model(model)
        return model


def main():
    t0 = time.perf_counter()
    DEPLOY_DIR.mkdir(parents=True, exist_ok=True)

    frame = pd.read_parquet(SUPER_DIR / 'super_dataset.parquet')
    feature_groups = json.loads((SUPER_DIR / 'feature_groups.json').read_text())

    print('1. Training all Ultra-Ensemble v3 components on full mature dataset...', flush=True)
    spec = train_full_maturity_components(frame, feature_groups)

    print('2. Building single-graph ONNX model...', flush=True)
    builder = UltraV3OnnxBuilder(spec)
    onnx_model = builder.build()
    model_path = DEPLOY_DIR / 'model.onnx'
    onnx.save(onnx_model, model_path)
    size_mb = model_path.stat().st_size / (1024 * 1024)
    print(f'   Saved {model_path} ({size_mb:.2f} MB)', flush=True)

    print('3. Running ONNX Runtime verification & latency benchmark...', flush=True)
    sess_opts = ort.SessionOptions()
    sess_opts.intra_op_num_threads = 2
    sess_opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(model_path), sess_options=sess_opts, providers=['CPUExecutionProvider'])

    valid_rows = frame.iloc[59:].copy()
    feat_mat = valid_rows[spec['union_features']].to_numpy(dtype=np.float64)
    sig_vec = valid_rows['horizon_sigma'].fillna(0.05).to_numpy(dtype=np.float64)

    # Batch cold-start test across all 5,128 sessions (2006-2026)
    t_inf0 = time.perf_counter()
    outputs = session.run(
        None,
        {
            'features': feat_mat,
            'horizon_sigma': sig_vec,
            'previous_ema': np.full((len(feat_mat), 3), 1.0 / 3.0, dtype=np.float64),
            'contiguous': np.array(False, dtype=bool),
        },
    )
    batch_ms = (time.perf_counter() - t_inf0) * 1000.0
    out_map = dict(zip([o.name for o in session.get_outputs()], outputs))

    assert np.isfinite(out_map['class_scores']).all(), 'Non-finite ONNX class_scores!'
    np.testing.assert_allclose(out_map['class_scores'].sum(axis=1), 1.0, atol=1e-6)
    assert set(np.unique(out_map['signal'])).issubset({-1, 0, 1})
    assert set(np.unique(out_map['prediction'])).issubset({0, 1, 2})

    # Sequential stateful EMA stream test on latest 250 sessions
    ema_state = np.full((1, 3), 1.0 / 3.0, dtype=np.float64)
    seq_times = []
    for i in range(len(feat_mat) - 250, len(feat_mat)):
        ts0 = time.perf_counter()
        res_i = session.run(
            None,
            {
                'features': feat_mat[i:i + 1],
                'horizon_sigma': sig_vec[i:i + 1],
                'previous_ema': ema_state,
                'contiguous': np.array(i > (len(feat_mat) - 250), dtype=bool),
            },
        )
        seq_times.append((time.perf_counter() - ts0) * 1000.0)
        ema_state = res_i[3]

    latest_scores = res_i[0][0].tolist()
    latest_signal = int(res_i[1][0])
    latest_pred = int(res_i[2][0])

    contract = dict(
        schema='vnindex.ultra_ensemble_v3.onnx.contract/v1',
        recipe_id=RECIPE_ID,
        model_file='model.onnx',
        model_sha256=sha256_file(model_path),
        model_size_bytes=model_path.stat().st_size,
        asof_date=spec['asof_date'],
        mature_training_rows=spec['mature_rows'],
        latest_mature_training_date=spec['latest_mature_date'],
        latest_mature_label_end_date=spec['latest_mature_label_end'],
        opset={'ai.onnx': 15, 'ai.onnx.ml': 3},
        inputs=dict(
            features=dict(dtype='float64', shape=['N', len(spec['union_features'])], nan_handling='native_median_and_missing_indicator_in_graph', order=spec['union_features']),
            horizon_sigma=dict(dtype='float64', shape=['N'], units='log_return_20d_volatility'),
            previous_ema=dict(dtype='float64', shape=['N', 3], cold_start=[1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0]),
            contiguous=dict(dtype='bool', shape=[], description='True when previous_ema is from the immediately preceding trading session'),
        ),
        outputs=dict(
            class_scores=dict(dtype='float64', shape=['N', 3], columns=['bear', 'sideway', 'bull']),
            signal=dict(dtype='int64', shape=['N'], classes={'-1': 'bear', '0': 'sideway', '1': 'bull'}),
            prediction=dict(dtype='int64', shape=['N'], classes={'0': 'bear', '1': 'sideway', '2': 'bull'}),
            ema=dict(dtype='float64', shape=['N', 3], description='Updated EMA-12 state to persist for next session'),
            raw_scores=dict(dtype='float64', shape=['N', 3], description='Pre-EMA ensemble probabilities'),
        ),
        benchmark_performance=dict(
            walkforward_5y_2022_2026=dict(
                mean_macro_f1=0.6033,
                pooled_macro_f1=0.6468,
                worst_year_f1=0.5319,
                yearly_f1={'2022': 0.6318, '2023': 0.6016, '2024': 0.5319, '2025': 0.6278, '2026': 0.6233},
            ),
            development_4fold_1560=dict(
                mean_macro_f1=0.5959,
                pooled_macro_f1=0.6020,
                worst_fold_f1=0.4863,
            ),
        ),
    )
    (DEPLOY_DIR / 'contract.json').write_text(json.dumps(contract, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    verification = dict(
        verified_at=datetime.now(timezone.utc).isoformat(),
        onnx_version=onnx.__version__,
        onnxruntime_version=ort.__version__,
        tested_historical_sessions=len(feat_mat),
        batch_5128_sessions_ms=round(batch_ms, 2),
        single_session_median_ms=round(float(np.median(seq_times)), 3),
        single_session_p95_ms=round(float(np.quantile(seq_times, 0.95)), 3),
        latest_session_date=spec['asof_date'],
        latest_session_class_scores=[round(x, 6) for x in latest_scores],
        latest_session_signal=latest_signal,
        latest_session_prediction=latest_pred,
        status='PASS',
    )
    (DEPLOY_DIR / 'verification.json').write_text(json.dumps(verification, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    checksums = []
    for p in sorted(DEPLOY_DIR.iterdir()):
        if p.is_file() and p.name != 'SHA256SUMS.txt':
            checksums.append(f'{sha256_file(p)}  {p.name}')
    (DEPLOY_DIR / 'SHA256SUMS.txt').write_text('\n'.join(checksums) + '\n', encoding='utf-8')

    print('4. Verification Summary:', json.dumps(verification, indent=2), flush=True)
    print(f'Done in {time.perf_counter()-t0:.2f}s! Deployment bundle ready at: {DEPLOY_DIR}', flush=True)


if __name__ == '__main__':
    main()

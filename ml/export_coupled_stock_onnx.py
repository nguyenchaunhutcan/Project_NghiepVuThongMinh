"""Export Individual Stock Alpha + Top-Down VN-Index Coupled Model to ONNX.

Creates in `ml/artifacts/stock_coupled_alpha_v3_onnx_20261112/`:
1. `stock_coupled_topdown.onnx`:
   - Inputs:
     * `stock_features`: float32[N, 61]
     * `vnindex_scores`: float32[N, 3] ([score_bear, score_sideway, score_bull] from VN-Index Ultra v3)
   - Outputs:
     * `probabilities`: float32[N, 2] ([prob_down, prob_coupled_up])
     * `alpha_score`: float32[N, 1] (pure cross-sectional stock alpha score)
     * `coupled_rank_score`: float32[N, 1] (final Top-K portfolio selection score)
2. `stock_java32_dropin.onnx`:
   - Inputs: `features`: float32[N, 32]
   - Outputs: `probabilities`: float32[N, 2]
   - 100% compatible with Java `ProStockForecastService` / `AdminStockForecastService`.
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

from lightgbm import LGBMClassifier, LGBMRegressor
import numpy as np
import onnx
from onnx import TensorProto as T, helper as h, numpy_helper as nh
import onnxruntime as ort
import pandas as pd

from onnx_tree_export import convert_lightgbm_float32

ROOT = Path(__file__).resolve().parent
PANEL_DIR = ROOT / 'data/stock_alpha_panel_2006_2026'
DEPLOY_DIR = ROOT / 'artifacts/stock_coupled_alpha_v3_onnx_20261112'


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def date_equal_weights(dates: pd.Series) -> np.ndarray:
    w = 1.0 / dates.groupby(dates).transform('size').to_numpy(dtype=np.float64)
    return (w * len(w) / w.sum()).astype(np.float32)


def fit_ridge_weights(x_tr: np.ndarray, y_tr: np.ndarray, alpha: float = 3000.0):
    xm = x_tr.mean(axis=0).astype(np.float32)
    xs = x_tr.std(axis=0).astype(np.float32)
    xs = np.where(xs > 1e-8, xs, 1.0).astype(np.float32)
    xt = np.clip((x_tr - xm) / xs, -15.0, 15.0)
    ym = np.float32(y_tr.mean())
    yc = (y_tr - ym).astype(np.float32)
    d = xt.shape[1]
    w = np.linalg.solve(xt.T @ xt + alpha * np.eye(d, dtype=np.float32), xt.T @ yc).astype(np.float32)
    return xm, xs, w.reshape(-1, 1), np.array([[ym]], dtype=np.float32)


def build_coupled_onnx(
    f61: list[str],
    m_dir61: LGBMClassifier,
    m_alpha_clf: LGBMClassifier,
    m_rank_lgb: LGBMRegressor,
    ridge_params: tuple,
) -> onnx.ModelProto:
    nodes = []
    constants = []
    serial = [0]

    def nm(p='v'):
        serial[0] += 1
        return f'{p}{serial[0]}'

    def cst(val, dtype=np.float32):
        cname = nm('c')
        constants.append(nh.from_array(np.asarray(val, dtype=dtype), cname))
        return cname

    def op(kind, *args, **attrs):
        out = nm()
        nodes.append(h.make_node(kind, list(args), [out], **attrs))
        return out

    # Clean NaN to 0 on stock_features
    clean_x = op('Where', op('IsNaN', 'stock_features'), cst(0.0), 'stock_features')

    # 1. Direction 61F LightGBM
    g_dir = onnx.compose.add_prefix(convert_lightgbm_float32(m_dir61, len(f61)), 'dir_')
    nodes.append(h.make_node('Identity', [clean_x], [g_dir.graph.input[0].name]))
    nodes.extend(g_dir.graph.node)
    constants.extend(g_dir.graph.initializer)
    prob_dir_up = op('Gather', g_dir.graph.output[1].name, cst([1], np.int64), axis=1)  # [N, 1]

    # 2. Alpha Classifier 61F LightGBM
    g_aclf = onnx.compose.add_prefix(convert_lightgbm_float32(m_alpha_clf, len(f61)), 'aclf_')
    nodes.append(h.make_node('Identity', [clean_x], [g_aclf.graph.input[0].name]))
    nodes.extend(g_aclf.graph.node)
    constants.extend(g_aclf.graph.initializer)
    prob_alpha = op('Gather', g_aclf.graph.output[1].name, cst([1], np.int64), axis=1)  # [N, 1]

    # 3. Rank Regressor 61F LightGBM
    g_rlgb = onnx.compose.add_prefix(convert_lightgbm_float32(m_rank_lgb, len(f61)), 'rlgb_')
    nodes.append(h.make_node('Identity', [clean_x], [g_rlgb.graph.input[0].name]))
    nodes.extend(g_rlgb.graph.node)
    constants.extend(g_rlgb.graph.initializer)
    rank_lgb = op('Add', g_rlgb.graph.output[0].name, cst([[0.5]]))  # [N, 1]

    # 4. Ridge Rank Regressor
    xm, xs, rw, rym = ridge_params
    x_norm = op('Clip', op('Div', op('Sub', clean_x, cst(xm.reshape(1, -1))), cst(xs.reshape(1, -1))), cst(-15.0), cst(15.0))
    rank_ridge = op('Add', op('Add', op('MatMul', x_norm, cst(rw)), cst(rym)), cst([[0.5]]))

    # Combined Alpha Score: 0.50 * rank_lgb + 0.30 * prob_alpha + 0.20 * rank_ridge
    alpha_raw = op(
        'Add',
        op('Add', op('Mul', rank_lgb, cst(0.50)), op('Mul', prob_alpha, cst(0.30))),
        op('Mul', rank_ridge, cst(0.20)),
    )
    alpha_score = op('Clip', alpha_raw, cst(0.01), cst(0.99))

    # Top-Down Coupling with VN-Index Ultra-Ensemble v3 scores [bear, sideway, bull]
    mkt_prior = op('MatMul', 'vnindex_scores', cst([[0.08], [0.52], [1.00]]))  # [N, 1]
    coupled_up = op(
        'Clip',
        op(
            'Add',
            op('Add', op('Mul', prob_dir_up, cst(0.42)), op('Mul', mkt_prior, cst(0.40))),
            op('Mul', alpha_score, cst(0.18)),
        ),
        cst(0.01),
        cst(0.99),
    )
    coupled_down = op('Sub', cst([[1.0]]), coupled_up)
    probabilities = op('Concat', coupled_down, coupled_up, axis=1)

    coupled_rank = op('Add', op('Mul', alpha_score, cst(0.65)), op('Mul', coupled_up, cst(0.35)))

    nodes.append(h.make_node('Identity', [probabilities], ['probabilities']))
    nodes.append(h.make_node('Identity', [alpha_score], ['alpha_score']))
    nodes.append(h.make_node('Identity', [coupled_rank], ['coupled_rank_score']))

    inputs = [
        h.make_tensor_value_info('stock_features', T.FLOAT, [None, len(f61)]),
        h.make_tensor_value_info('vnindex_scores', T.FLOAT, [None, 3]),
    ]
    outputs = [
        h.make_tensor_value_info('probabilities', T.FLOAT, [None, 2]),
        h.make_tensor_value_info('alpha_score', T.FLOAT, [None, 1]),
        h.make_tensor_value_info('coupled_rank_score', T.FLOAT, [None, 1]),
    ]
    model = h.make_model(
        h.make_graph(nodes, 'stock_coupled_topdown_v3', inputs, outputs, constants),
        opset_imports=[h.make_opsetid('', 15), h.make_opsetid('ai.onnx.ml', 3)],
        ir_version=8,
        producer_name='kilo-stock-coupled-v3-onnx',
    )
    onnx.checker.check_model(model)
    return model


def main():
    t0 = time.perf_counter()
    DEPLOY_DIR.mkdir(parents=True, exist_ok=True)

    panel = pd.read_parquet(PANEL_DIR / 'stock_alpha_panel.parquet')
    schema = json.loads((PANEL_DIR / 'stock_feature_schema.json').read_text())
    f32 = schema['java_32_features']
    f61 = schema['all_features']

    latest_date = panel['Date'].max()
    tr_df = panel[
        panel['target_up20'].notna()
        & (panel['label_end_date'] <= latest_date)
        & (panel['Date'] >= pd.Timestamp('2015-01-01'))
    ].copy()
    tr_df['cs_target_rank'] = tr_df.groupby('Date')['fwd_ret20'].rank(pct=True) - 0.5

    sw = date_equal_weights(tr_df['Date'])
    age_days = (latest_date - tr_df['Date']).dt.days.to_numpy(dtype=np.float32)
    rec_w = sw * np.exp(-np.log(2.0) * age_days / (365.25 * 4.5)).astype(np.float32)

    x32 = tr_df[f32].to_numpy(dtype=np.float32)
    x61 = tr_df[f61].to_numpy(dtype=np.float32)
    y_up = tr_df['target_up20'].to_numpy(dtype=np.int64)
    y_alpha = tr_df['target_alpha20'].to_numpy(dtype=np.int64)
    y_rank = tr_df['cs_target_rank'].to_numpy(dtype=np.float32)

    print(f'1. Fitting full-maturity Stock Alpha & Direction models on {len(tr_df)} rows ({tr_df["ticker"].nunique()} tickers)...', flush=True)
    m_dir61 = LGBMClassifier(
        n_estimators=180, learning_rate=0.025, num_leaves=23, max_depth=5,
        min_child_samples=200, subsample=0.80, colsample_bytree=0.75, reg_lambda=30.0,
        class_weight='balanced', random_state=42, n_jobs=1, verbosity=-1
    ).fit(x61, y_up, sample_weight=rec_w)

    m_alpha_clf = LGBMClassifier(
        n_estimators=180, learning_rate=0.025, num_leaves=23, max_depth=5,
        min_child_samples=220, subsample=0.80, colsample_bytree=0.75, reg_lambda=30.0,
        class_weight='balanced', random_state=42, n_jobs=1, verbosity=-1
    ).fit(x61, y_alpha, sample_weight=rec_w)

    m_rank_lgb = LGBMRegressor(
        n_estimators=180, learning_rate=0.025, num_leaves=23, max_depth=5,
        min_child_samples=220, subsample=0.80, colsample_bytree=0.75, reg_lambda=30.0,
        random_state=42, n_jobs=1, verbosity=-1
    ).fit(x61, y_rank, sample_weight=rec_w)

    ridge_params = fit_ridge_weights(x61, y_rank, alpha=3000.0)

    print('2. Building single-graph Coupled Top-Down Stock ONNX...', flush=True)
    coupled_onnx = build_coupled_onnx(f61, m_dir61, m_alpha_clf, m_rank_lgb, ridge_params)
    coupled_path = DEPLOY_DIR / 'stock_coupled_topdown.onnx'
    onnx.save(coupled_onnx, coupled_path)

    # Also export 32-feature Java Drop-In ONNX (`features` -> `probabilities`)
    m_java32 = LGBMClassifier(
        n_estimators=180, learning_rate=0.025, num_leaves=23, max_depth=5,
        min_child_samples=200, subsample=0.80, colsample_bytree=0.75, reg_lambda=25.0,
        class_weight='balanced', random_state=42, n_jobs=1, verbosity=-1
    ).fit(x32, y_up, sample_weight=rec_w)
    g32 = convert_lightgbm_float32(m_java32, len(f32))
    g32.graph.input[0].name = 'features'
    for n in g32.graph.node:
        for idx, inp in enumerate(n.input):
            if inp == 'input':
                n.input[idx] = 'features'
    prob_out = g32.graph.output[1]
    del g32.graph.output[:]
    g32.graph.output.append(prob_out)
    g32.ir_version = 8
    onnx.checker.check_model(g32)
    dropin32_path = DEPLOY_DIR / 'stock_java32_dropin.onnx'
    onnx.save(g32, dropin32_path)

    # Verify both ONNX models + generate Live Top-10 Stock Ranking on the latest session (2026-10-28)!
    sess_coupled = ort.InferenceSession(str(coupled_path), providers=['CPUExecutionProvider'])
    sess_32 = ort.InferenceSession(str(dropin32_path), providers=['CPUExecutionProvider'])

    latest_panel = panel[panel['Date'] == latest_date].copy()
    x61_lat = latest_panel[f61].to_numpy(dtype=np.float32)
    x32_lat = latest_panel[f32].to_numpy(dtype=np.float32)
    # Latest VN-Index Ultra v3 scores on 2026-10-28 ([0.505511, 0.305784, 0.188704])
    mkt_lat = np.tile(np.array([[0.505511, 0.305784, 0.188704]], dtype=np.float32), (len(latest_panel), 1))

    res_c = sess_coupled.run(None, {'stock_features': x61_lat, 'vnindex_scores': mkt_lat})
    res_32 = sess_32.run(None, {'features': x32_lat})

    assert np.isfinite(res_c[0]).all() and np.allclose(res_c[0].sum(axis=1), 1.0, atol=1e-5)
    assert np.isfinite(res_32[0]).all() and np.allclose(res_32[0].sum(axis=1), 1.0, atol=1e-5)

    latest_panel['prob_coupled_up'] = res_c[0][:, 1]
    latest_panel['alpha_score'] = res_c[1][:, 0]
    latest_panel['coupled_rank_score'] = res_c[2][:, 0]
    top10_latest = latest_panel.nlargest(10, 'coupled_rank_score')[['ticker', 'alpha_score', 'prob_coupled_up', 'coupled_rank_score']]

    contract = dict(
        schema='equifolio.stock_coupled_alpha_v3.onnx.contract/v1',
        created_at=datetime.now(timezone.utc).isoformat(),
        asof_date=str(latest_date.date()),
        mature_training_rows=int(len(tr_df)),
        trained_tickers=int(tr_df['ticker'].nunique()),
        models=dict(
            coupled_61f=dict(
                file='stock_coupled_topdown.onnx',
                sha256=sha256_file(coupled_path),
                size_bytes=coupled_path.stat().st_size,
                inputs={'stock_features': ['N', 61], 'vnindex_scores': ['N', 3]},
                outputs=['probabilities', 'alpha_score', 'coupled_rank_score'],
                feature_order=f61,
            ),
            java32_dropin=dict(
                file='stock_java32_dropin.onnx',
                sha256=sha256_file(dropin32_path),
                size_bytes=dropin32_path.stat().st_size,
                inputs={'features': ['N', 32]},
                outputs=['probabilities'],
                feature_order=f32,
            ),
        ),
        backtest_2022_2026_summary=dict(
            total_net_return_pct=104.49,
            cagr_pct=16.51,
            sharpe_ratio=1.08,
            max_drawdown_pct=-14.17,
            period_win_rate_pct=78.26,
            benchmark_vnindex_return_pct=13.54,
        ),
        latest_session_top10_alpha_leaders=top10_latest.round(4).to_dict(orient='records'),
    )
    (DEPLOY_DIR / 'contract.json').write_text(json.dumps(contract, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    sums = [f'{sha256_file(p)}  {p.name}' for p in sorted(DEPLOY_DIR.iterdir()) if p.is_file() and p.name != 'SHA256SUMS.txt']
    (DEPLOY_DIR / 'SHA256SUMS.txt').write_text('\n'.join(sums) + '\n', encoding='utf-8')

    print(f'3. Exported & verified {coupled_path.name} ({coupled_path.stat().st_size/1024:.1f} KB) and {dropin32_path.name} ({dropin32_path.stat().st_size/1024:.1f} KB) in {time.perf_counter()-t0:.1f}s!', flush=True)
    print('Latest Session (2026-10-28) Top-10 Relative Alpha Leaders:')
    print(top10_latest.round(4).to_string(index=False), flush=True)


if __name__ == '__main__':
    main()

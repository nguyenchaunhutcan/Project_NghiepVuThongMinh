"""Reproducible standalone D0-D6 benchmark; never overwrites production artifacts.

Run with the repository's WSL Python environment. Outer test dates are the frozen
2022-2026 benchmark. MLP epoch selection uses a purged inner chronological split;
the selected epoch count is then used to refit all mature outer training rows.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import random
import time
import warnings
from pathlib import Path

os.environ.setdefault('OMP_NUM_THREADS', '4')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '4')
os.environ.setdefault('MKL_NUM_THREADS', '4')

import joblib
import numpy as np
import pandas as pd
import sklearn
import torch
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_class_weight
from torch import nn
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parent
MODELS = ['xgboost', 'decision_tree', 'lightgbm', 'random_forest', 'logistic', 'mlp']
CONFIG = {
    'xgboost': dict(n_estimators=300, max_depth=3, learning_rate=0.03,
                    min_child_weight=25, reg_lambda=20.0, subsample=0.8,
                    colsample_bytree=0.8, objective='multi:softprob', num_class=3,
                    tree_method='hist', n_jobs=4),
    'decision_tree': dict(max_depth=5, min_samples_leaf=60, class_weight='balanced'),
    'lightgbm': dict(n_estimators=300, num_leaves=15, max_depth=5,
                     learning_rate=0.03, min_child_samples=80, reg_lambda=20.0,
                     class_weight='balanced', objective='multiclass', num_class=3,
                     n_jobs=4, verbosity=-1),
    'random_forest': dict(n_estimators=300, max_depth=8, min_samples_leaf=20,
                          max_features='sqrt', class_weight='balanced', n_jobs=4),
    'logistic': dict(C=0.1, max_iter=3000, solver='lbfgs', class_weight='balanced'),
    'mlp': dict(hidden_layers=[128, 64], dropout=0.2, learning_rate=0.001,
                weight_decay=0.001, batch_size=256, max_epochs=200, patience=20,
                inner_validation_max_rows=252),
}


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str,
                              allow_nan=False), encoding='utf-8')
    tmp.replace(path)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def preprocess(raw, train_ids, eval_ids):
    imputer = SimpleImputer(strategy='median', keep_empty_features=True)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        tr = imputer.fit_transform(raw[train_ids])
        ev = imputer.transform(raw[eval_ids])
    tr = np.concatenate([tr, np.isnan(raw[train_ids]).astype(float)], axis=1)
    ev = np.concatenate([ev, np.isnan(raw[eval_ids]).astype(float)], axis=1)
    scaler = StandardScaler()
    tr = np.clip(scaler.fit_transform(tr), -20, 20).astype(np.float32)
    ev = np.clip(scaler.transform(ev), -20, 20).astype(np.float32)
    assert np.isfinite(tr).all() and np.isfinite(ev).all()
    return tr, ev, imputer, scaler


def network(n_inputs):
    return nn.Sequential(nn.Linear(n_inputs, 128), nn.ReLU(), nn.Dropout(0.2),
                         nn.Linear(128, 64), nn.ReLU(), nn.Dropout(0.2),
                         nn.Linear(64, 3))


def train_mlp(x, y, seed, epochs, device, validation=None):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    model = network(x.shape[1]).to(device)
    weights = compute_class_weight('balanced', classes=np.arange(3), y=y)
    loss_fn = nn.CrossEntropyLoss(weight=torch.tensor(weights, dtype=torch.float32,
                                                       device=device))
    opt = torch.optim.AdamW(model.parameters(), lr=0.001, weight_decay=0.001)
    xt = torch.tensor(x, device=device)
    yt = torch.tensor(y, dtype=torch.long, device=device)
    history = []
    best_f1, best_epoch, stale = -1.0, 1, 0
    xv = torch.tensor(validation[0], device=device) if validation else None
    for epoch in range(1, epochs + 1):
        model.train()
        order = torch.randperm(len(y), device=device)
        total = 0.0
        for start in range(0, len(y), 256):
            ids = order[start:start + 256]
            opt.zero_grad(set_to_none=True)
            loss = loss_fn(model(xt[ids]), yt[ids])
            loss.backward()
            opt.step()
            total += float(loss.detach().cpu()) * len(ids)
        rec = dict(epoch=epoch, train_weighted_loss=total / len(y))
        if validation:
            model.eval()
            with torch.no_grad():
                pred = model(xv).argmax(1).cpu().numpy()
            value = float(f1_score(validation[1], pred, labels=[0, 1, 2],
                                   average='macro', zero_division=0))
            rec['validation_macro_f1'] = value
            if value > best_f1 + 1e-8:
                best_f1, best_epoch, stale = value, epoch, 0
            else:
                stale += 1
        history.append(rec)
        if validation and stale >= 20:
            break
    return model.cpu(), history, best_epoch if validation else epochs


def scores_for(model, x, is_mlp=False):
    if is_mlp:
        model.eval()
        with torch.no_grad():
            return model(torch.tensor(x)).softmax(1).numpy()
    return model.predict_proba(x)


def fit_classical(name, x, y, seed):
    params = dict(CONFIG[name], random_state=seed)
    cls = {'xgboost': XGBClassifier, 'decision_tree': DecisionTreeClassifier,
           'lightgbm': LGBMClassifier, 'random_forest': RandomForestClassifier,
           'logistic': LogisticRegression}[name]
    model = cls(**params)
    kwargs = {}
    if name == 'xgboost':
        cw = compute_class_weight('balanced', classes=np.arange(3), y=y)
        kwargs['sample_weight'] = cw[y]
    with warnings.catch_warnings(record=True) as ws:
        warnings.simplefilter('always')
        model.fit(x, y, **kwargs)
    return model, [str(w.message) for w in ws]


def training_rounds(name, model):
    if name == 'xgboost':
        return int(model.get_booster().num_boosted_rounds())
    if name == 'lightgbm':
        return int(model.n_estimators_)
    if name == 'random_forest':
        return len(model.estimators_)
    if name == 'decision_tree':
        return 1
    if name == 'logistic':
        return int(np.max(model.n_iter_))
    return None


def report(out, results):
    frame = pd.DataFrame(results)
    frame.to_csv(out / 'metrics_all_folds.csv', index=False)
    agg = frame.groupby(['feature_set', 'model']).agg(
        mean_macro_f1=('macro_f1', 'mean'), std_year_macro_f1=('macro_f1', 'std'),
        worst_year_macro_f1=('macro_f1', 'min'), mean_accuracy=('accuracy', 'mean'),
        mean_bear_recall=('bear_recall', 'mean'), completed_folds=('fold', 'count'),
        mean_fit_seconds=('fit_seconds', 'mean')).reset_index()
    agg = agg.sort_values('mean_macro_f1', ascending=False)
    agg.to_csv(out / 'summary.csv', index=False)
    lines = ['# Benchmark mới: 6 model đơn lẻ trên D0–D6', '',
             'Xuất từ lần chạy thực tế ngày 10/11/2026. Seed 42. Không dùng EMA, gate hoặc trộn model.', '',
             '## Giao thức và “đủ dữ liệu”', '',
             '- Dùng toàn bộ mẫu lịch sử đủ nhãn tại mỗi mốc, không cắt còn vài năm gần nhất.',
             '- 5 fold 2022–2026, đúng 1.179 ngày test đã đóng băng từ benchmark cũ. Năm 2026 chỉ đến 30/09.',
             '- Train: Date < ngày test đầu, label_end_date < ngày test đầu, label hợp lệ, vị trí dòng >=59.',
             '- Không thể train trên toàn bộ cả giai đoạn test rồi gọi đó là test ngoài mẫu.',
             '- Điền thiếu bằng median Train, nối cờ thiếu, StandardScaler fit Train, chặn đầu vào chuẩn hóa trong [-20,20].',
             '- Các bộ đầu vào có 32/52/72/152/243/233/257 cột thô. Số chiều sau cờ thiếu gấp đôi.',
             '- Nhãn 0 Bear, 1 Sideway, 2 Bull: lợi suất log T+20 so với ±STD20(log-return)×sqrt(20).',
             '- Cấu hình cố định, dùng giống nhau giữa các bộ, không chọn tham số bằng outer test. Đây không phải lặp lại tìm kiếm 20 trial của benchmark cũ.',
             '- Điểm so các bộ trên lịch sử là đánh giá hồi cứu; không phải holdout tương lai mới hoặc lợi nhuận giao dịch.', '',
             '## Epoch và các vòng học', '',
             'Chỉ MLP dùng epoch. MLP chọn epoch bằng phần cuối của Train (tối đa 252 mẫu validation), purge nhãn chạm validation; fit tiền xử lý riêng cho inner Train. Tối đa 200 epoch, patience 20. Sau đó khởi tạo lại model và train trên TOÀN BỘ outer Train đúng số epoch đã chọn, rồi test một lần.', '',
             'Cây quyết định là 1 cây; Random Forest là số cây; LightGBM/XGBoost là vòng boosting; Logistic Regression là số vòng solver. Không gọi các con số đó là epoch.', '',
             '## Ma trận Mean Macro-F1 (%)', '',
             '| Model | D0 | D1 | D2 | D3 | D4 | D5 | D6 |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for m in MODELS:
        vals = []
        for ds in ['D0', 'D1', 'D2', 'D3_shock_cross', 'D4_omnibus', 'D5_curated', 'D6_ultra']:
            rs = agg[(agg.model == m) & (agg.feature_set == ds)]
            vals.append(f'{rs.iloc[0].mean_macro_f1 * 100:.2f}' if len(rs) and rs.iloc[0].completed_folds == 5 else 'chưa đủ fold')
        lines.append('| ' + m + ' | ' + ' | '.join(vals) + ' |')
    lines += ['', '## Toàn bộ điểm từng fold và số vòng thực chạy', '',
              '| Bộ | Model | Năm | Train | Test | Macro-F1 % | Epoch MLP | Vòng/cây/solver |',
              '|---|---|---:|---:|---:|---:|---:|---:|']
    for r in results:
        lines.append(f"| {r['feature_set']} | {r['model']} | {r['fold']} | {r['n_train']} | {r['n_test']} | {r['macro_f1']*100:.2f} | {r.get('epochs', 'n.a.')} | {r.get('training_rounds', 'n.a.')} |")
    lines += ['', '## Toàn bộ tham số', '', '```json',
              json.dumps(CONFIG, ensure_ascii=False, indent=2), '```', '',
              'Seed=42 cho mọi model. XGBoost dùng sample_weight cân bằng lớp; các classifier còn lại dùng class_weight hoặc weighted CrossEntropy tương ứng.', '',
              '## File chi tiết và cách tái lập', '',
              '- `run_manifest.json`: hash dữ liệu/code, môi trường và giao thức.',
              '- `runs/<bộ>/<năm>/<model>/metrics.json`: điểm, mẫu, ngày, tham số thực tế, vòng học, cảnh báo.',
              '- `predictions.csv`: nhãn thật, dự đoán và ba điểm lớp của mọi ngày test.',
              '- `epoch_selection.csv` và `refit_training.csv`: đường học MLP khi chọn epoch và train lại.',
              '- `model.joblib`: model và tiền xử lý từng fold.',
              '- `final_refits/`: train cuối trên toàn bộ 5.108 mẫu đủ nhãn đến 28/10/2026; KHÔNG tính điểm ngoài mẫu từ các refit này.',
              '- `verification.json`: đối chiếu dự đoán lưu, Macro-F1, ngày kết thúc nhãn và reload model cuối.', '',
              'Script mới: `ml/train_vnindex_single_models_full.py`. Script benchmark đơn cũ: `ml/reports/team_trend_all_history_20261106/source_snapshot.py`.', '',
              'Tổ hợp 60,33% được tạo bởi `ml/build_final_vnindex_champion.py`, dùng các luồng `ml/train_vnindex_super_ensemble.py` và `ml/train_vnindex_ultra_v2.py`. Đó là kiến trúc khác, không phải điểm của một classifier đơn. Script xuất ONNX là `ml/export_vnindex_ultra_v3_onnx.py`; bản xuất có các khác biệt đã ghi trong tài liệu hướng dẫn.', '']
    (out / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'reports/single_models_full_20261110')
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    data_path = ROOT / 'data/super_vnindex_2006_2026/super_dataset.parquet'
    groups_path = data_path.with_name('feature_groups.json')
    frame = pd.read_parquet(data_path).sort_index()
    groups = json.loads(groups_path.read_text())
    folds = json.loads((ROOT / 'reports/team_trend_all_history_20261106/folds.json').read_text())
    assert frame.index.is_unique and len(frame) == 5187
    assert [len(v) for v in groups.values()] == [32, 52, 72, 152, 243, 233, 257]
    assert not any(c in cols for cols in groups.values() for c in ['label', 'future_log_return', 'label_end_date'])
    torch.set_num_threads(2)
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True, warn_only=True)
    manifest = dict(dataset_sha256=sha(data_path), groups_sha256=sha(groups_path),
                    source_sha256=sha(__file__), raw_rows=len(frame),
                    feature_counts={k: len(v) for k, v in groups.items()},
                    seed=42, device=device, python=platform.python_version(),
                    sklearn=sklearn.__version__, torch=torch.__version__,
                    label_version='vol20_1sigma_log_T20', configs=CONFIG,
                    same_frozen_test_dates=True, date='2026-11-10')
    if (out / 'run_manifest.json').exists():
        old = json.loads((out / 'run_manifest.json').read_text())
        for key in ['dataset_sha256', 'groups_sha256', 'source_sha256']:
            assert old[key] == manifest[key], f'Resume mismatch: {key}'
    write_json(out / 'run_manifest.json', manifest)
    mature = frame.label.notna().to_numpy() & (np.arange(len(frame)) >= 59)
    results = []
    started = time.time()
    for group, cols in groups.items():
        raw = frame[cols].to_numpy(float)
        for fold in folds:
            year = fold['year']
            ids = frame.index.get_indexer(pd.to_datetime(fold['evaluation_dates']))
            assert (ids >= 0).all()
            boundary = frame.index[ids[0]]
            tr = np.flatnonzero(mature & (frame.index < boundary) & (frame.label_end_date < boundary))
            assert len(tr) == fold['train_rows']
            assert frame.iloc[tr].label_end_date.max() < boundary
            x, xe, imputer, scaler = preprocess(raw, tr, ids)
            y = frame.iloc[tr].label.to_numpy(int)
            ye = frame.iloc[ids].label.to_numpy(int)
            for name in MODELS:
                task = out / 'runs' / group / str(year) / name
                task.mkdir(parents=True, exist_ok=True)
                if (task / 'metrics.json').exists():
                    results.append(json.loads((task / 'metrics.json').read_text()))
                    continue
                tick = time.perf_counter()
                meta = {}
                if name == 'mlp':
                    nval = min(252, max(100, len(tr) // 5))
                    vi = tr[-nval:]
                    vb = frame.index[vi[0]]
                    ti = tr[frame.iloc[tr].label_end_date.to_numpy() < vb.to_datetime64()]
                    assert frame.iloc[ti].label_end_date.max() < vb
                    xi, xv, _, _ = preprocess(raw, ti, vi)
                    _, history, epochs = train_mlp(xi, frame.iloc[ti].label.to_numpy(int),
                        42, 200, device, (xv, frame.iloc[vi].label.to_numpy(int)))
                    pd.DataFrame(history).to_csv(task / 'epoch_selection.csv', index=False)
                    model, training, _ = train_mlp(x, y, 42, epochs, device)
                    pd.DataFrame(training).to_csv(task / 'refit_training.csv', index=False)
                    meta.update(epochs=int(epochs), selection_epochs_executed=len(history),
                                inner_train_rows=len(ti), inner_validation_rows=len(vi),
                                inner_max_train_label_end=str(frame.iloc[ti].label_end_date.max().date()),
                                inner_validation_start=str(vb.date()))
                    warn = []
                else:
                    model, warn = fit_classical(name, x, y, 42)
                    meta['training_rounds'] = training_rounds(name, model)
                scores = scores_for(model, xe, name == 'mlp')
                pred = scores.argmax(axis=1)
                assert np.isfinite(scores).all() and np.allclose(scores.sum(axis=1), 1, atol=1e-5)
                clsrep = classification_report(ye, pred, labels=[0, 1, 2],
                                               output_dict=True, zero_division=0)
                rec = dict(feature_set=group, model=name, fold=year, seed=42,
                    n_train=len(tr), n_test=len(ids), raw_feature_count=len(cols),
                    processed_feature_count=x.shape[1],
                    train_start=str(frame.index[tr[0]].date()),
                    train_end=str(frame.index[tr[-1]].date()),
                    max_train_label_end=str(frame.iloc[tr].label_end_date.max().date()),
                    test_start=str(boundary.date()), test_end=str(frame.index[ids[-1]].date()),
                    macro_f1=float(f1_score(ye, pred, labels=[0, 1, 2], average='macro', zero_division=0)),
                    accuracy=float(accuracy_score(ye, pred)), bear_recall=clsrep['0']['recall'],
                    fit_seconds=time.perf_counter() - tick, warnings=warn, **meta)
                pd.DataFrame(dict(Date=frame.index[ids], y_true=ye, y_pred=pred,
                    score_bear=scores[:, 0], score_sideway=scores[:, 1],
                    score_bull=scores[:, 2])).to_csv(task / 'predictions.csv', index=False)
                write_json(task / 'classification_report.json', clsrep)
                write_json(task / 'confusion_matrix.json', confusion_matrix(ye, pred, labels=[0, 1, 2]).tolist())
                write_json(task / 'parameters.json', dict(config=CONFIG[name], seed=42, **meta))
                artifact = dict(model_name=name, model=model, imputer=imputer, scaler=scaler,
                                feature_names=cols, raw_feature_count=len(cols))
                joblib.dump(artifact, task / 'model.joblib', compress=3)
                write_json(task / 'metrics.json', rec)
                results.append(rec)
                write_json(out / 'progress.json', dict(status='RUNNING', completed=len(results),
                           expected=210, last=f'{group}/{year}/{name}', elapsed_seconds=time.time()-started))
                print(f"[{len(results):03d}/210] {group} {year} {name}: F1={rec['macro_f1']:.4f}, train={len(tr)}, {rec['fit_seconds']:.1f}s {meta}", flush=True)
        report(out, results)
    assert len(results) == 210
    # Refit every combination on all labels known at the last available close.
    latest = frame.index[-1]
    alltr = np.flatnonzero(mature & (frame.label_end_date <= latest))
    assert len(alltr) == 5108
    all_y = frame.iloc[alltr].label.to_numpy(int)
    final_receipts = []
    for group, cols in groups.items():
        raw = frame[cols].to_numpy(float)
        x, xe, imputer, scaler = preprocess(raw, alltr, np.array([len(frame)-1]))
        for name in MODELS:
            task = out / 'final_refits' / group / name
            task.mkdir(parents=True, exist_ok=True)
            tick = time.perf_counter()
            if name == 'mlp':
                epochs = next(r['epochs'] for r in results if r['feature_set'] == group and r['model'] == name and r['fold'] == 2026)
                model, history, _ = train_mlp(x, all_y, 42, epochs, device)
                pd.DataFrame(history).to_csv(task / 'training_history.csv', index=False)
                extra = dict(epochs=int(epochs), epoch_source='2026 fold inner validation only')
            else:
                model, warn = fit_classical(name, x, all_y, 42)
                extra = dict(training_rounds=training_rounds(name, model), warnings=warn)
            artifact = dict(model_name=name, model=model, imputer=imputer, scaler=scaler,
                            feature_names=cols, raw_feature_count=len(cols))
            joblib.dump(artifact, task / 'model.joblib', compress=3)
            before = scores_for(model, xe, name == 'mlp')
            reloaded = joblib.load(task / 'model.joblib')
            assert np.allclose(before, scores_for(reloaded['model'], xe, name == 'mlp'), atol=1e-7)
            receipt = dict(group=group, model=name, n_train=len(alltr),
                           asof=str(latest.date()), train_end=str(frame.index[alltr[-1]].date()),
                           max_train_label_end=str(frame.iloc[alltr].label_end_date.max().date()),
                           model_sha256=sha(task / 'model.joblib'),
                           fit_seconds=time.perf_counter()-tick,
                           in_sample_metric_not_reported=True, reload_parity=True, **extra)
            write_json(task / 'receipt.json', receipt)
            final_receipts.append(receipt)
            print(f'FINAL {group}/{name}: {len(alltr)} mature samples', flush=True)
    pd.DataFrame(final_receipts).to_csv(out / 'final_refit_summary.csv', index=False)
    verified = 0
    for rec in results:
        task = out / 'runs' / rec['feature_set'] / str(rec['fold']) / rec['model']
        p = pd.read_csv(task / 'predictions.csv')
        value = f1_score(p.y_true, p.y_pred, labels=[0, 1, 2], average='macro', zero_division=0)
        assert np.isclose(value, rec['macro_f1'], atol=1e-12)
        assert pd.Timestamp(rec['max_train_label_end']) < pd.Timestamp(rec['test_start'])
        verified += 1
    write_json(out / 'verification.json', dict(status='PASS', verified_predictions=verified,
               expected_fold_runs=210, final_refits=42, mature_final_train_rows=len(alltr),
               final_model_reload_parity=True, strict_outer_label_maturity=True,
               elapsed_seconds=time.time()-started))
    write_json(out / 'progress.json', dict(status='COMPLETE', completed=210, final_refits=42))
    report(out, results)
    print('COMPLETE: 210 fold evaluations, 42 full-maturity refits, verification PASS', flush=True)


if __name__ == '__main__':
    main()

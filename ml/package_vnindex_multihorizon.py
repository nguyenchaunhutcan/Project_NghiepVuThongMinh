"""Assemble trained horizon graphs plus ONNX-only server reference runtime."""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import zipfile
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
REPORT = ROOT/'reports/multihorizon_ensemble_20261111'
PACKAGE = ROOT/'deployment/vnindex_multihorizon_20261111'


def write(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def main():
    summary = {}
    for horizon in [20,60,120]:
        source = ROOT/'artifacts/vnindex_ultra_v3_onnx_20261108_deploy' if horizon == 20 else REPORT/f'T{horizon}'/'final'
        destination = PACKAGE/'models'/f'T{horizon}'
        destination.mkdir(parents=True,exist_ok=True)
        for name in ['model.onnx','contract.json','verification.json']:
            shutil.copy2(source/name,destination/name)
        contract = json.loads((destination/'contract.json').read_text())
        if horizon == 20:
            # Existing exporter attached a historical DIFFERENT recipe's metrics.
            # Preserve graph, explicitly separate those metrics from this graph.
            historical = contract.pop('benchmark_performance')
            contract.update(horizon_sessions=20,benchmark_performance={'exact_exported_graph_oos_macro_f1':None,'status':'NOT_REVALIDATED'},historical_reference_only={'different_recipe':True,'reason':'Historical benchmark used an XGBoost branch and different regression tail mapping; this graph uses LightGBM and logistic approximation. Do not attribute reference F1 to this graph.','metrics':historical})
            write(destination/'contract.json',contract)
        else:
            summary[str(horizon)] = json.loads((REPORT/f'T{horizon}'/'summary.json').read_text())
            shutil.copy2(REPORT/f'T{horizon}'/'summary.json',destination/'evaluation.json')
            shutil.copy2(REPORT/f'T{horizon}'/'model_parameters.json',destination/'model_parameters.json')
    write(PACKAGE/'evaluation_summary.json',summary)
    shutil.copy2(REPORT/'provenance.json',PACKAGE/'training_provenance.json')
    module_spec = importlib.util.spec_from_file_location('release_inference',PACKAGE/'inference.py')
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    data = pd.read_parquet(ROOT/'data/super_vnindex_2006_2026/super_dataset.parquet')
    prices = pd.read_csv(ROOT/'data/team_vnindex_2006_20261029/prices/VNINDEX.csv',parse_dates=['Date']).set_index('Date').sort_index()
    close = prices.Close.reindex(data.index)
    daily_sigma = np.log(close/close.shift(1)).rolling(20).std(ddof=1)
    (PACKAGE/'examples').mkdir(exist_ok=True)
    for horizon in [20,60,120]:
        model = module.Forecaster(horizon,PACKAGE)
        examples,expected,state = [],[],None
        for i in range(len(data)-3,len(data)):
            row = data.iloc[i]
            features = {col:float(row[col]) if pd.notna(row[col]) else None for col in model.columns}
            payload = dict(date=str(data.index[i].date()),previous_trading_date=str(data.index[i-1].date()),features=features,horizon_sigma=float(daily_sigma.iloc[i]*np.sqrt(horizon)))
            result,state = model.predict(payload,state)
            examples.append(payload)
            expected.append(result)
        write(PACKAGE/'examples'/f'T{horizon}.json',examples)
        write(PACKAGE/'examples'/f'T{horizon}_expected.json',expected)
        write(PACKAGE/'examples'/f'T{horizon}_single.json',examples[0])
    checksums = []
    for path in sorted(PACKAGE.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts and path.name != 'SHA256SUMS.txt':
            checksums.append(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(PACKAGE).as_posix()}')
    (PACKAGE/'SHA256SUMS.txt').write_text('\n'.join(checksums)+'\n',encoding='utf-8')
    archive = PACKAGE.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as handle:
        for path in sorted(PACKAGE.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                handle.write(path,path.relative_to(PACKAGE.parent))
    print(f'Package: {PACKAGE}\nArchive: {archive} ({archive.stat().st_size} bytes)')


if __name__ == '__main__':
    main()

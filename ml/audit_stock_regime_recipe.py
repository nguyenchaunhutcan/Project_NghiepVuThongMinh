"""Verify stock sigma/labels against actual original VNINDEX label helper."""
import ast,hashlib,json
from pathlib import Path
import numpy as np
import pandas as pd
from stock_regime_transfer_features import load_verified_frames,transferred_features,class_labels

root=Path(__file__).resolve().parent
path=root/'experiment_regime_labels.py';tree=ast.parse(path.read_text())
function=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='build_label_book')
namespace=dict(np=np,pd=pd,HORIZON=20,VOL_LOOKBACK=20,VOL_MULTIPLIER=1.)
exec(compile(ast.Module(body=[function],type_ignores=[]),str(path),'exec'),namespace)
frames,_=load_verified_frames(root/'data/research/vn30_2006_20261023');calendar=frames['VNINDEX'].index;rows=[]
for ticker in ['FPT','HPG','TCX']:
    frame=frames[ticker].reindex(calendar);valid=frame.valid.fillna(False).astype(bool);price=frame.Close.where(valid)
    book=namespace['build_label_book'](pd.DataFrame({'Date':calendar,'Price':price.to_numpy()}))
    feature=transferred_features(frame)
    actual_sigma=feature.horizon_sigma.to_numpy();expected_sigma=book.horizon_sigma.to_numpy()
    np.testing.assert_allclose(actual_sigma,expected_sigma,equal_nan=True,atol=1e-12,rtol=1e-12)
    ready=book.vol_label.notna().to_numpy();labels=class_labels(book.future_log_return.to_numpy()[ready],actual_sigma[ready])
    np.testing.assert_array_equal(labels,book.vol_label.to_numpy()[ready].astype(int))
    rows.append(dict(ticker=ticker,sigma_rows=int(np.isfinite(actual_sigma).sum()),matching_labels=len(labels),maximum_sigma_error=float(np.nanmax(np.abs(actual_sigma-expected_sigma)))))
output=root/'reports/stock_regime_transfer_20261026/recipe_parity.json'
output.write_text(json.dumps(dict(original_helper_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),audit_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),rows=rows,scope='Sigma and label formula parity only, not predictive accuracy; training adds stricter complete-future-path filter'),indent=2));print(output,rows)

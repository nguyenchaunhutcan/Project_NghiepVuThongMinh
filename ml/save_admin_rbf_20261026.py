"""Save the validation-selected approximate RBF model on all mature supplied history."""
import json,hashlib,platform
from pathlib import Path
import joblib,numpy as np,sklearn
from experiment_admin_kernels_20261026 import fit
from train_stock_direction_v2 import load,panel_from,FEATURES
from equity_data import digest
out=Path('ml/artifacts/admin_rbf_full_history_20261026');out.mkdir(parents=True,exist_ok=False)
source=Path('ml/reports/admin_kernels_20261026');selection=json.loads((source/'locked_before_evaluation.json').read_text())['kernel'];cfg=selection['config']
frames,_,_=load(Path('ml/data/research/vn30_2006_20261023'));panel,_=panel_from(frames);panel=panel.dropna(subset=['target','label_end'])
model=fit(panel,cfg);joblib.dump(model,out/'model.joblib')
x=panel[FEATURES].tail(1000).to_numpy(np.float32);expected=model.predict_proba(x);restored=joblib.load(out/'model.joblib');delta=float(np.max(abs(expected-restored.predict_proba(x))));assert delta==0
contract=dict(config=cfg,features=FEATURES,rows=len(panel),first=str(panel.date.min().date()),last_feature=str(panel.date.max().date()),last_label=str(panel.label_end.max().date()),model_sha256=digest(out/'model.joblib'),python=platform.python_version(),sklearn=sklearn.__version__,reload_max_abs_error=delta,production_eligible=False,notice='Nyström approximate kernel logistic, not exact SVM; final refit differs from quarterly evaluation weights',evaluation=json.loads((source/'results.json').read_text())['families']['kernel'])
(out/'contract.json').write_text(json.dumps(contract,indent=2));print(json.dumps({k:contract[k] for k in ['rows','first','last_label','reload_max_abs_error']}),flush=True)

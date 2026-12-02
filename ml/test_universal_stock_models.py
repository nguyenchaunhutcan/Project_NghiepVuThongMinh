"""Artifact checks for the released pooled models; no network, training or financial writes."""
import unittest,json,hashlib
from pathlib import Path
import numpy as np
import onnxruntime as ort
ROOT=Path(__file__).resolve().parents[1]
BUNDLE=ROOT/'backend/src/main/resources/stock-forecast-universal'
class UniversalArtifactsTest(unittest.TestCase):
 def test_protocol_excludes_symbols_and_future_labels(self):
  p=json.loads((ROOT/'ml/reports/universal_stock_20261026/protocol.json').read_text())
  self.assertEqual(20,len(p['unseen_symbols']));self.assertFalse(set(p['unseen_symbols'])&set(p['train_tickers']))
  self.assertLess(p['last_training_label'],p['test_start']);self.assertEqual(32,len(p['features']))
 def test_data_receipt_is_reproducible(self):
  p=json.loads((ROOT/'ml/reports/universal_stock_20261026/protocol.json').read_text())
  self.assertEqual(p['receipt']['manifest_sha256'],hashlib.sha256((ROOT/'ml/reports/universal_stock_20261026/source_data/manifest.json').read_bytes()).hexdigest())
 def test_all_models_match_python_parity_including_short_history(self):
  contract=json.loads((BUNDLE/'contract.json').read_text());fixtures=json.loads((BUNDLE/'parity.json').read_text())
  self.assertEqual({'logistic','catboost','rbf'},{m['id'] for m in contract['models']})
  self.assertTrue(any(f.get('scenario') for f in fixtures))
  for model in contract['models']:
   path=BUNDLE/model['file'];self.assertEqual(model['sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
   opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
   session=ort.InferenceSession(str(path),sess_options=opts)
   for f in fixtures:
    if f['features'] is not None:
     actual=float(session.run(None,{'features':np.array([f['features']],np.float32)})[0][0,1]);self.assertAlmostEqual(f['scores'][model['id']],actual,places=5)
 def test_unseen_evaluation_reports_all_rows_and_source_shift(self):
  report=json.loads((ROOT/'ml/reports/universal_stock_20261026/evaluation.json').read_text())
  for model in report.values():
   for group in ['unseen','dnse_unseen']:
    m=model[group]['metrics'];self.assertGreater(m['rows'],1000);self.assertEqual(m['rows'],m['directional_predictions_evaluated']);self.assertGreaterEqual(m['accuracy'],0);self.assertLessEqual(m['accuracy'],1)
if __name__=='__main__':unittest.main()

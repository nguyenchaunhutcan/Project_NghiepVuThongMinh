import unittest,tempfile
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from experiment_google_rnn_sweep_20261026 import alternate_window,train_slice,fit_one,prob,BASE,SweepRNN
class SweepSafetyTest(unittest.TestCase):
 def test_alternate_inputs_are_causal_and_finite(self):
  raw=np.column_stack([100+np.arange(30)+i for i in range(5)]).astype(float)
  for norm in ['joint_price','relative']:
   x=alternate_window(raw,norm);self.assertTrue(np.isfinite(x).all());self.assertEqual(x.shape,(30,5))
  self.assertAlmostEqual(alternate_window(raw,'relative')[-1,3],0.)
 def test_history_window_and_purge(self):
  p=pd.DataFrame(dict(date=pd.to_datetime(['2006-06-01','2016-01-01','2018-12-28']),label_end=pd.to_datetime(['2006-06-08','2016-01-08','2019-01-04'])))
  self.assertEqual(len(train_slice(p,'2019-01-01',0)),2)
  self.assertEqual(len(train_slice(p,'2019-01-01',5)),1)
 def test_fit_determinism_and_reload(self):
  torch.set_num_threads(1);rng=np.random.default_rng(4);x=rng.normal(size=(180,30,5)).astype(np.float32)
  p=pd.DataFrame(dict(date=pd.bdate_range('2006-01-02',periods=180),target=np.arange(180)%2,sequence_id=np.arange(180)))
  cfg=dict(BASE,family='gru',scope='pooled',years=0)
  a,_,_=fit_one(p.iloc[:140],None,x,cfg,42,2);b,_,_=fit_one(p.iloc[:140],None,x,cfg,42,2)
  np.testing.assert_array_equal(prob(a,x[140:]),prob(b,x[140:]))
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'model.pt';torch.save(a.state_dict(),path);net=SweepRNN(cfg);net.load_state_dict(torch.load(path,weights_only=True));np.testing.assert_array_equal(prob(a,x[140:]),prob(net,x[140:]))
if __name__=='__main__':unittest.main()

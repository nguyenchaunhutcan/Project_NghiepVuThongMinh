import unittest
import numpy as np
import pandas as pd
from experiment_google_rnn_local_20261026 import build,normalize_window,STOCKS
class SequenceSafetyTest(unittest.TestCase):
 def frames(self):
  dates=pd.bdate_range('2006-01-02',periods=80);frames={}
  for t in STOCKS+['VNINDEX']:
   c=100+np.arange(80,dtype=float)
   frames[t]=pd.DataFrame(dict(Open=c,High=c+1,Low=c-1,Close=c,Volume=np.arange(80)+1000,valid=True),index=dates)
  return frames,dates
 def test_future_changes_do_not_change_past_input(self):
  f,d=self.frames();p,x=build(f,5);f[STOCKS[0]].loc[d[50]:,'Close']*=1.001;q,z=build(f,5)
  a=p.index[(p.ticker==STOCKS[0])&(p.date==d[45])][0];b=q.index[(q.ticker==STOCKS[0])&(q.date==d[45])][0]
  np.testing.assert_array_equal(x[a],z[b])
 def test_original_calendar_and_future_bad_bar(self):
  f,d=self.frames();f[STOCKS[0]].loc[d[50],'valid']=False;p,_=build(f,5)
  self.assertFalse(((p.ticker==STOCKS[0])&(p.date==d[45])).any())
  row=p.loc[(p.ticker==STOCKS[1])&(p.date==d[45])].iloc[0];self.assertEqual(row.label_end,d[50])
 def test_normalization_bounds_and_constants(self):
  x=np.arange(150).reshape(30,5).astype(float);x[:,4]=10;y=normalize_window(x)
  self.assertTrue(np.isfinite(y).all());self.assertLessEqual(y.max(),1);self.assertGreaterEqual(y.min(),-1);self.assertTrue((y[:,4]==0).all())
if __name__=='__main__':unittest.main()

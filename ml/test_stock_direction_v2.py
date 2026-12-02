"""Causality, purge and evaluation checks for the isolated training pipeline."""
import unittest
import numpy as np
import pandas as pd
from train_stock_direction_v2 import panel_from,training_slice,metrics,FEATURES
from collect_vn30_long_history import STOCKS,INDEXES
class DirectionPipelineTest(unittest.TestCase):
 def frames(self):
  dates=pd.bdate_range('2006-01-02',periods=400);frames={}
  for i,ticker in enumerate(STOCKS+INDEXES):
   close=100*np.exp(np.arange(400)*.0004+.01*np.sin(np.arange(400)*.17+i*.1))
   frames[ticker]=pd.DataFrame(dict(Open=close,High=close,Low=close,Close=close,Volume=1000,valid=True),index=dates)
  return frames,dates
 def test_future_prices_do_not_change_past_features(self):
  frames,dates=self.frames();old,_=panel_from(frames);day=dates[200]
  frames[STOCKS[0]].loc[dates[210]:,'Close']*=1.1
  new,_=panel_from(frames)
  a=old.loc[(old.ticker==STOCKS[0])&(old.date==day)].iloc[0]
  b=new.loc[(new.ticker==STOCKS[0])&(new.date==day)].iloc[0]
  np.testing.assert_allclose(a[FEATURES].to_numpy(dtype=float),b[FEATURES].to_numpy(dtype=float))
  self.assertNotEqual(a.future_return,b.future_return)
 def test_bad_future_session_removes_label_without_polluting_features(self):
  frames,dates=self.frames();frames[STOCKS[0]].loc[dates[205],'valid']=False
  panel,_=panel_from(frames);row=panel.loc[(panel.ticker==STOCKS[0])&(panel.date==dates[200])].iloc[0]
  self.assertTrue(pd.isna(row.target));self.assertTrue(np.isfinite(row[FEATURES].to_numpy(dtype=float)).all())
 def test_purge_removes_training_labels_over_boundary(self):
  frames,dates=self.frames();panel,_=panel_from(frames);boundary=dates[300]
  train=training_slice(panel,boundary,0)
  self.assertTrue((train.label_end<boundary).all());self.assertTrue((train.date<boundary).all())
 def test_missing_vn30_is_explicit_context_flag_not_fake_prices(self):
  frames,dates=self.frames();frames['VN30']=frames['VN30'].loc[dates[250]:]
  panel,_=panel_from(frames);row=panel.loc[(panel.ticker==STOCKS[0])&(panel.date==dates[150])].iloc[0]
  self.assertEqual(row.vn30_available,0);self.assertEqual(row.vn30ret20,0)
 def test_unclear_predictions_are_still_counted_in_accuracy(self):
  result=metrics([0,1,0,1],[.49,.49,.51,.51])
  self.assertEqual(result['unclear_rate_45_55'],1);self.assertEqual(result['accuracy'],.5);self.assertEqual(result['directional_predictions_evaluated'],4)
if __name__=='__main__':unittest.main()

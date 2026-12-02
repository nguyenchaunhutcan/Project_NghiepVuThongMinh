import unittest,numpy as np,pandas as pd
from train_stock_direction_v2 import panel_from,FEATURES
class VN100FeaturesTest(unittest.TestCase):
 def test_explicit_universe_uses_same_causal_features_and_calendar_horizon(self):
  dates=pd.bdate_range('2020-01-01',periods=120);frames={}
  for i,s in enumerate(['AAA','BBB','VNINDEX','VN30']):
   close=100*np.exp(np.arange(len(dates))*.001+.01*np.sin(np.arange(len(dates))*.2+i))
   frames[s]=pd.DataFrame(dict(Close=close,Volume=1000,valid=True),index=dates)
  a,calendar=panel_from(frames,tickers=['AAA','BBB']);self.assertEqual(set(a.ticker),{'AAA','BBB'});self.assertTrue(calendar.equals(dates));self.assertEqual(len(FEATURES),32)
  day=dates[80];row=a.loc[(a.ticker=='AAA')&(a.date==day)].iloc[0];self.assertEqual(row.label_end,dates[100])
  frames['AAA'].loc[dates[90]:,'Close']*=1.1;b,_=panel_from(frames,tickers=['AAA','BBB']);changed=b.loc[(b.ticker=='AAA')&(b.date==day)].iloc[0]
  np.testing.assert_allclose(row[FEATURES].to_numpy(dtype=float),changed[FEATURES].to_numpy(dtype=float));self.assertNotEqual(row.future_return,changed.future_return)
if __name__=='__main__':unittest.main()

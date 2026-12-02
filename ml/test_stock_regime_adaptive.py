import unittest
import numpy as np
import pandas as pd
from stock_regime_adaptive_decisions import learn_offsets,adjust_scores
from train_stock_regime_adaptive import ordered_scores
from train_stock_regime_transfer import SCORE_COLS

class AdaptiveDecisionsTest(unittest.TestCase):
    def history(self):
        dates=np.repeat(pd.bdate_range('2018-01-01',periods=1200),5)
        labels=np.arange(len(dates))%3
        h=pd.DataFrame({'date':dates,'label_end':pd.DatetimeIndex(dates)+pd.offsets.BDay(20),'label':labels})
        h[SCORE_COLS]=np.eye(3)[labels]*.2+np.array([.1,.5,.1])
        h[SCORE_COLS]=h[SCORE_COLS].div(h[SCORE_COLS].sum(axis=1),axis=0)
        return h

    def test_future_and_unmatured_labels_do_not_change_offsets(self):
        h=self.history();boundary=pd.Timestamp('2021-01-01');a,audit=learn_offsets(h,boundary)
        self.assertLess(audit['max_label_end'],boundary)
        h.loc[h.label_end>=boundary,'label']=2
        h.loc[h.label_end>=boundary,SCORE_COLS]=[0,0,1]
        b,_=learn_offsets(h,boundary)
        np.testing.assert_array_equal(a,b)

    def test_no_history_falls_back_to_identity(self):
        h=self.history();weights,audit=learn_offsets(h,'2017-01-01')
        np.testing.assert_array_equal(weights,[1,1,1]);self.assertEqual(audit['rows'],0)

    def test_corrected_scores_remain_normalized(self):
        h=self.history();rows=h.loc[h.date.between('2021-01-01','2021-03-31')].copy()
        out,_=adjust_scores(rows,h)
        np.testing.assert_allclose(out[SCORE_COLS].sum(axis=1),1)
        self.assertTrue((out[SCORE_COLS]>=0).all().all())

    def test_ordinal_crossing_projection(self):
        scores,crossing=ordered_scores([.8,.2],[.2,.8])
        np.testing.assert_allclose(scores,[[.2,.6,.2],[.5,0,.5]])
        self.assertEqual(crossing,.5)

if __name__=='__main__':unittest.main()

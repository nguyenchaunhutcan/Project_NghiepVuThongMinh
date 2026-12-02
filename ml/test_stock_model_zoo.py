import unittest
import numpy as np
import pandas as pd
from experiment_stock_model_zoo import train_before,combine,order

class ModelZooTest(unittest.TestCase):
    def test_training_purges_future_labels(self):
        dates=pd.bdate_range('2015-01-01',periods=1400)
        panel=pd.DataFrame({'date':dates,'label_end':dates+pd.offsets.BDay(20),'target':np.arange(len(dates))%2})
        result=train_before(panel,'2020-01-01',3)
        self.assertTrue((result.label_end<pd.Timestamp('2020-01-01')).all())
        self.assertTrue((result.date>=pd.Timestamp('2017-01-01')).all())

    def test_ensemble_rejects_misaligned_tickers(self):
        a=pd.DataFrame({'date':['2020-01-01']*2,'ticker':['FPT','HPG'],'target':[1,0],'score':[.8,.2]})
        b=a.iloc[::-1].reset_index(drop=True)
        with self.assertRaises(AssertionError):combine([a,b])
        c=a.copy();c.score=[.6,.4]
        np.testing.assert_allclose(combine([a,c]).score,[.7,.3])

    def test_model_order_uses_balanced_accuracy_before_auc(self):
        a={'metrics':{'balanced_accuracy':.52,'auc':.51}}
        b={'metrics':{'balanced_accuracy':.51,'auc':.7}}
        self.assertIs(max([a,b],key=order),a)

if __name__=='__main__':unittest.main()

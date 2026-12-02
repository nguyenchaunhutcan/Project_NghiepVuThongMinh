import unittest
import numpy as np
import pandas as pd
from stock_regime_transfer_features import transferred_features,class_labels,EXTRA_NAMES
from train_stock_regime_transfer import mature_train,empirical_mass,quantile_mass,decision_scores,smooth_by_ticker,SCORE_COLS,summary,component_passes

class StockRegimeTransferTest(unittest.TestCase):
    def frame(self):
        dates=pd.bdate_range('2018-01-01',periods=400)
        close=100*np.exp(np.arange(400)*.0003+.02*np.sin(np.arange(400)*.17))
        frame=pd.DataFrame({'Close':close,'Open':close*.997,'High':close*1.01,'Low':close*.99,'Volume':1000+np.arange(400),'valid':True},index=dates)
        return frame

    def test_feature_causality_and_missing_data(self):
        frame=self.frame();before=transferred_features(frame)
        frame.iloc[260:,frame.columns.get_indexer(['Close','Open','High','Low','Volume'])]*=2
        after=transferred_features(frame)
        pd.testing.assert_frame_equal(before.iloc[:260],after.iloc[:260])
        self.assertTrue(np.isfinite(before[EXTRA_NAMES].iloc[250]).all())
        frame=self.frame();frame.loc[frame.index[200],'valid']=False
        self.assertTrue(pd.isna(transferred_features(frame).horizon_sigma.iloc[205]))

    def test_labels_exact_threshold_equality_is_neutral(self):
        np.testing.assert_array_equal(class_labels([-.2,-.1,0,.1,.2],[.1]*5),[0,1,1,1,2])
        with self.assertRaises(ValueError):class_labels([.1],[0])

    def test_empirical_leaf_mass_and_mean(self):
        leaves=np.array([[0],[0],[1],[1]])
        mass,mean=empirical_mass(leaves,np.array([[0],[1]]),[-2,0,1,3],[-1,-1],[1,1])
        np.testing.assert_allclose(mass,[[.5,.5,0],[0,.5,.5]])
        np.testing.assert_allclose(mean,[-1,2])
        with self.assertRaises(ValueError):empirical_mass(leaves,np.array([[2]]),[-2,0,1,3],[-1],[1])

    def test_quantile_mass_and_prior_balance(self):
        points=np.array([[-2,-1,0,1,2]])
        np.testing.assert_allclose(quantile_mass(points),[[.175,.65,.175]])
        np.testing.assert_allclose(decision_scores([[.2,.6,.2]],[.2,.6,.2]),[[1/3]*3])
        with self.assertRaises(ValueError):quantile_mass(points[:,::-1])

    def test_purge_keeps_only_mature_training_labels(self):
        dates=pd.bdate_range('2015-01-01',periods=1400)
        panel=pd.DataFrame({'date':dates,'label_end':dates+pd.offsets.BDay(20),'label':np.arange(len(dates))%3})
        train=mature_train(panel,'2020-01-01')
        self.assertTrue((train.label_end<pd.Timestamp('2020-01-01')).all())
        self.assertTrue((train.date>=pd.Timestamp('2017-01-01')).all())

    def test_ema_is_per_ticker_and_resets_on_missing_exchange_session(self):
        dates=pd.bdate_range('2020-01-01',periods=4)
        rows=pd.DataFrame({'date':[dates[0],dates[0],dates[1],dates[1],dates[3]],'ticker':['A','B','A','B','A']})
        rows[SCORE_COLS]=[[1,0,0],[0,0,1],[0,0,1],[1,0,0],[0,1,0]]
        smoothed=smooth_by_ticker(rows,dates)
        np.testing.assert_allclose(smoothed.loc[2,SCORE_COLS].to_numpy(float),[1/3,0,2/3])
        np.testing.assert_allclose(smoothed.loc[3,SCORE_COLS].to_numpy(float),[2/3,0,1/3])
        np.testing.assert_allclose(smoothed.loc[4,SCORE_COLS].to_numpy(float),[0,1,0])

    def test_neutral_predictions_are_not_excluded(self):
        rows=pd.DataFrame({'label':[0,1,2]})
        rows[SCORE_COLS]=[[0,1,0]]*3
        result=summary(rows)
        self.assertEqual(result['rows'],3);self.assertAlmostEqual(result['accuracy'],1/3)
        self.assertAlmostEqual(result['balanced_accuracy'],1/3)

    def test_density_gate_requires_consistent_yearly_improvement(self):
        base={'overall':{'macro_f1':.4,'balanced_accuracy':.4,'recall':[.4,.4,.4]},'by_year':{str(y):{'macro_f1':.4} for y in range(2019,2023)}}
        new={'overall':{'macro_f1':.42,'balanced_accuracy':.42,'recall':[.4,.4,.4]},'by_year':{str(y):{'macro_f1':.41 if y<2022 else .39} for y in range(2019,2023)}}
        self.assertTrue(component_passes(new,base))
        new['by_year']['2021']['macro_f1']=.39
        self.assertFalse(component_passes(new,base))

if __name__=='__main__':unittest.main()

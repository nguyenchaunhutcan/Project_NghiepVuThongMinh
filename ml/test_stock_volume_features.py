import unittest
import numpy as np
import pandas as pd
from stock_volume_features import volume_features, VOLUME_FEATURES

class VolumeFeaturesTest(unittest.TestCase):
    def frame(self):
        return pd.DataFrame({'Close':np.arange(100.)+100, 'Volume':np.arange(100.)+1000, 'valid':True}, index=pd.bdate_range('2020-01-01',periods=100))

    def test_future_changes_do_not_change_past(self):
        frame=self.frame(); before=volume_features(frame)
        frame.loc[frame.index[80]:,['Close','Volume']]*=4
        pd.testing.assert_frame_equal(before.iloc[:80],volume_features(frame).iloc[:80])

    def test_missing_volume_is_not_filled(self):
        frame=self.frame(); frame.loc[frame.index[70],'Volume']=np.nan
        result=volume_features(frame)
        self.assertFalse(result.volume_ready.iloc[70:100].any())

    def test_zero_volume_is_not_a_real_observation(self):
        frame=self.frame();frame.loc[frame.index[70],'Volume']=0
        result=volume_features(frame)
        self.assertFalse(result.volume_ready.iloc[70]);self.assertTrue(pd.isna(result.volume_rel20.iloc[70]))

    def test_constant_volume_and_rising_price(self):
        frame=self.frame();frame.Volume=1000
        row=volume_features(frame).iloc[-1]
        self.assertTrue(row.volume_ready)
        self.assertEqual(row.volume_rel20,0);self.assertEqual(row.up_volume_share20,1)
        self.assertEqual(row.signed_volume_share20,1)
        self.assertEqual(len(VOLUME_FEATURES),8)

if __name__=='__main__':unittest.main()

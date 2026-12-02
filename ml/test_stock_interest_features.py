import unittest
import pandas as pd
from stock_interest_features import interest_features

class InterestFeaturesTest(unittest.TestCase):
    def observations(self):
        dates=['2020-01-01','2020-02-01','2020-03-01','2020-04-01']
        return pd.DataFrame(dict(published_at=dates,effective_at=dates,available_at=dates,source_url=['https://example.org/synthetic']*4,rate6m=[4.,4.,4.,5.],rate12m=[5.,5.,5.,6.]))

    def test_future_quote_not_visible_and_changes_are_percentage_points(self):
        data=self.observations()
        result=interest_features(['2020-03-31','2020-04-02'],data)
        self.assertEqual(result.deposit_rate12m.iloc[0],5)
        self.assertEqual(result.deposit_change3m_pp.iloc[1],1)
        changed=data.copy();changed.loc[3,'rate12m']=10
        pd.testing.assert_series_equal(result.iloc[0],interest_features(['2020-03-31','2020-04-02'],changed).iloc[0])

    def test_stale_and_missing_history_stay_missing(self):
        result=interest_features(['2019-01-01','2021-01-01'],self.observations())
        self.assertTrue(result.deposit_rate12m.isna().all());self.assertFalse(result.interest_ready.any())

    def test_publication_cannot_be_backdated(self):
        data=self.observations();data.loc[0,'published_at']='2020-01-02'
        with self.assertRaises(ValueError):interest_features(['2020-04-02'],data)

if __name__=='__main__':unittest.main()

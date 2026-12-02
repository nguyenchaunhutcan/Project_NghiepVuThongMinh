import unittest
import numpy as np
import pandas as pd
from train_stock_cross_section_20261026 import daily_metrics,intervals

class RankingMetricsTest(unittest.TestCase):
    def test_perfect_order_reversal_and_market_shift(self):
        rows=pd.DataFrame(dict(date=pd.Timestamp('2020-01-01'),ticker=[f'T{i:02}' for i in range(10)],score=np.arange(10),future_return=np.arange(10)/100))
        perfect=daily_metrics(rows).iloc[0]
        self.assertAlmostEqual(perfect.ic,1.)
        self.assertAlmostEqual(perfect.top_excess,.025)
        self.assertAlmostEqual(perfect.spread,.05)
        shifted=rows.copy();shifted['future_return']-=.3
        shifted_metric=daily_metrics(shifted).iloc[0]
        self.assertLess(shifted_metric.top_return,0)
        self.assertAlmostEqual(shifted_metric.ic,perfect.ic)
        self.assertAlmostEqual(shifted_metric.top_excess,perfect.top_excess)
        reversed_rows=rows.copy();reversed_rows['score']=-reversed_rows.score
        self.assertAlmostEqual(daily_metrics(reversed_rows).iloc[0].ic,-1.)
    def test_constant_scores_and_deterministic_bootstrap(self):
        rows=pd.DataFrame(dict(date=pd.Timestamp('2020-01-01'),ticker=[f'T{i:02}' for i in range(10)],score=1.,future_return=np.arange(10)/100))
        self.assertEqual(daily_metrics(rows).iloc[0].ic,0.)
        daily=pd.DataFrame(dict(ic=np.ones(80),top_excess=np.ones(80)*.01,spread=np.ones(80)*.02))
        ci=intervals(daily)
        for x in ci.values():
            np.testing.assert_allclose(x['ic'],[1,1])
            np.testing.assert_allclose(x['top_excess'],[.01,.01])

if __name__=='__main__':unittest.main()

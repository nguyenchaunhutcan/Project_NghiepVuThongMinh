import unittest
import numpy as np
import pandas as pd
from equity_v3_cohorts import prepare, predict, export, FEATURES
from equity_execution import daily_screen as old_screen
from equity_v3_execution import daily_screen
from test_equity_v2 import fixture
import tempfile
from pathlib import Path

class CohortIntegrity(unittest.TestCase):
    def inputs(self):
        frames, dates = fixture()
        # At least two ETF series give the fixture a meaningful within-cohort order.
        frames['FUEVFVND'] = frames['E1VFVN30'].copy()
        frames['FUEVFVND']['Close'] *= 1.001
        p, c, _ = prepare(frames)
        return frames, dates, p, c

    def test_cohort_prediction_is_purged_and_does_not_use_future_labels(self):
        _, dates, p, c = self.inputs(); start, end = dates[330], dates[349]
        conf = dict(window=252, alpha=10.)
        a, audit = predict(p, c, start, end, conf)
        revised = p.copy(); revised.loc[revised.label_end >= start, 'target'] = 1000
        b, _ = predict(revised, c, start, end, conf)
        np.testing.assert_array_equal(a.prediction, b.prediction)
        self.assertTrue(all(pd.Timestamp(x['max_train_label_end']) < pd.Timestamp(x['forecast_start']) for x in audit))

    def test_separate_head_onnx_handles_both_types(self):
        _, _, p, c = self.inputs()
        with tempfile.TemporaryDirectory() as tmp:
            export(p, c, dict(window=252, alpha=10.), Path(tmp) / 'candidate')
            fixture_rows = pd.read_csv(Path(tmp) / 'candidate/ranking_parity.csv')
            self.assertGreater(fixture_rows.is_etf.nunique(), 1)
            np.testing.assert_allclose(fixture_rows.expected_python, fixture_rows.actual_onnx, atol=1e-5, rtol=1e-4)

    def test_capital_parameter_does_not_change_old_default_results(self):
        frames, dates, p, c = self.inputs()
        p = p.loc[p.date.between(dates[260], dates[380])].copy(); p['prediction'] = p.ret20
        a = old_screen(p, frames, c, blend=.5); b = daily_screen(p, frames, c, blend=.5)
        self.assertEqual(a, b)
        for capital in [100_000_000., 1_000_000_000.]:
            result = daily_screen(p, frames, c, blend=0, starting_cash=capital)
            self.assertEqual(result['metrics']['model'], result['metrics']['historical'])
            self.assertTrue(all(t['quantity'] % 100 == 0 for t in result['trades']))
            self.assertTrue(all(v >= -.01 for point in result['curve'] for key, v in point.items() if key.endswith('_cash')))

    def test_invalid_capital_is_rejected(self):
        for capital in [0, -1, np.nan, np.inf]:
            with self.assertRaises(ValueError):
                daily_screen(None, None, None, starting_cash=capital)

if __name__ == '__main__':
    unittest.main()

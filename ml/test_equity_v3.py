import unittest
import numpy as np
import pandas as pd
from equity_v3 import prepare, predict, matured, block_interval, FEATURES
from test_equity_v2 import fixture

class V3Integrity(unittest.TestCase):
    def test_new_features_cannot_see_future_prices_or_volume(self):
        frames, dates = fixture()
        original, _, _ = prepare(frames)
        future = {t: f.copy() for t, f in frames.items()}
        for f in future.values():
            f.loc[dates[350]:, ['Open', 'High', 'Low', 'Close']] *= 1.04
            f.loc[dates[350]:, 'Volume'] *= 100
        revised, _, _ = prepare(future)
        columns = ['date', 'ticker'] + FEATURES
        pd.testing.assert_frame_equal(original.loc[original.date < dates[350], columns].reset_index(drop=True),
                                      revised.loc[revised.date < dates[350], columns].reset_index(drop=True))

    def test_predictions_do_not_use_future_outcomes(self):
        frames, dates = fixture(); panel, calendar, _ = prepare(frames)
        start, end = dates[330], dates[349]
        config = dict(family='ridge', window=252, alpha=10.)
        a, audit = predict(panel, calendar, start, end, config)
        changed = panel.copy()
        changed.loc[changed.label_end >= start, 'target'] = 1e6
        b, _ = predict(changed, calendar, start, end, config)
        np.testing.assert_array_equal(a.prediction, b.prediction)
        self.assertTrue(all(pd.Timestamp(x['max_train_label_end']) < pd.Timestamp(x['forecast_start']) for x in audit))

    def test_selection_excludes_labels_not_matured_by_fold_end(self):
        frames, dates = fixture(); panel, _, _ = prepare(frames)
        selected = matured(panel.loc[panel.date.between(dates[300], dates[350])], dates[350])
        self.assertTrue((selected.label_end <= dates[350]).all())
        self.assertLess(selected.date.max(), dates[350])

    def test_bootstrap_handles_flat_signal_without_fake_positive_skill(self):
        result = block_interval(np.zeros(100), block=20, iterations=100)
        self.assertEqual((result['mean'], result['low'], result['high']), (0., 0., 0.))
        self.assertIsNone(block_interval([])['mean'])
        self.assertIsNone(block_interval([np.nan])['mean'])

    def test_cross_section_ranking_does_not_change_earlier_days_when_future_rows_added(self):
        frames, dates = fixture()
        short, _, _ = prepare({t: f.loc[:dates[350]] for t, f in frames.items()})
        full, _, _ = prepare(frames)
        pd.testing.assert_frame_equal(short[['date', 'ticker'] + FEATURES].reset_index(drop=True),
                                      full.loc[full.date <= dates[350], ['date', 'ticker'] + FEATURES].reset_index(drop=True))

if __name__ == '__main__':
    unittest.main()

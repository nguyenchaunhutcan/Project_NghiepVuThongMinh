"""Behavior tests for temporal integrity and allocation boundaries."""
import unittest
import numpy as np
import pandas as pd

from equity_data import audit_frame
from equity_research import FEATURES, allocation, make_panel, purged_train, RankReturnModel


def fixture():
    dates = pd.bdate_range('2021-01-04', periods=400)
    frames = {}
    for i, ticker in enumerate(['VNINDEX', 'FPT', 'HPG']):
        rng = np.random.default_rng(100 + i)
        close = 30000 * np.exp(np.cumsum(rng.normal(.0002, .006, len(dates))))
        frames[ticker] = pd.DataFrame(dict(Open=close * .999, High=close * 1.01,
            Low=close * .99, Close=close, Volume=np.full(len(dates), 1000000)), index=dates)
    return frames, dates


class TemporalTests(unittest.TestCase):
    def test_future_changes_do_not_change_past_features(self):
        frames, dates = fixture()
        first, _, _ = make_panel(frames)
        changed = {k: v.copy() for k, v in frames.items()}
        for frame in changed.values():
            frame.loc[dates[320]:, ['Open', 'High', 'Low', 'Close']] *= 1.05
        second, _, _ = make_panel(changed)
        a = first.loc[first.date < dates[320], ['date', 'ticker'] + FEATURES].reset_index(drop=True)
        b = second.loc[second.date < dates[320], ['date', 'ticker'] + FEATURES].reset_index(drop=True)
        pd.testing.assert_frame_equal(a, b)

    def test_labels_execute_next_open_and_finish_twenty_sessions_later(self):
        frames, dates = fixture()
        panel, _, _ = make_panel(frames)
        row = panel.loc[(panel.ticker == 'FPT') & (panel.date == dates[250])].iloc[0]
        expected = frames['FPT'].Open.iloc[271] / frames['FPT'].Open.iloc[251] - 1
        self.assertAlmostEqual(row.realized, expected)
        self.assertEqual(row.entry_date, dates[251])
        self.assertEqual(row.label_end, dates[271])

    def test_training_drops_labels_crossing_boundary(self):
        frames, dates = fixture()
        panel, _, _ = make_panel(frames)
        train = purged_train(panel, dates[330])
        self.assertTrue((train.label_end < dates[330]).all())
        self.assertTrue((train.date < dates[330]).all())
        self.assertTrue(set(train.date).isdisjoint(set(panel.loc[panel.date >= dates[330], 'date'])))

    def test_last_twenty_one_sessions_have_no_matured_label(self):
        frames, dates = fixture()
        panel, _, _ = make_panel(frames)
        self.assertTrue(panel.loc[panel.date >= dates[-21], 'target'].isna().all())

    def test_missing_prices_are_not_backfilled(self):
        frames, dates = fixture()
        frames['FPT'] = frames['FPT'].drop(dates[300])
        panel, _, _ = make_panel(frames)
        self.assertFalse(((panel.ticker == 'FPT') & (panel.date == dates[300])).any())
        # Missing future valuation invalidates labels rather than creating artificial returns.
        self.assertTrue(panel.loc[(panel.ticker == 'FPT') & (panel.date == dates[280]), 'target'].isna().all())

    def test_no_prelisting_feature_rows(self):
        frames, dates = fixture()
        frames['HPG'] = frames['HPG'].iloc[200:]
        panel, _, _ = make_panel(frames)
        self.assertFalse(((panel.ticker == 'HPG') & (panel.date < dates[399])).any())

    def test_duplicate_sessions_fail_closed(self):
        frames, _ = fixture()
        frames['FPT'] = pd.concat([frames['FPT'], frames['FPT'].iloc[[0]]])
        with self.assertRaises(ValueError):
            make_panel(frames)

    def test_audit_detects_bad_ohlc_and_zero_volume(self):
        frames, dates = fixture()
        frame = frames['FPT'].reset_index(names='Date')
        frame.loc[0, 'High'] = 1
        frame.loc[1, 'Volume'] = 0
        result = audit_frame(frame)
        self.assertEqual(result['ohlc_conflicts'], 1)
        self.assertEqual(result['zero_volume_rows'], 1)


class AllocationTests(unittest.TestCase):
    def test_allocation_is_capped_and_fully_invested(self):
        result = allocation(np.array([.9, .1, -.2, -.5]), np.eye(4) * .03)
        self.assertAlmostEqual(result.sum(), 1.)
        self.assertTrue((result >= -1e-8).all())
        self.assertLessEqual(result.max(), .350001)

    def test_two_assets_have_feasible_disclosed_cap(self):
        result = allocation(np.array([.9, -.2]), np.eye(2) * .03)
        np.testing.assert_allclose(result, [.5, .5], atol=1e-6)


class RankingMetricTests(unittest.TestCase):
    def test_flat_predictions_are_zero_skill_not_dropped_dates(self):
        from equity_research import prediction_metrics
        frame = pd.DataFrame({'date': [pd.Timestamp('2024-01-02')] * 3,
                              'target': [-.1, .0, .1], 'prediction': [.02, .02, .02]})
        result = prediction_metrics(frame)
        self.assertEqual(result['ranked_dates'], 1)
        self.assertEqual(result['rank_ic'], 0.)
        self.assertEqual(result['top_minus_bottom'], 0.)

    def test_source_snapshot_checksum_must_match(self):
        from equity_data import load_snapshot, save_json
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as folder:
            p = Path(folder)
            save_json(p / 'manifest.json', {'csv_sha256': {'FPT': 'incorrect'}})
            (p / 'FPT.csv').write_text('Date,Close\n2024-01-02,100\n')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                load_snapshot(p)


if __name__ == '__main__':
    unittest.main()

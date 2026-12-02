import json
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest import TestCase,main
from unittest.mock import patch
import pandas as pd
from equity_forward import require_closed_today,grade
from test_equity_v2 import fixture


class ForwardTests(TestCase):
    def test_issue_rejects_intraday_and_weekend(self):
        for time,day in [(datetime(2026,10,23,14,tzinfo=ZoneInfo('Asia/Ho_Chi_Minh')),'2026-10-23'),
                         (datetime(2026,10,24,17,tzinfo=ZoneInfo('Asia/Ho_Chi_Minh')),'2026-10-24')]:
            with self.assertRaises(ValueError):require_closed_today(day,time)

    def test_issue_accepts_completed_same_day_and_rejects_backdating(self):
        now=datetime(2026,10,23,18,tzinfo=ZoneInfo('Asia/Ho_Chi_Minh'))
        require_closed_today('2026-10-23',now)
        with self.assertRaises(ValueError):require_closed_today('2026-10-22',now)

    def test_twenty_future_opens_are_not_twenty_intervals(self):
        frames,dates=fixture();frames={t:f.iloc[:121] for t,f in frames.items()}
        record=dict(feature_date=str(dates[100].date()),horizon=20)
        with TemporaryDirectory() as d:
            path=Path(d)/'forecast.json';path.write_text(json.dumps(record));out=Path(d)/'grade'
            with patch('equity_forward.load_snapshot',return_value=(frames,{})):grade(path,'ignored',out)
            result=json.loads((out/'grade.json').read_text())
            self.assertEqual(result['status'],'WAITING_FOR_MATURED_LABELS');self.assertEqual(result['future_sessions_available'],20)
            self.assertIsNone(result['accuracy_claim'])

    def test_late_record_cannot_be_graded_as_prospective(self):
        frames,dates=fixture();frames={t:f.iloc[:122] for t,f in frames.items()}
        record=dict(feature_date=str(dates[100].date()),horizon=20,issued_at=str(dates[102].tz_localize('UTC')))
        with TemporaryDirectory() as d:
            path=Path(d)/'forecast.json';path.write_text(json.dumps(record))
            with patch('equity_forward.load_snapshot',return_value=(frames,{})):
                with self.assertRaisesRegex(ValueError,'before entry'):grade(path,'ignored',Path(d)/'grade')


    def test_constant_realized_outcomes_are_unscorable_not_nan_json(self):
        frames,dates=fixture();frames={t:f.iloc[:122].copy() for t,f in frames.items()}
        for frame in frames.values():frame['Open']=100.
        record=dict(feature_date=str(dates[100].date()),horizon=20,
            issued_at=str((dates[100]+pd.Timedelta(hours=17)).tz_localize('Asia/Ho_Chi_Minh')),
            predictions=[dict(ticker=t,ordinal_score=i) for i,t in enumerate(['FPT','HPG','TCB'])])
        with TemporaryDirectory() as d:
            path=Path(d)/'forecast.json';path.write_text(json.dumps(record));out=Path(d)/'grade'
            with patch('equity_forward.load_snapshot',return_value=(frames,{})):grade(path,'ignored',out)
            self.assertIsNone(json.loads((out/'grade.json').read_text())['rank_ic'])


if __name__=='__main__':main()

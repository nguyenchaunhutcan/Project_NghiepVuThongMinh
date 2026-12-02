"""Regression: missing recent source data must not create an empty inner holdout."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
import train_stock_paper_sequences_v2 as trainer

class MissingRecentCalendarTest(unittest.TestCase):
    def test_inner_holdout_ends_at_latest_mature_training_data(self):
        calendar=pd.bdate_range('2020-01-01','2024-01-01')
        dates=calendar[:500].repeat(3)
        train=pd.DataFrame(dict(date=dates,label_end=np.repeat(calendar[20:520],3),sequence_id=np.arange(len(dates)),target_z=np.zeros(len(dates))))
        test=pd.DataFrame(dict(sequence_id=np.arange(len(dates),len(dates)+6)))
        x=np.random.default_rng(42).normal(size=(len(dates)+6,20,13)).astype(np.float32)
        boundary=pd.Timestamp('2023-07-01')
        # The original outer-boundary window falls entirely in the source gap.
        old_inner=calendar[calendar.searchsorted(boundary)-126]
        self.assertEqual(int((train.date>=old_inner).sum()),0)
        trainer.torch.set_num_threads(1)
        with tempfile.TemporaryDirectory() as tmp,patch.dict(trainer.NN_CONFIG,max_epochs=1):
            for family in ['lstm','gru']:
                prediction,audit=trainer.fit_predict(train,test,x,family,boundary,calendar,Path(tmp),'regression')
                self.assertEqual(prediction.shape,(6,))
                self.assertTrue(np.isfinite(prediction).all())
                self.assertGreaterEqual(audit['inner_validation_rows'],200)
                self.assertLess(audit['inner_train_max_label_end'],audit['inner_boundary'])
                self.assertLess(audit['inner_validation_max_label_end'],boundary)
                self.assertLessEqual(audit['inner_boundary'],train.date.max())

if __name__=='__main__':unittest.main()

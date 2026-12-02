import unittest,tempfile
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from stock_paper_sequences import sequence_rows,causal_inputs
from train_stock_paper_sequences import fit_scaler,scale_sequences,ReturnRNN,assess,uncertainty

class PaperSequencesTest(unittest.TestCase):
    def test_calendar_gap_is_not_compressed(self):
        matrix=np.arange(8,dtype=float)[:,None];matrix[3]=np.nan
        x,ready=sequence_rows(matrix,[2,4,6],length=3)
        np.testing.assert_array_equal(ready,[True,False,True])
        np.testing.assert_allclose(x[2,:,0],[4,5,6])

    def test_future_inputs_do_not_change_past_windows(self):
        matrix=np.arange(20,dtype=float)[:,None]
        before,_=sequence_rows(matrix,[9],length=5);matrix[10:]*=100
        after,_=sequence_rows(matrix,[9],length=5);np.testing.assert_array_equal(before,after)

    def test_minmax_does_not_fit_or_clip_future(self):
        train=np.array([[[0.],[1.]]],np.float32);future=np.array([[[5.],[10.]]],np.float32)
        scaler=fit_scaler(train);out=scale_sequences(scaler,future)
        self.assertEqual(float(scaler.data_max_[0]),1.);self.assertEqual(float(out.max()),10.)

    def test_causal_ohlcv_features(self):
        dates=pd.bdate_range('2018-01-01',periods=320);c=100*np.exp(.01*np.sin(np.arange(320)*.1))
        frame=pd.DataFrame(dict(Close=c,Open=c*.999,High=c*1.01,Low=c*.99,Volume=1000.,valid=True),index=dates)
        before=causal_inputs(frame,frame)
        future=frame.copy();future.iloc[250:,future.columns.get_indexer(['Close','Open','High','Low','Volume'])]*=3
        after=causal_inputs(future,future);pd.testing.assert_frame_equal(before.iloc[:250],after.iloc[:250])

    def test_recurrent_checkpoints_roundtrip(self):
        torch.set_num_threads(1)
        for family in ['lstm','gru']:
            model=ReturnRNN(family).eval();x=torch.zeros(2,20,13)
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/'weights.pt';torch.save(model.state_dict(),path)
                restored=ReturnRNN(family).eval();restored.load_state_dict(torch.load(path,weights_only=True))
                with torch.no_grad():np.testing.assert_allclose(model(x).numpy(),restored(x).numpy(),atol=1e-6)

    def test_price_persistence_is_not_perfect_direction_forecast(self):
        rows=pd.DataFrame(dict(target_z=[1.,-1.],predicted_z=[0.,0.],future_log_return=[.1,-.1],horizon_sigma=[.1,.1],label=[1,1],anchor_close=[100.,100.]))
        result=assess(rows);self.assertEqual(result['direction_accuracy'],.5);self.assertGreater(result['price_mape_percent'],0)

    def test_block_bootstrap_keeps_perfect_predictions_perfect(self):
        dates=np.repeat(pd.bdate_range('2020-01-01',periods=30),2)
        y=np.tile([.1,-.1],30)
        rows=pd.DataFrame(dict(date=dates,future_log_return=y,predicted_z=y/.1,horizon_sigma=.1))
        for result in uncertainty(rows).values():
            np.testing.assert_allclose(result['balanced_direction_ci95'],[1,1])
            np.testing.assert_allclose(result['return_rmse_gain_vs_last_price_ci95'],[.1,.1])

if __name__=='__main__':unittest.main()

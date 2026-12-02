"""Integrity checks for v2 causal features and the isolated execution ledger."""
import unittest
import numpy as np
import pandas as pd
from equity_v2 import panel_v2,FEATURES
from equity_execution import daily_screen,capped_weights


def fixture():
    dates=pd.bdate_range('2021-01-04',periods=450);frames={}
    for seed,ticker in enumerate(['VNINDEX','FPT','HPG','TCB','MBB','E1VFVN30']):
        rng=np.random.default_rng(seed+100);c=10000*np.exp(np.cumsum(rng.normal(.0005,.01,len(dates))))
        frames[ticker]=pd.DataFrame(dict(Open=c*.999,High=c*1.02,Low=c*.98,Close=c,Volume=1000000.),index=dates)
    return frames,dates


class FeatureTests(unittest.TestCase):
    def test_future_cannot_change_features_or_cross_sectional_ranks(self):
        frames,dates=fixture();p,_,_=panel_v2(frames)
        revised={k:v.copy() for k,v in frames.items()}
        for f in revised.values():f.loc[dates[350]:,['Open','High','Low','Close']]*=1.04
        q,_,_=panel_v2(revised)
        columns=['date','ticker']+FEATURES
        pd.testing.assert_frame_equal(p.loc[p.date<dates[350],columns].reset_index(drop=True),q.loc[q.date<dates[350],columns].reset_index(drop=True))

    def test_etf_recovers_after_one_missing_quote_without_two_hundred_day_blackout(self):
        frames,dates=fixture();frames['E1VFVN30']=frames['E1VFVN30'].drop(dates[300]);p,_,_=panel_v2(frames)
        self.assertFalse(((p.ticker=='E1VFVN30')&(p.date==dates[300])).any())
        self.assertTrue(((p.ticker=='E1VFVN30')&(p.date==dates[301])).any())

    def test_filled_feature_price_cannot_create_missing_entry_trade(self):
        frames,dates=fixture();frames['FPT']=frames['FPT'].drop(dates[301]);p,_,_=panel_v2(frames)
        row=p.loc[(p.ticker=='FPT')&(p.date==dates[300])].iloc[0]
        self.assertTrue(pd.isna(row.target))

    def test_no_future_listing_is_created(self):
        frames,dates=fixture();frames['TCB']=frames['TCB'].iloc[250:];p,_,_=panel_v2(frames)
        self.assertFalse(((p.ticker=='TCB')&(p.date<dates[439])).any())


class LedgerTests(unittest.TestCase):
    def inputs(self):
        frames,dates=fixture();p,calendar,_=panel_v2(frames)
        p=p.loc[(p.date>=dates[260])&(p.date<=dates[380])].copy()
        p['prediction']=p.groupby('date').ret20.rank(pct=True)
        return frames,dates,p,calendar

    def test_no_margin_cash_and_round_lot_execution(self):
        frames,_,p,calendar=self.inputs();r=daily_screen(p,frames,calendar)
        self.assertTrue(r['trades'])
        for point in r['curve']:
            self.assertTrue(all(v>=-.01 for k,v in point.items() if k.endswith('_cash')))
        self.assertTrue(all(t['quantity']%100==0 for t in r['trades']))

    def test_missing_midperiod_trade_is_not_a_dropped_backtest_block(self):
        frames,dates,p,calendar=self.inputs()
        for t in ['FPT','HPG','TCB','MBB','E1VFVN30']:
            frames[t].loc[dates[270],['Open','Volume']]=[np.nan,0]
        r=daily_screen(p,frames,calendar)
        self.assertTrue(any(x['date']==str(dates[270].date()) for x in r['curve']))
        self.assertTrue(r['stale_marks'])
        self.assertFalse(any(t['date']==str(dates[270].date()) for t in r['trades']))

    def test_previous_close_not_future_close_is_used_for_missing_open(self):
        frames,dates,p,calendar=self.inputs();a={k:v.copy() for k,v in frames.items()};b={k:v.copy() for k,v in frames.items()}
        for t in ['FPT','HPG','TCB','MBB','E1VFVN30']:
            a[t].loc[dates[270],['Open','Volume']]=[np.nan,0];b[t].loc[dates[270],['Open','Volume']]=[np.nan,0]
            b[t].loc[dates[270],'Close']*=10
        x=daily_screen(p,a,calendar);y=daily_screen(p,b,calendar)
        px=next(v for v in x['curve'] if v['date']==str(dates[270].date()))
        py=next(v for v in y['curve'] if v['date']==str(dates[270].date()))
        self.assertEqual(px,py)

    def test_caps_remain_feasible_with_sparse_positive_scores(self):
        for v in [[0,0,1,2],[0,0,0],[1,2]]:
            w=capped_weights(v);self.assertAlmostEqual(w.sum(),1.);self.assertLessEqual(w.max(),max(.35,1/len(v))+1e-10)


if __name__=='__main__':unittest.main()

"""Paper-inspired causal OHLCV sequences; feature/target definitions are ours."""
import numpy as np
import pandas as pd
from stock_regime_transfer_features import STOCKS,transferred_features

INPUT_NAMES=['log_ret1','ret5','ret20','sigma20','rsi14','MACD_pct','MACD_Hist_pct','BB_PctB','IntradayRangeSigma','CloseLocation','BodySigma','VolumeLogRatio60','relative20']
SEQUENCE_LENGTH=20


def causal_inputs(source,market):
    close=source.Close.where(source.valid.fillna(False).astype(bool));returns=np.log(close).diff()
    extra=transferred_features(source)
    market_close=market.Close.where(market.valid.fillna(False).astype(bool))
    result=pd.DataFrame(index=source.index)
    result['log_ret1']=returns;result['ret5']=close/close.shift(5)-1;result['ret20']=close/close.shift(20)-1
    result['sigma20']=returns.rolling(20,min_periods=20).std(ddof=1)
    difference=close.diff();gain=difference.clip(lower=0).rolling(14,min_periods=14).mean();loss=(-difference.clip(upper=0)).rolling(14,min_periods=14).mean()
    result['rsi14']=(gain/(gain+loss).replace(0,np.nan)).where((gain+loss).ne(0),.5)
    for name in INPUT_NAMES[5:12]:result[name]=extra[name]
    result['relative20']=result.ret20-(market_close/market_close.shift(20)-1)
    return result[INPUT_NAMES].replace([np.inf,-np.inf],np.nan)


def sequence_rows(matrix,positions,length=SEQUENCE_LENGTH):
    """Use original exchange positions; never concatenate across dropped days."""
    matrix=np.asarray(matrix,np.float32);positions=np.asarray(positions,int)
    eligible=positions>=length-1
    result=np.full((len(positions),length,matrix.shape[1]),np.nan,np.float32)
    for i in np.flatnonzero(eligible):result[i]=matrix[positions[i]-length+1:positions[i]+1]
    ready=eligible&np.isfinite(result).all(axis=(1,2))
    return result,ready


def build_sequences(frames,panel,calendar):
    market=frames['VNINDEX'].reindex(calendar);parts=[];arrays=[]
    for ticker in STOCKS:
        target=panel.loc[panel.ticker==ticker].copy()
        inputs=causal_inputs(frames[ticker].reindex(calendar),market)
        x,ready=sequence_rows(inputs.to_numpy(),calendar.get_indexer(target.date))
        target=target.loc[ready].copy();x=x[ready]
        target['anchor_close']=frames[ticker].Close.reindex(pd.DatetimeIndex(target.date)).to_numpy()
        parts.append(target);arrays.append(x)
    cohort=pd.concat(parts,ignore_index=True);x=np.concatenate(arrays)
    order=cohort.sort_values(['date','ticker']).index.to_numpy();cohort=cohort.iloc[order].reset_index(drop=True);x=x[order]
    cohort['sequence_id']=np.arange(len(cohort))
    if cohort.duplicated(['date','ticker']).any():raise ValueError('Duplicate sequence sample')
    return cohort,x

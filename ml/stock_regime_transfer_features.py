"""Isolated causal stock mapping of VNINDEX regime ideas; no production writes."""
import json,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from collect_vn30_long_history import STOCKS,INDEXES
from train_stock_direction_v2 import panel_from,FEATURES
from stock_volume_features import volume_features,VOLUME_FEATURES

BASE_NAMES=FEATURES+VOLUME_FEATURES
SHOCK_NAMES=[f'momentum_z{h}' for h in [3,5,10,20,60]]+['shock_now','shock_lag1','shock_lag2','downside_energy_share20','negative_share5','negative_share20','volatility5_20','drawdown_z20','drawdown_z60','skew20','momentum_acceleration']
CANDLE_NAMES=['IntradayRangeSigma','CloseLocation','UpperWickSigma','BodySigma','VolumeLogRatio60','RangeVolumeInteraction']
TREND_NAMES=['MACD_pct','MACD_Signal_pct','MACD_Hist_pct','BB_Width','BB_PctB']
RISK_NAMES=['Drawdown120','Drawdown252','DownsideHV60','has252']
EXTRA_NAMES=SHOCK_NAMES+CANDLE_NAMES+TREND_NAMES+RISK_NAMES
FULL_NAMES=BASE_NAMES+EXTRA_NAMES


def load_verified_frames(snapshot):
    snapshot=Path(snapshot);expected=json.loads((snapshot/'crosscheck.json').read_text())['per_ticker']
    frames={};audits=[]
    for ticker in STOCKS+INDEXES:
        path=snapshot/'sources'/f'dnse_{ticker}.json';raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        if digest!=expected[ticker]['response_sha256']:raise ValueError('Changed DNSE snapshot: '+ticker)
        payload=json.loads(raw);dates=pd.to_datetime(payload['t'],unit='s',utc=True).tz_convert('Asia/Ho_Chi_Minh').tz_localize(None).normalize()
        scale=1 if ticker in INDEXES else 1000
        f=pd.DataFrame({k:np.asarray(payload[v],float)*(1 if k=='Volume' else scale) for k,v in [('Open','o'),('High','h'),('Low','l'),('Close','c'),('Volume','v')]},index=dates)
        duplicates=int(f.index.duplicated(keep=False).sum());f=f.loc[~f.index.duplicated(keep=False)].sort_index()
        f=f.loc[(f.index>=pd.Timestamp('2006-01-01'))&(f.index<=pd.Timestamp('2026-10-23'))&(f.index.day_of_week<5)]
        finite=np.isfinite(f).all(axis=1)&(f>0).all(axis=1)
        geometry=(f.High>=f[['Open','Close','Low']].max(axis=1))&(f.Low<=f[['Open','Close','High']].min(axis=1))
        jumps=f.Close.pct_change(fill_method=None).abs()>.2
        f['valid']=finite&geometry&~jumps
        frames[ticker]=f
        audits.append(dict(ticker=ticker,rows=len(f),duplicates_removed=duplicates,first=str(f.index.min()),last=str(f.index.max()),quarantined=int((~f.valid).sum()),jumps_over20pct=int(jumps.sum()),source_sha256=digest))
    return frames,audits


def transferred_features(frame):
    valid=frame.valid.fillna(False).astype(bool)
    price=frame.Close.where(valid);opening=frame.Open.where(valid);high=frame.High.where(valid);low=frame.Low.where(valid);volume=frame.Volume.where(valid)
    returns=np.log(price).diff();sigma=returns.rolling(20,min_periods=20).std(ddof=1).replace(0,np.nan)
    result=pd.DataFrame(index=frame.index)
    result['horizon_sigma']=sigma*np.sqrt(20)
    for h in [3,5,10,20,60]:result[f'momentum_z{h}']=np.log(price/price.shift(h))/(sigma*np.sqrt(h))
    shock=returns/sigma.shift(1)
    result['shock_now']=shock;result['shock_lag1']=shock.shift(1);result['shock_lag2']=shock.shift(2)
    energy=returns.pow(2).rolling(20,min_periods=20).sum().replace(0,np.nan)
    result['downside_energy_share20']=returns.clip(upper=0).pow(2).rolling(20,min_periods=20).sum()/energy
    for h in [5,20]:result[f'negative_share{h}']=(returns<0).astype(float).where(returns.notna()).rolling(h,min_periods=h).mean()
    result['volatility5_20']=returns.rolling(5,min_periods=5).std(ddof=1)/sigma
    for h in [20,60]:result[f'drawdown_z{h}']=np.log(price/price.rolling(h,min_periods=h).max())/(sigma*np.sqrt(h))
    result['skew20']=returns.rolling(20,min_periods=20).skew()
    result['momentum_acceleration']=result.momentum_z5-result.momentum_z20
    spread=high-low;flat=spread.eq(0)
    median_volume=volume.rolling(60,min_periods=30).median().where(lambda x:x>0)
    result['IntradayRangeSigma']=spread/price/sigma
    result['CloseLocation']=((price-low)/spread.where(~flat)).where(~flat,.5)
    result['UpperWickSigma']=((high-np.maximum(opening,price))/price/sigma).clip(lower=0)
    result['BodySigma']=(price-opening)/price/sigma
    result['VolumeLogRatio60']=np.log(volume/median_volume)
    result['RangeVolumeInteraction']=result.IntradayRangeSigma*result.VolumeLogRatio60
    # Finite 120-session EMA history per row, matching the close-v1 windowing
    # idea without allowing historical NaNs to carry through a gap via ewm.
    ema12=price.rolling(120,min_periods=120).apply(lambda a:pd.Series(a).ewm(span=12,adjust=False).mean().iloc[-1],raw=True)
    ema26=price.rolling(120,min_periods=120).apply(lambda a:pd.Series(a).ewm(span=26,adjust=False).mean().iloc[-1],raw=True)
    result['MACD_pct']=(ema12-ema26)/price*100
    # Causal 9-session EMA over already normalized MACD; gap readiness explicit.
    macd=result.MACD_pct
    result['MACD_Signal_pct']=macd.rolling(40,min_periods=40).apply(lambda a:pd.Series(a).ewm(span=9,adjust=False).mean().iloc[-1],raw=True)
    result['MACD_Hist_pct']=macd-result.MACD_Signal_pct
    mean=price.rolling(20,min_periods=20).mean();std=price.rolling(20,min_periods=20).std(ddof=0)
    result['BB_Width']=4*std/mean
    result['BB_PctB']=((price-(mean-2*std))/(4*std.replace(0,np.nan))).where(std.ne(0),.5)
    for h in [120,252]:
        ready=valid.rolling(h,min_periods=h).sum().eq(h)
        result[f'Drawdown{h}']=(price/price.rolling(h,min_periods=h).max()-1).where(ready,0.)
        if h==252:result['has252']=ready.astype(float)
    result['DownsideHV60']=returns.clip(upper=0).rolling(60,min_periods=60).std(ddof=1)*np.sqrt(252)
    return result.replace([np.inf,-np.inf],np.nan)


def class_labels(log_return,sigma):
    log_return=np.asarray(log_return,float);sigma=np.asarray(sigma,float)
    if not np.isfinite(log_return).all() or not np.isfinite(sigma).all() or (sigma<=0).any():raise ValueError('Invalid target volatility')
    return np.where(log_return < -sigma,0,np.where(log_return > sigma,2,1)).astype(int)


def assemble_panel(frames):
    base,calendar=panel_from(frames);parts=[]
    for ticker in STOCKS:
        source=frames[ticker].reindex(calendar)
        volume=volume_features(source);extra=transferred_features(source)
        joined=pd.concat([volume,extra],axis=1);joined['date']=calendar;joined['ticker']=ticker;parts.append(joined)
    panel=base.merge(pd.concat(parts,ignore_index=True),on=['date','ticker'],validate='one_to_one')
    panel['binary_target']=panel.target
    ready=panel.target.notna()&panel.volume_ready&np.isfinite(panel[FULL_NAMES+['horizon_sigma']]).all(axis=1)&(panel.horizon_sigma>0)
    panel=panel.loc[ready].copy()
    panel['future_log_return']=np.log1p(panel.future_return)
    panel['target_z']=panel.future_log_return/panel.horizon_sigma
    panel['label']=class_labels(panel.future_log_return,panel.horizon_sigma)
    return panel.sort_values(['date','ticker']).reset_index(drop=True),calendar

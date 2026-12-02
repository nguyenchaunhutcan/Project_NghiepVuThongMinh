"""Point-in-time joins for an audited, fixed-basket deposit-rate series.

Each observation is one paired 6m/12m basket quote, rates in annual percent
(e.g. 5.0 means 5%); same banks, channel and deposit conditions across time.
Input available_at must be >= both publication and effective timestamps.
No bundled historical dataset: callers must supply verified observations.
"""
import numpy as np
import pandas as pd

INTEREST_FEATURES=['deposit_rate6m','deposit_rate12m','deposit_change1m_pp',
                   'deposit_change3m_pp','deposit_spread12m6m_pp']


def interest_features(cutoffs, observations, max_age_days=45):
    """Join backward only, at explicit UTC prediction cutoffs; expire stale quotes."""
    columns=['published_at','effective_at','available_at','source_url','rate6m','rate12m']
    if max_age_days <= 0:
        raise ValueError('max_age_days must be positive')
    data=observations[columns].copy()
    for field in columns[:3]:
        data[field]=pd.to_datetime(data[field],utc=True,errors='raise')
        if data[field].isna().any():raise ValueError('Missing timestamp')
    if (data.available_at < data[['published_at','effective_at']].max(axis=1)).any():
        raise ValueError('Observation available before publication/effectiveness')
    if data.available_at.duplicated().any():raise ValueError('Ambiguous duplicate availability')
    if data.source_url.isna().any() or data.source_url.str.strip().eq('').any():raise ValueError('Missing source')
    for name in ['rate6m','rate12m']:
        if not (np.isfinite(data[name]) & data[name].between(0,30)).all():raise ValueError('Invalid annual percentage')
    data=data.sort_values('available_at')
    dates=pd.DatetimeIndex(pd.to_datetime(cutoffs,utc=True))
    result=pd.DataFrame(index=dates)
    for months in [0,1,3]:
        query=pd.DataFrame({'cutoff':dates-pd.DateOffset(months=months),'position':range(len(dates))}).sort_values('cutoff')
        joined=pd.merge_asof(query,data,left_on='cutoff',right_on='available_at',direction='backward').sort_values('position')
        fresh=(joined.cutoff-joined.available_at)<=pd.Timedelta(days=max_age_days)
        for tenor in ['6m','12m']:
            result[f'rate{tenor}_lag{months}']=joined['rate'+tenor].where(fresh).to_numpy()
    result['deposit_rate6m']=result.rate6m_lag0
    result['deposit_rate12m']=result.rate12m_lag0
    result['deposit_change1m_pp']=result.rate12m_lag0-result.rate12m_lag1
    result['deposit_change3m_pp']=result.rate12m_lag0-result.rate12m_lag3
    result['deposit_spread12m6m_pp']=result.rate12m_lag0-result.rate6m_lag0
    output=result[INTEREST_FEATURES].copy()
    output['interest_ready']=np.isfinite(output).all(axis=1)
    return output

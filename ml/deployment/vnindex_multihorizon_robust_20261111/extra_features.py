"""24 causal price features used by new H members. Standard library only."""
import math
from statistics import mean,stdev


def compute_extra_features(close_history):
    """Input: at least 241 consecutive trading-session closes, oldest first.

    End the list at the prediction session, after its close. Do not include any
    subsequent price. Return all 24 feature names, using None for zero-vol ratios.
    """
    if len(close_history)<241:
        raise ValueError('Need at least 241 consecutive historical closes')
    closes=[]
    for value in close_history:
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<=0:
            raise ValueError('Each Close must be a finite positive number')
        closes.append(float(value))
    returns=[math.log(b/a) for a,b in zip(closes[:-1],closes[1:])]
    short_vol=stdev(returns[-20:]);out={}
    for n in [60,120,240]:
        r=returns[-n:];prices=closes[-n:]
        volatility=stdev(r);momentum=math.log(closes[-1]/closes[-n-1])
        out.update({
            f'long_logret{n}':momentum,
            f'long_vol{n}':volatility,
            f'long_dist_ma{n}':closes[-1]/mean(prices)-1,
            f'long_drawdown{n}':closes[-1]/max(prices)-1,
            f'long_up_share{n}':sum(value>0 for value in r)/n,
            f'long_downside{n}':math.sqrt(mean([min(value,0)**2 for value in r])),
            f'long_trend_z{n}':momentum/(volatility*math.sqrt(n)) if volatility>0 else None,
            f'long_vol_ratio20_{n}':short_vol/volatility if volatility>0 else None,
        })
    return out

"""Causal end-of-day volume features; research only, never publish a model.

Input must be reindexed to the exchange calendar without forward filling.
Volume must have a consistent shares basis and Close must be VND/share.
Corporate-action and cross-provider volume audits remain a prerequisite.
"""
import numpy as np
import pandas as pd

VOLUME_FEATURES = [
    'volume_rel20', 'volume_rel60', 'volume_mean5_to20',
    'volume_mean20_to_previous20', 'up_volume_share20',
    'signed_volume_share20', 'traded_value_rel20', 'amihud20',
]


def volume_features(frame):
    """Return eight features and a readiness flag; missing data stays missing."""
    valid = frame['valid'].fillna(False).astype(bool)
    close = frame.Close.where(valid & np.isfinite(frame.Close) & (frame.Close > 0))
    volume = frame.Volume.where(valid & np.isfinite(frame.Volume) & (frame.Volume > 0))
    returns = close.pct_change(fill_method=None)
    traded_value = close * volume  # approximate turnover, not exchange actual value
    mean20 = volume.rolling(20, min_periods=20).mean()
    total20 = volume.rolling(20, min_periods=20).sum()
    output = pd.DataFrame(index=frame.index)
    output['volume_rel20'] = volume / mean20 - 1
    output['volume_rel60'] = volume / volume.rolling(60, min_periods=60).mean() - 1
    output['volume_mean5_to20'] = volume.rolling(5, min_periods=5).mean() / mean20 - 1
    output['volume_mean20_to_previous20'] = mean20 / mean20.shift(20) - 1
    output['up_volume_share20'] = volume.where(returns > 0, 0).where(returns.notna()).rolling(20, min_periods=20).sum() / total20
    output['signed_volume_share20'] = (volume * np.sign(returns)).rolling(20, min_periods=20).sum() / total20
    output['traded_value_rel20'] = traded_value / traded_value.rolling(20, min_periods=20).mean() - 1
    output['amihud20'] = (returns.abs() / (traded_value / 1e9)).rolling(20, min_periods=20).mean()
    output['volume_ready'] = np.isfinite(output[VOLUME_FEATURES]).all(axis=1)
    return output

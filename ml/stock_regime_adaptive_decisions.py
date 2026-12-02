"""Causal decision offsets from matured prior OOS forecasts, not probability calibration."""
import numpy as np
import pandas as pd
from train_stock_regime_transfer import SCORE_COLS

WEIGHTS=[(1.,1.,1.)]+[(bear,neutral,1.) for neutral in [.5,.75,1.,1.25,1.5,2.] for bear in [.75,1.,1.25] if (bear,neutral,1.)!=(1.,1.,1.)]


def macro_from_labels(y,pred):
    matrix=np.bincount(3*np.asarray(y,int)+np.asarray(pred,int),minlength=9).reshape(3,3)
    denominator=matrix.sum(axis=0)+matrix.sum(axis=1)
    return float(np.divide(2*np.diag(matrix),denominator,out=np.zeros(3),where=denominator>0).mean())


def learn_offsets(history,boundary):
    boundary=pd.Timestamp(boundary)
    past=history.loc[(history.date<boundary)&(history.label_end<boundary)&(history.date>=boundary-pd.DateOffset(years=1))]
    if len(past)<500 or any((past.label==c).sum()<30 for c in [0,1,2]):
        return np.ones(3),dict(status='INSUFFICIENT_MATURE_OOS',rows=len(past),max_label_end=None if past.empty else past.label_end.max())
    scores=past[SCORE_COLS].to_numpy(float);labels=past.label.to_numpy(int)
    original=macro_from_labels(labels,scores.argmax(axis=1));best=original;chosen=np.ones(3);best_penalized=original
    for candidate in WEIGHTS:
        vector=np.asarray(candidate)
        f1=macro_from_labels(labels,(scores*vector).argmax(axis=1))
        penalized=f1-.001*np.abs(np.log(vector)).sum()
        if f1>=original+.005 and penalized>best_penalized:
            best=f1;best_penalized=penalized;chosen=vector
    assert past.label_end.max()<boundary
    return chosen,dict(status='ADJUSTED' if not np.array_equal(chosen,np.ones(3)) else 'IDENTITY',rows=len(past),first_date=past.date.min(),last_date=past.date.max(),max_label_end=past.label_end.max(),past_raw_macro_f1=original,past_adjusted_macro_f1=best,weights=chosen.tolist(),score_semantics='decision scores, not calibrated probabilities')


def adjust_scores(rows,history):
    """Freeze one multiplier per forecast quarter; never fit on its labels."""
    result=rows.copy();result[SCORE_COLS]=result[SCORE_COLS].astype(float);audits=[]
    boundaries=pd.DatetimeIndex(result.date).to_period('Q').start_time
    for boundary in boundaries.unique():
        mask=boundaries==boundary
        weights,audit=learn_offsets(history,boundary)
        score=result.loc[mask,SCORE_COLS].to_numpy(float)*weights
        if not np.isfinite(score).all() or (score.sum(axis=1)<=0).any():raise ValueError('Invalid decision scores')
        result.loc[mask,SCORE_COLS]=score/score.sum(axis=1,keepdims=True)
        audits.append(dict(boundary=boundary,**audit))
    return result,audits

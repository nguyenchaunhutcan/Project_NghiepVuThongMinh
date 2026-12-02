"""Frozen v2 ledger extension for capital sensitivity; never changes old reports.

Starting capital is parameterized; execution assumptions remain uncertified.
"""
import numpy as np
import pandas as pd
from equity_research import allocation


def capped_weights(values, cap=.35):
    values = np.maximum(np.asarray(values, dtype=float), 0.)
    n = len(values)
    if n < 2: raise ValueError('Need at least two assets')
    cap = max(cap, 1/n)
    if values.sum() == 0: values = np.ones(n)
    result = np.zeros(n); remaining = np.ones(n, dtype=bool); mass = 1.
    while remaining.any():
        proposal = values[remaining] / values[remaining].sum() * mass
        if proposal.max() <= cap + 1e-12:
            result[remaining] = proposal; break
        ix = np.where(remaining)[0][proposal > cap]
        result[ix] = cap; remaining[ix] = False; mass -= len(ix)*cap
        if remaining.any() and values[remaining].sum() == 0: values[remaining] = 1.
    return result


def daily_screen(rows, frames, calendar, blend=.5, cost_multiplier=1., settlement_lag=2, subset=None, starting_cash=100_000_000.):
    if not np.isfinite(starting_cash) or starting_cash <= 0:
        raise ValueError("Starting cash must be finite and positive")
    strategies = ['model','equal','momentum','historical','buy_hold']
    states = {s:dict(cash=float(starting_cash), unsettled=[], shares={}, locked=[], plan=None, fees=0., turnover=0.) for s in strategies}
    close = pd.DataFrame({t: f.Close for t,f in frames.items() if t != 'VNINDEX'}).reindex(calendar)
    raw_open = pd.DataFrame({t: f.Open for t,f in frames.items() if t != 'VNINDEX'}).reindex(calendar)
    volume = pd.DataFrame({t: f.Volume for t,f in frames.items() if t != 'VNINDEX'}).reindex(calendar)
    # Marking uses today's reported open or information already known yesterday.
    prior_close = close.ffill().shift(1)
    traded = raw_open.gt(0) & volume.gt(0)
    marks = raw_open.where(traded).fillna(prior_close)
    signals = {d:g for d,g in rows.groupby('date')}
    first = rows.date.min(); last = min(rows.label_end.dropna().max(), calendar.max())
    curve=[]; events=[]; anomalies=[]; pending_signal=None; holding_ever=False
    for position, date in enumerate(calendar):
        if date < first or date > last: continue
        for name,state in states.items():
            matured = [x for x in state['unsettled'] if x[0] <= position]
            state['cash'] += sum(x[1] for x in matured)
            state['unsettled'] = [x for x in state['unsettled'] if x[0] > position]
            state['locked'] = [x for x in state['locked'] if x[0] > position]
        if pending_signal is not None:
            signal_date, group = pending_signal
            tickers = sorted(group.ticker.unique())
            if subset is not None: tickers = [t for t in tickers if t in subset]
            if len(tickers) >= 2:
                history = close.loc[:signal_date,tickers].pct_change(fill_method=None).tail(252)
                # Pairwise covariance + shrinkage; reject insufficient observed history.
                if (history.count() >= 60).all():
                    cov = history.cov(min_periods=40).fillna(0.).to_numpy()*20
                    # PSD projection uses historical information only.
                    eigen, vectors = np.linalg.eigh((cov+cov.T)/2)
                    cov = (vectors*np.maximum(eigen,1e-7))@vectors.T
                    base = allocation(history.mean().to_numpy()*20,cov)
                    scores = group.set_index('ticker').loc[tickers,'prediction']
                    rank = scores.rank(method='average',pct=True).to_numpy()
                    inverse_vol = 1/np.maximum(history.std().to_numpy(),.005)
                    tilted = capped_weights(np.maximum(rank-.5,0.)**2*inverse_vol)
                    momentum = group.set_index('ticker').loc[tickers,'ret60'].rank(pct=True).to_numpy()
                    target = dict(model=(1-blend)*base+blend*tilted,equal=np.full(len(tickers),1/len(tickers)),
                                  historical=base,momentum=capped_weights(np.maximum(momentum-.5,0.)**2*inverse_vol))
                    for name,state in states.items():
                        if name=='buy_hold' and state['shares']: continue
                        prices = marks.loc[date]
                        nav = state['cash']+sum(x[1] for x in state['unsettled'])+sum(q*prices[t] for t,q in state['shares'].items())
                        w = target.get(name,target['equal'])
                        wanted = {}
                        for i,t in enumerate(tickers):
                            if pd.notna(prices[t]) and prices[t]>0:
                                wanted[t] = int(np.floor(nav*.99*w[i]/prices[t]/100))*100
                        state['plan'] = dict(target=wanted,expiry=position+settlement_lag+1)
            pending_signal=None
        point={'date':str(date.date())}
        for name,state in states.items():
            plan=state['plan']
            if plan is not None and position<=plan['expiry']:
                wanted=plan['target']
                for t in sorted(set(state['shares']) | set(wanted)):
                    q=state['shares'].get(t,0)
                    locked=sum(x[2] for x in state['locked'] if x[1]==t)
                    sell=max(0,min(q-wanted.get(t,0),q-locked))
                    if sell>0 and traded.loc[date,t]:
                        gross=sell*raw_open.loc[date,t];cost=gross*.003*cost_multiplier
                        state['shares'][t]=q-sell;state['fees']+=cost;state['turnover']+=gross
                        if settlement_lag:
                            state['unsettled'].append((position+settlement_lag,gross-cost))
                        else: state['cash']+=gross-cost
                        events.append(dict(date=str(date.date()),strategy=name,ticker=t,side='SELL',quantity=sell,cost=cost))
                for t in sorted(wanted):
                    if not traded.loc[date,t]:continue
                    want=max(0,wanted[t]-state['shares'].get(t,0));unit=raw_open.loc[date,t]*(1+.002*cost_multiplier)
                    buy=min(want,max(0,int(np.floor(state['cash']/unit/100))*100))
                    if buy:
                        gross=buy*raw_open.loc[date,t];cost=gross*.002*cost_multiplier
                        state['cash']-=gross+cost;state['fees']+=cost;state['turnover']+=gross
                        state['shares'][t]=state['shares'].get(t,0)+buy
                        state['locked'].append((position+settlement_lag,t,buy))
                        events.append(dict(date=str(date.date()),strategy=name,ticker=t,side='BUY',quantity=buy,cost=cost))
                state['shares']={t:q for t,q in state['shares'].items() if q}
            if state['cash'] < -.01: raise AssertionError('Cash borrowing is forbidden')
            bad=[t for t in state['shares'] if pd.isna(marks.loc[date,t])]
            if bad: raise ValueError(f'No observable mark for held securities {bad}')
            stale=[t for t in state['shares'] if not traded.loc[date,t]]
            if stale:anomalies.append(dict(date=str(date.date()),strategy=name,stale_marks=stale))
            point[name]=float(state['cash']+sum(x[1] for x in state['unsettled'])+sum(q*marks.loc[date,t] for t,q in state['shares'].items()))
            point[name+'_cash']=float(state['cash'])
        curve.append(point)
        # Make decision only after today's close; execute starting next calendar open.
        if date in signals and position%20==0 and position+21<len(calendar) and calendar[position+21]<=last:
            pending_signal=(date,signals[date])
    metrics={}
    nav=pd.DataFrame(curve).set_index('date')
    for name,state in states.items():
        values=nav[name];daily=values.pct_change().dropna()
        metrics[name]=dict(total_return=float(values.iloc[-1]/starting_cash-1),max_drawdown=float((values/values.cummax()-1).min()),
            annual_volatility=float(daily.std()*np.sqrt(252)),fees=float(state['fees']),turnover=float(state['turnover']/starting_cash),
            terminal_cash=state['cash'],terminal_unsettled=sum(x[1] for x in state['unsettled']))
    return dict(metrics=metrics,curve=curve,trades=events,stale_marks=anomalies,
        assumptions=dict(settlement_lag_sessions=settlement_lag,buy_cost=.002*cost_multiplier,sell_cost=.003*cost_multiplier,
            starting_cash=starting_cash,lot=100,blend=blend,remaining_gates=['adjustment basis','exchange execution certification','unseen forward labels']))

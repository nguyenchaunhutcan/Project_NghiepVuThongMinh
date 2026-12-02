"""Replay DNSE evidence without discarding all good dates due to conflicting duplicate bars."""
import argparse,json
from pathlib import Path
import pandas as pd
import numpy as np
from equity_data import UNIVERSE,load_snapshot,save_json,digest


def replay(snapshot,evidence,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False);evidence=Path(evidence)
    frames,manifest=load_snapshot(snapshot);start,end=pd.Timestamp(manifest['start']),pd.Timestamp(manifest['end']);reports={}
    for ticker in UNIVERSE:
        path=evidence/'sources'/f'dnse_{ticker}.json';payload=json.loads(path.read_text())
        f=pd.DataFrame({c:payload[k] for c,k in [('Date','t'),('Open','o'),('High','h'),('Low','l'),('Close','c'),('Volume','v')]})
        f.Date=pd.to_datetime(f.Date,unit='s',utc=True).dt.tz_convert('Asia/Ho_Chi_Minh').dt.tz_localize(None).dt.normalize()
        f=f.loc[f.Date.between(start,end)].copy();bad=f.Date.duplicated(keep=False)
        duplicates={str(d.date()):g.to_dict('records') for d,g in f.loc[bad].assign(Date=lambda x:x.Date.astype(str)).groupby(pd.to_datetime(f.loc[bad,'Date']))}
        # Neither duplicated version is silently chosen; both are retained in evidence.
        clean=f.loc[~bad].set_index('Date');clean[['Open','High','Low','Close']]*=1000
        joined=frames[ticker][['Close']].join(clean[['Close']],how='inner',lsuffix='_kbs',rsuffix='_dnse')
        delta=(joined.Close_kbs/joined.Close_dnse-1).abs()
        reports[ticker]=dict(response_sha256=digest(path),excluded_duplicate_dates=duplicates,
            overlap=len(joined),within_0_3pct=int((delta<=.003).sum()),within_1pct=int((delta<=.01).sum()),
            conflicts_over_1pct=[str(d.date()) for d in joined.index[delta>.01]],max_difference=float(delta.max()))
    save_json(output/'report.json',dict(canonical_changed=False,comparisons=reports,
        methodology='Exclude BOTH conflicting duplicate bars from secondary comparison, not the primary price calendar',
        corporate_action_methodology_verified=False))
    print('Compared',len(reports),'securities; excluded ambiguous secondary dates explicitly')


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--snapshot',type=Path,required=True);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
 a=p.parse_args();replay(a.snapshot,a.evidence,a.output)

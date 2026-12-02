"""Document cross-broker close corroboration; never replace prices by voting."""
import argparse,json
from pathlib import Path
import pandas as pd
from equity_data import UNIVERSE,load_snapshot,save_json,digest


def resolve(snapshot,evidence,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False);evidence=Path(evidence);frames,_=load_snapshot(snapshot);records=[]
    for ticker in UNIVERSE:
        secondary={}
        for provider in ['vnd','dnse']:
            p=evidence/'sources'/f'{provider}_{ticker}.json';x=json.loads(p.read_text())
            f=pd.DataFrame({'date':pd.to_datetime(x['t'],unit='s',utc=True).tz_convert('Asia/Ho_Chi_Minh').tz_localize(None).normalize(),'close':pd.Series(x['c'],dtype=float)*1000})
            secondary[provider]=f.loc[~f.date.duplicated(keep=False)].set_index('date').close
        for date,row in frames[ticker].iterrows():
            primary=float(row.Close);v={p:float(s.loc[date]) for p,s in secondary.items() if date in s.index}
            matched=[p for p,price in v.items() if abs(primary/price-1)<=.003]
            records.append(dict(ticker=ticker,date=str(date.date()),kbs=primary,**v,
                corroborated=bool(matched),matching_sources='|'.join(matched),decision='KEEP_PRIMARY_CORROBORATED' if matched else 'REVIEW_REQUIRED'))
    table=pd.DataFrame(records);table.to_csv(output/'decisions.csv',index=False)
    save_json(output/'summary.json',dict(primary_sha256=digest(Path(snapshot)/'manifest.json'),total=len(table),
        corroborated=int(table.corroborated.sum()),review_required=int((~table.corroborated).sum()),
        per_ticker=table.groupby('ticker').corroborated.agg(['count','sum']).to_dict('index'),
        canonical_changed=False,adjustment_certified=False,feed_independence_proven=False,
        note='Agreement within 0.3% is evidence only; no averaged/corrected price is written. Ambiguous secondary duplicates are excluded.'))
    print('Corroborated',int(table.corroborated.sum()),'of',len(table),'primary closes')


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--snapshot',type=Path,required=True);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
 a=p.parse_args();resolve(a.snapshot,a.evidence,a.output)

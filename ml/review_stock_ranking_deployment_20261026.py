"""Deployment review only. Writes research artifacts, never production files."""
from pathlib import Path
import json,csv,hashlib,datetime,statistics
ROOT=Path(__file__).resolve().parent.parent
BASE=ROOT/'ml/reports/stock_cross_section_20261026'
OUT=ROOT/'ml/reports/stock_cross_section_deployment_review_20261026'
OUT.mkdir(exist_ok=False)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_text())
checks=read(BASE/'checksums.json')
assert all(sha(BASE/f)==h for f,h in checks.items())
report=read(BASE/'report.json');locked=read(BASE/'locked_before_evaluation.json');assert locked['champion']==report['locked_champion']
for f,h in read(BASE/'protocol.json')['sources'].items():
 p=ROOT/f.removeprefix('/workspace/') if f.startswith('/workspace/') else ROOT/'ml'/f
 assert sha(p)==h,f
for f in BASE.glob('*boundaries.json'):
 assert all(x['max_train_label_end']<x['boundary'] for x in read(f)),f
snapshot=ROOT/'ml/data/research/vn30_2006_20261023';raw={}
expected=read(snapshot/'crosscheck.json')['per_ticker']
for ticker in expected:
 p=snapshot/'sources'/f'dnse_{ticker}.json';assert sha(p)==expected[ticker]['response_sha256'];d=read(p)
 raw[ticker]={datetime.datetime.fromtimestamp(t,datetime.timezone(datetime.timedelta(hours=7))).date().isoformat():dict(o=o,c=c) for t,o,c in zip(d['t'],d['o'],d['c'])}
calendar=sorted(d for d in raw['VNINDEX'] if '2006-01-01'<=d<='2026-10-23' and datetime.date.fromisoformat(d).weekday()<5);positions={d:i for i,d in enumerate(calendar)}
rows=list(csv.DictReader((BASE/f"evaluation_{report['locked_champion']}_predictions.csv").open()));groups={}
for r in rows:groups.setdefault(r['date'],[]).append(r)
# One fixed phase: first available evaluation date; no best start-date search.
chosen=[];next_pos=-1
for day in sorted(groups):
 if positions[day]>=next_pos:
  chosen.append(day);next_pos=positions[day]+20
records=[];nav={k:1. for k in ['model_top5','momentum_top5','equal_available']};peaks=nav.copy();mdd={k:0. for k in nav}
for day in chosen:
 g=groups[day];entry=calendar[positions[day]+1]
 selections={'model_top5':sorted(g,key=lambda r:(-float(r['score']),r['ticker']))[:5],'momentum_top5':sorted(g,key=lambda r:(-float(r['relative20']),r['ticker']))[:5],'equal_available':g}
 for name,selected in selections.items():
  gains=[]
  for r in selected:
   assert r['label_end']==calendar[positions[day]+20]
   price=raw[r['ticker']];assert entry in price and r['label_end'] in price
   # Fees mirror project assumptions, not a claim about actual brokerage/tax law.
   # +10bp slippage at each side; every period fully liquidates/rebuys.
   gains.append(price[r['label_end']]['c']*(1-.001-.001)*(1-.001)/(price[entry]['o']*(1+.001)*(1+.001))-1)
  net=statistics.mean(gains);nav[name]*=1+net;peaks[name]=max(peaks[name],nav[name]);mdd[name]=max(mdd[name],1-nav[name]/peaks[name])
  records.append(dict(signal_date=day,entry_date=entry,exit_date=selected[0]['label_end'],strategy=name,tickers=','.join(r['ticker'] for r in selected),net_return=net,nav=nav[name]))
with (OUT/'nonoverlap_diagnostic.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
summary={name:dict(periods=len(chosen),mean_net_20session_return=statistics.mean(r['net_return'] for r in records if r['strategy']==name),compounded_net_return=nav[name]-1,period_boundary_max_drawdown=mdd[name]) for name in nav}
guard=read(Path('/tmp/equifolio-security-model-guard.json'));assert all(sha(ROOT/f)==h for f,h in guard.items())
result=dict(verified_artifacts=len(checks),verified_raw_sources=len(expected),protected_unchanged=len(guard),locked_champion=report['locked_champion'],quality_gates=report['quality_gates'],diagnostic=summary,diagnostic_limitations=['Future-valid-label candidate set: not issuance-time selection','Unverified adjusted/corporate action basis','Fractional equal weights, no lot100 rounding or settlement/liquidity/order simulation','Next-open entry, close t+20 exit; full liquidation each cycle','Fees .1% each side plus .1% sell tax use project assumptions; slippage .1% each side','One fixed phase with gaps; cash earns zero between periods; drawdown only at cycle boundaries','Repeatedly viewed evaluation years; no independent forward test'],web_integration='EquityInstrumentPlanner preserves relative proportions of existing individual holdings; rank score is not wired to target weights. New ranking is not a drop-in replacement.',production_eligible=False,deployed=False,decision='Do not deploy: all registered quality gates fail and evaluation cannot establish executable allocation benefit.')
(OUT/'review.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
(OUT/'checksums.json').write_text(json.dumps({p.name:sha(p) for p in OUT.iterdir() if p.is_file()},indent=2)+'\n')
print(json.dumps(result,indent=2,ensure_ascii=False))

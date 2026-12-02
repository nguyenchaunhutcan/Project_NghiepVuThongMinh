"""Immutable paper forecasts and delayed grading; no production model/order writes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import json
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
import onnxruntime as ort
from skl2onnx import to_onnx
from prepare_regime_data import download_broker
from equity_data import UNIVERSE,audit_frame,load_snapshot,digest,save_json
from equity_research import purged_train
from equity_adaptive import prepare,FEATURES


def require_closed_today(day,now=None):
    now=now or datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
    if pd.Timestamp(day).date()!=now.date() or now.hour<16 or now.weekday()>=5:
        raise ValueError('Paper issue requires same-day completed weekday session after 16:00 local time')


def collect(day,output):
    require_closed_today(day);output=Path(output);output.mkdir(parents=True,exist_ok=False);(output/'sources').mkdir()
    manifest=dict(schema_version=1,start='2021-01-04',end=day,created_at=datetime.now(timezone.utc).isoformat(),
      explicit_primary_provider='kbs',sources={},csv_sha256={},audits={},production_eligible=False,
      reason='Completed-session paper forecast snapshot; corporate-action methodology remains unverified')
    def one(t):
        f,m=download_broker('kbs',t,manifest['start'],day,output/'sources',timeout=20);return t,f,m
    with ThreadPoolExecutor(max_workers=3) as pool:
        for t,f,m in pool.map(one,UNIVERSE+['VNINDEX']):
            f.to_csv(output/f'{t}.csv',index=False);manifest['sources'][f'kbs_{t}']=m
            manifest['csv_sha256'][t]=digest(output/f'{t}.csv');manifest['audits'][t]=audit_frame(f)
            print(t,len(f),'last',str(f.Date.max().date()),flush=True)
    if manifest['audits']['VNINDEX']['last']!=day:raise ValueError('No completed index session for requested day')
    save_json(output/'manifest.json',manifest)


def publish(snapshot,selected,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False);frames,manifest=load_snapshot(snapshot)
    require_closed_today(manifest['end'])
    config=json.loads(Path(selected).read_text())['config']
    panel,calendar,audit=prepare(frames);date=panel.date.max()
    if str(date.date())!=manifest['end']:raise ValueError('Stale feature date')
    train=purged_train(panel,date+pd.Timedelta(days=1));dates=sorted(train.date.unique());train=train.loc[train.date>=dates[max(0,len(dates)-config['window'])]]
    y=train.groupby('date').target.rank(pct=True).to_numpy()-.5 if config['label']=='rank' else np.clip(train.target.to_numpy()/np.maximum(train.vol20.to_numpy()*np.sqrt(20),.02),-3,3)
    weights=1/train.groupby('date').date.transform('size').to_numpy();weights*=len(weights)/weights.sum()
    model=make_pipeline(StandardScaler(),Ridge(alpha=config['alpha']));model.fit(train[FEATURES].to_numpy(),y,ridge__sample_weight=weights)
    latest=panel.loc[panel.date==date].copy();x=latest[FEATURES].to_numpy(dtype=np.float32)
    path=output/'ranking.onnx';path.write_bytes(to_onnx(model,x[:1],target_opset=15).SerializeToString())
    session=ort.InferenceSession(str(path),providers=['CPUExecutionProvider']);input_name=session.get_inputs()[0].name
    actual=np.asarray(session.run(None,{input_name:x})[0]).reshape(-1);expected=model.predict(x)
    np.testing.assert_allclose(actual,expected,atol=1e-5,rtol=1e-4)
    fixture=latest[['date','ticker']+FEATURES].copy();fixture['expected_python']=expected;fixture['actual_onnx']=actual;fixture.to_csv(output/'ranking_parity.csv',index=False)
    issued=datetime.now(timezone.utc).isoformat()
    predictions=[dict(ticker=t,ordinal_score=float(v)) for t,v in zip(latest.ticker,actual)]
    record=dict(schema_version=1,status='PAPER_RESEARCH_NOT_APPROVED',issued_at=issued,feature_date=str(date.date()),
      horizon=20,entry_rule='First actual future exchange session after feature date; record issued before entry',
      exit_rule='Open twenty actual market-session intervals after entry',
      snapshot_sha256=digest(Path(snapshot)/'manifest.json'),selection_sha256=digest(selected),model_sha256=digest(path),
      train_label_end=str(train.label_end.max().date()),features=FEATURES,input_name=input_name,
      score_semantics='ordinal ranking score, NOT probability or expected price return',
      production_eligible=False,order_creation_allowed=False,market_regime_changed=False,
      policy='No ML allocation approved; production allocation remains untouched',predictions=predictions)
    save_json(output/'forecast.json',record)
    print('Paper issue:',issued,'feature date',record['feature_date'],'securities',len(predictions),flush=True)


def grade(record_path,snapshot,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False);record=json.loads(Path(record_path).read_text());frames,_=load_snapshot(snapshot)
    market=frames['VNINDEX'];calendar=market.index[(market.index>pd.Timestamp(record['feature_date']))&(market.Volume>0)&(market.index.day_of_week<5)]
    if len(calendar)<21:
        save_json(output/'grade.json',dict(status='WAITING_FOR_MATURED_LABELS',future_sessions_available=len(calendar),future_sessions_required=21,
                  horizon_intervals=20,forecast_sha256=digest(record_path),accuracy_claim=None,production_eligible=False))
        print('Waiting for future observations:',len(calendar),'of 21 opens');return
    entry,exit_date=calendar[0],calendar[20]
    issue=pd.Timestamp(record['issued_at']).tz_convert('Asia/Ho_Chi_Minh')
    if issue.date()>=entry.date():raise ValueError('Forecast was not published before entry session')
    benchmark=market.Open.loc[exit_date]/market.Open.loc[entry]-1;rows=[];missing=[]
    for prediction in record['predictions']:
        f=frames[prediction['ticker']]
        if entry not in f.index or exit_date not in f.index or f.Volume.loc[entry]<=0 or f.Volume.loc[exit_date]<=0:
            missing.append(prediction['ticker']);continue
        ret=f.Open.loc[exit_date]/f.Open.loc[entry]-1
        rows.append(dict(**prediction,realized_price_return=float(ret),realized_excess=float(ret-benchmark)))
    pd.DataFrame(rows).to_csv(output/'outcomes.csv',index=False)
    scores=[r['ordinal_score'] for r in rows];outcomes=[r['realized_excess'] for r in rows]
    ic=float(spearmanr(scores,outcomes).statistic) if len(rows)>=3 and len(set(scores))>1 and len(set(outcomes))>1 else None
    save_json(output/'grade.json',dict(status='ONE_PAPER_COHORT_NOT_INDEPENDENT_PROOF_OF_EDGE',entry=str(entry.date()),exit=str(exit_date.date()),
      graded=len(rows),missing=missing,rank_ic=ic,forecast_sha256=digest(record_path),production_eligible=False,
      note='Requires more independent dates, source/adjustment review, and portfolio evidence before promotion'))


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['collect','publish','grade']);p.add_argument('--snapshot',type=Path);p.add_argument('--selected',type=Path);p.add_argument('--record',type=Path);p.add_argument('--day');p.add_argument('--output',type=Path,required=True)
 a=p.parse_args()
 if a.action=='collect':collect(a.day,a.output)
 elif a.action=='publish':publish(a.snapshot,a.selected,a.output)
 else:grade(a.record,a.snapshot,a.output)

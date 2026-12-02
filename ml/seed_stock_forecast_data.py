"""Seed/refresh the independent dynamic forecast cache from verified local DNSE archives.
Stdlib only. Runs after the existing daily collector; never writes financial tables.
"""
import argparse,csv,gzip,io,json,subprocess,hashlib,re,fcntl
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def run(folder,container,database):
 if not re.fullmatch(r'[A-Za-z0-9_.-]+',container) or not re.fullmatch(r'[A-Za-z0-9_]+',database):raise ValueError('Invalid local target')
 folder=Path(folder)
 with (folder/'.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_SH);manifest=json.loads((folder/'manifest.json').read_text())
  if manifest['state']!='COMPLETE' or manifest.get('errors'):raise ValueError('Incomplete archive')
  buf=io.StringIO();writer=csv.writer(buf,lineterminator='\n');count=0
  for ticker,meta in manifest['symbols'].items():
   if not re.fullmatch(r'[A-Z][A-Z0-9]{2,7}',ticker):raise ValueError('Invalid symbol')
   path=folder/'symbols'/ticker/'dnse.csv.gz'
   if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']['dnse.csv.gz']:raise ValueError('Archive checksum mismatch')
   with gzip.open(path,'rt') as f:rows=list(csv.DictReader(f))[-600:]
   for row in rows:writer.writerow([ticker,row['Date'],row['Close'],row['Volume']]);count+=1
 sql="""\\set ON_ERROR_STOP on
BEGIN;
CREATE TEMP TABLE forecast_import(symbol text,trade_date date,close_price numeric(19,4),volume numeric(24,4)) ON COMMIT DROP;
COPY forecast_import FROM STDIN WITH(FORMAT csv);
"""+buf.getvalue()+"\\.\n"+"""
INSERT INTO stock_forecast_bars SELECT * FROM forecast_import
 ON CONFLICT(symbol,trade_date) DO UPDATE SET close_price=excluded.close_price,volume=excluded.volume
 WHERE (stock_forecast_bars.close_price,stock_forecast_bars.volume) IS DISTINCT FROM (excluded.close_price,excluded.volume);
INSERT INTO stock_forecast_fetch_state SELECT DISTINCT symbol,now() FROM forecast_import
 ON CONFLICT(symbol) DO UPDATE SET fetched_at=excluded.fetched_at;
DELETE FROM stock_forecast_bars WHERE trade_date<current_date-800;
COMMIT;
"""
 subprocess.run(['docker','exec','-i',container,'psql','-X','-U','postgres','-d',database],input=sql,text=True,capture_output=True,check=True)
 print(json.dumps({'rows_staged':count,'symbols':len(manifest['symbols']),'source':'verified DNSE archive','financial_tables_modified':False}))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--data',default=str(ROOT/'ml/data/vn100/current'));p.add_argument('--container',required=True);p.add_argument('--database',default='equifolio');a=p.parse_args();run(a.data,a.container,a.database)

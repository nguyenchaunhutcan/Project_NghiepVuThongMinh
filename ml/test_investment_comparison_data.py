import csv
import gzip
import hashlib
import io
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
import build_investment_comparison_data as builder


class ComparisonRefreshTest(unittest.TestCase):
 def setUp(self):
  self.temporary=tempfile.TemporaryDirectory();self.addCleanup(self.temporary.cleanup)
  self.root=Path(self.temporary.name);self.output=self.root/'public/comparison.json';self.archive=self.root/'archive'
  days=[];day=date(2026,10,27)
  while len(days)<600:
   if day.weekday()<5:days.append(day)
   day-=timedelta(days=1)
  self.days=list(reversed(days))
  stream=io.StringIO();writer=csv.writer(stream);writer.writerow(['Date','Close','Volume'])
  writer.writerows((day.isoformat(),1000+i,1000000) for i,day in enumerate(self.days))
  raw=gzip.compress(stream.getvalue().encode(),mtime=0)
  index=self.root/'ml/data/vn100/current/symbols/VNINDEX/dnse.csv.gz';index.parent.mkdir(parents=True);index.write_bytes(raw)
  (self.root/'ml/data/vn100/current/manifest.json').write_text(json.dumps({'symbols':{'VNINDEX':{'sha256':{'dnse.csv.gz':hashlib.sha256(raw).hexdigest()}}}}))
  self.addCleanup(patch.stopall);patch.object(builder,'ROOT',self.root).start()
 def source(self,include_latest=True):
  days=self.days if include_latest else self.days[:-1]
  stock={k:[] for k in ['t','o','h','l','c','v']}
  for day in days:
   for key,value in {'t':int(datetime.combine(day,datetime.min.time(),builder.ZONE).timestamp()),'o':30,'h':31,'l':29,'c':30,'v':10000}.items():stock[key].append(value)
  gold=[{'date':day.isoformat(),'buy':139,'sell':142} for day in days]
  return json.dumps(stock).encode(),json.dumps(gold).encode()
 def refresh(self,include_latest=True,as_of=date(2026,10,27)):
  stock,gold=self.source(include_latest)
  with patch.object(builder,'request',side_effect=lambda url:stock if 'ohlcs' in url else gold) as request:
   builder.run(self.output,self.archive,as_of)
  self.assertEqual(request.call_count,2)
  return json.loads(self.output.read_bytes())
 def test_reused_archive_refetches_sources_and_advances_actual_session(self):
  older=self.refresh(False);self.assertEqual(older['asOf'],'2026-10-26');self.assertEqual(older['metadata']['requestedAsOf'],'2026-10-27')
  newer=self.refresh(True);self.assertEqual(newer['asOf'],'2026-10-27');self.assertEqual(newer['rows'][-1]['goldDate'],'2026-10-27')
  self.assertEqual(len(newer['rows']),len(older['rows'])+1)
  receipt=json.loads((self.archive/'receipt.json').read_bytes());self.assertEqual(receipt['public_dataset_sha256'],hashlib.sha256(self.output.read_bytes()).hexdigest())
 def test_weekend_label_is_last_actual_session_not_requested_day(self):
  data=self.refresh(as_of=date(2026,10,31));self.assertEqual(data['asOf'],'2026-10-27');self.assertEqual(data['metadata']['toDate'],data['asOf'])
 def test_upstream_failure_and_older_dataset_keep_last_good_output(self):
  self.refresh();before=self.output.read_bytes()
  with patch.object(builder,'request',side_effect=OSError('source unavailable')):
   with self.assertRaises(OSError):builder.run(self.output,self.archive,date(2026,10,27))
  self.assertEqual(self.output.read_bytes(),before)
  with self.assertRaisesRegex(ValueError,'newer comparison data'):self.refresh(False)
  self.assertEqual(self.output.read_bytes(),before)
 def test_invalid_quote_and_index_hash_never_replace_last_good_output(self):
  self.refresh();before=self.output.read_bytes();stock,gold=self.source();broken=json.loads(gold);broken[-1]['buy']=999
  with patch.object(builder,'request',side_effect=[stock,json.dumps(broken).encode()]):
   with self.assertRaisesRegex(ValueError,'gold quote'):builder.run(self.output,self.archive,date(2026,10,27))
  self.assertEqual(self.output.read_bytes(),before)
  (self.root/'ml/data/vn100/current/symbols/VNINDEX/dnse.csv.gz').write_bytes(b'changed')
  with self.assertRaisesRegex(ValueError,'Changed index archive'):builder.run(self.output,self.archive,date(2026,10,27))
  self.assertEqual(self.output.read_bytes(),before)
 def test_failed_atomic_publish_does_not_truncate_existing_json(self):
  self.refresh();before=self.output.read_bytes()
  original=builder.os.replace
  def fail_output(source,target):
   if Path(target)==self.output:raise OSError('publication failed')
   return original(source,target)
  with patch.object(builder.os,'replace',side_effect=fail_output):
   with self.assertRaisesRegex(OSError,'publication failed'):self.refresh()
  self.assertEqual(self.output.read_bytes(),before);self.assertEqual(list(self.output.parent.glob('.comparison.json.*')),[])

if __name__=='__main__':unittest.main()

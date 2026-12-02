import unittest,math,json
from sync_vn100_data import normalize,crosscheck,CATALOGUE
class VN100CollectionTest(unittest.TestCase):
 def test_catalogue_has_100_unique_symbols_and_explicit_provenance(self):
  x=json.loads(CATALOGUE.read_text());self.assertEqual(len({m['ticker'] for m in x['members']}),100);self.assertEqual(x['verification'],'PROVIDER_REPORTED');self.assertIsNone(x['effective_from'])
 def test_conflicts_and_invalid_ohlc_never_leak_into_training_csv(self):
  rows=[['2026-10-19',10,12,9,11,100],['2026-10-19',10,12,9,11,100],['2026-10-20',11,12,10,11,100],['2026-10-20',11,12,10,12,100],['2026-10-21',11,10,9,12,100],['2026-10-22',11,12,10,float('nan'),100],['2026-10-23',11,12,10,12,0],['2026-10-24',11,12,10,12,100]]
  r,b,a=normalize({'sym':'FPT','index':False,'bars':rows},'FPT','2006-01-01','2026-10-26','nmquan');self.assertEqual([x[0] for x in r],['2026-10-19','2026-10-23']);self.assertEqual(a['exact_duplicates'],1);self.assertEqual(a['conflicting_dates'],['2026-10-20']);self.assertEqual(a['zero_volume_rows'],1);self.assertEqual(len(b),5)
 def test_dnse_units_timezone_and_array_lengths(self):
  x=dict(t=[1792458000],o=[10],h=[12],l=[9],c=[11],v=[100]);rows,_,_=normalize(x,'FPT','2006-01-01','2026-10-26','dnse');self.assertEqual(rows[0][4],11000)
  with self.assertRaises(ValueError):normalize(dict(x,v=[]),'FPT','2006-01-01','2026-10-26','dnse')
 def test_return_comparison_requires_same_previous_session(self):
  a=[['2026-10-19',0,0,0,10,1],['2026-10-20',0,0,0,11,1],['2026-10-21',0,0,0,12,1]]
  b=[['2026-10-19',0,0,0,100,1],['2026-10-20',0,0,0,110,1],['2026-10-21',0,0,0,125,1]]
  self.assertEqual(crosscheck(a,b)['return_conflict_dates'],['2026-10-21']);self.assertEqual(crosscheck(a,[b[0],b[2]])['comparable_return_days'],0)
if __name__=='__main__':unittest.main()

import unittest
from gem_age475 import percentile,raw_score,gender_ok,lookup,attach
from gem_practice473 import YOUTH,shortlist
class AgeTest(unittest.TestCase):
 def test_percentile(self):
  self.assertEqual(percentile(list(range(100)),90),90.5)
  self.assertIsNone(percentile([1]*29,1))
  self.assertEqual(percentile([1]*100,1),50)
 def test_core_guard(self):
  self.assertIsNone(raw_score({},'stc',90,150))
 def test_gender(self):
  info={'genders':{'x':1,'y':0},'target_gender':0}
  self.assertFalse(gender_ok(info,'x'));self.assertTrue(gender_ok(info,'y'))
  self.assertTrue(gender_ok(info,'unbekannt'))
 def test_scope_and_position(self):
  info={'genders':{'1':0},'target_gender':0,'src':'a','reference':'b','day':'2028-04-08'}
  cache={'rows':{'1':[16,0,{'stc':[90,80,85]}]},'bins':{'16:0:stc':list(range(100))}}
  self.assertEqual(lookup(cache,info,'1','stc')['index'],90.5)
  self.assertIsNone(lookup(cache,info,'1','dc')['index'])
  self.assertIsNone(lookup(cache,info,'2')['index'])
 def test_keep_classic(self):
  row={'gemfit':13,'advanced':{}}
  attach(row,{'index':99.3},True)
  self.assertEqual(row['gemfit'],13);self.assertEqual(row['gem_absolute475'],65)
 def test_shortlist_relative(self):
  def r(n,i,classic):return {'n':n,'gemfit':classic,'age475':{'index':i},'practice473':{'focus':YOUTH}}
  self.assertEqual(shortlist([r(1,80,18),r(2,95,12)],limit=1)[0]['n'],2)
if __name__=='__main__':unittest.main()

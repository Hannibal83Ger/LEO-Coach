import unittest,json
from ability_compass46 import *
class Compass46(unittest.TestCase):
 def setUp(self):
  self.a={k:15 for _,w in D.values() for k in w}
  self.raw=json.dumps(list(self.a.items()))
 def test_formula_and_unknown(self):
  for key in ("air","ground","offense","defense","index"):
   r=evaluate(self.a,"stc",key,True)
   self.assertEqual(r["value"],75)
   self.assertTrue(r["complete"])
  incomplete=dict(self.a);incomplete.pop("heading")
  value=evaluate(incomplete,"stc","air")
  self.assertFalse(value["complete"]);self.assertIsNone(value["value"])
  self.assertIsNone(match(json.dumps(list(incomplete.items())),"stc",(("air",60),)))
 def test_partial_not_eligible(self):
  a=dict(self.a);a.pop("bravery")
  v=evaluate(a,"stc","air")
  self.assertEqual(v["value"],75);self.assertEqual(v["coverage"],90);self.assertFalse(v["complete"])
  self.assertIsNone(match(json.dumps(list(a.items())),"stc",(("air",75),)))
 def test_filter_and_keeper(self):
  self.assertTrue(match(self.raw,"dc",(("air",75),("defense",75))))
  self.assertIsNone(match(self.raw,"dc",(("air",76),("defense",75))))
  self.assertFalse(evaluate(self.a,"gk","index")["applicable"])
  self.assertEqual(evaluate(self.a,"gk","gkindex")["value"],75)
  self.assertFalse(evaluate(self.a,"stc","gkindex")["applicable"])
 def test_no_compensation(self):
  a=dict(self.a,jumpingreach=6,heading=8,strength=20,bravery=20)
  raw=json.dumps(list(a.items()))
  self.assertGreaterEqual(evaluate(a,"dc","air")["value"],50)
  self.assertIsNone(match(raw,"dc",(("air",50),),"2. Liga / Championship"))
  for k,core in CORE.items():
   for attr in core:
    a=dict(self.a);a[attr]=6
    self.assertIsNone(match(json.dumps(list(a.items())),"gk" if k in KEEPER else "dm" if k=="dm_direct" else "dc",((k,40),)),(k,attr))
  self.assertTrue(match(self.raw,"dc",(("air",70),),"2. Liga / Championship"))
 def test_dm_hybrid(self):
  from scout_critical471 import assess
  good=dict(self.a);raw=json.dumps(list(good.items()))
  self.assertTrue(match(raw,"dm",(("dm_direct",70),),"2. Liga / Championship"))
  self.assertIsNone(match(raw,"dc",(("dm_direct",70),),"2. Liga / Championship"))
  self.assertEqual(assess(raw,("dm","",""),(("dm_wunder","Muss"),))["status"],"ok")
  for key in CORE["dm_direct"]:
   bad=dict(good);bad[key]=6;raw2=json.dumps(list(bad.items()))
   self.assertIsNone(match(raw2,"dm",(("dm_direct",60),),"2. Liga / Championship"))
   self.assertEqual(assess(raw2,("dm","",""),(("dm_wunder","Muss"),))["status"],"stop")
 def test_equivalent_feeds(self):
  a={k.replace("jumpingreach","jumping_reach").replace("firsttouch","first_touch"):v for k,v in self.a.items()}
  self.assertEqual(from_attrs(a,"dc")["air"],from_raw(self.raw,"dc")["air"])
  self.assertEqual(from_attrs(a,"dc")["index"],from_raw(self.raw,"dc")["index"])
if __name__=="__main__":unittest.main()

import unittest
from gem_practice473 import *
class Practice(unittest.TestCase):
 def setUp(self):
  self.row={"tag":"1","club":"A","age":18}
  self.ctx={"scope":{},"bins":{},"strength":{},"target":None}
 def test_pens_and_missing(self):
  d={"benchmark":"a-team-league-save-wide","minutes":900,"goals":8,"penalties":3}
  self.assertEqual(metric_values(d)["npG"],.5)
  self.assertNotIn("npG",metric_values(dict(d,penalties=None)))
  self.assertNotIn("npG",metric_values(dict(d,penalties=9)))
 def test_evidence_and_scope(self):
  d={"benchmark":"a-team-league-save-wide","club":"A","minutes":900,"goals":8,"penalties":3,"non_penalty_expected_goals":5,"shots_on_target":20}
  self.assertIsNotNone(performance(self.row,d,"stc","goal",PRACTICE,self.ctx)["score"])
  self.assertIsNone(performance(self.row,dict(d,club="B"),"stc","goal",PRACTICE,self.ctx)["score"])
  self.assertIsNone(performance(self.row,dict(d,minutes=180),"stc","goal",PRACTICE,self.ctx)["score"])
  self.assertIsNone(performance(self.row,dict(d,penalties=None),"stc","goal",PRACTICE,self.ctx)["score"])
 def test_partner(self):
  p={"uid":"12","name":"Test partner","attrs":{k:16 for k in WEIGHTS[LINK]}}
  a={k:14 for k in WEIGHTS[FINISH]}
  self.assertEqual(duo_fit(a,p,FINISH)["score"],73.5)
  self.assertIsNone(duo_fit({},p,FINISH))
 def test_shortlist(self):
  rows=[{"n":i,"gemfit":i,"practice473":{"focus":PRACTICE,"task":"goal","performance_score":80 if i%2 else None}} for i in range(100)]
  out=shortlist(rows)
  self.assertEqual(len(out),26)
  self.assertTrue(all(x["n"]%2 for x in out))
  self.assertEqual(out[0]["n"],49)
  self.assertEqual(out[-1]["n"],99)
  self.assertEqual(len(shortlist(rows[:8])),4)
 def test_critical_and_youth(self):
  good={"n":1,"gemfit":12,"practice473":{"focus":YOUTH,"task":"goal","performance_score":None}}
  self.assertEqual(shortlist([good]),[good])
  self.assertEqual(shortlist([dict(good,critical471={"status":"stop"})]),[])
 def test_missing_scope_no_rank(self):
  row=self.row; d={"benchmark":"a-team-league-save-wide","club":"A","minutes":900,"goals":6,"penalties":0,"non_penalty_expected_goals":4,"shots_on_target":15}
  self.assertEqual(performance(row,d,"stc","goal",PRACTICE,self.ctx)["percentiles"],{})
if __name__=="__main__":unittest.main()

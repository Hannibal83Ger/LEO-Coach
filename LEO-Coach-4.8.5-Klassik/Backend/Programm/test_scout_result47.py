import unittest
from scout_result47 import project,rank,columns
class ScoutResult47(unittest.TestCase):
 def setUp(self):
  self.c=(("anchor","Muss"),);self.a=(("build",60),("progress",60))
  self.row={"position":"dm","performance42":{"status":"passt","lines":[("Anker","Muss","passt",[("Inter",2,90,30),("Ball",7,95,30),("Pass",90,100,30)],[])],"zone":"Egal","side":"Egal"},"ability46":{"build":{"complete":True,"value":65},"progress":{"complete":True,"value":70}}}
 def test_combination(self):
  r=project(self.row,self.c,self.a)
  self.assertEqual(r["values"]["p47_anchor"],95)
  self.assertEqual(r["values"]["match47"],76.7)
  self.assertEqual(r["texts"]["coverage47"],"5/5")
  self.assertFalse(r["uncertain"])
  self.assertIn("p47_anchor", [x[0] for x in columns(self.c,self.a)])
 def test_no_fake_scores(self):
  self.row["performance42"]["lines"][0][3][0]=("Inter",None,None,0)
  r=project(self.row,self.c,self.a)
  self.assertIsNone(r["values"]["p47_anchor"])
  self.assertIsNone(r["values"]["match47"])
  self.assertEqual(r["texts"]["coverage47"],"4/5")
 def test_sort(self):
  rows=[{"n":1,"result47":{"values":{"a47_build":70}}},{"n":2},{"n":3,"result47":{"values":{"a47_build":90}}}]
  self.assertEqual([x["n"] for x in rank(rows,"a47_build",True)],[3,1,2])
  self.assertEqual([x["n"] for x in rank(rows,"a47_build",False)],[1,3,2])
 def test_no_budget_financial(self):
  import gem_intelligence as g
  r=g.financial({"value_high":10000},[],None,None,g.Options(),{})
  self.assertIsNone(r["price_score"])
  self.assertIn("Kein Budgetlimit",r["status"])
  self.assertIsNone(g.financial({"value_high":10000},[],None,None,g.Options(price="Belegter Preis im Budget"),{}))

 def test_weight_and_common_cohort(self):
  from scout_result47 import common_comparison
  w={"p47_anchor":50,"a47_build":25,"a47_progress":25}
  r=project(self.row,self.c,self.a,w)
  self.assertEqual(r["values"]["match47"],81.2) # 95*0.5 + 65*0.25 + 70*0.25
  full=[{"result47":project(self.row,self.c,self.a,w)} for i in range(12)]
  common_comparison(full,self.c,self.a,w)
  self.assertEqual(full[0]["result47"]["values"]["relative47"],50)
  self.assertIn("n=12",full[0]["result47"]["comparison_note"])
  small=[{"result47":project(self.row,self.c,self.a,w)}]
  common_comparison(small,self.c,self.a,w)
  self.assertIsNone(small[0]["result47"]["values"]["relative47"])
 def test_core_dominance_and_unique_attributes(self):
  from scout_result47 import common_comparison
  def row(a,b,compass):
   return {"ability46":{"air":{"value":compass,"complete":True,"critical":[{"key":"jumpingreach","label":"Sprunghöhe","min":12,"value":a},{"key":"heading","label":"Kopfball","min":11,"value":b}]}}}
  ability=(("air",65),)
  stronger=project(row(18,18,70),(),ability)
  weaker=project(row(13,13,85),(),ability)
  self.assertEqual(stronger["values"]["core47"],90)
  self.assertEqual(stronger["values"]["match47"],83)
  self.assertGreater(stronger["values"]["match47"],weaker["values"]["match47"])
  self.assertEqual(project(row(18,18,70),(),ability,{"a47_air":100})["values"]["match47"],83)
  self.assertEqual(project(row(18,18,70),(),ability,{"a47_air":0})["values"]["match47"],90)
  candidates=[{"result47":project(row(18,18,70),(),ability)} for _ in range(6)]+[{"result47":project(row(13,13,85),(),ability)} for _ in range(6)]
  common_comparison(candidates,(),ability)
  self.assertGreater(candidates[0]["result47"]["values"]["relative47"],candidates[-1]["result47"]["values"]["relative47"])
  self.assertIn("core47",[x[0] for x in columns((),ability)])
 def test_save_weight_preferences(self):
  from tempfile import TemporaryDirectory
  from pathlib import Path
  from scout_result47 import read_weights,save_weights
  with TemporaryDirectory() as d:
   root=Path(d);self.assertEqual(read_weights(root),{})
   w={"p47_anchor":50,"a47_build":25,"a47_progress":25}
   save_weights(root,w);self.assertEqual(read_weights(root),w)

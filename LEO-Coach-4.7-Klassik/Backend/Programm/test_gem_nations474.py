import unittest
from gem_nations474 import matches,EU,label
from gem_practice473 import youth_basis
class Nations(unittest.TestCase):
 def test_27(self):self.assertEqual(len(EU),27);self.assertEqual(EU[771],"DE")
 def test_scope(self):
  d={"primary":999999,"secondary":[771],"club":769}
  self.assertTrue(matches(d,"Deutschland"))
  self.assertFalse(matches(d,"Deutschland",False))
  self.assertTrue(matches(d,"EU-intern"))
  self.assertFalse(matches(dict(d,club=999999),"EU-intern"))
  self.assertTrue(matches(dict(d,club=999999),"EU-Nationalität"))
  self.assertFalse(matches(None,"EU-Nationalität"))
  self.assertFalse(matches({"primary":None,"secondary":[],"club":771},"Deutschland"))
 def test_mental(self):
  a={k:14 for k in ("decisions","anticipation","offtheball","composure","concentration","professionalism","determination","ambition","consistency","acceleration","pace","balance","strength","stamina","naturalfitness")}
  self.assertEqual(youth_basis(a,"stc",16)["score"],70)
  self.assertGreater(youth_basis(dict(a,decisions=17),"stc",16)["score"]-70,youth_basis(dict(a,pace=17),"stc",16)["score"]-70)
  self.assertIsNone(youth_basis({}, "stc",16)["score"])
if __name__=="__main__":unittest.main()

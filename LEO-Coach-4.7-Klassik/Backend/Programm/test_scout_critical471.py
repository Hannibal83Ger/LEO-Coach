import unittest,json
from scout_critical471 import assess,apply,scaled,RULES,LEVELS,DEFAULT_LEVEL
from gem_play42 import P
class Critical471(unittest.TestCase):
 def test_all_profiles_and_levels(self):
  self.assertEqual(set(RULES),set(P))
  for k,v in RULES.items():
   self.assertTrue(v)
   for level in LEVELS:self.assertEqual(set(scaled(v,level)),set(v))
   self.assertTrue(all(scaled(v,"5. Liga / National League")[a]<=scaled(v,"1. Liga / Premier League")[a] for a in v))
 def test_all_native_roles(self):
  from role_panel import catalog,weights,fit,key
  from role_priority472 import CORE_ROLES,floors
  assert set(CORE_ROLES)==set(catalog()),(set(catalog())-set(CORE_ROLES),set(CORE_ROLES)-set(catalog()))
  for (ph,k),r in catalog().items():
   core,w=weights(ph,k);assert set(core)==set(floors(ph,k))
   self.assertGreaterEqual(sum(w[a] for a in core),sum(w[a] for a in w if a not in core))
   self.assertAlmostEqual(fit({a:15 for a in w},ph,k),15)
   raw=json.dumps([(a,15 if a!=core[0] else 5) for a in w])
   self.assertEqual(assess(raw,(r["positions"][0],k if ph=="ip" else "",k if ph=="oop" else ""),())["status"],"stop")
  self.assertGreater(CORE_ROLES["ip","W-IP"]["pace"],CORE_ROLES["ip","W-IP"]["technique"])
  self.assertGreater(CORE_ROLES["oop","CCB"]["pace"],CORE_ROLES["oop","CCB"]["jumpingreach"])
 def test_automatic_gem_profiles_have_cores(self):
  from gem_intelligence import MODELS,archetype_core
  for lens,table in MODELS.items():
   for name in table:
    core=archetype_core(lens,name)
    self.assertTrue(core,(lens,name))
    self.assertTrue(all(0<w<=5 for w in core.values()),(lens,name,core))
 def test_no_compensation(self):
  a={k:15 for k in RULES["depth"]};a["agility"]=8
  raw=json.dumps(list(a.items()));chosen=(("depth","Muss"),)
  g=assess(raw,("dc","",""),chosen)
  self.assertEqual(g["status"],"stop")
  self.assertEqual(assess(raw,("dc","",""),chosen,"5. Liga / National League")["status"],"ok")
  perf,_=apply(raw,("dc","",""),chosen,{"status":"passt"});self.assertEqual(perf["status"],"ausgeschlossen")
 def test_unknown_not_failure_but_not_confirmed(self):
  perf,g=apply("[]",("dc","",""),(("depth","Muss"),),{"status":"passt"})
  self.assertEqual(perf["status"],"prüfen");self.assertEqual(g["status"],"offen")

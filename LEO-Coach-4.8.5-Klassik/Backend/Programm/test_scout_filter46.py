import unittest,sqlite3,json
from contextlib import closing
from scout_filter46 import *
from scout_performance46 import candidates
from gem_play42 import P
class Filter46(unittest.TestCase):
 def test_catalogue(self):
  self.assertEqual(len(role_options("")),79)
  self.assertEqual(len(profile_options("")),len(P))
  self.assertIn("anchor",profile_options("dm").values());self.assertIn("creator",profile_options("dm").values())
  self.assertNotIn("anchor",profile_options("stc").values())
  self.assertIn("dm_wunder",profile_options("dm").values())
  self.assertNotIn("dm_wunder",profile_options("stc").values())
  role=next(iter(role_options("dm").values()))
  pick=set_role(("dm","",""),role)
  self.assertNotEqual(pick,("dm","",""))
  self.assertEqual(set_role(pick,None),("dm","",""))
  self.assertEqual(set_position(pick,(("anchor","Muss"),("creator","Bonus")),"stc")[1],())
 def test_both_search_and_no_budget(self):
  import scouting,gem_stats
  from tempfile import TemporaryDirectory
  from pathlib import Path
  with TemporaryDirectory() as t,closing(scouting.open_db(Path(t))) as db:
   db.executescript(gem_stats.SCHEMA)
   row=dict(minutes=900,competition="liga",benchmark="same",interceptions=9,possession_won=65,passes_completed=450,passes_attempted=600,key_passes=10,expected_assists=3)
   columns=("src","n","tag","name","club","position","age","ca","pa","value_low","value_high","normalized","raw")
   for i in range(16):
    e=dict(row,interceptions=28,possession_won=130,passes_completed=550,key_passes=28,expected_assists=8) if i==0 else row
    if i==15:e=dict(row,expected_assists=None)
    pos="stc" if i==14 else "dm"
    db.execute("insert into players("+",".join(columns)+") values("+",".join("?"*len(columns))+")",("s",i,str(i),f"player{i}","club",pos,22,100,150,1000,2000,f"player{i}",json.dumps([(k,15) for k in ("positioning","anticipation","tackling","decisions","teamwork","passing","vision","technique","concentration","strength","firsttouch","composure")])) )
    db.execute("insert into gem_season values(?,?,?)",("s",str(i),json.dumps(e)))
   rs=candidates(db,"s","",None,None,25,False,("dm","",""),((("anchor","Muss"),("creator","Muss")),"Egal","Egal"))
   self.assertIn(0,[r["n"] for r in rs if r["performance42"]["status"]=="passt"])
   self.assertNotIn(14,[r["n"] for r in rs])
   self.assertEqual(candidates(db,"s","",None,100,25,False,("dm","",""),((("anchor","Muss"),),"Egal","Egal")),[])
if __name__=="__main__":unittest.main()

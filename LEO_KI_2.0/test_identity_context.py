from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from identity_context import IdentityBook
class Identity(unittest.TestCase):
    def test_distinct_matches(self):
        b=IdentityBook()
        x={"Zweig":1,"Spiel-ID":52,"Datum":"2028-02-12","Eigenes Team-ID":750,"Gegner-ID":752,"Revision":"a"}
        y=dict(x,**{"Spiel-ID":49,"Gegner-ID":1786})
        self.assertEqual(b.match(x),"SPIEL_A")
        self.assertEqual(b.match(y),"SPIEL_B")
        self.assertEqual(b.match(x),"SPIEL_A")
        self.assertNotEqual(b.resolve("SPIEL","SPIEL_A"),b.resolve("SPIEL","SPIEL_B"))
    def test_distinct_careers(self):
        b=IdentityBook()
        self.assertEqual(b.player("career-A",100),"SPIELER_A")
        self.assertEqual(b.player("career-B",100),"SPIELER_B")
        self.assertEqual(b.resolve("SPIELER","SPIELER_A"),("career-A",100))
    def test_reject_cross_type_and_unknown(self):
        b=IdentityBook();b.player("career-A",100)
        with self.assertRaises(ValueError):b.resolve("SPIEL","SPIELER_A")
        with self.assertRaises(ValueError):b.resolve("SPIELER","SPIELER_Z")
    def test_no_fake_ids(self):
        b=IdentityBook()
        with self.assertRaises(ValueError):b.player("career-A",None)
        with self.assertRaises(ValueError):b.match({"Spiel-ID":52})
if __name__=="__main__":unittest.main(verbosity=2)

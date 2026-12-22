"""Synthetic public checks; no game, private career, or live process."""
import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import datawatch49 as d

class DataWatchPublicTests(unittest.TestCase):
    def test_age(self):
        self.assertEqual(d.age_status("2030-01-01","2030-01-08")["age_status"],"SAVE_7_GAME_DAYS_OLD")
        self.assertEqual(d.age_status("2030-01-01","2030-01-07")["age_status"],"SAVE_DATED")
        self.assertEqual(d.age_status("2030-01-02","2030-01-01")["age_status"],"LIVE_DATE_CONFLICT")
        self.assertEqual(d.age_status("2030-01-01")["age_status"],"LIVE_DATE_UNAVAILABLE")
        self.assertEqual(d.age_status("2030-01-01","bad")["age_status"],"LIVE_DATE_INVALID")
    def test_integrity(self):
        data={"schema":d.SCHEMA,"revision":"synthetic","club_uid":1,"team_id":2}
        data["integrity_sha256"]=d.digest(data)
        self.assertEqual(data["integrity_sha256"],d.digest(data))
        data["club_uid"]=3
        self.assertNotEqual(data["integrity_sha256"],d.digest(data))
    def test_atomic_roundtrip(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"catalog.json"
            d.atomic(p,{"a":[1,2],"b":None})
            self.assertEqual(d.load(p),{"a":[1,2],"b":None})
    def test_exact_revision_and_signature(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"synthetic.txt";p.write_text("test")
            stat=p.stat()
            doc={"source":{"file":str(p),"signature":[stat.st_size,stat.st_mtime_ns]}}
            ident={"career_key":"synthetic","revision":"rev1","date":"2030-01-01","build":"test","club_uid":1,"team_id":2}
            data=dict(schema=d.SCHEMA,**ident);data["integrity_sha256"]=d.digest(data)
            with patch.object(d,"identity",return_value=ident):
                self.assertTrue(d.current(root,data,doc))
                wrong=dict(data,revision="rev2");wrong["integrity_sha256"]=d.digest(wrong)
                self.assertFalse(d.current(root,wrong,doc))
                wrong=dict(data,team_id=3);wrong["integrity_sha256"]=d.digest(wrong)
                self.assertFalse(d.current(root,wrong,doc))
                wrong=dict(data,club_uid=2)
                self.assertFalse(d.current(root,wrong,doc))
                p.write_text("changed value")
                self.assertFalse(d.current(root,data,doc))

"""Unwired 3.1 prototype. Accept validated observations only from an approved visible-menu producer."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from threading import RLock
import normal_fm_source as fm

PAGES = {
    "Aufstellung": frozenset({"Aufstellung"}),
    "Taktik": frozenset({"Taktik: Mit Ball", "Taktik: Ohne Ball", "Taktik: Teamanweisungen", "Taktik: Spieleranweisungen", "Taktik: Standards"}),
    "Training": frozenset({"Training"}),
    "Transfers": frozenset({"Verein"}),
    "Standards": frozenset({"Taktik: Standards"}),
}
ROUTES = {"squad": PAGES["Aufstellung"], "tactics": PAGES["Taktik"]}
@dataclass(frozen=True)
class Read:
    visible: bool
    outside_3d: bool
    captured_at: datetime
    packet: bytes
class Gate:
    def __init__(self, *, max_age=20, clock=None):
        self._clock=clock or (lambda:datetime.now(timezone.utc))
        self._age=max_age
        self._lock=RLock()
        self.activate(None)
    def activate(self, club):
        with self._lock:
            self._club=club
            self._generation=getattr(self,"_generation",0)+1
            self._current={}
    def _fresh(self, at):
        return isinstance(at,datetime) and at.tzinfo is not None and 0 <= (self._clock()-at).total_seconds() <= self._age
    def request(self, page, fetch):
        needed=PAGES.get(page)
        if not needed:return False
        with self._lock:
            self._generation+=1
            gen,club=self._generation,self._club
            for key in needed:self._current.pop(key,None)
        if not club or fetch is None:return False
        try:
            proof=fetch(needed)
            if not isinstance(proof, Read) or proof.visible is not True or proof.outside_3d is not True or not self._fresh(proof.captured_at):
                return False
            if type(proof.packet) is not bytes:return False
            data=fm.packet(proof.packet)
            if data["club"]!=club or not data["game_date"] or not set(data["observations"]).issubset(needed):return False
        except (OSError,ValueError,TypeError,AttributeError,KeyError):
            return False
        with self._lock:
            if gen!=self._generation or club!=self._club:return False
            same_epoch=all(x["date"]==data["game_date"] for x in self._current.values())
            if not same_epoch:self._current={}
            for key,value in data["observations"].items():
                self._current[key]={"at":proof.captured_at,"date":data["game_date"],"value":value}
            return True
    def endpoint(self,name):
        if name not in ROUTES:return 404,{"error":"unknown_menu_route"}
        with self._lock:
            parts=[self._current[k] for k in sorted(ROUTES[name]) if k in self._current]
            fresh=[p for p in parts if self._fresh(p["at"])]
            if not fresh:return 503,{"error":"normal_fm_menu_stale" if parts else "normal_fm_menu_source_unavailable"}
            ans={"source":"visible_fm_menu","mode":"outside_3d","club":self._club,"date":fresh[0]["date"],
                 "observations":[p["value"]|{"captured_at":p["at"].isoformat()} for p in fresh]}
        return 200,json.loads(json.dumps(ans))

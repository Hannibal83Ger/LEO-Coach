"""Deterministic identities for one conversation. No model-created numeric IDs."""
from dataclasses import dataclass,field
@dataclass
class IdentityBook:
    _aliases:dict=field(default_factory=dict)
    _reverse:dict=field(default_factory=dict)
    def assign(self,kind,key):
        if kind not in ("SPIEL","SPIELER","TOR","PASS","SCOUT","TAKTIK"):raise ValueError("Unbekannter Identitätstyp")
        marker=(kind,key)
        if marker in self._aliases:return self._aliases[marker]
        n=sum(k[0]==kind for k in self._aliases)
        # A..Z, AA..AZ and so on, fixed within one session.
        code=""; index=n+1
        while index:
            index,r=divmod(index-1,26);code=chr(65+r)+code
        alias=kind+"_"+code
        self._aliases[marker]=alias;self._reverse[alias]=marker
        return alias
    def resolve(self,kind,alias):
        item=self._reverse.get(alias)
        if not item or item[0]!=kind:raise ValueError("Fremde oder unbekannte Kennung")
        return item[1]
    def match(self,identity):
        if not isinstance(identity,dict):raise ValueError("Spielschlüssel fehlt")
        key=(identity.get("Zweig"),identity.get("Spiel-ID"),identity.get("Datum"),identity.get("Eigenes Team-ID"),identity.get("Gegner-ID"),identity.get("Revision"))
        if any(v is None for v in key[:5]):raise ValueError("Unvollständige Spielidentität")
        return self.assign("SPIEL",key)
    def player(self,career_scope,uid):
        if not career_scope or type(uid) is not int:raise ValueError("Spieler-ID oder Karriereschlüssel fehlt")
        return self.assign("SPIELER",(career_scope,uid))

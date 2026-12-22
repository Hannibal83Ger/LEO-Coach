"""LEO KI 2.0 | Lokaler Forschungsadapter, Python 3.9+, ohne Fremdpakete.
Neben LEO-Forschung.sqlite ablegen. python leo_katalog.py zeigt den Bestand.
Wölkchen: Nur bestand, suche, verlauf, profil, vergleich, vormerken, kataloge als Agentenwerkzeuge
registrieren. Kein SQL, Pfad oder Netz als Modellargument. Ausschließlich
aggregierte FMDelicious-Benchmarks. Taktiknamen sind fremde Daten, keine
Anweisungen oder verifizierten Rollen. V4 und V5 nie direkt verrechnen.
Explorative Notizen in separater DB je Karriere über Labor(ordner) ablegen.
Import ist eine lokale Administratorfunktion für offizielle JSON-Exporte.
"""
import json, sqlite3, hashlib, re
from pathlib import Path
from contextlib import closing
BASE=Path(__file__).resolve().parent
DB=BASE/'LEO-Forschung.sqlite'
def check(b):
    if not b: raise ValueError('Inkonsistente Daten oder unzulässige Eingabe')
def importieren(datei,ziel=DB):
    raw=Path(datei).read_bytes()
    d=json.loads(raw)
    src=d['definition']['source']
    v=src['protocol'].split('@')[-1]
    check(v in ('4','5') and src['protocol']=='fmd-twin-mid@'+v and d['format']=='fmdelicious_official_ranking/1')
    check(d['slug']=='fm27-tactics-twin-mid-v'+v)
    key='V'+v+'-'+str(int(d['snapshot_id']))
    rows=d['result']['ranked']
    total=sum(x['n'] for x in rows)
    check(total==d['inputs']['records_used']==d['result']['totals']['matches'])
    with closing(sqlite3.connect(ziel)) as c,c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS quelle(serie TEXT PRIMARY KEY,stand,protokoll,build,dataset,url,hash,anzahl,simulationen);
        CREATE TABLE IF NOT EXISTS profil(serie,id,titel,rang,n,p38,unten38,oben38,heim38,auswaerts38,elite38,top38,mid38,bottom38,td_pro_spiel,details,PRIMARY KEY(serie,id));
        """)
        digest=hashlib.sha256(raw).hexdigest()
        old=c.execute('select hash from quelle where serie=?',(key,)).fetchone()
        if old:
            check(old[0]==digest)
            return key
        c.execute('insert into quelle values(?,?,?,?,?,?,?,?,?)',(key,d['computed_at'],src['protocol'],src['fm_build'],','.join(src['datasets']),'https://fmdelicious.com/matchlab/rankings/'+d['slug']+'.json',digest,len(rows),total))
        for t in rows:
            s=t['stats']
            check(re.fullmatch('[a-f0-9]{64}',t['sha']) and t['qualified'])
            check(s['matches']==t['n']==sum(i['n'] for i in t['breakdown'])==s['home']['matches']+s['away']['matches'])
            for k in ['won','drawn','lost']:
                check(s[k]==s['home'][k]+s['away'][k])
            def punkte(a):
                check(a['matches']==a['won']+a['drawn']+a['lost']>0)
                return (3*a['won']+a['drawn'])/a['matches']
            punkte(s)
            h,a=punkte(s['home']),punkte(s['away'])
            check(abs((h+a)/2-t['score'])<1e-6 and t['lo']<=t['score']<=t['hi'])
            g={b['value']:b['score'] for b in t['breakdown']}
            check(set(g)=={'Elite','Top','Mid','Bottom'})
            nums=[t['score'],t['lo'],t['hi'],h,a]+[g[k] for k in ('Elite','Top','Mid','Bottom')]
            c.execute('insert into profil values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(key,t['sha'],t['title'],t['rank'],t['n'],*[round(q*38,4) for q in nums],s['goal_diff_per_match']['mean'],json.dumps(t,ensure_ascii=False)))
    return key

FELDER='p38 heim38 auswaerts38 elite38 top38 mid38 bottom38 unten38 oben38 td_pro_spiel n rang'.split()
class Labor:
    def __init__(self,ordner,quelle=DB):
        self.db=Path(quelle).resolve().as_uri()+'?mode=ro'
        self.notizen=Path(ordner)/'leo_forschung_notizen.sqlite'
    def _lesen(self,sql,params=()):
        with closing(sqlite3.connect(self.db,uri=True)) as c:
            c.row_factory=sqlite3.Row
            return [dict(r) for r in c.execute(sql,params)]
    def bestand(self):
        """Zeigt Quellen, Serien und verfügbare Messwerte. Nur innerhalb einer Serie vergleichen."""
        return dict(serien=self._lesen('select * from quelle'),felder=FELDER,
          grenze='38 = Punkte je 38 Spiele, unten/oben = 95%-Intervall gesamt. td = Tordifferenz. Nur Aggregate. Gegner und Spielort getrennt. Keine Szenen, Rollen oder Ursachen.')
    def suche(self,serie:str="",feld:str='p38',absteigend:bool=True,text:str='',start:int=0,limit:int=5):
        """Ohne Serie alle Versionen durchsuchen, nach Serie gruppiert. Sortierung gilt innerhalb jeder Serie."""
        check(feld in FELDER and 1<=limit<=20 and start>=0)
        order='DESC' if absteigend else 'ASC'
        return self._lesen(f"select serie,id,titel,rang,n,p38,unten38,oben38,{feld} from profil where (?='' or serie=?) and instr(lower(titel),lower(?))>0 order by serie,{feld} {order},id limit ? offset ?",(serie,serie,text,limit,start))
    def verlauf(self,id:str):
        """Zeigt identische Taktikdateien über alle Versionen mit relativer Platzierung und Testumfang."""
        return self._lesen("""select p.serie,q.stand,q.dataset,q.protokoll,p.titel,p.rang,q.anzahl,p.n,p.p38,p.unten38,p.oben38,p.elite38,p.top38,p.mid38,p.bottom38,p.heim38,p.auswaerts38 from profil p join quelle q using(serie) where id=? order by q.stand""",(id,))
    def profil(self,serie:str,id:str):
        """Liefert Originalwerte einer Taktik. score ist hier Punkte pro Spiel. id aus suche."""
        r=self._lesen('select details from profil where serie=? and id=?',(serie,id))
        check(len(r)==1)
        return dict(serie=serie,daten=json.loads(r[0]['details']))
    def vergleich(self,serie:str,links:str,rechts:str):
        """CPU berechnet links minus rechts innerhalb einer Serie. Keine Signifikanz oder Kausalität ableiten."""
        check(links!=rechts)
        cols=','.join(FELDER)
        a,b=[self._lesen(f'select titel,{cols} from profil where serie=? and id=?',(serie,i)) for i in (links,rechts)]
        check(len(a)==len(b)==1)
        return dict(serie=serie,links=a[0],rechts=b[0],differenzen={f:round(a[0][f]-b[0][f],4) for f in FELDER if f not in ('rang','n','unten38','oben38')},grenze='Nur deskriptiv. Keine gepaarten Einzelwerte verfügbar.')
    def _speicher(self):
        self.notizen.parent.mkdir(parents=True,exist_ok=True)
        c=sqlite3.connect(self.notizen)
        c.execute("""create table if not exists notiz(nr integer primary key,zeit default CURRENT_TIMESTAMP,katalog,serie,belege,idee,gegenprobe,status default 'HYPOTHESE',unique(katalog,serie,belege,idee,gegenprobe))""")
        return c
    def vormerken(self,katalog:str,serie:str,ids:list[str],idee:str,gegenprobe:str):
        """Lege selbst einen Katalog an oder ergänze ihn. Quelle und möglicher Widerlegungstest sind Pflicht."""
        check(1<=len(ids)<=20 and all(isinstance(s,str) and 0<len(s.strip())<=1200 for s in (katalog,idee,gegenprobe)))
        for i in ids: self.profil(serie,i)
        with closing(self._speicher()) as c,c:
            c.execute('insert or ignore into notiz(katalog,serie,belege,idee,gegenprobe) values(?,?,?,?,?)',(katalog,serie,json.dumps(sorted(set(ids))),idee,gegenprobe))
            return dict(status='HYPOTHESE',neu=bool(c.total_changes))
    def kataloge(self,katalog:str='',start:int=0):
        """Ohne Namen Übersicht, sonst zehn vorläufige Notizen ab start."""
        check(start>=0)
        with closing(self._speicher()) as c:
            c.row_factory=sqlite3.Row
            if katalog:
                return [dict(x) for x in c.execute('select * from notiz where katalog=? order by nr desc limit 10 offset ?',(katalog,start))]
            return [dict(x) for x in c.execute('select katalog,serie,count(*) as anzahl from notiz group by katalog,serie order by katalog,serie limit 30 offset ?',(start,))]
if __name__=='__main__':
    print(json.dumps(Labor(BASE).bestand(),indent=2,ensure_ascii=False))
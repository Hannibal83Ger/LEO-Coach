"""Lokale Übersetzung. Deutsche Namen und vorläufige Rohcode-Zuordnung bleiben getrennt."""
import csv,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ROLES=json.loads((ROOT/'Rollen-DE.json').read_text(encoding='utf8'))
def normalize(s):
    return re.sub('[^a-z0-9]','',s.casefold().replace('center','centre').replace('defense','defence'))
INDEX={}
for k,r in ROLES.items():
    for alias in [k,r['en'],*r['aliases']]:
        tag=r['phase'],normalize(alias)
        if INDEX.setdefault(tag,k)!=k:raise ValueError(tag)
def lookup(phase,name):
    f={'ip':'mb','oop':'ob','in_possession':'mb','out_of_possession':'ob'}.get(phase.lower(),phase.lower())
    return INDEX.get((f,normalize(name or '')))
def translate(phase,name):
    return ROLES.get(lookup(phase,name),{}).get('de')
# Nur mit explizit geprüftem lokalen Snapshot. Position, Phase und kompletter Duty-Code müssen stimmen.
HINTS={}
def hint(key,duty,positions,why):
    for pos in positions:
        HINTS[ROLES[key]['phase'],pos,duty]=key,why
hint('NGK',0x20000000200000,[1],'Torwart mit weniger Risiko und weniger Dribblings')
hint('PWB-IP',0x80000000400000,[32,64],'SmFV im Mai-Bild links, gleicher rekonstruierter Code rechts und links im Januar')
hint('PFB',0x400400,[4,8],'PrAV im Mai-Bild, häufigeres Pressing')
hint('IWB',0x100000200000,[64],'Linker FV mit Position halten, schwacher Hinweis')
hint('W-IP',0x400080,[2048,4096],'Beide offensiven Außen mit identischem Code, Standardrolle vermutet')
hint('TWM',0x1000200000,[256,512],'Beide äußeren Mittelfeldpositionen, Mitarbeit nur vermutet')
hint('AM-IP',0x800200,[8192],'Zentrale Zehn, Standardrolle vermutet')
hint('GK-IP',0x200001,[1],'TW im Mai-Bild und identischer Rohwert')
hint('GK-OOP',0x400001,[1],'TW im Mai-Bild, Duty auch am benannten PEP-Torwart beobachtet')
hint('SDM',0x240000,[128],'Sechser mit seltenerem Pressing')
hint('WB-IP',0x400008,[32],'FV im Mai-Bild, weiter aufrücken')
hint('TF',0x800400,[0x204000],'Sturm mit Ball abschirmen, auch andere Rollen möglich')
hint('CM-IP',0x400020,[1024],'Zentrales Mittelfeld, Standardrolle vermutet')
hint('WFD',0x200000800000,[4096],'AS im Mai-Bild, gleicher Positions- und Einstellungsblock')
def enrich(result):
    src=result['quelle']
    allow=(src['build'],src['game_date'],result['team']['team_id'],result['team'].get('club_uid'))==('27.2.1+2536568','local_reference_not_distributed',750,921)
    for x in result['slots']:
        key=lookup(x['phase'],x['reader'])
        x.update(de=ROLES[key]['de'] if key else None,vorschlag=None,rolle_id=key)
        if not x['reader'] and allow and x['katalog'] and x['status'] in ('eindeutig','leer'):
            h=HINTS.get((x['phase'],int(x['maske'],16),int(x['duty'],16)))
            if h:
                k,why=h
                x['vorschlag']=dict(id=k,en=ROLES[k]['en'],de=ROLES[k]['de'],grund=why)
    return result
if __name__=='__main__':
    from .decoder05 import decode
    r=decode(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig')))
    Path('Fortuna-DE.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8')
    with open('Fortuna-DE.tsv','w',encoding='utf-8-sig',newline='') as h:
        w=csv.writer(h,delimiter='\t')
        w.writerow(['Taktik','MB','OB','Phase','Code','Reader EN','Übersetzung DE','Vorschlag EN','Vorschlag DE','Indiz'])
        for x in r['slots']:
            v=x['vorschlag'] or {}
            w.writerow([x[k] for k in ['taktik','mb','ob','phase','duty','reader','de']]+[v.get(k) for k in ['en','de','grund']])

"""Fortuna, Offline-Analyse des unveränderten Reader-Exports. Keine FM-Verbindung."""
import json,sys,csv
from pathlib import Path
from .catalogue import catalog, ROLE_KEY_MASK, slot_state
from .rollenhilfe import translate,enrich
def unpack(p,phase):
    s=p['settings']
    r=int(p['role_raw_decimal'])
    if r!=p['role_raw'] or len(s)!=p['settings_count']:raise ValueError('Inkonsistenter Export')
    lo=s[-1]['second_bits_high'] if s else r>>32
    duty=(p['trail_raw']<<32)|lo
    keys=[r]+[(q['second_bits_high']<<32)|q['second_bits_middle'] for q in s[:-1]] if s else []
    flags=[q['head_byte']|(q['first_bits']<<8) for q in s]
    key=duty&ROLE_KEY_MASK
    matches=[i for i,k in enumerate(keys) if k==key]
    policy=catalog()['policy']
    pos=p['position_mask_raw']
    known=f'{duty:X}' in policy['inPossession' if phase=='ip' else 'outOfPossession'] and pos in policy['positions']
    status='unbekannt' if not known else 'leer' if not s else 'eindeutig' if len(matches)==1 else 'ungeklärt'
    ix=matches[0] if status=='eindeutig' else None
    groups=slot_state(dict(roleDuty=f'{duty:X}',positionMask=pos,instructions=[dict(roleKey=f'{key:X}',bits=f'{flags[ix]:X}')] if ix is not None else []),phase) if known else {}
    hits={}
    for group,x in groups.items():
        if x['labels']:
            hits[group]={'art':x['status'],'kandidaten':x['labels'],'konflikt':len(x['labels'])>1}
    return dict(slot=p['slot'],maske=hex(pos),seite_hypothese={32:'rechts',64:'links'}.get(pos),reader=p['role_upstream_name'],de=translate(phase,p['role_upstream_name']),duty=hex(duty),key=hex(key),katalog=known,status=status,block_ab_0=ix,bits=hex(flags[ix]) if ix is not None else None,anweisungen_hypothese=hits,alle_bloecke=[(hex(k),hex(b)) for k,b in zip(keys,flags)])
def decode(d):
    if d['schema']!='leo.fm27.individual-tactical-settings.v1' or d['source']['build']!='27.2.1+2536568':raise ValueError('Schema/Build ungeprüft')
    out=[]
    for t in d['tactics']:
        rows=t['tactic_individual_settings']
        mapping=t['slot_mapping_mb_to_ob']
        if sorted(mapping)!=list(range(11)) or sorted(p['mb']['slot'] for p in rows)!=list(range(11)):raise ValueError('Slots')
        for pair in rows:
            a,b=pair['mb']['slot'],pair['ob']['slot']
            if mapping[a]!=b:raise ValueError('Phasenpaar')
            for f,phase in [('mb','ip'),('ob','oop')]:
                out.append(dict(taktik=t['identity']['native_name'],mb=a,ob=b,phase=f,**unpack(pair[f],phase)))
    return enrich(dict(quelle=d['source'],team=d['team'],aktiv=None,hinweis='Experimentelle Save-Rekonstruktion. Anweisungen sind Kandidaten. Kein Nachweis persönlicher Spieler-Overrides.',slots=out))
if __name__=='__main__':
    result=decode(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig')))
    Path('Analyse.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    with open('Kontrolle.tsv','w',encoding='utf-8-sig',newline='') as h:
        w=csv.writer(h,delimiter='\t')
        w.writerow(['Taktik','MB','OB','Phase','Maske','Seite vermutet','Rolle Reader DE','Duty','Key','Block ab 0','Status','Bit-Kandidaten','Rollenvorgaben vermutet'])
        for x in result['slots']:
            w.writerow([x[k] for k in ('taktik','mb','ob','phase','maske','seite_hypothese','de','duty','key','block_ab_0','status')]+[', '.join(z for y in x['anweisungen_hypothese'].values() if y['art'].startswith(prefix) for z in y['kandidaten']) for prefix in ('Bit','Durch')])

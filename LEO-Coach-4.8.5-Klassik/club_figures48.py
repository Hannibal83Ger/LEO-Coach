"""Read-only native captaincy; exact person pointers, native UID, dated scope."""
import sys,json,pathlib,struct,statistics,datetime as dt
ROOT=pathlib.Path(__file__).resolve().parent
LAB=ROOT.parent/'LEO-Reader-2.0'
sys.path.insert(0,str(LAB))
import reader20 as r
def resolve(mem,target,roster,team):
    if not target:return None
    l=r.LAYOUT['player']; matches=[]
    for p in roster:
        row=r.player_read(mem,p,team)
        if not row:continue
        for shift in l['person_block_shifts']:
            if p+l['person_block']+shift==target and r.read_u(mem,p+l['uid']+shift,'I')==row['native_uid']:
                matches.append(dict(uid=row['native_uid'],name=row['name'],birth_date=row['date_of_birth']))
    return matches[0] if len(matches)==1 else None
def capture(mem,club_name,club_uid,team_id):
    a=r.witness(mem); (club,uid,name),_=r.club_find(mem,club_name,club_uid)
    t=r.LAYOUT['team']; team=r.ptr_at(mem,r.ptr_at(mem,club+r.LAYOUT['club']['teams']))
    if r.ptr_at(mem,team+t['club'])!=club or r.read_u(mem,team+t['kind'],'B')!=0 or r.read_u(mem,team+r.LAYOUT['tactics']['team_id'],'I')!=team_id:raise ValueError('TEAM_MISMATCH')
    roster=r.vector(mem,team+t['players'],1000)
    ca=r.ptr_at(mem,team+t['captain']);vc=r.ptr_at(mem,team+t['vice_captain'])
    captain=resolve(mem,ca,roster,team); vice=resolve(mem,vc,roster,team)
    if a!=r.witness(mem) or roster!=r.vector(mem,team+t['players'],1000) or ca!=r.ptr_at(mem,team+t['captain']) or vc!=r.ptr_at(mem,team+t['vice_captain']):raise ValueError('LIVE_STATE_CHANGED')
    if captain and vice and captain['uid']==vice['uid']:raise ValueError('DUPLICATE_CAPTAIN')
    # Calculated candidates, not a decoded FM 'key player' or 'hot prospect' label.
    def winner(rows,field):
        rows=[x for x in rows if x and type(x.get(field)) is int and 0<x[field]<=200]
        if not rows:return None
        best=max(x[field] for x in rows); matches=[x for x in rows if x[field]==best]
        if len(matches)!=1:return None
        x=matches[0]
        return dict(uid=x['native_uid'],name=x['name'],birth_date=x['date_of_birth'],value=best)
    senior=[r.player_read(mem,p,team) for p in roster if r.pointer(p)]
    other=[]
    for tm in r.vector(mem,club+r.LAYOUT['club']['teams'],20):
        if not r.pointer(tm) or tm==team or r.ptr_at(mem,tm+t['club'])!=club:continue
        other.extend(r.player_read(mem,p,tm) for p in r.vector(mem,tm+t['players'],1000,empty=True) if r.pointer(p))
    if a!=r.witness(mem):raise ValueError('LIVE_STATE_CHANGED')
    key_candidate=winner(senior,'CA');talent_candidate=winner(other,'PA')
    facts={}
    try:
        st=r.LAYOUT['stadium'];ptr=r.ptr_at(mem,team+st['team_pointer'])
        stadium=dict(name=r.fmtext(mem,r.ptr_at(mem,ptr+st['name'])),**{k:r.read_u(mem,ptr+st[k],'I') for k in ('capacity','seating','used','expansion')})
        if stadium['name'] and 0<stadium['capacity']<=200000 and 0<=stadium['seating']<=stadium['capacity'] and 0<=stadium['used']<=stadium['capacity']:facts['stadium']=stadium
        ci=r.LAYOUT['club_info']; inf=r.ptr_at(mem,club+r.LAYOUT['club']['info'])
        founded=r.read_u(mem,inf+ci['founded'],'H'); season_tickets=r.read_u(mem,inf+ci['season_tickets'],'I')
        if 1800<=founded<=int(a[0][:4]):facts['founded']=founded
        if 0<=season_tickets<=200000:facts['season_tickets']=season_tickets
    except (r.ReaderError,ValueError,TypeError,KeyError):pass
    try:
        cl=r.LAYOUT['club'];begin,end=struct.unpack('<QQ',mem.read(club+cl['relations'],16)); rel=r.LAYOUT['relation']
        if end>=begin and (end-begin)%16==0 and end-begin<=8192:
            rivals=[]
            for off in range(begin,end,16):
                data=mem.read(off,16);kind=data[rel['target_kind']];typ=data[rel['relation']];value=data[rel['value']];target=struct.unpack_from('<Q',data,0)[0]
                if kind==1 and typ==5 and r.pointer(target) and 0<value<=100:
                    name=r.fmtext(mem,r.ptr_at(mem,target+cl['name']));uid2=r.read_u(mem,target+cl['uid'],'I')
                    if name and uid2 and uid2!=club_uid:rivals.append(dict(uid=uid2,name=name,strength=value))
            if len({x['uid'] for x in rivals})==len(rivals):facts['rivals']=sorted(rivals,key=lambda x:-x['strength'])
    except (r.ReaderError,ValueError,TypeError,KeyError):pass
    try:
        l=r.LAYOUT['player'];heights=[];ages=[];caps=[]
        now=dt.date.fromisoformat(a[0])
        for p in roster:
            x=r.player_read(mem,p,team)
            if not x:continue
            h=r.read_u(mem,p+l['height'],'H');d=dt.date.fromisoformat(x['date_of_birth'])
            ages.append(now.year-d.year-((now.month,now.day)<(d.month,d.day)))
            if 140<=h<=220:heights.append(dict(uid=x['native_uid'],name=x['name'],value=h))
            shifts=[z for z in l['person_block_shifts'] if r.read_u(mem,p+l['uid']+z,'I')==x['native_uid']]
            if len(shifts)==1:
                cap=r.read_u(mem,p+l['international_caps']+shifts[0],'H')
                if 0<=cap<=500:caps.append(dict(uid=x['native_uid'],name=x['name'],value=cap))
        n=sum(x is not None for x in senior);facts['senior_count']=n
        if len(heights)==n and n:
            facts['height_min']=min(heights,key=lambda x:x['value']);facts['height_max']=max(heights,key=lambda x:x['value']);facts['height_avg']=statistics.mean(x['value'] for x in heights)
        if len(ages)==n and n:facts['age_avg']=statistics.mean(ages)
        if len(caps)==n and n:facts['caps_max']=max(caps,key=lambda x:x['value'])
    except (r.ReaderError,ValueError,TypeError,KeyError):pass
    if a!=r.witness(mem):raise ValueError('LIVE_STATE_CHANGED')
    return dict(schema='leo.club-figures48.v1',date=a[0],club_uid=uid,team_id=team_id,captain=captain,vice=vice,key_candidate=key_candidate,talent_candidate=talent_candidate,facts=facts,source='FMLibreEditor native captaincy profile, TEST / COMMUNITY; career not bound')
def main():
    pid=int(sys.argv[1]);name=sys.argv[2]
    save=r.load_save(str(ROOT/'Backend'/'Daten'/'fm-save-snapshots.sqlite3'))
    if not save:raise ValueError('NO_SAVE_CONTEXT')
    with r.WindowsReader(pid) as mem: result=capture(mem,name,save['team']['club_uid'],save['team']['team_id'])
    print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()

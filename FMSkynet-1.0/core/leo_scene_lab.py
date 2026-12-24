
"""Local data-driven scene lab. Exact FMMatchLens frames, no generated footage."""
import argparse,array,hashlib,json,math,os,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import leo_matchlens_compute as m
q=m.q
OUTPUT=ROOT/'Scene-Lab'
def find(mid):
 rows=[(r,p) for r,p in m.candidates() if r['id']==mid]
 if len(rows)!=1:raise ValueError('Match not in unique development archive catalogue')
 return rows[0]

def list_goals(mid):
 r,_=find(mid)
 return {'match_id':mid,'date':r['date'],'teams':{s:r['teams'][s]['name'] for s in ('home','away')},'goals':[{k:g.get(k) for k in ('seq','tick','display','side','actor','xg')} for g in r['goals']]}

def options(ps,j):
 if j is None:return []
 x,y=ps[j]['xcm'],ps[j]['ycm'];s=ps[j]['side'];out=[]
 for k,p in enumerate(ps):
  if k==j or p['side']!=s:continue
  a,b=p['xcm'],p['ycm'];dx,dy=a-x,b-y;d=dx*dx+dy*dy
  if not 90000<=d<=9000000:continue
  for o in ps:
   if o['side']==s:continue
   u,v=o['xcm'],o['ycm']
   if (u-a)**2+(v-b)**2<90000:break
   dot=(u-x)*dx+(v-y)*dy
   if d<10*dot<9*d and ((u-x)*dy-(v-y)*dx)**2<22500*d:break
  else:out.append(k)
 return out
def load_scene(mid,seq):
 rec,path=find(mid);goal=next((x for x in rec['goals'] if x['seq']==seq),None)
 if goal is None:raise ValueError('Goal not verified in catalogue')
 if path.stat().st_size>32*1024*1024 or hashlib.sha256(path.read_bytes()).hexdigest()!=rec['sha256']:raise ValueError('Archive identity mismatch')
 center=goal['tick'];lo=max(0,center-40);hi=center+20;meta={};frames=[];events={};seenid=None;inp=array.array('i');width=length=None
 for kind,d in m.lens.records(path):
  if kind==0:seenid=d
  elif kind in (1,5):m.lens.metadata(d,meta,kind==5)
  elif kind==2:
   a,b,_,_=d
   if b<lo or a>hi:continue
   for tick,disp,per,owner,z,w,l,teams,players,tail,ta,bx,by in m.lens.block(*d,include_ball=True):
    if not lo<=tick<=hi:continue
    for e in tail:
     if lo<=e['tick']<=hi:events[e['sequence']]=e
    if per!=goal['period']:raise ValueError('Scene crosses period')
    live=sorted((p for p in players if p.get('onPitch')),key=lambda p:(p['side']!='home',p['playerId']))
    if len(live)!=22 or sum(p['side']=='home' for p in live)!=11 or len({(p['side'],p['playerId']) for p in live})!=22:raise ValueError('Scene is not complete 11v11')
    if not (10<w<100 and 20<l<120) or not all(abs(p['x'])<=100*(w+2) and abs(p['y'])<=100*(l+2) and abs(p['x'])<=8500 and abs(p['y'])<=8500 for p in live):raise ValueError('Invalid pitch geometry')
    if width and (w!=width or l!=length):raise ValueError('Pitch dimension changed')
    width,length=w,l
    pts=[];carrier=None
    for p in live:
     side=p['side'];ix=p['playerId'];name=meta.get((side,ix),{}).get('name') or 'Unknown player'
     pts.append({'id':ix,'side':side,'name':name,'x':p['x']/100,'y':p['y']/100,'xcm':p['x'],'ycm':p['y'],'outside_pitch':abs(p['x'])>100*w or abs(p['y'])>100*l})
     inp.extend((p['x'],p['y'],-1,int(side=='away'),1))
    if owner in ('home','away') and 0<=z<=150:
     ix=sorted(((p['xcm']-bx)**2+(p['ycm']-by)**2,j) for j,p in enumerate(pts) if p['side']==owner)
     if ix[0][0]<=22500 and math.sqrt(ix[1][0])-math.sqrt(ix[0][0])>=35:carrier=ix[0][1]
    frames.append({'tick':tick,'display':disp,'period':per,'owner':owner,'ball':[bx/100,by/100,z/100],'players':pts,'carrier':carrier,'options':options(pts,carrier),'score':[teams[s].get('goals') for s in ('home','away')]})
 if seenid!=mid or meta.get('date')!=rec['date'] or [f['tick'] for f in frames]!=list(range(lo,hi+1)):raise ValueError('Incomplete scene or wrong archive identity')
 e=events.get(seq)
 if not e or e['type']!=1 or e['tick']!=center or e['side']!=goal['side']:raise ValueError('Exact goal event not reverified')
 if hashlib.sha256(path.read_bytes()).hexdigest()!=rec['sha256']:raise ValueError('Archive changed')
 # Pressure/nearest marker is real geometry; no inference for unsupported frames.
 t=time.monotonic();result=m.cpu(inp);cpu_s=time.monotonic()-t;gpu_status='CPU_REFERENCE_ONLY';gpu_s=None;temp=None
 if not q.STOP.exists() and not q.LOCK.exists() and q.available_ram() is not None and q.available_ram()>=7*q.GIB:
  try:
   if any(q.INFERENCE_PATTERN.fullmatch(n) for n in q.process_names()):raise q.Blocked('Competing inference')
   with q.local_lock(),m.AMDMetrics() as met:
    a=met.read()
    if a['util']>15 or a['gfx']>=75 or a['soc']>=78 or a['throttle']&2:raise q.Blocked('AMD guard')
    gpu=m.AMD()
    try:
     t=time.monotonic();g=gpu.run(inp);gpu_s=time.monotonic()-t
     if g!=result:raise ValueError('Exact CPU/GPU parity failed')
     gpu_status='AMD_CPU_EXACT_PARITY';temp=met.read()['gfx']
    finally:gpu.close()
  except q.Blocked:pass
 for j,f in enumerate(frames):
  for i,p in enumerate(f['players']):
   n,c3,c5,c10,sup,opts,motion=result[(j*22+i)*7:(j*22+i+1)*7]
   p['nearest_m']=round(math.sqrt(n)/100,3);p['pressure']=[c3,c5,c10];p['options']=opts
   del p['xcm'];del p['ycm']
  if f['carrier'] is not None and len(f['options'])!=f['players'][f['carrier']]['options']:raise ValueError('Option geometry mismatch')
 # Actual recorded action trajectories only; no fabricated pass trajectories.
 out_events=[{'tick':v['tick'],'completion':v['completion'],'sequence':v['sequence'],'type':v['type'],'side':v['side'],'xy':list(v['xy']),'trajectory':[list(x) for x in v['trajectory']]} for v in sorted(events.values(),key=lambda x:x['tick'])]
 return {'schema':'leo.scene.v1','source_sha256':rec['sha256'],'match_id':mid,'date':rec['date'],'teams':{s:rec['teams'][s]['name'] for s in ('home','away')},'goal':{k:goal[k] for k in ('seq','tick','display','period','side','actor','xg','xy')},'half_width':width,'half_length':length,'frames':frames,'events':out_events,'all_goals':list_goals(mid)['goals'],'metrics':{'frames':len(frames),'player_samples':len(frames)*22,'values':len(result),'compute':gpu_status,'cpu_s':round(cpu_s,6),'gpu_s':round(gpu_s,6) if gpu_s is not None else None,'temp':temp},'limits':'Original tracking at 4 ticks/s, no interpolation; recorded off-pitch movement within 2m margin retained. Pressure is geometric radius, options hypothetical, shape is player positions incl. GK, ball-side cover proxy not tactical intent.'}
HTML=r"""<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>LEO Szenen-Labor</title><style>
:root{color-scheme:dark;--bg:#081424;--panel:#11283a;--fg:#e8f4fa;--muted:#a9c1d0;--accent:#51dfb1}*{box-sizing:border-box}body{font:15px system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--fg);margin:0;padding:24px}header{display:flex;gap:14px;align-items:center;margin-bottom:18px}h1{font-size:26px;margin:0}h2{font-size:17px;margin:0 0 8px}small,.muted{color:var(--muted)}.chip{background:#1b3d43;color:var(--accent);border-radius:8px;padding:8px 12px;font-weight:650}main{display:grid;grid-template-columns: minmax(0,3fr) minmax(260px,1fr);gap:18px}.panel{background:var(--panel);border:1px solid #26465a;border-radius:12px;padding:16px}.field{width:100%;aspect-ratio:105/68;display:block;background:#174d3e;border-radius:9px}.controls{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:12px}button{background:#234e61;border:1px solid #416b7b;color:var(--fg);border-radius:7px;padding:9px 14px;cursor:pointer;font-weight:600}button:hover{background:#32657a}input[type=range]{flex:1;min-width:120px;accent-color:var(--accent)}label{display:block;margin:12px 0;color:#d4e4ec}input[type=checkbox]{accent-color:var(--accent)}.stat{display:grid;grid-template-columns:1fr auto;border-bottom:1px solid #284353;padding:8px 0;gap:9px}.stat strong{color:var(--accent)}.legend{font-size:13px;color:var(--muted);margin:10px 0}.home{color:#ff8268}.away{color:#5ce7e1}.events{margin:12px 0;padding-left:18px;font-size:13px}footer{margin-top:16px;color:var(--muted);font-size:12px} @media(max-width:850px){main{grid-template-columns:1fr}body{padding:10px}}
</style></head><body><header><span class="chip">LEO · LAB</span><div><h1>Taktische Szenenwiedergabe</h1><small id="source"></small></div></header><main><section class="panel"><div style="display:flex;justify-content:space-between;align-items:center"><h2 id="score"></h2><span id="when" class="chip"></span></div><canvas id="pitch" class="field" width="1050" height="680" aria-label="Originale FM-Spieler- und Ballpositionen"></canvas><div class="controls"><button id="play">▶ Abspielen</button><button id="back">−1 Frame</button><button id="goal">Zum Tor</button><button id="fwd">+1 Frame</button><input id="seek" type="range" min="0" value="0" aria-label="Szenenposition"><select id="speed" aria-label="Geschwindigkeit"><option value="1">1×</option><option value="0.5">0,5×</option><option value="2">2×</option></select></div><div class="legend"><span class="home">● Heim</span> · <span class="away">● Gast</span> · ⚪ Ball · goldene Linie = aufgezeichnete Aktion · gestrichelt = geometrische Option</div></section><aside class="panel"><h2 id="goalname"></h2><small id="goalinfo"></small><label><input id="pressure" type="checkbox" checked> Gegnerdruck (3 / 5 m)</label><label><input id="passes" type="checkbox" checked> Aufgezeichnete Pass-/Schusswege</label><label><input id="options" type="checkbox" checked> Geometrisch freie Optionen</label><label><input id="shape" type="checkbox" checked> Mannschaftsbreite / Staffelung</label><label><input id="cover" type="checkbox"> Ballseitige Tiefenstaffelung (Proxy)</label><h2 style="margin-top:20px">Aktueller Frame</h2><div id="stats"></div><div id="eventlist" class="events"></div></aside></main><footer id="limit"></footer><script id="data" type="application/json">__DATA__</script><script>
"use strict";const D=JSON.parse(document.querySelector('#data').textContent),F=D.frames,goal=D.goal;const $=id=>document.getElementById(id);const c=$('pitch'),ctx=c.getContext('2d');const W=c.width,H=c.height,pad=30;const px=y=>pad+(y+D.half_length)/(2*D.half_length)*(W-2*pad),py=x=>pad+(x+D.half_width)/(2*D.half_width)*(H-2*pad),pt=p=>[px(p.y),py(p.x)],clr=s=>s==='home'?'#ff8268':'#5ce7e1';let index=0,playing=false,timer=null;
$('source').textContent=D.date+' · '+D.teams.home+' – '+D.teams.away+' · '+D.metrics.frames+' Originalframes';$('goalname').textContent='Tor: '+goal.actor;$('goalinfo').textContent='xG '+goal.xg.toFixed(3)+' · '+D.metrics.compute;$('limit').textContent='Originale Positionen; keine interpolierten Frames. Druck und Passoptionen sind Geometrie, keine bestätigte Absicht. Tiefenstaffelung ist nur ein Proxy. Archiv-ID: '+D.match_id;$('seek').max=F.length-1;
function line(a,b,color,width=2,dash=[]){ctx.strokeStyle=color;ctx.lineWidth=width;ctx.setLineDash(dash);ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke();ctx.setLineDash([])}
function circle(p,r,color,fill=false){ctx.beginPath();ctx.arc(p[0],p[1],r,0,Math.PI*2);if(fill){ctx.fillStyle=color;ctx.fill()}else{ctx.strokeStyle=color;ctx.lineWidth=2;ctx.stroke()}}
function field(){ctx.clearRect(0,0,W,H);ctx.fillStyle='#174d3e';ctx.fillRect(0,0,W,H);for(let i=0;i<10;i+=2){ctx.fillStyle='#1b5944';ctx.fillRect(pad+i*(W-2*pad)/10,pad,(W-2*pad)/10,H-2*pad)}ctx.strokeStyle='#c9e6d9';ctx.lineWidth=2;ctx.strokeRect(pad,pad,W-2*pad,H-2*pad);line([W/2,pad],[W/2,H-pad],'#c9e6d9');circle([W/2,H/2],9.15*(W-2*pad)/(2*D.half_length),'#c9e6d9');for(let s of [-1,1]){const edge=s*D.half_length,outer=px(edge),inner=px(edge-s*16.5);ctx.strokeRect(Math.min(outer,inner),py(-20.16),Math.abs(inner-outer),py(20.16)-py(-20.16));const box=px(edge-s*5.5);ctx.strokeRect(Math.min(outer,box),py(-9.16),Math.abs(box-outer),py(9.16)-py(-9.16))}}
function draw(){const f=F[index];field();$('seek').value=index;$('score').textContent=D.teams.home+' '+(f.score[0]??'?')+' : '+(f.score[1]??'?')+' '+D.teams.away;const t=(f.tick-goal.tick)/4;$('when').textContent=(t>=0?'+':'')+t.toFixed(2)+' s';
const carrier=f.carrier==null?null:f.players[f.carrier];if($('cover').checked){line([px(f.ball[1]),pad],[px(f.ball[1]),H-pad],'#dfb76e',2,[5,6]);ctx.fillStyle='#dfb76e';ctx.font='13px Segoe UI';ctx.fillText('Balltiefe (keine verifizierte Restverteidigung)',pad+8,H-pad-12)}
if($('shape').checked)for(const side of ['home','away']){const ps=f.players.filter(p=>p.side===side),xs=ps.map(p=>px(p.y)),ys=ps.map(p=>py(p.x));ctx.strokeStyle=clr(side)+'99';ctx.lineWidth=2;ctx.setLineDash([6,6]);ctx.strokeRect(Math.min(...xs),Math.min(...ys),Math.max(...xs)-Math.min(...xs),Math.max(...ys)-Math.min(...ys));ctx.setLineDash([])}
if(carrier&&$('pressure').checked){for(const r of [3,5])circle(pt(carrier),r*(W-2*pad)/(2*D.half_length),'#ffdf7199');for(const p of f.players.filter(p=>p.side!==carrier.side&&Math.hypot(p.x-carrier.x,p.y-carrier.y)<=5))line(pt(carrier),pt(p),'#ffdf7177',2)}
if(carrier&&$('options').checked)for(const i of f.options)line(pt(carrier),pt(f.players[i]),'#78ffb5cc',2,[6,5]);
const acts=D.events.filter(e=>e.tick<=f.tick&&f.tick-e.tick<=8&&((e.type>=7&&e.type<=16)||e.type>=1&&e.type<=5));if($('passes').checked)for(const e of acts){const ps=[e.xy,...e.trajectory];for(let j=1;j<ps.length;j++)line([px(ps[j-1][1]),py(ps[j-1][0])],[px(ps[j][1]),py(ps[j][0])],'#ffd789',3)}
for(const p of f.players){const a=pt(p);circle(a,10,clr(p.side),true);circle(a,10,'#092125');if(p===carrier)circle(a,15,'#fff093');ctx.fillStyle='#fff';ctx.font='12px Segoe UI';ctx.textAlign='center';ctx.fillText(p.name.split(' ').pop(),a[0],a[1]-14)}circle([px(f.ball[1]),py(f.ball[0])],5,'#fff',true);ctx.textAlign='start';const stats=[['Ballbesitz',f.owner?D.teams[f.owner]:'Unbekannt'],['Ballführender (Proxy)',carrier?carrier.name:'Unbekannt'],['Gegner ≤3 m',carrier?carrier.pressure[0]:'–'],['Gegner ≤5 m',carrier?carrier.pressure[1]:'–'],['Gegner ≤10 m',carrier?carrier.pressure[2]:'–'],['Geometrische Optionen',carrier?f.options.length:'–']];for(const s of ['home','away']){const ps=f.players.filter(p=>p.side===s);stats.push([D.teams[s]+' Breite',(Math.max(...ps.map(p=>p.x))-Math.min(...ps.map(p=>p.x))).toFixed(1)+' m'])}
$('stats').replaceChildren();for(const [k,v] of stats){const a=document.createElement('div');a.className='stat';const b=document.createElement('span'),d=document.createElement('strong');b.textContent=k;d.textContent=v;a.append(b,d);$('stats').append(a)}$('eventlist').textContent=acts.length+' aufgezeichnete Abschluss-/Passereignisse im letzten 2‑Sekunden-Fenster.'}
function set(i){index=Math.max(0,Math.min(F.length-1,i));draw()}
function stop(){playing=false;clearInterval(timer);$('play').textContent='▶ Abspielen'}
function play(){if(playing){stop();return}if(index===F.length-1)set(0);playing=true;$('play').textContent='Ⅱ Pause';timer=setInterval(()=>{if(index===F.length-1){stop();return}set(index+1)},250/Number($('speed').value))}
$('play').onclick=play;$('back').onclick=()=>{stop();set(index-1)};$('fwd').onclick=()=>{stop();set(index+1)};$('goal').onclick=()=>{stop();set(F.findIndex(f=>f.tick===goal.tick))};$('seek').oninput=e=>{stop();set(Number(e.target.value))};$('speed').onchange=()=>{if(playing){stop();play()}};for(const id of ['pressure','passes','options','shape','cover'])$(id).onchange=draw;draw();
</script></body></html>"""
def export(data):
 OUTPUT.mkdir(exist_ok=True)
 name='Scene-'+data['match_id']+'-goal-'+str(data['goal']['seq'])+'.html'
 p=OUTPUT/name;packet=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
 tmp=p.with_suffix('.tmp');tmp.write_text(HTML.replace('__DATA__',packet),encoding='utf8');os.replace(tmp,p)
 return p
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--match',required=True);ap.add_argument('--goal',type=int);ap.add_argument('--export',action='store_true');a=ap.parse_args()
 if not a.export:print(json.dumps(list_goals(a.match),ensure_ascii=False));return
 if os.environ.get('LEO_SCENE_AUTHORIZED')!='1' or a.goal is None:raise ValueError('Explicit scene export authorization and exact goal sequence required')
 data=load_scene(a.match,a.goal);p=export(data);print(json.dumps({'status':'PASS','scene':p.name,'goal':data['goal'],'metrics':data['metrics'],'file_bytes':p.stat().st_size,'no_production_writes':True},ensure_ascii=False))
if __name__=='__main__':main()

"""Guarded AMD Mini inference, separate from ordinary Big LEO.
CPU host one thread, full Radeon Vulkan offload. Model test requires explicit GO.
No parallel Big/Mini: use sequential sessions with verified exit, no production changes."""
import contextlib,ctypes as c,time,threading,subprocess,re,socket,uuid
from pathlib import Path
import leo_inference_qa as q
C=c.c_int;P=c.c_void_p;S=c.c_char*256
class Adapter(c.Structure):
 _fields_=[('size',C),('idx',C),('udid',S),('bus',C),('device',C),('function',C),('vendor',C),('name',S),('display',S),('present',C),('exist',C),('driver',S),('driverext',S),('pnp',S),('osindex',C)]
class Sensor(c.Structure):_fields_=[('supported',C),('value',C)]
class PM(c.Structure):_fields_=[('size',C),('sensors',Sensor*256)]
class AMDMetrics:
 def __enter__(self):
  self.lib=c.CDLL('atiadlxx.dll');self.crt=c.CDLL('msvcrt');self.crt.malloc.argtypes=[c.c_size_t];self.crt.malloc.restype=P;self.CB=c.CFUNCTYPE(P,C);self.alloc=self.CB(lambda n:self.crt.malloc(n));self.ctx=P()
  if self.fn('ADL2_Main_Control_Create',[self.CB,C,c.POINTER(P)])(self.alloc,1,c.byref(self.ctx))!=0:raise q.Blocked('ADL context unavailable.')
  try:
   n=C()
   if self.fn('ADL2_Adapter_NumberOfAdapters_Get',[P,c.POINTER(C)])(self.ctx,c.byref(n))!=0 or not 0<n.value<32:raise q.Blocked('ADL adapter inventory invalid.')
   arr=(Adapter*n.value)()
   for a in arr:a.size=c.sizeof(Adapter)
   if self.fn('ADL2_Adapter_AdapterInfo_Get',[P,c.POINTER(Adapter),C])(self.ctx,arr,c.sizeof(arr))!=0:raise q.Blocked('ADL adapter information missing.')
   hits=[a for a in arr if a.name==b'AMD Radeon(TM) Graphics' and a.vendor==1002]
   if not hits or len({(a.bus,a.device,a.function) for a in hits})!=1:raise q.Blocked('AMD identity ambiguous.')
   self.idx=hits[0].idx;self.query=self.fn('ADL2_New_QueryPMLogData_Get',[P,C,c.POINTER(PM)])
   return self
  except Exception:self.__exit__(None,None,None);raise
 def fn(self,n,args):f=getattr(self.lib,n);f.argtypes=args;f.restype=C;return f
 def read(self):
  pm=PM();pm.size=c.sizeof(pm)
  if self.query(self.ctx,self.idx,c.byref(pm))!=0 or any(pm.sensors[j].supported!=1 for j in (19,28,29,35)):raise q.Blocked('AMD temperature/activity missing.')
  out={k:pm.sensors[j].value for k,j in [('util',19),('gfx',28),('soc',29),('throttle',35)]}
  if not 0<=out['util']<=100 or not 1<=out['gfx']<=110 or not 1<=out['soc']<=110:raise q.Blocked('AMD invalid sample.')
  return out
 def __exit__(self,*_):
  if self.ctx:self.fn('ADL2_Main_Control_Destroy',[P])(self.ctx);self.ctx=P()
def choose_amd(listing,ram,weights,sensors):
 rows=[x for x in listing.splitlines() if 'AMD Radeon(TM) Graphics' in x]
 if len(rows)!=1:raise q.Blocked('Exact AMD Vulkan device missing.')
 match=re.search(r'(Vulkan\d+):.*?(\d+) MiB free',rows[0])
 if not match or int(match[2])<max(8000,int(weights/q.MIB)+3072):raise q.Blocked('AMD budget insufficient.')
 if type(ram) is not int or ram<weights+5*q.GIB:raise q.Blocked('Gaming reserve insufficient.')
 if sensors['util']>15 or sensors['gfx']>=75 or sensors['soc']>=78 or sensors['throttle']&2:raise q.Blocked('AMD busy or hot.')
 return {'device':'amd','selected_device':match[1],'gpu_layers':99,'threads':1,'observed_amd':dict(sensors),'free_budget_mib':int(match[2])}
MINI_WEIGHTS=q.RUNTIME/'Modelle'/'KI-1'/'Qwen3.5-4B-Q4_K_M.gguf'
def mini_preflight():
 return {'model':MINI_WEIGHTS.name,'model_installed':MINI_WEIGHTS.is_file(),'server_installed':q.SERVER.is_file(),'device':'AMD_iGPU','model_started':False,'go_required':True,'sequential_with_big':True,'ram_budget_gib':6,'minimum_system_ram_reserve_gib':5,'verified_pilot':'4/4 structured choices, 35.04 s, 33/33 AMD layers; not free planning proof'}
@contextlib.contextmanager
def local_mini(go,allow_during_game=False):
 q.require_go(go)
 if not MINI_WEIGHTS.is_file() or not q.SERVER.is_file():raise q.Blocked('Mini model/runtime missing.')
 def guard(initial):
  names=q.process_names()
  if not allow_during_game and any(q.FM_PATTERN.fullmatch(n) for n in names):raise q.Blocked('FM active; large test not permitted while playing.')
  runs=[n for n in names if q.INFERENCE_PATTERN.fullmatch(n)]
  if (initial and runs) or (not initial and (len(runs)>1 or any(n.casefold()!='llama-server.exe' for n in runs))):raise q.Blocked('Competing inference.')
  if q.STOP.exists():raise q.Blocked('STOP marker.')
  ram=q.available_ram()
  if type(ram) is not int or ram<(MINI_WEIGHTS.stat().st_size+5*q.GIB if initial else 5*q.GIB):raise q.Blocked('RAM reserve insufficient.')
  return ram
 guard(True)
 with AMDMetrics() as metrics, q.local_lock() as lease:
  listing=q.vulkan_devices();ram_before=guard(True);profile=choose_amd(listing,ram_before,MINI_WEIGHTS.stat().st_size,metrics.read());profile['ram_budget_gib']=6;profile['minimum_system_ram_reserve_gib']=5
  with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
  token=uuid.uuid4().hex;args=q.make_args(port,token,profile);args[args.index('-m')+1]=str(MINI_WEIGHTS);args[args.index('--ctx-size')+1]='2048'
  log_path=q.ROOT/('mini-cortex-'+uuid.uuid4().hex+'.server.log');profile['log_file']=log_path.name;stop=threading.Event();fault=[];p=None;watcher=None;start=time.monotonic()
  def cpu_times():
   a,b,z=c.c_ulonglong(),c.c_ulonglong(),c.c_ulonglong()
   if not c.windll.kernel32.GetSystemTimes(c.byref(a),c.byref(b),c.byref(z)):raise q.Blocked('CPU telemetry unavailable.')
   return a.value,b.value+z.value
  def watch():
   previous=None;high=0
   while not stop.wait(2.5):
    try:
     ram=guard(False);s=metrics.read();now=cpu_times()
     if previous is not None and now[1]>previous[1]:
      util=100*(1-(now[0]-previous[0])/(now[1]-previous[1]));profile['peak_sample_system_cpu_pct']=max(profile.get('peak_sample_system_cpu_pct',0),round(util,1));high=high+1 if util>80 else 0
      if high>=2:raise q.Blocked('CPU pressure: FM has priority.')
     previous=now
     delta=max(0,(ram_before-ram)/q.GIB);profile['peak_observed_system_ram_delta_gib']=max(profile.get('peak_observed_system_ram_delta_gib',0),round(delta,2))
     if delta>6:raise q.Blocked('Mini 6 GiB conservative physical-memory budget exceeded.')
     if s['gfx']>=75 or s['soc']>=78 or s['throttle']&2:raise q.Blocked('AMD temperature limit.')
     profile['min_ram_gib']=min(profile.get('min_ram_gib',ram/q.GIB),round(ram/q.GIB,2));profile['peak_amd_gfx_c']=max(profile.get('peak_amd_gfx_c',0),s['gfx'])
     profile['peak_amd_util']=max(profile.get('peak_amd_util',0),s['util'])
     if time.monotonic()-start>180:raise q.Blocked('Mini time limit.')
    except Exception as exc:
     fault.append(str(exc))
     if p is not None and p.poll() is None:p.terminate()
     return
  with log_path.open('xb') as log:
   try:
    p=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=q.FLAGS|q.BELOW_NORMAL);lease['exit_verified']=False
    watcher=threading.Thread(target=watch,daemon=True);watcher.start()
    for _ in range(160):
     if p.poll() is not None or fault:raise q.Blocked(fault[0] if fault else 'Mini process exited.')
     try:
      if q.http_request(port,token,'/health',timeout=.5).get('status')=='ok':break
     except Exception:pass
     time.sleep(.25)
    else:raise q.Blocked('Mini startup timeout.')
    raw=log_path.read_text('utf8',errors='replace');matches=re.findall(r'offloaded\s+(\d+)\s*/\s*(\d+)\s+layers',raw,re.I)
    if not matches or int(matches[-1][0])<=0 or matches[-1][0]!=matches[-1][1] or not re.search(r'using device '+re.escape(profile['selected_device'])+r'.*AMD Radeon',raw,re.I):raise q.Blocked('AMD full offload not witnessed.')
    profile['offloaded_layers']=list(map(int,matches[-1]));profile['load_seconds']=round(time.monotonic()-start,2)
    def transport(body):
     if fault:raise q.Blocked(fault[0])
     a=q.http_request(port,token,'/v1/chat/completions',body,timeout=40)
     if fault:raise q.Blocked(fault[0])
     return a
    yield transport,profile
   finally:
    stop.set()
    if watcher:watcher.join(timeout=7)
    if p is not None and p.poll() is None:
     p.terminate()
     try:p.wait(timeout=5)
     except subprocess.TimeoutExpired:p.kill();p.wait(timeout=5)
    lease['exit_verified']=p is None or p.poll() is not None

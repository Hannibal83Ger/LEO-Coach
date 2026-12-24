using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Text;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
using System.Windows.Threading;
using IOPath=System.IO.Path;
namespace Leo{
 internal sealed class MapReplay50:UserControl{
  static readonly Brush White=Brushes.White,Mint=Brushes.MediumAquamarine,Gold=Brushes.Gold,Blue=Brushes.LightSkyBlue,Pink=Brushes.LightPink,Dim=Brushes.LightSlateGray;
  static Dictionary<string,object> D(object v)=>v as Dictionary<string,object>??new Dictionary<string,object>();
  static object V(object d,string k){object o;return D(d).TryGetValue(k,out o)?o:null;}
  static object[] A(object v)=>v as object[]??Array.Empty<object>();
  static string S(object v,string f="")=>v==null?f:Convert.ToString(v,CultureInfo.InvariantCulture);
  static int I(object v,int f=-1){int n;return Int32.TryParse(S(v),out n)?n:f;}
  static double N(object v){double n;return Double.TryParse(S(v),NumberStyles.Float,CultureInfo.InvariantCulture,out n)&&!Double.IsNaN(n)&&!Double.IsInfinity(n)?n:Double.NaN;}
  static object Parse(string s)=>new JavaScriptSerializer{MaxJsonLength=6000000,RecursionLimit=80}.DeserializeObject(s);
  static string Q(string s){if(s==null||s.Contains('"')||s.Any(Char.IsControl))throw new IOException("Ungültige lokale Eingabe.");return "\""+s+"\"";}
  static TextBlock Text(string t,double n=13,Brush b=null)=>new TextBlock{Text=t,Foreground=b??White,FontSize=n,TextWrapping=TextWrapping.Wrap,Margin=new Thickness(0,4,0,4)};
  static Button Btn(string t,Action a){var b=new Button{Content=t,Padding=new Thickness(10,6,10,6),Margin=new Thickness(3),Foreground=White,Background=new SolidColorBrush(Color.FromRgb(32,66,79))};b.Click+=(s,e)=>a();return b;}
  static ComboBox Combo(double w)=>new ComboBox{Width=w,Margin=new Thickness(3),MinHeight=30};
  readonly string mode,day,opponent,root,helper,py,store,session53,career53,match53;readonly int[] ids;readonly int gf,ga,low,high;readonly int club;readonly int focusSeq;
  readonly StackPanel panel=new StackPanel();readonly ComboBox match=Combo(420), events=Combo(470), perspective=Combo(145), enemies=Combo(145), speed=Combo(90), duration=Combo(110);
  readonly TextBlock status=Text("Archiv wird vorbereitet"), timerLabel=Text("",16,Mint), details=Text("",13,Blue);
  readonly CheckBox trail=new CheckBox{Content="Laufwege",IsChecked=true,Foreground=White,Margin=new Thickness(5)}, offside=new CheckBox{Content="Beide Abseitsreferenzen",IsChecked=true,Foreground=White,Margin=new Thickness(5)}, paths=new CheckBox{Content="Pass-/Flugwege",IsChecked=true,Foreground=White,Margin=new Thickness(5)};
  readonly Canvas pitch=new Canvas{Width=840,Height=544,Background=new SolidColorBrush(Color.FromRgb(22,76,62)),ClipToBounds=true};
  readonly Slider seek=new Slider{Minimum=0,Maximum=0,Width=250,Margin=new Thickness(5)};
  readonly DispatcherTimer timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(250)};
  object current;object[] frames=Array.Empty<object>(),overviewEvents=Array.Empty<object>();int index,gen;bool alive,updating;
  string Sha=>S(V((match.SelectedItem as ComboBoxItem)?.Tag,"sha256"));
  string Perspective=>perspective.SelectedIndex==1?"opp":"own";
  internal static void SelfTest(string root){throw new NotSupportedException("Real capture QA fixture excluded from public preview.");}
  static int ActiveClub(string r){try{var p=IOPath.Combine(r,"Backend","Daten");var a=Parse(File.ReadAllText(IOPath.Combine(p,"datawatch-status.json")));var b=Parse(File.ReadAllText(IOPath.Combine(p,"verified-club.json")));var uid=I(V(a,"club_uid"));return uid>0&&uid==I(V(b,"club_uid"))&&S(V(a,"revision"))!=""&&S(V(a,"revision"))==S(V(b,"revision"))&&S(V(a,"career_key"))!=""&&S(V(a,"career_key"))==S(V(b,"career_key"))?uid:-1;}catch{return -1;}}
  public MapReplay50(string appRoot,string mode,int[] ids,string day=null,string opponent=null,int gf=-1,int ga=-1,int low=0,int high=120,string session=null,string career=null,string nativeMatch=null,int sessionClub=0,int focusSeq=-1,bool opponentPerspective=false){
   this.focusSeq=focusSeq;this.mode=mode;this.ids=(ids??Array.Empty<int>()).Where(x=>x>0).Distinct().Take(3).ToArray();this.day=day;this.opponent=opponent;this.gf=gf;this.ga=ga;this.low=low;this.high=high;root=appRoot;session53=session;career53=career;match53=nativeMatch;club=session53==null?ActiveClub(root):sessionClub;
   helper=IOPath.Combine(root,"Labs","LEO-LastGame-Labor","map_replay50.py");py=IOPath.Combine(root,"Backend","Programm","runtime","python.exe");
   var directory=new DirectoryInfo(root);if(session53!=null)store=IOPath.Combine(directory.Parent.Parent.FullName,"LEO-Eigenmodell-Labor","SessionArchiv-Labor");else for(int i=0;i<6&&directory!=null;i++,directory=directory.Parent)if(Directory.Exists(IOPath.Combine(directory.FullName,"Daten","MatchLens-Archiv"))){store=IOPath.Combine(directory.FullName,"Daten","MatchLens-Archiv");break;}
   panel.Margin=new Thickness(12);Content=new ScrollViewer{Content=panel,VerticalScrollBarVisibility=ScrollBarVisibility.Auto};panel.Children.Add(Text("SZENENWIEDERGABE • "+(mode=="cross"?"FLANKEN":mode=="pass"?"PÄSSE":mode.ToUpperInvariant()),24,Mint));
   panel.Children.Add(Text("Originale Positionen, keine interpolierten Laufwege. Statische Aktionskarte aus den belegten Start-/Endpunkten, darunter Originalanimation. Empfängerlauf vor belegter Ankunft blau, danach pink; bei Fehlpass keine Ankunft angenommen.",13,Dim));
   var nav=new WrapPanel();nav.Children.Add(match);nav.Children.Add(events);perspective.ItemsSource=new[]{"Unsere Mannschaft","Gegner"};perspective.SelectedIndex=opponentPerspective?1:0;if(mode=="duo"||mode=="trio")perspective.IsEnabled=false;nav.Children.Add(perspective);panel.Children.Add(nav);panel.Children.Add(status);
   var layer=new WrapPanel();enemies.ItemsSource=new[]{"Gegner: alle","Gegner: im 5 m-Kreis","Gegner: ausblenden"};enemies.SelectedIndex=0;layer.Children.Add(enemies);layer.Children.Add(trail);layer.Children.Add(offside);layer.Children.Add(paths);panel.Children.Add(layer);
   panel.Children.Add(timerLabel);panel.Children.Add(new Viewbox{Child=pitch,Stretch=Stretch.Uniform,MaxHeight=620});var ctrl=new WrapPanel();
   ctrl.Children.Add(Btn("▶ / Pause",()=>{if(frames.Length==0)return;if(timer.IsEnabled)timer.Stop();else {if(index==frames.Length-1)Set(0);timer.Start();}}));
   ctrl.Children.Add(Btn("◀ Frame",()=>{timer.Stop();Set(index-1);}));ctrl.Children.Add(Btn("Frame ▶",()=>{timer.Stop();Set(index+1);}));
   ctrl.Children.Add(Btn("Zur Aktion",()=>{timer.Stop();Set(Array.FindIndex(frames,f=>I(V(f,"tick"))==I(V(V(current,"selected"),"tick"))));}));
   ctrl.Children.Add(Btn("Empfänger-Szene",()=>LoadClip(false)));ctrl.Children.Add(Btn("Passkette weiter ▶",()=>LoadClip(true)));
   speed.ItemsSource=new[]{"1×","0,5×","2×"};speed.SelectedIndex=0;ctrl.Children.Add(speed);duration.ItemsSource=new[]{"5 Sekunden","10 Sekunden","20 Sekunden"};duration.SelectedIndex=1;ctrl.Children.Add(duration);ctrl.Children.Add(seek);panel.Children.Add(ctrl);panel.Children.Add(details);
   Loaded+=(s,e)=>{alive=true;LoadMatches();};Unloaded+=(s,e)=>{alive=false;++gen;timer.Stop();};
   timer.Tick+=(s,e)=>{if(index>=frames.Length-1)timer.Stop();else Set(index+1);};
   seek.ValueChanged+=(s,e)=>{if(!updating){timer.Stop();Set((int)seek.Value);}};
   speed.SelectionChanged+=(s,e)=>timer.Interval=TimeSpan.FromMilliseconds(speed.SelectedIndex==1?500:speed.SelectedIndex==2?125:250);duration.SelectionChanged+=(s,e)=>{if(!updating&&events.SelectedItem!=null)LoadClip(false);};
   match.SelectionChanged+=(s,e)=>{if(!updating)LoadEvents();};perspective.SelectionChanged+=(s,e)=>{if(!updating)LoadEvents();};
   events.SelectionChanged+=(s,e)=>{if(!updating)LoadClip(false);};enemies.SelectionChanged+=(s,e)=>Draw();
   foreach(var ch in new[]{trail,offside,paths}){ch.Checked+=(s,e)=>Draw();ch.Unchecked+=(s,e)=>Draw();}
   Draw();
  }
  string Abs(string action)=>"-B -X utf8 "+Q(helper)+" "+action+" --store "+Q(store)+" --club "+club.ToString(CultureInfo.InvariantCulture)+" --mode "+mode+" --side "+Perspective+" --lo "+low+" --hi "+high+(ids.Length>0?" --ids "+String.Join(" ",ids):"")+(session53==null?"":" --session "+Q(session53)+" --career "+Q(career53)+" --match "+Q(match53));
  object Run(string args){
   if(session53==null||club<1||store==null||!File.Exists(helper)||!File.Exists(py))throw new IOException("Keine bestätigte Karriere / Archivquelle verfügbar.");
   var cfg=new ProcessStartInfo(py,args){UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8};
   using(var p=Process.Start(cfg)){try{p.PriorityClass=ProcessPriorityClass.BelowNormal;}catch{}var stdout=p.StandardOutput.ReadToEndAsync();var stderr=p.StandardError.ReadToEndAsync();if(!p.WaitForExit(30000)){try{p.Kill();}catch{}throw new IOException("Zeitlimit für Archiv.");}if(p.ExitCode!=0)throw new IOException("Archiv-Adapter: "+p.ExitCode);var result=Parse(stdout.Result);if(S(V(result,"schema"))!="leo.map.replay.v1")throw new IOException("Falsches Schema.");return result;}
  }
  async Task Request(string args,Action<object> done){int token=++gen;timer.Stop();status.Text="Archiv wird im Hintergrund gelesen …";try{var x=await Task.Run(()=>Run(args)).ConfigureAwait(false);await Dispatcher.InvokeAsync(()=>{if(alive&&token==gen){status.Text=S(V(x,"error"),S(V(x,"note"),"Archiv geprüft"));done(x);}});}catch(Exception e){await Dispatcher.InvokeAsync(()=>{if(alive&&token==gen)status.Text=e.Message;});}}
  async void LoadMatches(){string args=Abs("list");if(day!=null)args+=" --day "+Q(day)+" --opponent "+Q(opponent)+" --gf "+gf+" --ga "+ga;await Request(args,x=>{updating=true;match.Items.Clear();foreach(var m in A(V(x,"matches"))){var t=V(m,"teams");var h=V(t,"home");var a=V(t,"away");match.Items.Add(new ComboBoxItem{Tag=m,Content=S(V(m,"date"))+" • "+S(V(h,"name"))+" "+S(V(h,"goals"))+":"+S(V(a,"goals"))+" "+S(V(a,"name"))});}if(match.Items.Count==1)match.SelectedIndex=0;else status.Text=match.Items.Count>0?"Archivpartie auswählen.":"Keine eindeutige Partie im geprüften Archiv.";updating=false;if(match.SelectedIndex>=0)LoadEvents();});}
  bool ValidSha()=>Sha.Length==64&&Sha.All(Uri.IsHexDigit);
  void Clear(){timer.Stop();frames=Array.Empty<object>();current=null;index=0;Draw();}
  async void LoadEvents(){overviewEvents=Array.Empty<object>();Clear();updating=true;events.Items.Clear();updating=false;if(!ValidSha())return;await Request(Abs("events")+" --sha "+Sha,x=>{updating=true;overviewEvents=A(V(x,"events"));foreach(var e in overviewEvents){var k=S(V(e,"kind"));int code=I(V(e,"type"));var label=code==7||code==12?"angekommen":code>=6&&code<=17?"nicht angekommen":code==23?"Abseitsereignis":code==1||code==49?"Tor":k;events.Items.Add(new ComboBoxItem{Tag=e,Content=N(V(e,"minute")).ToString("0.0")+"' · "+S(V(e,"actor"))+" → "+S(V(e,"receiver"))+" · "+label});}if(focusSeq>=0){var n=Array.FindIndex(overviewEvents,e=>I(V(e,"seq"))==focusSeq);if(n>=0)events.SelectedIndex=n;}updating=false;Draw();if(events.Items.Count==0)status.Text="Keine belegten Aktionen für die Auswahl. "+S(V(x,"note"),S(V(x,"error")));else status.Text=I(V(x,"count"),events.Items.Count)+" belegte Aktionen. Originalaktion auswählen.";if(events.SelectedIndex>=0)LoadClip(false);});}
  async void LoadClip(bool chain){var e=(events.SelectedItem as ComboBoxItem)?.Tag;if(e==null||!ValidSha())return;int seq=I(V(e,"seq"));if(seq<0)return;Clear();await Request(Abs("clip")+" --sha "+Sha+" --seq "+seq+" --seconds "+new[]{5,10,20}[Math.Max(0,duration.SelectedIndex)]+(chain?" --chain":""),x=>{current=x;frames=A(V(x,"frames"));updating=true;seek.Maximum=Math.Max(0,frames.Length-1);updating=false;if(frames.Length>0){Set(0);timer.Start();}else status.Text=S(V(x,"error"),"Keine Originalframes.");});}
  static Point Pt(double x,double y)=>new Point(420+y*400,272-x*252);
  static Point Pos(object p)=>Pt(N(V(p,"x")),N(V(p,"y")));
  static bool Good(Point p)=>!Double.IsNaN(p.X)&&!Double.IsNaN(p.Y)&&!Double.IsInfinity(p.X)&&!Double.IsInfinity(p.Y);
  void Line(Point p,Point q,Brush b,double n=2,bool dash=false){if(!Good(p)||!Good(q))return;var l=new Line{X1=p.X,Y1=p.Y,X2=q.X,Y2=q.Y,Stroke=b,StrokeThickness=n,Opacity=.85};if(dash)l.StrokeDashArray=new DoubleCollection{4,3};pitch.Children.Add(l);}
  void Circle(Point p,double rad,Brush b,bool fill=false){if(!Good(p))return;var x=new Ellipse{Width=rad*2,Height=rad*2,Stroke=b,StrokeThickness=2,Fill=fill?b:Brushes.Transparent};Canvas.SetLeft(x,p.X-rad);Canvas.SetTop(x,p.Y-rad);pitch.Children.Add(x);}
  void Rect(double x,double y,double w,double h){var a=new Rectangle{Width=w,Height=h,Stroke=White,StrokeThickness=1};Canvas.SetLeft(a,x);Canvas.SetTop(a,y);pitch.Children.Add(a);}
  void Label(Point p,string text,Brush b){if(!Good(p))return;var t=Text(text,11,b);Canvas.SetLeft(t,p.X+9);Canvas.SetTop(t,p.Y-17);pitch.Children.Add(t);}
  object Player(object f,int id,string s)=>A(V(f,"players")).FirstOrDefault(p=>I(V(p,"player_id"))==id&&S(V(p,"side"))==s);
  double Dist(object a,object b)=>Math.Sqrt(Math.Pow((N(V(a,"x"))-N(V(b,"x")))*N(V(current,"width")),2)+Math.Pow((N(V(a,"y"))-N(V(b,"y")))*N(V(current,"length")),2));
  void Set(int n){if(frames.Length==0)return;index=Math.Max(0,Math.Min(frames.Length-1,n));updating=true;seek.Value=index;updating=false;Draw();}
  void Draw(){
   pitch.Children.Clear();Rect(20,20,800,504);Line(new Point(420,20),new Point(420,524),White,1);Circle(new Point(420,272),70,White);Rect(20,122,126,300);Rect(694,122,126,300);Rect(20,204,42,136);Rect(778,204,42,136);
   if(frames.Length==0||current==null){
    int shown=0;foreach(var e in overviewEvents.Take(250)){var a=A(V(e,"event_xy"));var z=A(V(e,"target_xy"));if(a.Length!=2)continue;var start=Pt(N(a[0]),N(a[1]));int code=I(V(e,"type"));var color=code==7||code==12?Mint:code==23?Pink:code>=1&&code<=5||code==49?Blue:Gold;Circle(start,2.4,color,true);if(z.Length==2&&paths.IsChecked==true){var end=Pt(N(z[0]),N(z[1]));Line(start,end,color,1.3,code!=7&&code!=12);}shown++;}
    timerLabel.Text=shown>0?"Native Aktionskarte · "+shown+"/"+overviewEvents.Length+" dargestellte Aktionen":"Keine belegte Szene ausgewählt";details.Text=overviewEvents.Length>0?"Grün: angekommene Pässe/Flanken · Gold: nicht angekommen · Blau: Abschluss · Pink: Abseits · Auswahl startet Originalframes.":"";return;
   }
   var f=frames[index];var own=S(V(current,"side"));var reference=S(V(current,"reference_side"),own);var selected=V(current,"selected");int tick=I(V(f,"tick"));int actor=I(V(selected,"actor_id")),receiver=I(V(selected,"receiver_id"));int arrival=I(V(selected,"completion"));int eventType=I(V(selected,"type"));bool completedArrival=(eventType==7||eventType==12)&&arrival>=I(V(selected,"tick"));
   var selectedIds=(mode=="duo"||mode=="trio"?ids:new[]{actor,receiver}.Concat(A(V(current,"chain")).SelectMany(e=>new[]{I(V(e,"actor_id")),I(V(e,"receiver_id"))})).ToArray()).Where(x=>x>0).Distinct().ToArray();var group=A(V(f,"players")).Where(p=>S(V(p,"side"))==own&&selectedIds.Contains(I(V(p,"player_id")))).ToArray();
   if((mode=="duo"||mode=="trio")&&group.Length==3){var poly=new Polygon{Fill=new SolidColorBrush(Color.FromArgb(45,180,160,255)),Stroke=Pink,StrokeThickness=2,Points=new PointCollection(group.Select(Pos))};pitch.Children.Add(poly);}
   if(mode=="duo"||mode=="trio")for(int a=0;a<group.Length;a++)for(int b=a+1;b<group.Length;b++){var p=Pos(group[a]);var q=Pos(group[b]);Line(p,q,Pink,3);Label(new Point((p.X+q.X)/2,(p.Y+q.Y)/2),Dist(group[a],group[b]).ToString("0.0")+" m",Pink);}
   if(paths.IsChecked==true)foreach(var e in A(V(current,"paths")).Where(e=>I(V(e,"tick"))<=tick&&tick-I(V(e,"tick"))<=12||I(V(e,"seq"))==I(V(selected,"seq")))){var p=A(V(e,"trajectory")).Select(v=>A(v)).Where(v=>v.Length==2).Select(v=>Pt(N(v[0]),N(v[1]))).ToArray();int type=I(V(e,"type"));var color=type==7||type==12?Mint:type==23?Pink:type>=1&&type<=5||type==49?Blue:Gold;for(int j=1;j<p.Length;j++)Line(p[j-1],p[j],color,3,true);if(p.Length>=2){var h=p[p.Length-1];var v=p[p.Length-2];double angle=Math.Atan2(h.Y-v.Y,h.X-v.X);Line(h,new Point(h.X-12*Math.Cos(angle-.5),h.Y-12*Math.Sin(angle-.5)),color,3);Line(h,new Point(h.X-12*Math.Cos(angle+.5),h.Y-12*Math.Sin(angle+.5)),color,3);}}
   if(trail.IsChecked==true){foreach(int id in selectedIds){Point? prev=null;foreach(var z in frames){int t=I(V(z,"tick"));if((mode=="duo"||mode=="trio")&&id!=receiver?(t<tick-8||t>tick):(t<I(V(selected,"tick"))-new[]{10,20,40}[Math.Max(0,duration.SelectedIndex)]||t>I(V(selected,"tick"))+new[]{10,20,40}[Math.Max(0,duration.SelectedIndex)]))continue;var pl=Player(z,id,own);if(pl==null){prev=null;continue;}var p=Pos(pl);if(prev.HasValue)Line(prev.Value,p,id==receiver&&completedArrival&&t>=arrival?Pink:Blue,2);prev=p;}}}
   var ball=A(V(f,"ball"));
   if(offside.IsChecked==true&&ball.Length==2)foreach(string s in new[]{"home","away"}){var per=V(V(current,"period_directions"),S(V(f,"period")));int dir=I(V(per,s),0);if(dir==0)continue;var ds=A(V(f,"players")).Where(p=>S(V(p,"side"))!=s).Select(p=>dir*N(V(p,"y"))).OrderByDescending(x=>x).ToArray();if(ds.Length<2)continue;double limit=dir*Math.Max(0,Math.Max(ds[1],dir*N(ball[1])));var p=Pt(-1,limit);var q=Pt(1,limit);Line(p,q,s==own?Mint:Gold,2,true);}
   foreach(var p in A(V(f,"players"))){bool isOwn=S(V(p,"side"))==reference;bool isActor=S(V(p,"side"))==own&&selectedIds.Contains(I(V(p,"player_id")));if(!isOwn&&!isActor&&(enemies.SelectedIndex==2||(enemies.SelectedIndex==1&&!group.Any(g=>Dist(g,p)<=5))))continue;var pos=Pos(p);int id=I(V(p,"player_id"));Circle(pos,8,isOwn?Mint:Gold,true);if(isActor)Circle(pos,15,Pink);if(!isOwn&&group.Any(g=>Dist(g,p)<=5))Circle(pos,12,Gold);Label(pos,S(V(p,"player_name"),"Spieler"),White);}
   if(ball.Length==2)Circle(Pt(N(ball[0]),N(ball[1])),4,White,true);
   timerLabel.Text="Frame "+(index+1)+"/"+frames.Length+" • "+((tick-I(V(selected,"tick")))/4.0).ToString("+0.00;-0.00;0.00")+" s • "+S(V(selected,"actor"))+" → "+S(V(selected,"receiver"));
   details.Text=group.Length+" markierte Spieler · "+S(V(current,"note"))+" · "+A(V(current,"chain")).Length+" belegte Ereignisse in Folge. Clipdauer "+((I(V(frames[frames.Length-1],"tick"))-I(V(frames[0],"tick")))/4.0).ToString("0.##")+" s."+(D(V(V(current,"period_directions"),S(V(f,"period")))).Count==0?" Abseitsreferenzen in diesem Abschnitt nicht belegt.":"");
  }
 }
 public partial class Board{
  void OpenOriginalScene50(){
   var holder=Stack();holder.Children.Add(T("SZENEN-LABOR • ORIGINAL",22,Mint,true));holder.Children.Add(T("Die unveränderte Szenen-Labor-V2-Oberfläche mit ihren fünf Schichten.",13,Muted));
   var dir=new DirectoryInfo(Start.AppRoot);string sceneDir=null;for(int i=0;i<6&&dir!=null;i++,dir=dir.Parent){var q=IOPath.Combine(dir.FullName,"LEO-Eigenmodell-Labor","Scene-Lab");if(Directory.Exists(q)){sceneDir=q;break;}}
   if(sceneDir==null)Note(holder,"OFFEN","Kein vorhandener Szenen-Labor-Ordner.",Gold);
   else foreach(var f in Directory.GetFiles(sceneDir,"Scene-*-units.html").OrderByDescending(File.GetLastWriteTimeUtc).Take(20)){var captured=f;holder.Children.Add(Btn(IOPath.GetFileName(f),true,()=>{try{Process.Start(new ProcessStartInfo(captured){UseShellExecute=true});}catch(Exception e){Note(holder,"OFFEN",e.Message,Gold);}}));}
   Pin("Szenen-Labor • Original",()=>ScrollLeo(holder));
  }
  void OpenMapReplay50(string mode,int[] ids,MatchView m=null,int low=0,int high=120){
   OpenSessionMap53(mode,ids,m?.day,m?.name,m?.gf??-1,m?.ga??-1,low,high);
  }
 }
}

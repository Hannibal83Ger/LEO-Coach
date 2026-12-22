using System;
using System.Linq;
using System.Collections.Generic;
using System.Runtime.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Shapes;
using System.Windows.Controls.Primitives;
namespace Leo {
 [DataContract] public class ActionRow {
  [DataMember] public int? uid,rid,minute;
  [DataMember] public string actor,receiver,kind,detail,restart,subtype,pass_height;
  [DataMember] public int? second,added,period_end,event_id;
  [DataMember] public bool? on_target;
  [DataMember] public bool? completed,key,counted;
  [DataMember] public bool goal,gain,duplicate,entry;
  [DataMember] public double? xg;
  [DataMember] public double[] start,end;
 }
 public partial class Board {
  static readonly Brush RedLeo=C("#CE1539");
  static ScrollViewer ScrollLeo(UIElement e)=>new ScrollViewer{Content=e,VerticalScrollBarVisibility=ScrollBarVisibility.Auto,HorizontalScrollBarVisibility=ScrollBarVisibility.Disabled};
  static Grid SplitLeo(params double[] sizes){
   var g=new Grid();foreach(double w in sizes)g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(Math.Abs(w),w<0?GridUnitType.Pixel:GridUnitType.Star)});return g;
  }
  static void Note(StackPanel s,string label,string body,Brush accent){
   var t=Stack();t.Children.Add(T(label,13,accent,true));Gap(t,5);t.Children.Add(T(body,15,Text));
   s.Children.Add(B(t,C("#19253A"),8,12));Gap(s,8);
  }
  static void WideBtn(StackPanel s,string label,bool active,Action act){
   var b=Btn(label,active,act);b.HorizontalContentAlignment=HorizontalAlignment.Left;b.Margin=new Thickness(0,0,0,5);
   b.Padding=new Thickness(10,8,6,8);s.Children.Add(b);
  }
  UIElement TacticDetailsLeo(string tab){
   var s=Stack();
   foreach(var t in model.tactics.Where(v=>tab=="Vergleich"||v==model.tactics[tactic])){
    Note(s,t.name,"Mentalität · "+(t.mentality??"–"),Mint);
    if(tab=="Team"||tab=="Vergleich"){
     foreach(var h in t.data??Array.Empty<Hint>())Note(s,(h.phase=="ip"?"MB":"OB")+"   "+h.title,"⚑ "+(h.badge??"Testzuordnung")+" · "+h.candidate,Gold);
     if((t.data?.Length??0)==0)s.Children.Add(T("Keine weiteren Anweisungen belegt.",14,Muted));
    }
    if(tab=="Team")continue;
    foreach(var a in t.mb.OrderBy(x=>x.identity)){
     var b=t.ob.SingleOrDefault(x=>x.identity==a.identity);
     string slot=a.identity.ToString("00")+"    "+(marked>=0&&marked<model.tactics.Length&&t==model.tactics[marked]?a.starter??a.pos:a.pos);
     string phases="MB    "+a.pos+" · "+(a.role??"–")+"\nOB    "+b?.pos+" · "+(b?.role??"–");
     if(tab=="Spieler")phases+="\nAnweisungskandidaten · unbestätigt\n"+String.Join("\n",(a.candidates??Array.Empty<string>()).Select(x=>"MB ? "+x).Concat((b?.candidates??Array.Empty<string>()).Select(x=>"OB ? "+x)).DefaultIfEmpty("–"));
     Note(s,slot,phases,tab=="Spieler"?Gold:Sky);
    }
   }return ScrollLeo(s);
  }
  void RouteLeo(bool squad){EndEmbedded();home=training=hub=labOpen=false;roster=squad;Build();}
  void Insights(int k){mode=k;RevealNav466(k);SetHub();}
  UIElement Rail(){
   var s=Stack();s.Children.Add(T("LEO COACH",24,Text,true));s.Children.Add(T("4.8.5    /    WÖLKCHEN DESIGN",11,Coral,true));s.Children.Add(T("OFFLINE  /  LOKALER DATENSTAND",10,Muted,true));Gap(s,19);
   WideBtn(s,"Klubzentrale",home&&!labOpen,NavHome);
   WideBtn(s,"Mannschaft",IsEmbedded("squad48"),OpenSquad48);
   WideBtn(s,"Aufstellung",roster&&!home&&!labOpen&&!training&&!hub,()=>RouteLeo(true));
   WideBtn(s,"Taktik",embeddedPage==null&&!roster&&!home&&!labOpen&&!training&&!hub,()=>RouteLeo(false));
   BuildAnalysisNav466(s);
   Gap(s,7);
   WideBtn(s,"Kaderatmosphäre",IsEmbedded("dynamics"),OpenKader42);
   WideBtn(s,"Training",training,SetTraining);
   WideBtn(s,"Standards",IsEmbedded("standards"),()=>OpenWolkeClassic("standards"));
   WideBtn(s,"Scouting & GEM",IsEmbedded("scout"),()=>OpenWolkeClassic("scout"));
   if(LabEnabled())WideBtn(s,"LEO LAB",labOpen,OpenLab);
   WideBtn(s,"Einstellungen",false,LabSettings);Gap(s,12);
   s.Children.Add(T("VEREINSDATEN",11,Muted));Gap(s,6);
   WideBtn(s,"Mystic Stats",IsEmbedded("mystic"),()=>OpenWolkeClassic("mystic"));
   WideBtn(s,"Verlauf",IsEmbedded("history"),()=>OpenWolkeClassic("history"));
   WideBtn(s,"Leo & Daten",IsEmbedded("data"),()=>OpenWolkeClassic("data"));
   return B(ScrollLeo(s),WolkeTheme.BrushFor("rail","#130F24"),8,10);
  }
  static bool PassLeo(ActionRow e)=>e.kind=="Pass";
  static bool ShotLeo(ActionRow e)=>e.kind=="Schuss";
  static bool GoodLeo(ActionRow e)=>PassLeo(e)&&e.completed==true;
  static bool KeyLeo(ActionRow e)=>PassLeo(e)&&e.key==true;
  static bool LossLeo(ActionRow e)=>e.detail=="Ballverlust";
  static bool WonLeo(ActionRow e)=>e.detail=="Ballgewinn";
  static bool CrossLeo(ActionRow e)=>e.kind=="Flanke";
  static readonly string[] LayersLeo={"Aktionsdichte","Angekommen","Fehlpässe","Raumgewinn","Schlüsselpässe","Flanken","Abschlüsse","Ballgewinne","Ballverluste","Dribblings","Zweikämpfe","Letztes Drittel","Abspiele im Netz","Laufwege MB","Laufwege OB","Standards"};
  static readonly string[] ColorsLeo={"#B5FF65","#AEEBFF","#FF516A","#FFC856","#23FFF4","#D4A2FF","#FFF481","#56FFA7","#FF8253","#FF88DF","#ACC7FF","#FAEA64","#8CF8FB","#38FFD0","#FF76BC","#BBADFF"};
  static bool InLayer(ActionRow e,int i){
   switch(i){
    case 0:return !e.duplicate;case 1:return GoodLeo(e);case 2:return PassLeo(e)&&e.completed==false;
    case 3:return e.gain;case 4:return KeyLeo(e);case 5:return CrossLeo(e);case 6:return ShotLeo(e);
    case 7:return WonLeo(e);case 8:return LossLeo(e);case 9:return e.detail=="Dribbling";
    case 10:return (e.detail??"").StartsWith("Tackling")||(e.detail??"").StartsWith("Luftduell");
    case 11:return e.entry;case 12:return GoodLeo(e)&&e.uid.HasValue&&e.rid.HasValue;
    case 13:return e.kind=="Lauf"&&e.detail=="MB";case 14:return e.kind=="Lauf"&&e.detail=="OB";
    case 15:return !e.duplicate&&!String.IsNullOrEmpty(e.restart)&&e.restart!="Offenes Spiel";
    default:return false;
   }
  }
  static string PctLeo(int a,int b)=>b>0?(100d*a/b).ToString("0.#")+" %":"–";
  static string MoveType42(ActionRow r)=>ShotLeo(r)?r.subtype:(PassLeo(r)||CrossLeo(r))?r.pass_height:null;
  static string InfoLeo(ActionRow r){
   string time=r.added>0&&r.period_end.HasValue?r.period_end+"+"+r.added+"′":r.minute.HasValue?r.minute+"′":"Zeit offen";
   string type=MoveType42(r);
   string detail=ShotLeo(r)?(r.goal?"Tor":"Abschluss"):r.detail;
   return time+"   ·   "+(r.actor??"Unbekannt")+(r.receiver==null?"":" → "+r.receiver)+"   ·   "+detail
    +(String.IsNullOrWhiteSpace(type)?"":"   ·   "+type)
    +(r.xg.HasValue?"   xG "+r.xg.Value.ToString("0.00"):"")+(r.key==true?"   ·   Schlüsselpass":"");
  }
  // Coordinates use the same normalized pitch as the 4.0 match bridge.
  static void DensityLeo(Canvas c,ActionRow[] rows,double blur){
   const int w=148,h=98;
   var heat=new double[h,w];double peak=0;
   foreach(var e in rows.Where(z=>WolkePitch.PointOk(z.start)&&!z.duplicate)){
    int x=(int)Math.Round((1-e.start[1])*(w-1)),y=(int)Math.Round((1-e.start[0])*(h-1));
    int r=(int)Math.Ceiling(blur*3);
    for(int j=Math.Max(0,y-r);j<=Math.Min(h-1,y+r);j++)
    for(int i=Math.Max(0,x-r);i<=Math.Min(w-1,x+r);i++)
      peak=Math.Max(peak,heat[j,i]+=Math.Exp(-((i-x)*(i-x)+(j-y)*(j-y))/(2*blur*blur)));
   }
   if(peak<=0)return;
   var buf=new byte[w*h*4];
   var colors=new[]{Colors.Transparent,Color.FromArgb(120,0,235,153),Color.FromArgb(177,130,255,42),Color.FromArgb(216,255,231,0),Color.FromArgb(235,255,89,0),Color.FromArgb(245,245,0,48)};
   for(int j=0;j<h;j++)for(int i=0;i<w;i++){
    double d=5*Math.Pow(heat[j,i]/peak,.69);int k=Math.Min(4,(int)d);var a=colors[k];var b=colors[k+1];int ix=(j*w+i)*4;
    byte L(byte v,byte u)=>(byte)Math.Round(v+(u-v)*(d-k));
    buf[ix]=L(a.B,b.B);buf[ix+1]=L(a.G,b.G);buf[ix+2]=L(a.R,b.R);buf[ix+3]=L(a.A,b.A);
   }
   var img=new Image{Source=BitmapSource.Create(w,h,96,96,PixelFormats.Bgra32,null,buf,w*4),Stretch=Stretch.Fill,Width=590,Height=392,IsHitTestVisible=false};
   Canvas.SetLeft(img,35);Canvas.SetTop(img,28);c.Children.Insert(10,img);
  }
  static void NetworkLeo(Canvas c,ActionRow[] rows){
   var passes=rows.Where(r=>InLayer(r,12)&&r.start!=null&&r.end!=null).ToArray();
   var nodes=passes.SelectMany(r=>new[]{(id:r.uid.Value,q:FieldPoint(r.start),name:r.actor),(id:r.rid.Value,q:FieldPoint(r.end),name:r.receiver)}).GroupBy(p=>p.id)
    .ToDictionary(g=>g.Key,g=>(p:new Point(g.Average(z=>z.q.X),g.Average(z=>z.q.Y)),name:g.First().name));
   foreach(var g in passes.GroupBy(r=>(a:r.uid.Value,b:r.rid.Value)).OrderByDescending(z=>z.Count()).Take(18)){
    var a=nodes[g.Key.a];var b=nodes[g.Key.b];DrawArrow(c,a.p,b.p,Mint,Math.Min(7,1+Math.Sqrt(g.Count())),a.name+" → "+b.name+" · "+g.Count(),true);
   }
   foreach(var node in nodes.Values){
    var el=B(T((node.name??"–").Split(' ').Last(),10,Text,true),RedLeo,5,4);Canvas.SetLeft(el,node.p.X-20);Canvas.SetTop(el,node.p.Y-11);c.Children.Add(el);
   }
  }
  static int VisibleFingerprintLayer(ActionRow r,HashSet<int> layers)=>new[]{13,14,6,5,4,11,3,15,7,8,9,10,2,1}.FirstOrDefault(i=>layers.Contains(i)&&InLayer(r,i));
  static bool DrawableFingerprint(ActionRow r){
   if(!WolkePitch.PointOk(r.start))return false;
   if((PassLeo(r)||CrossLeo(r))&&WolkePitch.PointOk(r.end))return (FieldPoint(r.start)-FieldPoint(r.end)).Length>=2;
   return true;
  }
  static int FingerZone(double v)=>Math.Min(2,Math.Max(0,(int)((1-v)*3)));
  static void FingerprintZoneHover(Canvas c,ActionRow[] rows){
   var located=rows.Where(r=>!r.duplicate&&WolkePitch.PointOk(r.start)).ToArray();
   string[] thirds={"Erstes Drittel","Mittleres Drittel","Letztes Drittel"};
   string[] lanes={"Obere Spur","Zentrum","Untere Spur"};
   for(int x=0;x<3;x++)for(int y=0;y<3;y++){
    var hits=located.Where(r=>FingerZone(r.start[1])==x&&FingerZone(r.start[0])==y).ToArray();
    var tip=thirds[x]+" · "+lanes[y]+"\n"+hits.Length+" / "+located.Length+" verortete Startaktionen ("+PctLeo(hits.Length,located.Length)+")";
    if(hits.Length>0)tip+="\n"+String.Join(" · ",hits.GroupBy(r=>r.kind??"Unbekannt").OrderByDescending(z=>z.Count()).Select(z=>z.Key+": "+z.Count()));
    tip+="\nAnteil der gewählten Aktionen, keine Aufenthaltszeit.";
    var tile=new Rectangle{Width=590d/3,Height=392d/3,Fill=Brushes.Transparent,Stroke=Brushes.Transparent,StrokeThickness=1,ToolTip=tip,Tag="finger-zone"};
    Canvas.SetLeft(tile,35+x*590d/3);Canvas.SetTop(tile,28+y*392d/3);c.Children.Add(tile);
    tile.MouseEnter+=(o,e)=>tile.Stroke=Mint;tile.MouseLeave+=(o,e)=>tile.Stroke=Brushes.Transparent;
   }
  }
  Canvas LayerPitch(MatchView m,ActionRow[] rows,HashSet<int> layers,double blur=5,bool fingerprintHover=false){
   var field=Field(m,6,false);
   if(layers.Contains(0))DensityLeo(field,rows,blur);
   if(fingerprintHover)FingerprintZoneHover(field,rows);
   if(layers.Contains(12))NetworkLeo(field,rows);
   foreach(var r in rows.Where(z=>WolkePitch.PointOk(z.start))){
    int k=VisibleFingerprintLayer(r,layers);
    if(k==0)continue;
    var ink=C(ColorsLeo[k]);var a=FieldPoint(r.start);
    if(r.kind=="Lauf"&&WolkePitch.PointOk(r.end)){
      var dest=FieldPoint(r.end);Seg(field,a.X,a.Y,dest.X,dest.Y,ink,1.8);
      if((dest-a).Length>12)DrawArrow(field,a,dest,ink,1,InfoLeo(r),true);
    }else if((PassLeo(r)||CrossLeo(r))&&WolkePitch.PointOk(r.end)){
      var b=FieldPoint(r.end);if((a-b).Length>=2)DrawArrow(field,a,b,ink,k==4?3.5:1.75,InfoLeo(r),true);
    }else{
      double radius=ShotLeo(r)?4+12*Math.Sqrt(Math.Max(0,r.xg??0)):3;
      bool shot=ShotLeo(r),known=!String.IsNullOrWhiteSpace(r.subtype);
      var marker=shot?(known?(r.subtype=="Kopf"?Gold:Sky):C("#B2ADC1")):ink;
      var dot=new Ellipse{Width=2*radius,Height=2*radius,Stroke=r.goal?Text:BG,StrokeThickness=r.goal?2.5:1,Fill=marker,ToolTip=InfoLeo(r),Opacity=.9};
      Canvas.SetLeft(dot,a.X-radius);Canvas.SetTop(dot,a.Y-radius);field.Children.Add(dot);
    }
   }
   return field;
  }
  static string LayerInfo(ActionRow[] rows,int k){
   var a=rows.Where(x=>InLayer(x,k)).ToArray();
   if(a.Length==0)return "Keine passenden Ereignisse in der Auswahl.";
   if(k==6)return a.Count(x=>x.goal)+" Tore · "+(a.All(x=>x.xg.HasValue)?a.Sum(x=>x.xg.Value).ToString("0.00")+" xG":"xG unvollständig")+" · "+a.Count(x=>!String.IsNullOrWhiteSpace(x.subtype))+" mit belegter Abschlussart · neutrale Marker ohne Typ.";
   if(k==5)return a.Count(x=>x.start!=null&&x.end!=null)+" Wege · "+a.Count(x=>x.completed==true)+" angekommen · "+PctLeo(a.Count(x=>x.completed==true),a.Count(x=>x.completed.HasValue));
   if(k==3)return "Gelungene Pässe ≥ 9 % Feldlänge vorwärts · LEO";
   if(k==11)return "Gelungene Zuspiele über die Drittellinie";
   if(k==0)return "Startorte der Aktionen · relativ zur Auswahl";
   if(k==12)return "Mittlere Passorte · bis zu 18 Verbindungen";
   var top=a.Where(x=>x.actor!=null).GroupBy(x=>x.actor).OrderByDescending(z=>z.Count()).FirstOrDefault();
   return top==null?"Ohne Spielerzuordnung":top.Key+" · "+top.Count()+" von "+a.Length;
  }
  UIElement OverlaysLeo(MatchView m,int initial=0,Duo duo=null,int? player=null){
   if(m.events==null||m.events.Length==0)return B(T("Für diesen Spieltag liegen keine Einzelereignisse vor.",16,Gold),Panel);
   var grid=SplitLeo(2,-8,6,-8,2.4);var left=Stack();var right=Stack();var center=new Grid();
   center.RowDefinitions.Add(Auto());center.RowDefinitions.Add(new RowDefinition());center.RowDefinitions.Add(Auto());
   Add(grid,B(ScrollLeo(left),Panel),0);Add(grid,B(center,Panel),0,2);Add(grid,B(ScrollLeo(right),Panel),0,4);
   var players=new HashSet<int>();var layers=new HashSet<int>{initial};
   var title=T("",17,Text,true);var holder=new Viewbox();var note=T("",13,Muted);var info=Stack();
   Add(center,title,0);Add(center,holder,1);Add(center,note,2);
   var max=Math.Max(90,m.events.Max(r=>r.minute??0));var first=new Slider{Minimum=0,Maximum=max,TickFrequency=1,IsSnapToTickEnabled=true};
   var last=new Slider{Minimum=0,Maximum=max,Value=max,TickFrequency=1,IsSnapToTickEnabled=true};
   var radius=new Slider{Minimum=2,Maximum=10,Value=5};
   var start=T("",13,Text,true);var end=T("",13,Text,true);
   void PaintLayers(){
    int lo=(int)Math.Min(first.Value,last.Value),hi=(int)Math.Max(first.Value,last.Value);
    var rows=m.events.Where(x=>(players.Count==0||(x.uid.HasValue&&players.Contains(x.uid.Value)))&&
     (x.minute.HasValue?(x.minute>=lo&&x.minute<=hi):(lo==0&&hi==max))&&
     (duo==null||(GoodLeo(x)&&((duo.auid.HasValue&&duo.buid.HasValue&&x.uid==duo.auid&&x.rid==duo.buid)||(duo.auid.HasValue&&duo.buid.HasValue&&x.uid==duo.buid&&x.rid==duo.auid))))).ToArray();
    title.Text=(duo!=null?duo.a+" ↔ "+duo.b:players.Count==0?"Gesamtes Team":players.Count+" ausgewählt")+"   ·   "+lo+"′ – "+hi+"′";
    start.Text="Grenze A   "+first.Value+"′";end.Text="Grenze B   "+last.Value+"′";
    holder.Child=LayerPitch(m,rows,layers,radius.Value);
    note.Text="Angriff →   ·   "+rows.Count(z=>z.start!=null&&layers.Any(k=>InLayer(z,k)))+" Aktionsorte   ·   Maus über Pfeil oder Punkt für Details";
    info.Children.Clear();
    foreach(var i in layers.OrderBy(k=>k))Note(info,LayersLeo[i]+"   "+rows.Count(r=>InLayer(r,i)),LayerInfo(rows,i),C(ColorsLeo[i]));
    if(duo!=null){
     var forward=rows.Where(x=>x.gain).ToArray();
     Note(info,"RAUMGEWINN",duo.a+"   "+forward.Count(x=>x.uid==duo.auid)+"\n"+duo.b+"   "+forward.Count(x=>x.uid==duo.buid),Gold);
    }
   }
   left.Children.Add(T("SPIELER  /  MEHRFACHAUSWAHL",11,Mint,true));Gap(left,8);
   var picks=new List<CheckBox>();bool batching=false;
   void GroupLeo(string[] pos){
    var ids=m.players.Where(p=>pos.Contains(p.position)).Select(p=>p.uid).ToHashSet();
    batching=true;foreach(var b in picks)b.IsChecked=ids.Contains((int)b.Tag);batching=false;PaintLayers();
   }
   WideBtn(left,"Gesamtes Team",false,()=>GroupLeo(Array.Empty<string>()));
   void Unit(string name,params string[] pos){
    if(duo==null&&m.players.Any(p=>pos.Contains(p.position)&&m.events.Any(e=>e.uid==p.uid)))WideBtn(left,name,false,()=>GroupLeo(pos));
   }
   Unit("Defensive","RV","LV","IV","RIV","LIV","RFV","LFV");Unit("Mittelfeld","DM","ZM","OM","RM","LM");Unit("Offensive","LA","RA","ST","RS","LS","MS");
   foreach(var g in m.events.Where(r=>r.uid.HasValue).GroupBy(x=>x.uid.Value).OrderBy(z=>z.First().actor)){
     var box=new CheckBox{Tag=g.Key,Content=g.First().actor,Foreground=Text,Margin=new Thickness(0,4,0,4)};
     if(player==g.Key){players.Add(g.Key);box.IsChecked=true;}picks.Add(box);box.Checked+=(o,e)=>{players.Add(g.Key);if(!batching)PaintLayers();};box.Unchecked+=(o,e)=>{players.Remove(g.Key);if(!batching)PaintLayers();};left.Children.Add(box);
   }
   Gap(left,12);foreach(var el in new UIElement[]{start,first,end,last,T("Dichte · Radius",13,Muted),radius})left.Children.Add(el);
   foreach(var slide in new[]{first,last,radius})slide.ValueChanged+=(o,e)=>PaintLayers();
   right.Children.Add(T("EBENEN   /   EIGENE AKTIONEN",11,Mint,true));Gap(right,8);
   for(int i=0;i<LayersLeo.Length;i++){
    int j=i;var box=new CheckBox{Content=LayersLeo[i],Foreground=C(ColorsLeo[i]),IsChecked=layers.Contains(i),Margin=new Thickness(0,3,0,3)};
    if((j==13||j==14)&&!m.events.Any(r=>InLayer(r,j)))box.IsEnabled=false;
    box.Checked+=(o,e)=>{layers.Add(j);PaintLayers();};box.Unchecked+=(o,e)=>{layers.Remove(j);PaintLayers();};right.Children.Add(box);
   }
   right.Children.Add(T(m.events.Any(r=>r.kind=="Lauf")?"Laufwege aus zugeordneter Routendatei.":m.tracks+" Rohpfade im Spiel · keine zugeordneten Laufwege.",12,Muted));Gap(right,10);right.Children.Add(info);
   PaintLayers();return grid;
  }
 }
}

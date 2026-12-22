using System;
using System.Linq;
using System.Collections.Generic;
using System.Globalization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;

namespace Leo {
 internal sealed class WolkePitch : FrameworkElement {
  internal static readonly string Cyan=WolkeTheme.ColorFor("mint","#43F2D5"), Pink=WolkeTheme.ColorFor("rose","#F77F9C"),
    Amber=WolkeTheme.ColorFor("amber","#FFC96B"), Violet=WolkeTheme.ColorFor("violet","#AE83FF");
  readonly ActionRow[] lines; readonly double[][] heat; readonly bool flights;
  readonly bool small;readonly Dictionary<int,PlayerCard> people;
  internal WolkePitch(ActionRow[] rows,double[][] density,bool show,Dictionary<int,PlayerCard> roster,bool mini=false){
   lines=rows;heat=density;flights=show;people=roster;small=mini;Width=mini?432:976;Height=mini?169:492;
   Focusable=!mini;MouseMove+=Hover;MouseLeave+=(s,e)=>ToolTip=null;
  }
  static Brush B(string hex){var b=(Brush)new BrushConverter().ConvertFromString(hex);b.Freeze();return b;}
  static Pen P(string hex,double w,double a=1){var b=B(hex).Clone();b.Opacity=a;b.Freeze();var p=new Pen(b,w);p.StartLineCap=p.EndLineCap=PenLineCap.Round;p.Freeze();return p;}
  Point Pt(double[] v)=>new Point((1-v[1])*ActualWidth,(1-v[0])*ActualHeight);
  internal static bool PointOk(double[] a)=>a!=null&&a.Length==2&&a.All(x=>!Double.IsNaN(x)&&x>=0&&x<=1);
  internal static bool Route(ActionRow r)=>PointOk(r.start)&&PointOk(r.end)&&!r.start.SequenceEqual(r.end);
  protected override void OnRender(DrawingContext dc){
   base.OnRender(dc);
   double w=ActualWidth,h=ActualHeight;
   if(w<1||h<1)return;
   var full=new Rect(0,0,w,h);dc.PushClip(new RectangleGeometry(full,9,9));
   dc.DrawRectangle(WolkeTheme.BrushFor("pitch_dark","#191E3E"),null,full);
   for(int i=0;i<10;i+=2)dc.DrawRectangle(WolkeTheme.BrushFor("pitch_light","#222449"),null,new Rect(i*w/10,0,w/10,h));
   var glow=new RadialGradientBrush();
   if(small){glow.GradientStops.Add(new GradientStop(Color.FromArgb(195,83,247,216),0));glow.GradientStops.Add(new GradientStop(Color.FromArgb(100,62,111,246),.55));}
   else{glow.GradientStops.Add(new GradientStop(Color.FromArgb(175,255,209,105),0));glow.GradientStops.Add(new GradientStop(Color.FromArgb(110,222,84,219),.46));}
   glow.GradientStops.Add(new GradientStop(Colors.Transparent,1));glow.Freeze();
   foreach(var p in heat){var t=Pt(p);dc.DrawEllipse(glow,null,t,w*.083,w*.083);}
   var chalk=P("#A7ABC8",1,.62);
   dc.DrawLine(chalk,new Point(w/2,0),new Point(w/2,h));
   dc.DrawEllipse(null,chalk,new Point(w/2,h/2),w*9.15/105,h*9.15/68);
   dc.DrawEllipse(chalk.Brush,null,new Point(w/2,h/2),2,2);
   for(int i=0;i<2;i++){
    var s=i==0?1:-1;var x=i==0?0:w;
    foreach(var d in new[]{new[]{16.5,20.16},new[]{5.5,9.16}}){
     var dep=s*w*d[0]/105;var box=h*d[1]/68;
     dc.DrawLine(chalk,new Point(x,h/2-box),new Point(x+dep,h/2-box));
     dc.DrawLine(chalk,new Point(x+dep,h/2-box),new Point(x+dep,h/2+box));
     dc.DrawLine(chalk,new Point(x+dep,h/2+box),new Point(x,h/2+box));
    }
    dc.DrawEllipse(chalk.Brush,null,new Point(x+s*w*11/105,h/2),2,2);
   }
   if(flights){
    var good=P(Cyan,2.4,.87);var bad=P(Pink,1.15,.42);var neutral=P("#B7AECB",1.3,.52);
    foreach(var r in lines.Where(Route).OrderBy(a=>a.completed==true)){
     var a=Pt(r.start);var b=Pt(r.end);var v=b-a;if(v.Length<2)continue;
     var pen=r.completed==true?good:r.completed==false?bad:neutral;
     dc.DrawLine(pen,a,b);v.Normalize();var n=new Vector(-v.Y,v.X);double tip=r.completed==true?9:6;
     dc.DrawLine(pen,b,b-tip*v+tip*.45*n);dc.DrawLine(pen,b,b-tip*v-tip*.45*n);
     if(r.completed==true)dc.DrawEllipse(good.Brush,null,a,2.4,2.4);
    }
    var received=lines.Where(z=>z.completed==true&&z.rid.HasValue&&PointOk(z.end)&&!String.IsNullOrEmpty(z.receiver)).GroupBy(z=>z.rid.Value).OrderByDescending(z=>z.Count()).Take(3).ToArray();
    var labels=new List<Rect>();
    foreach(var grp in received){
     var row=grp.First();var p=Pt(row.end);PlayerCard player;people.TryGetValue(grp.Key,out player);
     string name=row.receiver.Split(' ').Last()+(String.IsNullOrWhiteSpace(player?.position)?"":" · "+player.position);
     var text=new FormattedText(name,CultureInfo.GetCultureInfo("de-DE"),FlowDirection.LeftToRight,
       new Typeface(new FontFamily("Segoe UI"),FontStyles.Normal,FontWeights.SemiBold,FontStretches.Normal),12,B(Amber),VisualTreeHelper.GetDpi(this).PixelsPerDip);
     var rw=text.Width+22;
     double xx=Math.Max(8,Math.Min(w-rw-8,p.X-rw-21)),yy=Math.Max(7,Math.Min(h-29,p.Y-10));
     var rect=new Rect(xx,yy,rw,25);int k=0;
     while(labels.Any(q=>q.IntersectsWith(rect))&&k++<8){yy=(yy+31)%(h-27);rect.Y=yy;}
     labels.Add(rect);var accent=P(Amber,1,.84);
     dc.DrawLine(accent,p,new Point(rect.Right,rect.Top+12));dc.DrawEllipse(B("#241732"),accent,p,4.7,4.7);
     dc.DrawRoundedRectangle(B("#23172D"),accent,rect,7,7);
     dc.DrawText(text,new Point(rect.Left+11,rect.Top+4));
    }
   }
   dc.Pop();dc.DrawRoundedRectangle(null,P("#70608C",1),full,9,9);
  }
  void Hover(object sender,MouseEventArgs e){
   if(small||!flights)return;
   var p=e.GetPosition(this);double limit=100;ActionRow best=null;
   foreach(var row in lines.Where(Route)){
    var a=Pt(row.start);var b=Pt(row.end);Vector v=b-a,w=p-a;double n=v.LengthSquared;if(n==0)continue;
    var projection=a+v*Math.Max(0,Math.Min(1,Vector.Multiply(v,w)/n));double d=(p-projection).LengthSquared;
    if(d<limit){best=row;limit=d;}
   }
   if(best==null){ToolTip=null;return;}
   var r=best;PlayerCard receiver=null;if(r.rid.HasValue)people.TryGetValue(r.rid.Value,out receiver);
   string label=(r.minute.HasValue?r.minute+"′":"Zeit nicht erfasst")+"  ·  "+(r.actor??"Abspieler offen")+" → "+(r.receiver??"Empfänger offen")+
    (String.IsNullOrWhiteSpace(receiver?.position)?"":" ("+receiver.position+")")+"\n"+(r.completed==true?"Angekommen":r.completed==false?"Nicht angekommen":"Ausgang unbekannt")+
    (String.IsNullOrWhiteSpace(r.restart)?"":"  ·  "+r.restart)+(r.key==true?"  ·  Schlüsselpass":"");
   if(!Equals(ToolTip,label))ToolTip=label;
  }
 }

 public partial class Board {
  static Brush WolkeInk()=>Text;
  static Brush WolkeDim()=>Muted;
  static Brush WolkeGlass()=>Panel;
  static Brush WolkeEdge()=>Line;
  static Brush WolkeMint()=>Mint;
  static string F0(double? x)=>x.HasValue?x.Value.ToString("N0",CultureInfo.GetCultureInfo("de-DE")):"nicht belegt";
  static TextBlock WolkeText(string s,double n,Brush ink,bool bold=false)=>T(s,n,ink,bold);
  Border WolkeCard(UIElement content,double pad=21){
   return new Border{Child=content,Background=WolkeGlass(),BorderBrush=WolkeEdge(),BorderThickness=new Thickness(1),
                     Padding=new Thickness(pad),CornerRadius=new CornerRadius(17)};
  }
  static void Place(Canvas c,FrameworkElement e,double x,double y,double w=0,double h=0){
   if(w>0)e.Width=w;if(h>0)e.Height=h;Canvas.SetLeft(e,x);Canvas.SetTop(e,y);c.Children.Add(e);
  }
  static void TextAt(Canvas c,string value,double x,double y,double size,Brush ink,bool heavy=false){
   Place(c,WolkeText(value,size,ink,heavy),x,y);
  }
  internal static ActionRow[] WolkeCrossRows(MatchView match,int? sender,int? receiver,int lo,int hi,int max){
   return (match.events??new ActionRow[0]).Where(r=>r.kind=="Flanke"&&
      (!sender.HasValue||r.uid==sender)&&(!receiver.HasValue||r.rid==receiver)&&
      (r.minute.HasValue?r.minute>=lo&&r.minute<=hi:lo==0&&hi==max)).ToArray();
  }
  void OpenWolkeCrossFull(MatchView m,CrossState42 filter=null){
   var snapshot=filter?.Copy();
   var w=CreatePinned("Flanken-Fingerabdruck · "+m.name,()=>WolkeCross(m,true,snapshot),true);
   w.WindowState=WindowState.Maximized;w.Show();
  }
  sealed class CrossState42 {
   internal int low,high;
   internal int? sender,receiver;
   internal bool flights=true,heat=true,origins;
   internal CrossState42 Copy()=>(CrossState42)MemberwiseClone();
  }
  UIElement WolkeCross(MatchView m,bool pinned=false,CrossState42 state=null){
   var all=(m.events??new ActionRow[0]).Where(x=>x.kind=="Flanke").ToArray();
   if(all.Length==0)return WolkeCard(WolkeText("Für diese Partie sind keine Flankenereignisse belegt.",19,Gold,true));
   var people=(m.players??new PlayerCard[0]).GroupBy(p=>p.uid).ToDictionary(v=>v.Key,v=>v.First());
   int max=Math.Max(90,all.Max(x=>x.minute??0));
   state=state??new CrossState42{high=max};
   var host=new Grid();
   var board=new Canvas{Width=1600,Height=900,Background=C("#0C0A19")};
   var zoom=new Viewbox{Stretch=Stretch.Uniform,StretchDirection=StretchDirection.Both,Child=board,HorizontalAlignment=HorizontalAlignment.Center,VerticalAlignment=VerticalAlignment.Top};
   host.Children.Add(zoom);
   void Repaint(){
    var rows=WolkeCrossRows(m,state.sender,state.receiver,state.low,state.high,max);
    var routes=rows.Count(WolkePitch.Route);var good=rows.Where(r=>r.completed==true).ToArray();int known=rows.Count(r=>r.completed.HasValue);
    var density=state.heat?(state.origins?rows.Where(z=>WolkePitch.PointOk(z.start)).Select(z=>z.start):good.Where(z=>WolkePitch.PointOk(z.end)).Select(z=>z.end)).ToArray():new double[0][];
    board.Children.Clear();
    var gradient=new LinearGradientBrush(Color.FromRgb(50,22,94),Color.FromRgb(17,14,34),0);
    Place(board,new Border{Background=gradient},0,0,1600,191);
    Place(board,new Border{Background=C("#AD183F"),CornerRadius=new CornerRadius(10),Child=new TextBlock{Text="LEO",FontSize=21,FontWeight=FontWeights.Bold,Foreground=WolkeInk(),HorizontalAlignment=HorizontalAlignment.Center,VerticalAlignment=VerticalAlignment.Center}},33,28,66,34);
    TextAt(board,"DATA CENTER  /  "+model.club.ToUpperInvariant(),114,34,14,C("#D4C6EE"),true);
    var score=WolkeText(m.day+"   /   ARCHIV   /   EIGENES TEAM "+m.gf+" : "+m.ga+" "+m.name.ToUpperInvariant(),14,WolkeMint(),true);score.TextAlignment=TextAlignment.Right;Place(board,score,850,34,705);
    TextAt(board,"Flanken-Fingerabdruck",35,64,51,WolkeInk(),true);
    TextAt(board,"Wo wir flanken. Wen wir finden. Welche Wege ankommen.",37,135,20,C("#CFC4E8"));
    var filters=Btn("Filter · "+state.low+"′ – "+state.high+"′",true,()=>OpenFilters());Place(board,filters,1396,113,159,36);
    if(!pinned)Place(board,Btn("Vollbild ↗",false,()=>OpenWolkeCrossFull(m,state)),1240,113,149,36);
    Place(board,WolkeCard(new Border(),0),32,189,1028,666);
    Place(board,WolkeCard(new Border(),0),1080,189,488,666);
    TextAt(board,"01   /   FLANKENWEGE + "+(state.origins?"STARTDICHTE":"ZIELDICHTE"),58,209,14,WolkeMint(),true);
    TextAt(board,state.origins?"Wo unsere Flanken starten":"Wo unsere Flanken landen",58,232,26,WolkeInk(),true);
    Place(board,Btn("Zieldichte",state.heat&&!state.origins,()=>{state.heat=state.origins||!state.heat;state.origins=false;Repaint();}),680,213,117,34);
    Place(board,Btn("Flugwege",state.flights,()=>{state.flights=!state.flights;Repaint();}),800,213,110,34);
    Place(board,Btn("Startdichte",state.heat&&state.origins,()=>{state.heat=!state.origins||!state.heat;state.origins=true;Repaint();}),915,213,126,34);
    Place(board,new WolkePitch(rows,density,state.flights,people),58,280);
    TextAt(board,"●  Angekommen",59,795,14,WolkeMint(),true);TextAt(board,"●  Nicht angekommen",233,795,14,C(WolkePitch.Pink),true);
    TextAt(board,"●  Empfänger am Aktionsort",437,795,14,Gold,true);TextAt(board,"ANGRIFF →",940,795,14,WolkeMint(),true);
    TextAt(board,state.origins?"Wärme = archivierte Flankenstartorte, keine Laufwege.":"Wärme = Zielorte angekommener Flanken, keine Spieler-Trackingdaten.",58,827,12,WolkeDim());
    TextAt(board,"02   /   WAS DARAUS WIRD",1107,209,14,C(WolkePitch.Violet),true);
    void Kpi(int x,int width,string v,string label,string detail,bool active=false){
     var stack=Stack();stack.Children.Add(WolkeText(v,29,active?WolkeMint():WolkeInk(),true));stack.Children.Add(WolkeText(label,13,WolkeDim()));
     var item=WolkeCard(stack,12);item.ToolTip=detail;Place(board,item,x,248,width,90);
    }
    Kpi(1106,119,rows.Length.ToString(),"Flanken","Alle gespeicherten Flankenereignisse in der aktuellen Auswahl, auch ohne Koordinaten.");
    Kpi(1245,119,routes.ToString(),"Flugwege","Flanken mit verschiedenen, vollständigen Start- und Zielkoordinaten.");
    Kpi(1384,156,known==0?"—":(100d*good.Length/known).ToString("0.0",CultureInfo.GetCultureInfo("de-DE"))+" %",good.Length+" angekommen",good.Length+" angekommen / "+known+" mit bekanntem Ausgang.",true);
    TextAt(board,"Startorte",1107,350,23,WolkeInk(),true);TextAt(board,"DICHTE DER FLANKENSTARTS",1347,362,11,WolkeDim(),true);
    Place(board,new WolkePitch(rows,rows.Where(r=>WolkePitch.PointOk(r.start)).Select(r=>r.start).ToArray(),false,people,true),1107,396);
    TextAt(board,"Häufigste Abnehmer",1107,582,23,WolkeInk(),true);
    TextAt(board,"ANGEKOMMENE FLANKEN",1376,593,11,WolkeDim(),true);
    var targets=good.Where(r=>r.rid.HasValue&&!String.IsNullOrWhiteSpace(r.receiver)).GroupBy(r=>r.rid.Value).OrderByDescending(g=>g.Count()).Take(3).ToArray();
    for(int i=0;i<targets.Length;i++){
     var g=targets[i];int y=626+i*48;PlayerCard pl;people.TryGetValue(g.Key,out pl);
     var cell=new Canvas{Background=C("#211836"),ToolTip=g.Count()+" angekommene Flanken mit eindeutiger Empfänger-ID. Klicken, um auf diesen Spieler zu filtern."};
     cell.MouseLeftButtonUp+=(a,b)=>{state.receiver=state.receiver==g.Key?(int?)null:g.Key;Repaint();};
     TextAt(cell,g.First().receiver,13,6,15,WolkeInk(),true);TextAt(cell,pl?.position??"—",273,8,12,WolkeDim());
     TextAt(cell,PctLeo(g.Count(),good.Length),315,8,12,WolkeDim());
     TextAt(cell,g.Count().ToString(),407,6,16,WolkeMint(),true);Place(board,cell,1107,y,432,36);
    }
    if(targets.Length==0)TextAt(board,"Keine eindeutigen Empfänger in der Auswahl.",1110,630,14,WolkeDim());
    if(pinned){
     var duo=good.Where(r=>r.uid.HasValue&&r.rid.HasValue&&!String.IsNullOrWhiteSpace(r.actor)&&!String.IsNullOrWhiteSpace(r.receiver))
      .GroupBy(r=>Tuple.Create(r.uid.Value,r.rid.Value)).OrderByDescending(z=>z.Count()).FirstOrDefault();
     if(duo!=null){
      var pair=duo.First();var cap="Duo · "+pair.actor.Split(' ').Last()+" → "+pair.receiver.Split(' ').Last()+"  ·  "+duo.Count();
      Place(board,Btn(cap,state.sender==pair.uid&&state.receiver==pair.rid,()=>{
       bool reset=state.sender==pair.uid&&state.receiver==pair.rid;
       state.sender=reset?null:pair.uid;state.receiver=reset?null:pair.rid;Repaint();
      }),1107,766,432,30);
     }else TextAt(board,"Keine eindeutig belegte Flankenverbindung.",1107,773,13,WolkeDim());
    }else TextAt(board,"Ankunft und Koordinatenabdeckung sind getrennte Werte.",1107,773,13,WolkeDim());
    if(pinned)Place(board,Btn("Spieler- und Duo-Statistik ↗",false,()=>OpenCrossDetail42(m,rows,state)),1107,802,432,33);
    else TextAt(board,"Filter: Abspieler · Empfänger · Minute   /   Hover: Einzelaktion",1107,804,13,C(WolkePitch.Violet),true);
    TextAt(board,"LEO 4.4  /  WÖLKCHEN DESIGN     ·     ECHTE ARCHIVDATEN",34,869,12,WolkeDim(),true);
   }
   void OpenFilters(){
    var senders=all.Where(r=>r.uid.HasValue&&r.actor!=null).GroupBy(r=>r.uid.Value).Select(z=>Tuple.Create((int?)z.Key,z.First().actor)).OrderBy(z=>z.Item2).Prepend(Tuple.Create((int?)null,"Alle Abspieler")).ToArray();
    var receivers=all.Where(r=>r.rid.HasValue&&r.receiver!=null).GroupBy(r=>r.rid.Value).Select(z=>Tuple.Create((int?)z.Key,z.First().receiver)).OrderBy(z=>z.Item2).Prepend(Tuple.Create((int?)null,"Alle Empfänger")).ToArray();
    var s=Stack();var a=DarkSelect(290,senders.Select(z=>z.Item2).ToArray(),Math.Max(0,Array.FindIndex(senders,z=>z.Item1==state.sender)));
    var b=DarkSelect(290,receivers.Select(z=>z.Item2).ToArray(),Math.Max(0,Array.FindIndex(receivers,z=>z.Item1==state.receiver)));
    var lower=new Slider{Minimum=0,Maximum=max,TickFrequency=1,IsSnapToTickEnabled=true,Value=state.low};
    var upper=new Slider{Minimum=0,Maximum=max,TickFrequency=1,IsSnapToTickEnabled=true,Value=state.high};
    s.Children.Add(a);Gap(s,8);s.Children.Add(b);Gap(s,10);s.Children.Add(WolkeText("Von Minute",13,WolkeDim()));s.Children.Add(lower);
    s.Children.Add(WolkeText("Bis Minute",13,WolkeDim()));s.Children.Add(upper);Gap(s,10);
    var window=CreatePinned("Flankenfilter · "+m.name,()=>s,true);window.Width=540;window.Height=450;
    s.Children.Add(Btn("Anwenden",true,()=>{state.sender=senders[a.SelectedIndex].Item1;state.receiver=receivers[b.SelectedIndex].Item1;
      state.low=(int)Math.Min(lower.Value,upper.Value);state.high=(int)Math.Max(lower.Value,upper.Value);Repaint();window.Close();}));
    window.Show();
   }
   Repaint();return host;
  }
  void OpenCrossDetail42(MatchView m,ActionRow[] rows,CrossState42 state){
   var snapshot=state.Copy();
   var group=SplitLeo(1,-12,1,-12,1);
   var a=Stack();var b=Stack();var c=Stack();
   void G(Panel panel,string title){panel.Children.Add(T(title,18,Mint,true));}
   G(a,"Abspieler");G(b,"Empfänger");G(c,"Flanken-Duos");
   string coverage=snapshot.low+"′–"+snapshot.high+"′ · "+rows.Length+" archivierte Flanken";
   Note(a,"AKTUELLE AUSWAHL",coverage,Sky);
   foreach(var slot in rows.Where(r=>r.uid.HasValue).GroupBy(r=>r.uid.Value).OrderByDescending(r=>r.Count())){
    int n=slot.Count(),known=slot.Count(x=>x.completed.HasValue),good=slot.Count(x=>x.completed==true);
    Note(a,slot.First().actor??"Name offen",good+" angekommen · "+known+" mit Ausgang · "+n+" insgesamt",Mint);
   }
   var arrivals=rows.Where(r=>r.completed==true&&r.rid.HasValue).ToArray();
   foreach(var slot in arrivals.GroupBy(r=>r.rid.Value).OrderByDescending(r=>r.Count()))
    Note(b,slot.First().receiver??"Name offen",slot.Count()+" zugeordnete Ankünfte · "+slot.Count(WolkePitch.Route)+" zeichnbare Wege",Mint);
   foreach(var duo in arrivals.Where(r=>r.uid.HasValue).GroupBy(r=>Tuple.Create(r.uid.Value,r.rid.Value)).OrderByDescending(r=>r.Count())){
    var first=duo.First();
    WideBtn(c,(first.actor??"Name offen")+" → "+(first.receiver??"Name offen")+" · "+duo.Count(),false,()=>{
     var detail=snapshot.Copy();detail.sender=first.uid;detail.receiver=first.rid;OpenWolkeCrossFull(m,detail);
    });
   }
   if(a.Children.Count==2)Note(a,"ABDECKUNG","Keine eindeutig identifizierten Abspieler.",Gold);
   if(b.Children.Count==1)Note(b,"ABDECKUNG","Keine eindeutig identifizierten Empfänger.",Gold);
   if(c.Children.Count==1)Note(c,"ABDECKUNG","Keine eindeutig verbundenen Paare.",Gold);
   Add(group,B(ScrollLeo(a),Panel),0);Add(group,B(ScrollLeo(b),Panel),0,2);Add(group,B(ScrollLeo(c),Panel),0,4);
   Pin("Flanken · "+m.name+" · "+coverage,()=>group);
  }
  string WpfWolkePreview(MatchView match){
   var control=WolkeCross(match,true);
   var size=new Size(1600,900);
   control.Measure(size);control.Arrange(new Rect(new Point(0,0),size));control.UpdateLayout();
   var bmp=new System.Windows.Media.Imaging.RenderTargetBitmap(1600,900,96,96,PixelFormats.Pbgra32);
   bmp.Render(control);
   var encoder=new System.Windows.Media.Imaging.PngBitmapEncoder();
   encoder.Frames.Add(System.Windows.Media.Imaging.BitmapFrame.Create(bmp));
   var full=System.IO.Path.Combine(Start.AppRoot,"Woelkchen-Flanken-Detail.png");
   using(var stream=System.IO.File.Create(full))encoder.Save(stream);
   return full;
  }
 }
}

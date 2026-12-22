using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
namespace Leo {
 public partial class Board {
  Canvas Trend42(double[] values,string[] labels,Brush accent){
   var c=new Canvas{Width=385,Height=176};
   if(values.Length==0)return c;
   const double left=23,right=360,top=21,bottom=145;
   double lo=Math.Min(0,values.Min()),hi=Math.Max(lo+.01,values.Max());
   double X(int i)=>values.Length==1?(left+right)/2:left+(right-left)*i/(values.Length-1);
   double Y(double v)=>bottom-(bottom-top)*(v-lo)/(hi-lo);
   for(int i=0;i<4;i++){double y=top+(bottom-top)*i/3;Seg(c,left,y,right,y,Line,1);}
   var area=new Polygon{Fill=accent,Opacity=.14,IsHitTestVisible=false};
   area.Points.Add(new Point(X(0),bottom));for(int i=0;i<values.Length;i++)area.Points.Add(new Point(X(i),Y(values[i])));
   area.Points.Add(new Point(X(values.Length-1),bottom));c.Children.Add(area);
   var poly=new Polyline{Stroke=accent,StrokeThickness=3,StrokeLineJoin=PenLineJoin.Round};
   for(int i=0;i<values.Length;i++)poly.Points.Add(new Point(X(i),Y(values[i])));
   c.Children.Add(poly);
   for(int i=0;i<values.Length;i++){
    var region=new Rectangle{Width=values.Length<2?100:(right-left)/(values.Length-1),Height=140,Fill=Brushes.Transparent,ToolTip=labels[i]+" · "+values[i].ToString("0.##")};
    Canvas.SetLeft(region,X(i)-region.Width/2);Canvas.SetTop(region,top);c.Children.Add(region);
   }
   Label42(c,values[0].ToString("0.##"),left,Y(values[0])-19,12,Muted);
   if(values.Length>1)Label42(c,values[values.Length-1].ToString("0.##"),right-22,Y(values[values.Length-1])-19,13,accent);
   return c;
  }
  static void Label42(Canvas c,string value,double x,double y,double size,Brush ink){
   var t=T(value,size,ink,true);Canvas.SetLeft(t,x);Canvas.SetTop(t,y);c.Children.Add(t);
  }
  Canvas Radial42(string[] axes,double?[] vals,double?[] scale,Brush ink){
   var c=new Canvas{Width=358,Height=250};
   const double x=179,y=122,R=87;
   if(axes.Length==0)return c;
   for(int i=1;i<=4;i++)Oval(c,x-R*i/4,y-R*i/4,2*R*i/4,2*R*i/4,null,Line,1);
   for(int i=0;i<axes.Length;i++){
    var a=i*2*Math.PI/axes.Length-Math.PI/2;
    Point P(double u,double r)=>new Point(x+Math.Cos(u)*r,y+Math.Sin(u)*r);
    var n=P(a,R+20);var label=T((i+1).ToString("00"),12,vals[i].HasValue?ink:Muted,true);
    label.ToolTip=axes[i]+" · "+(vals[i]?.ToString("0.##")??"nicht belegt");Canvas.SetTop(label,n.Y-9);Canvas.SetLeft(label,n.X-8);c.Children.Add(label);
    if(!vals[i].HasValue||!scale[i].HasValue||scale[i].Value<=0)continue;
    double radius=R*Math.Max(0,Math.Min(1,vals[i].Value/scale[i].Value));
    var wedge=new Polygon{Fill=ink,Opacity=.65+i%3*.12,ToolTip=label.ToolTip};
    wedge.Points.Add(new Point(x,y));double half=2.7/axes.Length;
    for(int k=0;k<=24;k++)wedge.Points.Add(P(a-half+2*half*k/24,radius));c.Children.Add(wedge);
   }
   return c;
  }
  Canvas AttackLanes42(MatchView m,ActionRow[] rows) {
   var c=Field(m,6,false);
   var chosen=rows.Where(r=>!r.duplicate&&r.completed==true&&WolkePitch.Route(r)&&(r.kind=="Pass"||r.kind=="Flanke")).ToArray();
   bool Box(double[] p)=>p[1]<=16.5/105&&Math.Abs(p[0]-.5)<=20.16/68;
   var third=new int[5];var box=new int[5];
   foreach(var r in chosen){
    int lane=Math.Min(4,(int)(r.end[0]*5));
    if(r.start[1]>1d/3&&r.end[1]<=1d/3)third[lane]++;
    if(!Box(r.start)&&Box(r.end))box[lane]++;
   }
   var labels=new[]{"Links","Halbraum L","Zentrum","Halbraum R","Rechts"};
   int peak=Math.Max(1,third.Max());
   for(int i=0;i<5;i++){
    int j=4-i;double y=28+392d*i/5;
    Rect(c,35,y,590,392d/5,Mint,null,0);
    var e=(FrameworkElement)c.Children[c.Children.Count-1];e.Opacity=third[j]==0?.045:.14+.45*third[j]/peak;
    e.ToolTip=labels[j]+" · "+third[j]+" Eintritte letztes Drittel · "+box[j]+" Strafraumeintritte";
    Label42(c,labels[j]+" · "+third[j]+" / "+box[j],48,y+28,17,Text);
   }
   return c;
  }
  void TeamChartsLeo(MatchView match,Action<string,UIElement,string,Action> card){
   var past=matches.Where(g=>String.CompareOrdinal(g.day,match.day)<=0&&g.competition==match.competition).OrderByDescending(g=>g.day).Take(20).Reverse().ToArray();
   double? Value(MatchView g,string name)=>name=="Tore"?g.gf:g.metrics.FirstOrDefault(r=>r.title==name)?.own;
   var ar=match.events??new ActionRow[0];
   if(ar.Any(r=>!r.duplicate&&r.kind=="Pass"&&r.completed==true&&WolkePitch.Route(r))){
    card("Angriffstiefe",AttackLanes42(match,ar),"Fünf Korridore · letztes Drittel / Strafraum",()=>Pin("Angriffstiefe",()=>new Viewbox{Child=AttackLanes42(match,ar)}));
    card("Passspiel",LayerPitch(match,ar,new System.Collections.Generic.HashSet<int>{12}),"Passnetz · Linienbreite nach erfolgreichen Verbindungen",()=>Pin("Passnetz",()=>OverlaysLeo(match,12)));
   }
   void Trend(string title,string metric){
    var items=past.Where(g=>Value(g,metric).HasValue).ToArray();
    if(items.Length<2||!Value(match,metric).HasValue)return;
    var values=items.Select(g=>Value(g,metric).Value).ToArray();var labels=items.Select(g=>g.day+" · "+g.name).ToArray();
    string caption=values[values.Length-1].ToString("0.##")+" aktuell · "+values.Average().ToString("0.##")+" Ø · "+items.Length+" Partien";
    card(title,Trend42(values,labels,Mint),caption,()=>Pin(title,()=>{
     var t=Stack();Note(t,title,caption+" · nur dokumentierte Werte desselben Wettbewerbs.",Mint);
     t.Children.Add(new Viewbox{Child=Trend42(values,labels,Mint),MaxHeight=390});
     for(int i=items.Length-1;i>=0;i--)Note(t,labels[i],values[i].ToString("0.##"),i==items.Length-1?Mint:Sky);
     return ScrollLeo(t);
    }));
   }
   Trend("Abschlussqualität","xG");Trend("Angekommene Pässe","Pässe angekommen");Trend("Lufthoheit","Kopfbälle gewonnen");
   void Profile(string title,params string[] axes){
    var actual=axes.Select(a=>Value(match,a)).ToArray();
    if(actual.Count(v=>v.HasValue)<3||past.Length<2)return;
    var benchmark=axes.Select(a=>past.Select(g=>Value(g,a)).Max()).ToArray();
    card(title,Radial42(axes,actual,benchmark,Mint),"Segmenthöhe relativ zum eigenen Maximum · "+past.Length+" Partien",()=>Pin(title,()=>{
     var t=Stack();t.Children.Add(new Viewbox{Child=Radial42(axes,actual,benchmark,Mint),MaxHeight=360});
     for(int i=0;i<axes.Length;i++)Note(t,(i+1).ToString("00")+"  "+axes[i],actual[i]?.ToString("0.##")??"Nicht belegt",Mint);
     return ScrollLeo(t);
    }));
   }
   Profile("Angriffsprofil","Schüsse","Aufs Tor","xG","Großchancen","Tore");
   Profile("Ballbesitzprofil","Ballbesitz %","Pässe","Pässe letztes Drittel","Progressive Pässe","Flanken");
   Profile("Defensivduelle","Tacklings","Tacklings gewonnen","Luftduelle","Kopfbälle gewonnen","Fouls");
  }
 }
}

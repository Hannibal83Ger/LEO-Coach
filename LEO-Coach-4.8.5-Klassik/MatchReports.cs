using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
using System.Runtime.Serialization;

namespace Leo {
 [DataContract] public class PlayerCard {
  [DataMember] public int uid;
  [DataMember] public string name,position;
  [DataMember] public bool? starter;
  [DataMember] public int? minutes,goals,assists,passes,completed,entry,exit,shots,on_target,crosses,key_passes;
  [DataMember] public double? rating,xg;
 }
 [DataContract] public class ShotPoint {
  [DataMember] public int minute;
  [DataMember] public double value;
 }
 public partial class Board {
  int playerIndex;
  int teamFocus;
  static readonly string[] TeamFocus={"Alles","Offensiv","Defensiv","Neutral"};
  static readonly string[] TeamGroups={"Chancen & Abschluss","Ball & Aufbau","Duelle, Disziplin & Standards"};
  UIElement TeamAnalysis(MatchView m){
   var g=new Grid();g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(1.38,GridUnitType.Star)});
   g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(16)});g.ColumnDefinitions.Add(new ColumnDefinition());
   var left=Stack();
   left.Children.Add(T("CHANCENVERLAUF   /   KUMULIERTES xG",13,Mint,true));Gap(left,8);
   left.Children.Add(new Viewbox{Height=262,Child=XgCurve(m),Stretch=Stretch.Uniform});Gap(left,14);
   var mtx=m.metrics.FirstOrDefault(x=>x.title=="xG");
   if(mtx!=null&&mtx.own.HasValue&&mtx.opponent.HasValue)
    left.Children.Add(T("xG-Differenz im Spielbericht: "+Val(mtx.own-mtx.opponent),17,Text,true));
   Gap(left,8);
   left.Children.Add(T("Die Kurve summiert die belegten Einzelabschlüsse. Sie muss bei unvollständigen Ereignissen nicht dem Spielbericht entsprechen.",12,Muted));
   Gap(left,20);
   Leaders(left,m.shot_leaders,"EIGENES TEAM · MEISTE ABSCHLÜSSE","aufs Tor");
   Add(g,B(new ScrollViewer{Content=left,VerticalScrollBarVisibility=ScrollBarVisibility.Auto},Panel),0);
   var right=Stack();
   foreach(string category in new[]{"Allgemein","Offensiv","Defensiv"}){
    var shown=m.metrics.Where(x=>MetricCategory466(x)==category).ToArray();if(shown.Length==0)continue;
    right.Children.Add(T(category.ToUpperInvariant(),13,Mint,true));Gap(right,5);
    foreach(var k in shown){var line=new DockPanel{Margin=new Thickness(0,1,0,2)};var number=T(Val(k.own)+"  :  "+Val(k.opponent),13,Text,true);DockPanel.SetDock(number,Dock.Right);line.Children.Add(number);line.Children.Add(T(k.title,12,Muted));right.Children.Add(line);}Gap(right,12);
   }
   right.Children.Add(T("Nicht im Archiv belegt: PPDA, Pitch Tilt und Liga-Perzentile. Nicht als null gewertet.",11,Gold));
   Add(g,B(new ScrollViewer{Content=right,VerticalScrollBarVisibility=ScrollBarVisibility.Auto},Panel),0,2);
   return g;
  }
  Canvas XgCurve(MatchView m){
    var c=new Canvas{Width=650,Height=245,Background=BG};
    const int L=44, R=622, U=22, D=204;
    var x=m.timeline_own;var y=m.timeline_other;
    int stop=Math.Max(90,x.Concat(y).Select(v=>v.minute).DefaultIfEmpty(90).Max());
    double max=Math.Max(1,Math.Max(x.Sum(q=>q.value),y.Sum(q=>q.value)));
    for(int i=0;i<4;i++){var iy=D-(D-U)*i/3d;Seg(c,L,iy,R,iy,Line,1);var tick=T(Val(max*i/3d),10,Muted);Canvas.SetLeft(tick,5);Canvas.SetTop(tick,iy-7);c.Children.Add(tick);}
    foreach(int i in new[]{0,15,30,45,60,75,90}) {
     double ix=L+(R-L)*i/(double)stop;
     var tick=T(i.ToString()+"′",10,Muted);Canvas.SetLeft(tick,ix-7);Canvas.SetTop(tick,D+9);c.Children.Add(tick);
    }
    CurveLine(c,x,L,R,U,D,stop,max,Mint);CurveLine(c,y,L,R,U,D,stop,max,Coral);
    var label=T("●  Eigenes Team    /    ●  "+m.name,11,Muted,true);Canvas.SetLeft(label,48);Canvas.SetTop(label,225);c.Children.Add(label);
    if(x.Length+y.Length==0){var missing=T("Keine Einzel-xG-Werte belegt",15,Gold,true);Canvas.SetLeft(missing,175);Canvas.SetTop(missing,92);c.Children.Add(missing);}
    return c;
  }
  static void CurveLine(Canvas c,ShotPoint[] data,int l,int r,int u,int d,int stop,double max,Brush color){
   if(data.Length==0)return;
   double prevX=l,prevY=d,sum=0;
   foreach(var p in data.OrderBy(q=>q.minute)){
     var X=l+(r-l)*p.minute/(double)stop;sum+=p.value;
     var Y=d-(d-u)*sum/max;
     Seg(c,prevX,prevY,X,prevY,color,2.7);Seg(c,X,prevY,X,Y,color,2.7);prevX=X;prevY=Y;
   }
   Seg(c,prevX,prevY,r,prevY,color,2.7);
  }
  UIElement PlayerAnalysis(MatchView m){
   bool fromMatch=m.players.Length>0;
   var displayed=fromMatch?m.players:(WolkeReadClub()?.players??Array.Empty<WolkeClubPlayer>())
      .Where(a=>a.uid>0).Select(a=>new PlayerCard{uid=a.uid,name=a.name,position=a.positions}).ToArray();
   if(displayed.Length==0)return B(T("Keine bestätigten Spielerberichte oder Kaderprofile verfügbar.",16,Gold),Panel);
   playerIndex=Math.Max(0,Math.Min(playerIndex,displayed.Length-1));
   var pick=displayed[playerIndex];
   var g=new Grid();g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(1,GridUnitType.Star)});
   g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(16)});g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(1.9,GridUnitType.Star)});
   var l=Stack();l.Children.Add(T(fromMatch?"SPIELER IM SPIELBERICHT":"KADER IM DATIERTEN KATALOG",12,Mint,true));Gap(l,8);
   for(int i=0;i<displayed.Length;i++){
    int j=i;var item=displayed[i];
    var row=Btn(item.name+"   ·   "+(item.position??"–")+"   ·   "+Val(item.rating),i==playerIndex,()=>{playerIndex=j;Build();});
    row.ToolTip=(item.position??"Position offen")+" · "+F0(item.minutes)+" Min · Note "+Val(item.rating)+"\nPässe: "+F0(item.completed)+" / "+F0(item.passes)+" · Tore: "+F0(item.goals)+" · Vorlagen: "+F0(item.assists)+" · xG: "+Val(item.xg);
    row.Margin=new Thickness(0,0,0,6);row.HorizontalContentAlignment=HorizontalAlignment.Left;l.Children.Add(row);
   }
   Add(g,B(new ScrollViewer{Content=l,VerticalScrollBarVisibility=ScrollBarVisibility.Auto},Panel),0);
   var r=Stack();
   if(fromMatch)r.Children.Add(Btn("Positionsprofil & Diagramme ↗",false,()=>Pin(pick.name+" · Positionsprofil",()=>EffectLeo(m,pick.uid))));
   r.Children.Add(T("SPIELERDOSSIER   /   "+m.day,12,Mint,true));Gap(r,7);
   r.Children.Add(T(pick.name,32,Text,true));Gap(r,4);
   if(fromMatch)r.Children.Add(WolkePositionCard(m,pick));Gap(r,8);
   r.Children.Add(PlayerDossier42(m,pick));Gap(r,12);
   if(!fromMatch){
    Note(r,"PARTIE","Für diese Partie sind keine Spielerberichte gespeichert. Das Dossier zeigt nur den getrennten Katalogstand.",Gold);
    Add(g,B(new ScrollViewer{Content=r,VerticalScrollBarVisibility=ScrollBarVisibility.Auto},Panel),0,2);return g;
   }
   var fact=(pick.position??"Position nicht belegt")+"  ·  "+(pick.starter==true?"Startelf":pick.entry.HasValue?"Eingewechselt":"Einsatzstatus offen");
   if(pick.entry.HasValue)fact+="  ·  rein "+pick.entry+"′";
   if(pick.exit.HasValue)fact+="  ·  raus "+pick.exit+"′";
   r.Children.Add(T(fact,14,Muted));Gap(r,11);
   int mapIndex=Array.FindIndex(m.actor_maps,a=>a.uid==pick.uid);
   if(mapIndex>=0){r.Children.Add(Btn("Spielerkarte öffnen  ↗",false,()=>{actorIndex=mapIndex+1;mode=3;Build();}));Gap(r,8);}
   Gap(r,6);
   var tiles=new Grid();for(int i=0;i<4;i++)tiles.ColumnDefinitions.Add(new ColumnDefinition());
   MetricTile(tiles,0,"BEWERTUNG",Val(pick.rating));MetricTile(tiles,1,"MINUTEN",Val(pick.minutes));
   MetricTile(tiles,2,"TORE",Val(pick.goals));MetricTile(tiles,3,"VORLAGEN",Val(pick.assists));
   r.Children.Add(tiles);Gap(r,15);
   r.Children.Add(T("VERTEILUNG DER PÄSSE",12,Mint,true));
   if(pick.passes.HasValue&&pick.completed.HasValue&&pick.passes>=pick.completed)
    r.Children.Add(Ring(pick.completed.Value,pick.passes.Value-pick.completed.Value,0,new[]{"Angekommen","Nicht angekommen","Nicht zugeordnet"}));
   else{r.Children.Add(T("Kein vollständiger Passbericht zum Spieler.",12,Muted));Gap(r,9);}
   r.Children.Add(T("BELEGTE EINZELEREIGNISSE",12,Mint,true));Gap(r,9);
   r.Children.Add(T("Abschlüsse "+Val(pick.shots)+"  ·  aufs Tor "+Val(pick.on_target)+"  ·  xG "+Val(pick.xg),16,Text,true));Gap(r,7);
   r.Children.Add(T("Schlüsselpässe (Archiv) "+Val(pick.key_passes)+"  ·  Flanken "+Val(pick.crosses),16,Text,true));
   Gap(r,12);
   r.Children.Add(T("Spieldaten aus derselben archivierten Partie. Die Positionsangabe ist keine erratene Taktikrolle.",11,Muted));
   Add(g,B(new ScrollViewer{Content=r,VerticalScrollBarVisibility=ScrollBarVisibility.Auto},Panel),0,2);return g;
  }
  void MetricTile(Grid tiles,int i,string label,string value){
   var s=Stack();s.Children.Add(T(label,10,Mint,true));Gap(s,4);s.Children.Add(T(value,24,Text,true));
   var b=B(s,C("#122E28"),9,10);b.Margin=new Thickness(0,0,7,0);Add(tiles,b,0,i);
  }
 }
}

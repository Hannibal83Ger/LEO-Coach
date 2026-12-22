using System;
using System.Linq;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
namespace Leo {
 public partial class Board {
  UIElement DesignBody(MatchView m,int k){
   if(k==11)return OverlaysLeo(m);
   if(k==12)return EffectLeo(m);
   if(k==13)return ArchiveLeo(m);
   if(k==14)return WolkeCross(m);
   if(k==15)return WolkeLab(m);
   if(k==16)return Gallery42(m);
   if(k==17)return GoalsReport42(m);
   if(k==18)return Defense42(m);
   var s=Stack();var tiles=new WrapPanel();string category=StatsCategory466(k);
   var rows=m.events??Array.Empty<ActionRow>();
   Note(s,category.ToUpperInvariant()+"E STATISTIKEN   /   "+model.club,"Eigene Aktionen und Berichte. Kachel öffnen für Details. "+matches.Count(z=>z.events?.Length>0)+" von "+matches.Length+" Partien haben Einzelereignisse.",Mint);
   if(rows.Length==0)Note(s,"BERICHT","Für diese Partie fehlen Einzelereignisse. Die verfügbaren Berichtswerte stehen unten.",Gold);
   s.Children.Add(tiles);
   void Card(string label,UIElement chart,string body,Action open){
    var tile=Stack();WideBtn(tile,label+"   ↗",false,open);
    tile.Children.Add(new Viewbox{Height=139,Child=chart});Gap(tile,6);tile.Children.Add(T(body,13,Text));
    var card=B(tile,Panel,9,10);card.Width=280;card.MinHeight=260;card.Margin=new Thickness(0,0,9,9);tiles.Children.Add(card);
   }
   if(category=="Offensiv"&&rows.Any(r=>r.kind=="Flanke"))Card("Flanken-Fingerabdruck",LayerPitch(m,rows,new HashSet<int>{5}),"Zieldichte und Wege · mit echten Abnehmern",()=>OpenWolkeCrossFull(m));
   for(int i=0;i<LayersLeo.Length&&rows.Length>0;i++){
    if(LayerCategory466(i)!=category||((i==13||i==14)&&!rows.Any(r=>InLayer(r,i))))continue;int j=i;var name=LayersLeo[i];var count=rows.Count(e=>InLayer(e,i));
    Card(name+"   "+count,LayerPitch(m,rows,new HashSet<int>{j}),LayerInfo(rows,j),()=>Pin(name+" · "+m.name,()=>OverlaysLeo(m,j)));
   }
   if(category=="Offensiv"&&m.timeline_own?.Length>0){
    var shots=m.timeline_own.OrderBy(z=>z.minute).ToArray();
    Canvas Timeline(){
     var c=new Canvas{Width=440,Height=210};double total=Math.Max(.01,shots.Sum(z=>z.value)),x=10,y=194;
     foreach(var q in shots){
      double u=10+420d*q.minute/Math.Max(90,shots.Last().minute),v=y-175*q.value/total;
      Seg(c,x,y,u,y,Sky,3);Seg(c,u,y,u,v,Mint,3);
      c.Children[c.Children.Count-1].SetValue(FrameworkElement.ToolTipProperty,q.minute+"′   +"+q.value.ToString("0.00")+" xG");x=u;y=v;
     }Seg(c,x,y,430,y,Sky,3);return c;
    }
    Card("Eigener xG-Verlauf",Timeline(),shots.Length+" Schüsse mit xG · Summe "+shots.Sum(z=>z.value).ToString("0.00"),()=>Pin("Kumuliertes xG · "+m.name,()=>new Viewbox{Child=Timeline()}));
   }
   TeamChartsLeo(m,(label,chart,body,open)=>{if(ChartCategory466(label)==category)Card(label,chart,body,open);});
   foreach(var stat in m.metrics.Where(z=>z.own.HasValue&&MetricCategory466(z)==category)){
    var history=matches.Where(z=>String.CompareOrdinal(z.day,m.day)<=0)
     .Select(z=>new{game=z,v=z.metrics.FirstOrDefault(q=>q.title==stat.title)?.own})
     .Where(t=>t.v.HasValue).OrderByDescending(t=>t.game.day).Take(10).Reverse().ToArray();
    if(history.Length==0)continue;
    var avg=history.Average(z=>z.v.Value);double peak=Math.Max(.01,history.Max(z=>z.v.Value));
    Canvas Chart(){
     return Trend42(history.Select(x=>x.v.Value).ToArray(),history.Select(x=>x.game.day+" · "+x.game.name).ToArray(),Mint);
    }
    string summary=stat.own.Value.ToString("0.##")+" : "+(stat.opponent?.ToString("0.##")??"-")+"   ·   Ø "+avg.ToString("0.##")+" aus "+history.Length+" Partien";
    Card(stat.title,Chart(),summary,()=>Pin(stat.title+" · "+m.name,()=>{
     var t=Stack();Note(t,stat.group+"   /   "+stat.title,summary+". Der Durchschnitt umfasst die Auswahl. Nur Spiele mit Messwert zählen.",Gold);
     t.Children.Add(new Viewbox{Child=Chart(),MaxHeight=350});
     foreach(var a in history.Reverse())Note(t,a.game.day+"   ·   "+a.game.name,a.v.Value.ToString("0.##"),a.game==m?Mint:Sky);
     return ScrollLeo(t);
    }));
   }
   if(category=="Defensiv"){
    void OppTrend(string label,string source){
     var all=matches.Where(z=>String.CompareOrdinal(z.day,m.day)<=0).Select(z=>new{game=z,v=source=="ga"?(double?)z.ga:z.metrics.FirstOrDefault(q=>q.title==source)?.opponent}).Where(z=>z.v.HasValue).OrderByDescending(z=>z.game.day).Take(10).Reverse().ToArray();
     if(all.Length==0)return;var xx=all.Select(z=>z.v.Value).ToArray();var ll=all.Select(z=>z.game.day+" | "+z.game.name).ToArray();string value=xx.Last().ToString("0.##")+" aktuell | Ø "+xx.Average().ToString("0.##")+" / "+xx.Length+" Spiele";
     Card(label,Trend42(xx,ll,Coral),value,()=>Pin(label,()=>new Viewbox{Child=Trend42(xx,ll,Coral)}));
    }
    OppTrend("Gegentore (Spielbericht)","ga");OppTrend("Zugelassene xG","xG");OppTrend("Zugelassene Abschlüsse","Schüsse");OppTrend("Gegnerflanken angekommen","Flanken angekommen");
   }
   tiles.SizeChanged+=(o,e)=>{double w=e.NewSize.Width;if(w>100)foreach(FrameworkElement card in tiles.Children)card.Width=Math.Max(90,Math.Floor(w/Math.Max(1,Math.Floor(w/276)))-10);};
   return ScrollLeo(s);
  }
  UIElement ArchiveLeo(MatchView current){
   var s=Stack();var history=matches.OrderByDescending(g=>g.day).ToArray();
   Note(s,"SPIELARCHIV   /   ALLE GESPEICHERTEN PARTIEN",history.Length+" Partien   ·   "+history.Sum(x=>x.gf)+" eigene Tore   ·   "+history.Count(x=>x.events?.Length>0)+" mit Einzelereignissen",Mint);
   var filters=new WrapPanel();var list=Stack();s.Children.Add(filters);s.Children.Add(list);
   var years=history.Select(g=>g.day.Substring(0,4)).Distinct().Prepend("Alle Jahre").ToArray();
   var comps=history.Select(g=>g.competition).Where(z=>!String.IsNullOrWhiteSpace(z)).Distinct().Prepend("Alle Wettbewerbe").ToArray();
   var year=DarkSelect(155,years,0);var comp=DarkSelect(210,comps,0);var maps=new CheckBox{Content="Mit Karten",Foreground=Text,Margin=new Thickness(10)};
   filters.Children.Add(year);filters.Children.Add(comp);filters.Children.Add(maps);
   void Filter(){
   list.Children.Clear();
   foreach(var g in history.Where(z=>(year.SelectedIndex<=0||z.day.StartsWith(year.SelectedItem.ToString()))&&(comp.SelectedIndex<=0||z.competition==comp.SelectedItem.ToString())&&(maps.IsChecked!=true||z.events?.Length>0))){
    WideBtn(list,g.day+"     "+g.gf+" : "+g.ga+"     "+g.name+"     ·     "+(g.events?.Length>0?"Bericht + Karten":"Bericht"),g==current,()=>{
     int n=Array.IndexOf(matches,g);if(n<0)return;matchIndex=n;playIndex=actorIndex=duoIndex=playerIndex=0;mode=10;RevealNav466(10);home=training=labOpen=false;hub=true;Build();
    });
   }
   if(list.Children.Count==0)list.Children.Add(T("Keine Partien zur Auswahl",15,Muted));
   }
   year.SelectionChanged+=(o,e)=>Filter();comp.SelectionChanged+=(o,e)=>Filter();maps.Click+=(o,e)=>Filter();Filter();return ScrollLeo(s);
  }
  UIElement EffectLeo(MatchView m,int? focus=null){
   if(m.players==null||m.players.Length==0)return B(T("Keine Einzelberichte vorhanden.",16,Muted),Panel);
   var g=SplitLeo(1,-10,1);var left=Stack();var right=Stack();var chart=Stack();
   Add(g,B(ScrollLeo(left),Panel),0);Add(g,B(ScrollLeo(right),Panel),0,2);
   var pick=DarkSelect(278,m.players.Select(p=>p.name+"  ·  "+p.position).ToArray(),Math.Max(0,Array.FindIndex(m.players,p=>p.uid==focus)));
   left.Children.Add(pick);Gap(left,10);left.Children.Add(chart);
   void Refresh(){
    if(pick.SelectedIndex<0)return;
    var p=m.players[pick.SelectedIndex];chart.Children.Clear();right.Children.Clear();
    var all=m.events??Array.Empty<ActionRow>();var rows=all.Where(r=>r.kind!="Lauf"&&r.uid==p.uid).ToArray();
    string F(double? x)=>x?.ToString("0.##")??"–";
    Note(chart,"SPIELERBERICHT   /   "+m.day,p.name+"   ·   "+F(p.minutes)+" Min.    Note "+F(p.rating)+"\n"+F(p.goals)+" Tore    "+F(p.assists)+" Vorlagen    "+F(p.xg)+" xG",Mint);
    if(rows.Length>0){
     var c=new Canvas{Width=400,Height=370};int[] cats={1,3,4,5,6,7,9,10};var legend=Stack();
     for(int j=1;j<=4;j++)Oval(c,200-j*40,185-j*40,80*j,80*j,null,Line,1);
     for(int i=0;i<cats.Length;i++){
      int k=cats[i],n=rows.Count(r=>InLayer(r,k)),total=all.Count(r=>InLayer(r,k));double a=i*Math.PI/4-Math.PI/2;
      Point At(double angle,double d)=>new Point(200+Math.Cos(angle)*d,185+Math.Sin(angle)*d);
      var color=C(ColorsLeo[k]);string key=(i+1)+"   "+LayersLeo[k]+"    "+n+" / "+total+"    "+PctLeo(n,total);
      if(total>0){
       var wedge=new Polygon{Fill=color,Opacity=.85,ToolTip=key};wedge.Points.Add(At(a,0));
       for(int j=-12;j<=12;j++)wedge.Points.Add(At(a+j*.031,160d*n/total));c.Children.Add(wedge);
      }
      var pt=At(a,173);var label=T((i+1).ToString(),15,color,true);Canvas.SetLeft(label,pt.X-5);Canvas.SetTop(label,pt.Y-10);c.Children.Add(label);
      WideBtn(legend,key,false,()=>Pin(p.name+" · "+LayersLeo[k],()=>OverlaysLeo(m,k,null,p.uid)));
     }
     chart.Children.Add(T("ANTEIL AN EIGENEN TEAMAKTIONEN   /   RINGE JE 25 %",12,Muted,true));
     chart.Children.Add(new Viewbox{Child=c,MaxHeight=350});chart.Children.Add(legend);
    }else Note(chart,"KARTEN","Keine eindeutig zugeordneten Aktionen.",Gold);
    right.Children.Add(T("Taktische Effektivität",23,Text,true));Gap(right,10);
    Note(right,"EINSATZ   /   "+(p.position??"Position offen"),"Taktikverständnis, Akzeptanz und FM-Rollenbewertung fehlen im Spielbericht. Die aktuell gewählte Taktik ist für diese Partie nicht belegt.",Gold);
    if(p.minutes>0)Note(right,"PRO 90 MINUTEN","Pässe "+F(p.passes*90d/p.minutes)+"   ·   Abschlüsse "+F(p.shots*90d/p.minutes)+"   ·   xG "+F(p.xg*90d/p.minutes)+(p.minutes<45?"\nKurzer Einsatz, Hochrechnung vorsichtig lesen.":""),Sky);
    if(rows.Length>0){
     int good=rows.Count(GoodLeo),passes=rows.Count(PassLeo),forward=rows.Count(r=>r.gain),cross=rows.Count(CrossLeo),arrived=rows.Count(r=>CrossLeo(r)&&r.completed==true);
     int known=rows.Count(r=>PassLeo(r)&&r.completed.HasValue);
     Note(right,"SPIELAUFBAU",good+" von "+known+" Pässen mit bekanntem Ausgang kamen an ("+passes+" archiviert). "+forward+" davon überbrückten mindestens 9 % der Spielfeldlänge nach vorne. "+rows.Count(KeyLeo)+" Schlüsselpässe.",Mint);
     var partner=rows.Where(r=>GoodLeo(r)&&r.rid.HasValue).GroupBy(r=>r.receiver).OrderByDescending(z=>z.Count()).FirstOrDefault();
     if(partner!=null)Note(right,"HÄUFIGSTES ANSPIEL",partner.Key+" erhielt "+partner.Count()+" Pässe, davon "+partner.Count(r=>r.gain)+" mit Raumgewinn.",Lilac);
     string idea=null;
     if(cross>=5&&rows.Count(r=>CrossLeo(r)&&r.completed.HasValue)==cross&&arrived*3<cross)
      idea=arrived+" von "+cross+" Flanken kamen an. Prüfe auf der Karte Zielräume und Abnehmer. Bei wiederholtem Muster Flügelspiel mit abgestimmten Läufen an beide Pfosten üben. Danach Ankunftsquote und Abschlüsse nach Flanken vergleichen.";
     else if(p.shots>=4&&p.on_target.HasValue&&p.on_target*3<p.shots)
      idea=p.on_target+" von "+p.shots+" Schüssen gingen aufs Tor. Prüfe zuerst die Winkel. Bei guten Abschlussorten Abschlüsse üben, bei spitzen Winkeln Rückpässe und bessere Schussauswahl. Danach Schüsse aufs Tor je Versuch vergleichen.";
     else if(known>=15&&good*4<known*3)
      idea=(known-good)+" von "+passes+" Pässen kamen nicht an. Zeigt die Karte viele kurze Fehlpässe, Ballbesitz mit engem Anspiel und Freilaufen üben. Risikopässe in die Tiefe separat prüfen. Passquote und Raumgewinn gemeinsam vergleichen.";
     Note(right,"TRAININGSIDEE   /   LEO-HEURISTIK",idea==null?"Aus dieser Stichprobe ergibt sich kein eindeutiger Schwerpunkt. Vergleiche weitere Spiele auf derselben Position.":idea+" In einer normalen Woche nach der Regeneration einplanen. Belastung und nächsten Spieltermin vorher prüfen.",Coral);
     WideBtn(right,"Spielerkarte öffnen  ↗",false,()=>Pin(p.name+" · "+m.name,()=>OverlaysLeo(m,0,null,p.uid)));
    }
    WideBtn(right,"Zum Trainingsplan",false,SetTraining);
   }
   pick.SelectionChanged+=(o,e)=>Refresh();Refresh();return g;
  }
 }
}

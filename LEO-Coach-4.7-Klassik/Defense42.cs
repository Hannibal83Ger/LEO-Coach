using System;
using System.Linq;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace Leo {
 public partial class Board {
  static ActionRow[] DefShots(MatchView m)=>Events42(m,true).Where(r=>r.kind=="Schuss").ToArray();
  static bool DefBox(ActionRow r)=>Spot42(r.start)&&r.start[1]<=16.5/105&&Math.Abs(r.start[0]-.5)<=20.16/68;
  static Sequence42 DefChain(MatchView m,ActionRow shot){
   if(!shot.event_id.HasValue||DefShots(m).Count(r=>r.event_id==shot.event_id)!=1)return null;
   var found=Sequences42(m,true).Where(r=>r.shot?.goal==shot.goal&&r.shot?.event_id==shot.event_id).Take(2).ToArray();
   return found.Length==1?found[0]:null;
  }
  static string DefShot(ActionRow q)=>Minute42(q)+" · "+(q.actor??"Schütze offen")+
   (String.IsNullOrEmpty(q.subtype)?"":" · "+q.subtype)+(q.xg.HasValue?" · "+q.xg.Value.ToString("0.00")+" xG":"");
  static Point DefPoint(double[] p,bool opposite)=>FieldPoint(opposite?new[]{1-p[0],1-p[1]}:p);
  UIElement Defense42(MatchView m,bool full=false,int init=0){
   var s=Stack();s.Children.Add(WolkeText("ANALYSE  /  DEFENSIVE",13,Coral,true));
   s.Children.Add(WolkeText(m.ga==0?"Wie stabil standen wir?":"Wie sind die Gegentore gefallen?",32,WolkeInk(),true));Gap(s,7);
   var all=DefShots(m);var goals=all.Where(r=>r.goal).OrderBy(r=>r.minute??999).ThenBy(r=>r.second??999).ToArray();
   var shotCov=m.evidence42?.other?.coverage?.shots;
   var xg=all.Where(r=>r.xg.HasValue).ToArray();
   var located=all.Count(r=>Spot42(r.start));
   var chains=goals.Count(q=>DefChain(m,q)!=null);
   var own=Events42(m,false);
   var layout=SplitLeo(1.65,-13,1);s.Children.Add(layout);
   var main=Stack();var rail=Stack();
   Add(layout,WolkeCard(main,16),0);Add(layout,rail,0,2);
   var toolbar=new WrapPanel();main.Children.Add(toolbar);
   var labels=new[]{"Alle Gegnerschüsse"}.Concat(goals.Select((q,i)=>(i+1)+". Gegentor · "+Minute42(q))).ToArray();
   var picker=DarkSelect(248,labels,Math.Max(0,Math.Min(init,goals.Length)));toolbar.Children.Add(picker);
   AutomationProperties42(picker,"Defensivszene");
   if(!full)toolbar.Children.Add(Btn("Vollbild & Anpinnen",false,()=>Max42("Defensive · "+m.name,()=>Defense42(m,true,picker.SelectedIndex))));
   toolbar.Children.Add(Btn("Letzte fünf Spiele",false,OpenDefense44Pane));
   if(HasResponse42(m))toolbar.Children.Add(Btn("Reaktion nach Gegentor",false,()=>Max42("Reaktionsfenster · "+m.name,()=>GoalResponse42(m))));
   Gap(main,8);
   var detail=Stack();main.Children.Add(detail);
   void Draw(){
    detail.Children.Clear();
    var index=picker.SelectedIndex;
    var selected=index>0&&index<=goals.Length?goals[index-1]:null;
    var seq=selected==null?null:DefChain(m,selected);
    var routes=seq?.chain??Array.Empty<ActionRow>();
    var shown=selected==null?all:new[]{selected};
    bool hasMap=shown.Any(r=>Spot42(r.start))||routes.Any(WolkePitch.Route)||Spot42(seq?.loss?.start);
    if(hasMap){
     var c=Field(m,6,false);
     Label42(c,"←  UNSER TOR",35,6,12,Coral);
     Label42(c,"Gegnerische Angriffsrichtung",449,7,10,Muted);
     foreach(var q in routes.Where(WolkePitch.Route))
      DrawArrow(c,DefPoint(q.start,true),DefPoint(q.end,true),q.kind=="Flanke"?Gold:Lilac,2.4,InfoLeo(q),false);
     if(Spot42(seq?.loss?.start)){
      var pt=DefPoint(seq.loss.start,false);Oval(c,pt.X-7,pt.Y-7,14,14,Gold,Text,2);
      ((FrameworkElement)c.Children[c.Children.Count-1]).ToolTip="Verknüpfter Ballverlust · "+(seq.loss.actor??"Spieler offen");
     }
     foreach(var q in shown.Where(r=>Spot42(r.start)).OrderBy(r=>r.goal)){
      var pt=DefPoint(q.start,true);double size=q.goal?8:5;
      Oval(c,pt.X-size,pt.Y-size,size*2,size*2,q.goal?Coral:Sky,q.goal?Text:BG,2);
      ((FrameworkElement)c.Children[c.Children.Count-1]).ToolTip=(q.goal?"Tor · ":"Schuss · ")+DefShot(q);
     }
     detail.Children.Add(new Viewbox{Child=c,MaxHeight=full?670:483});
     detail.Children.Add(WolkeText("Koralle: Gegentor · Blau: Gegnerschuss · Violett: Pass · Gold: Flanke oder beschrifteter Ballverlust",12,WolkeDim()));
     Gap(detail,7);
    }else Note(detail,"Keine Karte für diese Auswahl","Für diese Szene sind keine Positionen oder Wege belegt.",Gold);
    if(selected==null){
     if(goals.Length==0)Note(detail,m.ga==0?"Kein Gegentor laut Ergebnis":"Keine Gegentorszenen im Archiv",
      m.ga==0?"Zugelassene Chancen und Gegentore sind getrennt.":"Das Ergebnis ist bekannt, aber der Hergang lässt sich daraus nicht ableiten.",m.ga==0?Mint:Gold);
     for(int i=0;i<goals.Length;i++){
      var ix=i+1;var q=goals[i];
      var b=Btn("Szene "+ix+"  ·  "+DefShot(q)+"   ›",false,()=>picker.SelectedIndex=ix);
      b.HorizontalContentAlignment=HorizontalAlignment.Left;detail.Children.Add(b);
     }
     return;
    }
    Note(detail,"GEGENTOR · "+DefShot(selected),
     Spot42(selected.start)?(DefBox(selected)?"Abschluss im Strafraum.":"Abschluss außerhalb des Strafraums."):"Abschlussort nicht belegt.",Coral);
    if(seq==null)Note(detail,"Zuspiel nicht belegt","Das Tor ist erfasst; eine zusammenhängende Passfolge wurde nicht bestätigt.",Gold);
    else{
     for(int i=0;i<routes.Length;i++){
      var r=routes[i];var typ=String.IsNullOrEmpty(r.restart)||r.restart=="Offenes Spiel"?r.kind:r.restart+" / "+r.kind;
      Note(detail,(i+1).ToString("00")+" · "+typ,Minute42(r)+" · "+(r.actor??"Absender offen")+" → "+(r.receiver??"Empfänger offen")+
       (r.pass_height==null?"":" · "+r.pass_height),Lilac);
     }
     var loss=seq.loss;
     if(loss!=null)Note(detail,"VERKNÜPFTER BALLVERLUST",Minute42(loss)+" · "+(loss.actor??"Spieler offen")+
        ". Die Szene belegt den Ballverlust, nicht die alleinige Verantwortung fürs Gegentor.",Gold);
    }
    if(seq?.loss==null)Note(detail,"Kein individueller Fehler nachweisbar",
     "Für dieses Gegentor ist kein eigener Ballverlust eindeutig mit der Folge verknüpft. Zuordnung, Deckung und Laufwege bleiben offen.",Gold);
   }
   picker.SelectionChanged+=(o,e)=>Draw();Draw();
   Note(rail,"GEGENGEFAHR",m.ga+" Gegentore laut Ergebnis · "+(shotCov.HasValue?all.Length+" Gegnerschüsse im Archiv":"Gegnerschüsse nicht archiviert")+
      (xg.Length>0?"\n"+xg.Sum(r=>r.xg.Value).ToString("0.00")+" xGA aus "+xg.Length+"/"+all.Length+" Schüssen":""),
      Coral);
   if(located>0)Note(rail,"WO WURDE ES GEFÄHRLICH?",all.Count(DefBox)+" im Strafraum · "+(located-all.Count(DefBox))+
      " außerhalb · "+(all.Length-located)+" ohne Ort. Die Karte zeigt Abschlussorte, keine Deckungspositionen.",Lilac);
   Note(rail,"WAS LEO BELEGEN KANN",goals.Length+" von "+m.ga+" Gegentoren als Szene · "+chains+" mit verknüpfter Passfolge · "+
      goals.Count(r=>DefChain(m,r)?.loss!=null)+" mit belegtem eigenem Ballverlust in der Folge."+
      (goals.Length<m.ga?" Fehlende Szenen bleiben offen.":""),Gold);
   var metric=(m.metrics??Array.Empty<Metric>()).Where(r=>r.focus=="Defensiv"&&r.own.HasValue).ToArray();
   if(metric.Length>0)Note(rail,"AUS DEM SPIELBERICHT",String.Join(" · ",metric.Select(r=>r.title+" "+r.own.Value.ToString("0.##"))),Mint);
   Gap(rail,5);
   var rows=own.Where(r=>r.kind=="Aktion"&&new[]{"Ballgewinn","Ballverlust","Luftduell gewonnen","Luftduell verloren",
      "Tackling gewonnen","Tackling verloren","Ball festgehalten","Ball abgewehrt","Ball zur Seite gelenkt"}.Contains(r.detail)).ToArray();
   var people=rows.Where(r=>r.uid.HasValue&&!String.IsNullOrWhiteSpace(r.actor))
     .GroupBy(r=>r.uid.Value).OrderBy(g=>g.First().actor).ToArray();
   if(people.Length>0){
    var pp=DarkSelect(225,people.Select(p=>p.First().actor).ToArray(),0);rail.Children.Add(pp);Gap(rail,5);
    var evidence=Stack();rail.Children.Add(evidence);
    void Player(){
     evidence.Children.Clear();if(pp.SelectedIndex<0)return;
     var who=people[pp.SelectedIndex];
     var entries=who.GroupBy(r=>r.detail).OrderByDescending(g=>g.Count()).Select(g=>g.Key+": "+g.Count());
     Note(evidence,"AKTIONEN · "+who.First().actor,String.Join(" · ",entries)+
        "\nNur erfasste Aktionen. Ein verlorener Zweikampf ist kein belegter Gegentorfehler.",Sky);
    }
    pp.SelectionChanged+=(o,e)=>Player();Player();
   }else Note(rail,"SPIELERAKTIONEN","Keine eigenen Defensivaktionen eindeutig einem Spieler zugeordnet.",Gold);
   Note(rail,"LAUFWEGE & STELLUNGSSPIEL","Ohne durchgehende, zugeordnete Spielerpositionen zeigen Ereignisse weder falsch gelaufene Wege noch Pressing- oder Deckungsfehler.",Gold);
   return ScrollLeo(s);
  }

  static void AutomationProperties42(DependencyObject o,string name)=>System.Windows.Automation.AutomationProperties.SetName(o,name);
  public void TestDefense42(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

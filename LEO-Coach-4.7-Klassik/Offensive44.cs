using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 public partial class Board {
  static ActionRow[] FinishingShots44(MatchView match)=>Events42(match,false)
   .Where(s=>s.kind=="Schuss"&&!s.duplicate).ToArray();
  static bool FinishingXg44(ActionRow shot)=>shot.xg.HasValue&&shot.xg.Value>=0&&shot.xg.Value<=1;
  static bool FinishingBox44(ActionRow shot)=>Spot42(shot.start)&&shot.start[1]<=16.5/105&&Math.Abs(shot.start[0]-.5)<=20.16/68;
  static (int matched,int goals,double total,double delta) FinishingBasis44(ActionRow[] shots){
   var rows=shots.Where(FinishingXg44).ToArray();
   int goals=rows.Count(s=>s.goal);var xg=rows.Sum(s=>s.xg.Value);
   return (rows.Length,goals,xg,goals-xg);
  }
  static string FinishingLine44(ActionRow[] shots){
   var values=FinishingBasis44(shots);
   return values.matched==0?"Kein xG für diese Auswahl verfügbar.":
    values.goals+" Tore aus "+values.matched+" Abschlüssen mit xG / "+values.total.ToString("0.00")+
    " xG / "+values.delta.ToString("+0.00;-0.00;0.00")+" Tore minus xG";
  }
  UIElement OffensiveFinishing44(MatchView m,bool full=true){
   var s=Stack(); s.Children.Add(WolkeText("OFFENSIVE  /  ABSCHLUSSBILANZ",13,WolkeMint(),true));
   s.Children.Add(WolkeText("Chancenqualität und Verwertung",29,WolkeInk(),true));Gap(s,7);
   s.Children.Add(KiAnalysisButton45("offensive"));
   var all=FinishingShots44(m);
   Note(s,"BELEGT  /  "+m.name,m.day+" • "+m.gf+" eigene Tore laut Ergebnis • "+
        all.Length+" archivierte Abschlüsse • "+all.Count(x=>x.goal)+" davon Tore im Archiv. Ergebnis und Ereignisse bleiben getrennt.",Mint);
   var players=all.Where(r=>r.uid.HasValue&&!String.IsNullOrWhiteSpace(r.actor))
      .GroupBy(r=>r.uid.Value).OrderBy(g=>g.First().actor).ToArray();
   var tools=new WrapPanel();
   var picker=DarkSelect(255,new[]{"Alle Abschlussspieler"}.Concat(players.Select(g=>g.First().actor)).ToArray(),0);
   var zones=DarkSelect(225,new[]{"Alle Positionen","Im Strafraum","Außerhalb","Position nicht verfügbar"},0);
   tools.Children.Add(picker);tools.Children.Add(zones);s.Children.Add(tools);Gap(s,9);
   var card=Stack();s.Children.Add(card);
   void Draw(){
    card.Children.Clear();
    var shots=all.Where(r=>picker.SelectedIndex<=0||r.uid==players[picker.SelectedIndex-1].Key)
      .Where(r=>zones.SelectedIndex<=0||zones.SelectedIndex==1&&FinishingBox44(r)||
       zones.SelectedIndex==2&&Spot42(r.start)&&!FinishingBox44(r)||zones.SelectedIndex==3&&!Spot42(r.start)).ToArray();
    int known=shots.Count(FinishingXg44);
    int knownPosition=shots.Count(r=>Spot42(r.start));
    var heads=shots.Count(r=>r.subtype=="Kopf");var feet=shots.Count(r=>r.subtype=="Fuß");
    Note(card,known==0?"NICHT VERFÜGBAR  /  xG":"BERECHNET  /  NUR ABSCHLÜSSE MIT xG",FinishingLine44(shots)+
       "\n"+known+" von "+shots.Length+" Abschlüssen mit xG • "+shots.Count(q=>q.goal&&!FinishingXg44(q))+" Tore ohne xG nicht im Delta.",known==0?Gold:Lilac);
    if(knownPosition>0)card.Children.Add(new Viewbox{MaxHeight=full?670:410,
         Child=ScoringZones42(m,shots,true,Gold)});
    Note(card,knownPosition==0?"NICHT VERFÜGBAR  /  SCHUSSORTE":"BELEGT  /  SCHUSSORTE",
      knownPosition+" von "+shots.Length+" mit Ort. Ohne belegte Koordinate kein Punkt auf der Karte.",knownPosition==0?Gold:Sky);
    Note(card,"BELEGT  /  KONTAKTART","Kopf "+heads+" • Fuß "+feet+" • nicht verfügbar "+(shots.Length-heads-feet)+
      ". Abschlussart wird nicht aus der Position abgeleitet.",Mint);
    foreach(var group in shots.Where(r=>r.uid.HasValue&&!String.IsNullOrWhiteSpace(r.actor))
             .GroupBy(r=>r.uid.Value).OrderByDescending(g=>g.Count(FinishingXg44)).Take(6))
     Note(card,group.First().actor,FinishingLine44(group.ToArray())+" • "+group.Count()+" archivierte Abschlüsse.",Sky);
    Note(card,"EINORDNUNG","Das Delta beschreibt die Auswahl, kein 0–100-Score und kein Nachweis nachhaltiger Abschlussstärke.",Gold);
   }
   picker.SelectionChanged+=(o,e)=>Draw();zones.SelectionChanged+=(o,e)=>Draw();Draw();
   return ScrollLeo(s);
  }
  internal void TestOffense44(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
  static void TestOffensiveFinishing44(MatchView match){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

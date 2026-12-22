using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;

namespace Leo{
 public partial class Board {
  // Coarse archive minutes: exclude goal minute and never cross a half boundary.
  static int ResponseEnd42(ActionRow goal){
   int m=goal.minute??0;
   if(m<1||m>89||goal.added.GetValueOrDefault()>0)return 0;
   return Math.Min(m+10,m<45?44:m>45?89:45);
  }
  static ActionRow[] ResponseShots42(ActionRow[] rows,ActionRow goal){
   int m=goal.minute??0,end=ResponseEnd42(goal);
   return end<=m?Array.Empty<ActionRow>():rows.Where(q=>q.kind=="Schuss"&&q.minute>m&&q.minute<=end&&
       q.added.GetValueOrDefault()==0).OrderBy(q=>q.minute).ThenBy(q=>q.second).ToArray();
  }
  static bool HasResponse42(MatchView match)=>
   match.evidence42?.own?.coverage?.shots.HasValue==true&&match.evidence42?.other?.coverage?.shots.HasValue==true&&
   DefShots(match).Any(r=>r.goal&&ResponseEnd42(r)>r.minute.GetValueOrDefault());
  UIElement GoalResponse42(MatchView m){
   var s=Stack();s.Children.Add(WolkeText("DEFENSIVE  /  REAKTIONSFENSTER",13,Coral,true));
   s.Children.Add(WolkeText("Was kam nach dem Gegentor?",30,WolkeInk(),true));Gap(s,8);
   if(!HasResponse42(m)){
    Note(s,"FENSTER NICHT BELEGT","Es fehlen beidseitige Schussdaten oder eine eindeutige Gegentor-Minute innerhalb einer Halbzeit.",Gold);
    return ScrollLeo(s);
   }
   Note(s,"SO LIEST DU ES","Bis zu zehn nachfolgende Spielminuten innerhalb derselben Halbzeit. Die Minute des Gegentors und Nachspielzeit bleiben außen vor. Keine Aussage über die Ursache.",Lilac);
   foreach(var goal in DefShots(m).Where(r=>r.goal).OrderBy(r=>r.minute??999)){
    int end=ResponseEnd42(goal),start=goal.minute.GetValueOrDefault();
    var section=Stack();
    section.Children.Add(WolkeText(DefShot(goal),19,WolkeInk(),true));Gap(section,5);
    if(end<=start){
     section.Children.Add(WolkeText("Kein auswertbares Zeitfenster vor der Halbzeitgrenze.",13,WolkeDim()));
    }else{
     section.Children.Add(WolkeText("Minuten "+(start+1)+"–"+end+" im Archiv",13,WolkeDim()));Gap(section,7);
     var layout=SplitLeo(1,-10,1);section.Children.Add(layout);
     var own=ResponseShots42(Events42(m,false),goal);var other=ResponseShots42(DefShots(m),goal);
     for(int i=0;i<2;i++){
      var rows=i==0?own:other;var tone=i==0?Mint:Coral;var part=Stack();Add(layout,part,0,i*2);
      var known=rows.Where(r=>r.xg.HasValue).ToArray();
      string extra=known.Length>0?" · "+known.Sum(r=>r.xg.Value).ToString("0.00",German)+" xG aus "+known.Length+"/"+rows.Length:"";
      Note(part,(i==0?"EIGENE ANTWORT":"GEGNERISCHER DRUCK"),rows.Length+" archivierte Abschlüsse · "+rows.Count(r=>r.goal)+" Tore"+extra,tone);
      foreach(var shot in rows)part.Children.Add(WolkeText(DefShot(shot)+(shot.goal?" · TOR":""),13,tone));
     }
    }
    s.Children.Add(WolkeCard(section,14));Gap(s,8);
   }
   return ScrollLeo(s);
  }

  static string Kabinenzettel42(KaderReport42 data){
   if(data?.error!=null||data?.players==null)return "Kein verifizierter Kaderkatalog.";
   var p=data.players;var checks=WatchKader(p);
   var m=p.Where(q=>q.morale.HasValue).GroupBy(q=>q.morale).OrderByDescending(g=>g.Key);
   var lines=new System.Collections.Generic.List<string>{
    "LEO · KABINENZETTEL · Kaderstand "+data.day,
    "Spielermoral: "+(m.Any()?String.Join(", ",m.Select(g=>KMorale(g.First())+" "+g.Count())):"nicht belegt"),
    "⚑ Spielzeitgespräche prüfen: "+(checks.Length==0?"keine Hinweise nach LEO-Regel":
       String.Join(" / ",checks.Select(q=>q.name+" ("+KN(q.minutes)+" Ligaminuten, "+q.status+")"))),
    "Gesprächseinstieg: Passt die aktuelle Rolle? Falls mehr Einsatzzeit gewünscht ist, was ist realistisch?",
    "Keine belegten Beschwerden. Kabinenatmosphäre, Teamzusammenhalt und interne Gruppen nicht ausgelesen."
   };
   return String.Join(Environment.NewLine,lines);
  }
  UIElement KabinenzettelPanel42(KaderReport42 data){
   var s=Stack();s.Children.Add(WolkeText("KABINENZETTEL",14,WolkeMint(),true));Gap(s,6);
   s.Children.Add(WolkeText(Kabinenzettel42(data),15,WolkeInk()));Gap(s,8);
   var state=WolkeText("",12,WolkeDim());
   s.Children.Add(Btn("In die Zwischenablage",false,()=>{
    try{Clipboard.SetText(Kabinenzettel42(data));state.Text="Kopiert.";}
    catch(System.Runtime.InteropServices.ExternalException){state.Text="Zwischenablage beschäftigt. Noch einmal versuchen.";}
   }));s.Children.Add(state);
   return WolkeCard(s,14);
  }
  public void TestFinalExtras42(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

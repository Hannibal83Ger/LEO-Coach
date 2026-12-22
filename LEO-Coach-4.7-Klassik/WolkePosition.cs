using System;
using System.Linq;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;

namespace Leo{
 public partial class Board{
  string[] WolkePositionKeys(string raw){
   var p=(raw??"").Trim().ToUpperInvariant();
   if(p=="TW"||p=="GK")return new[]{"Paraden","Fanganteil","Gegentore","Pässe","Passquote"};
   if(p=="IV"||p=="RIV"||p=="LIV"||p=="DC")return new[]{"Tacklings","Luftduelle","Blocks","Klärungen","Progressive Pässe"};
   if(new[]{"AV","RV","LV","RFV","LFV","RAV","LAV","RWB","LWB","WB","DR","DL"}.Contains(p))return new[]{"Flanken","Flankenquote","Progressive Pässe","Ballgewinne","Tacklings","Laufdistanz"};
   if(p=="DM"||p=="ZDM")return new[]{"Ballgewinne","Abfangen","Passquote","Progressive Pässe","Laufdistanz"};
   if(p=="ZM"||p=="CM"||p=="MC"||p=="ZR"||p=="ZL")return new[]{"Pässe","Passquote","Progressive Pässe","Laufdistanz","Ballgewinne"};
   if(p=="OM"||p=="OMZ"||p=="AM"||p=="AMC")return new[]{"Schlüsselpässe","xA","Großchancen kreiert","Progressive Pässe","Vorlagen"};
   if(new[]{"LA","RA","LM","RM","LF","RF","AML","AMR","OML","OMR"}.Contains(p))return new[]{"Dribblings","Flanken","Flankenquote","Schlüsselpässe","Tore","Vorlagen"};
   if(new[]{"ST","STC","HS","LS","RS","CF"}.Contains(p))return new[]{"Tore","xG","Abschlüsse","Chancenverwertung","Vorlagen"};
   return new[]{"Minuten","Pässe","Tore","Vorlagen"};
  }
  UIElement WolkePositionCard(MatchView match,PlayerCard pl,bool big=false){
   var q=(WolkeReadClub()?.players??new WolkeClubPlayer[0]).FirstOrDefault(p=>p.uid==pl.uid);
   var plan=WolkePositionKeys(pl.position);
   var here=(match.events??new ActionRow[0]).Where(a=>a.uid==pl.uid).ToArray();
   double? observed(string type)=>here.Length==0?(double?)null:here.Count(z=>z.detail==type);
   var now=new Dictionary<string,double?>{["Minuten"]=pl.minutes,["Pässe"]=pl.passes,["Passquote"]=Rate(pl.completed,pl.passes),["Tore"]=pl.goals,
    ["Vorlagen"]=pl.assists,["xG"]=pl.xg,["Abschlüsse"]=pl.shots,["Chancenverwertung"]=Rate(pl.goals,pl.shots),
    ["Schlüsselpässe"]=pl.key_passes,["Flanken"]=pl.crosses,["Dribblings"]=observed("Dribbling"),
    ["Ballgewinne"]=observed("Ballgewinn"),
    ["Flankenquote"]=here.Any(x=>x.kind=="Flanke"&&x.completed.HasValue)?Rate(here.Count(x=>x.kind=="Flanke"&&x.completed==true),here.Count(x=>x.kind=="Flanke"&&x.completed.HasValue)):(double?)null};
   double? Season(string key){
    if(q==null)return null;
    switch(key){
     case "Minuten":return q.minutes;
     case "Tore":return q.goals;
     case "Vorlagen":return q.assists;
     case "Pässe":return q.passes_attempted;
     case "Passquote":return Rate(q.passes_completed,q.passes_attempted);
     case "Flanken":return q.crosses_attempted;
     case "Flankenquote":return Rate(q.crosses_completed,q.crosses_attempted);
     case "Ballgewinne":return q.possession_won;
     case "Abfangen":return q.interceptions;
     case "Laufdistanz":return q.distance_km;
     case "Progressive Pässe":return q.progressive_passes;
     case "Schlüsselpässe":return q.key_passes;
     case "xA":return q.expected_assists;
     case "Großchancen kreiert":return q.clear_cut_chances_created;
     case "xG":return q.expected_goals;
     case "Abschlüsse":return q.shots;
     case "Chancenverwertung":return Rate(q.goals,q.shots);
     case "Dribblings":return q.dribbles;
     case "Tacklings":return q.tackles_completed;
     case "Luftduelle":return q.headers_won;
     case "Blocks":return q.blocks;
     case "Klärungen":return q.clearances;
     case "Gegentore":return q.goals_allowed;
     case "Paraden":return q.saves_held.HasValue&&q.saves_parried.HasValue&&q.saves_tipped.HasValue?q.saves_held+q.saves_parried+q.saves_tipped:null;
     case "Fanganteil":return Rate(q.saves_held,Season("Paraden"));
     default:return null;
    }
   }
   string Render(double? v,string k)=>v.HasValue?v.Value.ToString("0.##",German)+(k.EndsWith("quote")||k=="Chancenverwertung"||k=="Fanganteil"?" %":k=="Laufdistanz"?" km":""):"—";
   var s=Stack();s.Children.Add(WolkeText("POSITIONSPROFIL  /  "+(pl.position??"POSITION OFFEN"),13,WolkeMint(),true));
   if(big)s.Children.Add(WolkeText(pl.name,27,WolkeInk(),true));
   s.Children.Add(WolkeText("Partie "+match.day+"  ·  Saisonstand "+(WolkeReadClub()?.date??"unbekannt"),12,WolkeDim()));Gap(s,8);
   foreach(string k in plan){
    now.TryGetValue(k,out double? one);
    var season=Season(k);
    if(!one.HasValue&&!season.HasValue)continue;
    var row=new DockPanel();var v=WolkeText(Render(one,k)+"   /   "+Render(season,k),15,one.HasValue?WolkeMint():WolkeDim(),true);
    DockPanel.SetDock(v,Dock.Right);row.Children.Add(v);row.Children.Add(WolkeText(k,15,WolkeInk()));
    row.ToolTip="Links: ausgewählte Partie. Rechts: letzte belegte Saison-Gesamtzeile. „—“ ist kein Nullwert. "+
      (k=="Fanganteil"?"Festgehaltene Paraden geteilt durch gehaltene + abgewehrte + zur Seite gelenkte Paraden.":k=="Luftduelle"?"Saisonwert: gewonnene Kopfballduelle.":"");
    row.Margin=new Thickness(0,0,0,5);s.Children.Add(row);
   }
   if(!big){Gap(s,6);s.Children.Add(Btn("Positionskarte anpinnen ↗",false,()=>Pin(pl.name+" · Position",()=>ScrollLeo(WolkePositionCard(match,pl,true)))));}
   return WolkeCard(s,14);
  }
  static double? Rate(double? a,double? b)=>a.HasValue&&b.HasValue&&b.Value>0?(double?)Math.Round(a.Value/b.Value*100,1):null;
 }
}

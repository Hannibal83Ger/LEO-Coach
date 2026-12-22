using System;
using System.IO;
using System.Linq;
using System.Globalization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Collections.Generic;

namespace Leo {
 [DataContract] public class WolkeClubData{
  [DataMember] public string date,manager,minute_scope,freshness,revision;
  [DataMember] public int? historical_rank;
  [DataMember] public WolkeLeagueTable league_table;
  [DataMember] public WolkeFacilities facility;
  [DataMember] public double? age,balance,renown;
  [DataMember] public WolkeClubPlayer[] players;
  [DataMember] public WolkeFixture[] future;
  [DataMember] public WolkeFinance[] finance;
 }
 [DataContract] public class WolkeLeagueTable{ [DataMember] public int? position,points,played,competition_id; [DataMember] public string competition; }
 [DataContract] public class WolkeFacilities{ [DataMember] public WolkeFacility academy_coaching,corporate_facilities,youth_recruitment; }
 [DataContract] public class WolkeFacility{ [DataMember] public int? raw; [DataMember] public WolkeFacilityLabel label; }
 [DataContract] public class WolkeFacilityLabel{ [DataMember] public int? code; [DataMember] public string label; }
 [DataContract] public class WolkeClubPlayer{
  [DataMember] public string name,positions,end;
  [DataMember] public double? age,wage,market,minutes,goals,assists,rating;
  [DataMember] public int suspensions,uid;
  [DataMember] public double? passes_attempted,passes_completed,crosses_attempted,crosses_completed,possession_won,interceptions,distance_km,progressive_passes,key_passes,expected_assists,clear_cut_chances_created,expected_goals,shots,dribbles,tackles_completed,headers_won,blocks,clearances,goals_allowed,saves_held,saves_parried,saves_tipped;
 }
 [DataContract] public class WolkeFixture{
  [DataMember] public string day,name,competition;
  [DataMember] public int competition_id;
  [DataMember] public int? season;
  [DataMember] public bool home;
  [DataMember] public bool? neutral;
 }
 [DataContract] public class WolkeFinance{
  [DataMember] public string month;
  [DataMember] public double? balance,transfer_budget_remaining,wage_budget_weekly,wage_payroll_weekly,total_income,total_expenditure;
 }
 public partial class Board {

  static CultureInfo German=>CultureInfo.GetCultureInfo("de-DE");
  WolkeClubData WolkeReadClub(){
   return model.club_info;
  }
  static string Money(double? v){
   if(!v.HasValue)return "nicht belegt";
   double q=v.Value;return Math.Abs(q)>=1e6?(q/1e6).ToString("0.##",German)+" Mio.":q.ToString("N0",German);
  }
  static string FixtureVenue(WolkeFixture f)=>f.neutral==true?"Neutral":f.home?"Heim":"Auswärts";
  static string FixtureName(WolkeFixture f)=>String.IsNullOrWhiteSpace(f.name)?"Gegner nicht belegt":f.name;
  UIElement WolkeHomeDetails(){
   var info=WolkeReadClub();LoadHub();
   var games=matches??new MatchView[0];var recent=games.OrderByDescending(g=>g.day).ToArray();
   var latest=recent.FirstOrDefault();
   var roster=info?.players??new WolkeClubPlayer[0];var money=info?.finance??new WolkeFinance[0];
   var forecast=(info?.future??new WolkeFixture[0]).Where(g=>String.CompareOrdinal(g.day,model.day)>=0 && !games.Any(m=>m.day==g.day&&String.Equals(m.name,g.name,StringComparison.OrdinalIgnoreCase))).ToArray();
   var urgent=roster.Where(p=>p.suspensions>0).ToArray();
   DateTime baseDate;DateTime.TryParseExact(info?.date,"yyyy-MM-dd",CultureInfo.InvariantCulture,DateTimeStyles.None,out baseDate);
   DateTime end;
   var expiring=roster.Where(p=>DateTime.TryParseExact(p.end,"yyyy-MM-dd",CultureInfo.InvariantCulture,DateTimeStyles.None,out end)&&baseDate!=DateTime.MinValue&&end>=baseDate&&end<=baseDate.AddMonths(6)).OrderBy(p=>p.end).ToArray();
   var s=Stack();var intro=Stack();
   intro.Children.Add(WolkeText("LEO COACH   /   KLUBZENTRALE",13,WolkeMint(),true));
   var coachTools=new WrapPanel();coachTools.Children.Add(KiMemoryButton45());
   coachTools.Children.Add(Btn("Nächster Gegner",true,OpenNextOpponent465));coachTools.Children.Add(Btn("Mannschaftskompass",true,()=>OpenTeamCompass46()));coachTools.Children.Add(CoachPlannerButton45());coachTools.Children.Add(CoachProfileButton45());coachTools.Children.Add(KiHistoryButton45());coachTools.Children.Add(CoachChatButton45());coachTools.Children.Add(Btn("Forschung (CPU)",false,()=>Pin("Taktikforschung – CPU",ResearchPanel46)));intro.Children.Add(coachTools);
   intro.Children.Add(WolkeText(model.club,42,WolkeInk(),true));Gap(intro,5);
   intro.Children.Add(WolkeText((info?.manager??"Trainer nicht belegt")+"   ·   Save "+model.day+
     (info==null?"":"   ·   Klubdaten "+info.date),16,WolkeDim()));
   var hero=WolkeCard(intro,23);
   hero.Background=new LinearGradientBrush(Color.FromRgb(52,23,89),Color.FromRgb(20,15,37),0);
   s.Children.Add(hero);Gap(s,16);
   var infoTiles=new WrapPanel();s.Children.Add(infoTiles);
   void Card(string title,string main,string meta,Func<UIElement> detail,Func<UIElement> mini=null){
    var tile=Stack();tile.Children.Add(WolkeText(title,13,WolkeMint(),true));Gap(tile,7);
    tile.Children.Add(WolkeText(main,25,WolkeInk(),true));Gap(tile,4);tile.Children.Add(WolkeText(meta,13,WolkeDim()));
    if(mini!=null){Gap(tile,12);tile.Children.Add(mini());}
    Gap(tile,12);
    tile.Children.Add(Btn("Details & Anpinnen ↗",false,()=>Pin(title+" · "+model.club,()=>{
     var big=Stack();big.Children.Add(WolkeText(title,13,WolkeMint(),true));big.Children.Add(WolkeText(main,26,WolkeInk(),true));
     big.Children.Add(WolkeText(meta,15,WolkeDim()));Gap(big,14);big.Children.Add(detail());return ScrollLeo(big);
    })));
    var shown=WolkeCard(tile,15);shown.MinHeight=172;shown.Width=320;shown.Margin=new Thickness(0,0,10,10);shown.ToolTip=meta;infoTiles.Children.Add(shown);
   }
   Func<UIElement> form=()=>{
    var x=new WrapPanel();
    foreach(var g in recent.Take(10).Reverse()){
     var b=WolkeText(g.gf>g.ga?"S":g.gf==g.ga?"U":"N",15,g.gf>g.ga?WolkeMint():g.gf==g.ga?Gold:Coral,true);
     b.ToolTip=g.day+"   "+g.gf+":"+g.ga+"   "+g.name;x.Children.Add(new Border{Background=C("#241B3D"),CornerRadius=new CornerRadius(6),Child=b,Padding=new Thickness(8,4,8,4),Margin=new Thickness(0,0,5,4)});
    }return x;
   };
   Card("LETZTES SPIEL",latest==null?"Kein Bericht":latest.gf+" : "+latest.ga+"  "+latest.name,
    latest==null?"Kein archiviertes Ergebnis":latest.day+"  ·  xG "+(latest.xg?.ToString("0.00",German)??"nicht belegt"),
    ()=>{var a=Stack();if(latest!=null){
      foreach(var z in (latest.metrics??new Metric[0]).Where(x=>x.own.HasValue).Take(12))Note(a,z.title,z.own.Value.ToString("0.##",German),Sky);
      a.Children.Add(Btn("Allgemeine Statistiken",true,()=>{matchIndex=Array.IndexOf(matches,latest);Insights(10);}));
     }return a;});
   var next=forecast.FirstOrDefault();int? until=null;
   if(next!=null&&DateTime.TryParseExact(next.day,"yyyy-MM-dd",CultureInfo.InvariantCulture,DateTimeStyles.None,out var fixture)&&DateTime.TryParseExact(model.day,"yyyy-MM-dd",CultureInfo.InvariantCulture,DateTimeStyles.None,out var snapshot))until=(fixture-snapshot).Days;
   Card("NÄCHSTER GEGNER",next==null?"Termin nicht belegt":FixtureName(next),
     next==null?"Kein offener Termin im Katalog":next.day+"  ·  "+FixtureVenue(next)+(until.HasValue?"  ·  "+until+" Tage":""),
     ()=>{var x=Stack();foreach(var z in forecast)Note(x,z.day+" · "+FixtureName(z),(z.competition??"Wettbewerbs-ID "+z.competition_id)+(" · "+FixtureVenue(z)),Sky);return x;});
   Card("FORMKURVE",recent.Length==0?"Nicht belegt":recent.Take(10).Count(z=>z.gf>z.ga)+" Siege",
    "Letzte "+recent.Take(10).Count()+" archivierte Ergebnisse",()=>{var x=Stack();foreach(var z in recent.Take(10))Note(x,z.gf+" : "+z.ga+"  "+z.name,z.day,Gold);return x;},form);
   Card("HANDLUNGSBEDARF",expiring.Length+" auslaufend",
     (info?.date??"Kein Katalog")+"  ·  Verträge nächste 6 Monate  ·  "+urgent.Length+" gespeicherte Sperren",
     ()=>{var x=Stack();foreach(var p in expiring)Note(x,p.name,"Vertragsende "+p.end,Gold);foreach(var p in urgent)Note(x,p.name,p.suspensions+" gespeicherte Sperreinträge",Coral);
      x.Children.Add(WolkeText("Verletzungen, Unzufriedenheit und Überlastung sind für diesen Stand nicht vollständig belegt.",14,WolkeDim()));return x;});
   var last=money.LastOrDefault();
   Func<UIElement> balances=()=>{
    var chart=new Canvas{Width=280,Height=66};var series=money.Where(z=>z.balance.HasValue).Reverse().Take(12).Reverse().ToArray();
    if(series.Length<2)return chart;
    var mn=series.Min(q=>q.balance.Value);var mx=series.Max(q=>q.balance.Value);var span=Math.Max(1,mx-mn);
    for(int i=1;i<series.Length;i++){
     double x0=8+264.0*(i-1)/(series.Length-1),x1=8+264.0*i/(series.Length-1);
     double y0=55-48*(series[i-1].balance.Value-mn)/span,y1=55-48*(series[i].balance.Value-mn)/span;
     Seg(chart,x0,y0,x1,y1,WolkeMint(),2);
     Oval(chart,x1-3,y1-3,6,6,WolkeMint(),null,0);
     chart.Children[chart.Children.Count-1].SetValue(FrameworkElement.ToolTipProperty,series[i].month+" · "+Money(series[i].balance));
    }
    return new Viewbox{Height=57,HorizontalAlignment=HorizontalAlignment.Stretch,Child=chart};
   };

   Card("FINANZEN",Money(info?.balance??last?.balance),"Kontostand · Save "+(info?.date??"nicht belegt")+" · Beträge in Save-Währung",
    ()=>{var x=Stack();if(last!=null){
      Note(x,"MONATSSTAND  /  "+last.month,"Transferbudget verbleibend: "+Money(last.transfer_budget_remaining)+
       "\nGehaltsbudget / Wochen-Ausgaben: "+Money(last.wage_budget_weekly)+" / "+Money(last.wage_payroll_weekly),Mint);
      foreach(var z in money.Reverse())Note(x,z.month,"Ein "+Money(z.total_income)+" · Aus "+Money(z.total_expenditure)+" · Saldo "+Money(z.balance),Sky);
     }return x;},balances);
   Card("KADER",roster.Length+" Spieler",info?.age.HasValue==true?"Ø "+info.age.Value.ToString("0.0",German)+" Jahre · Kaderstand "+info.date:"Kein Alterswert",
    ()=>{var x=Stack();double max=Math.Max(1,roster.Select(p=>p.minutes??0).DefaultIfEmpty().Max());
     foreach(var z in roster.OrderByDescending(p=>p.minutes??-1)){
      var line=Stack();line.Children.Add(WolkeText(z.name+"  ·  "+(z.positions??"—")+"  ·  "+F0(z.minutes)+" Min",14,WolkeInk(),true));
      var bar=new ProgressBar{Minimum=0,Maximum=max,Value=z.minutes??0,Height=7,Foreground=WolkeMint(),Background=WolkeEdge(),Margin=new Thickness(0,5,0,7)};
      bar.ToolTip="Tore "+F0(z.goals)+" · Vorlagen "+F0(z.assists)+" · Marktwert "+Money(z.market);line.Children.Add(bar);x.Children.Add(line);}
     x.Children.Add(WolkeText(info?.minute_scope??"Keine Minutenquelle",13,WolkeDim()));return x;});
   var priced=roster.Where(p=>p.market.HasValue).ToArray();
   Card("KADERWERT",priced.Length==0?"Nicht belegt":Money(priced.Sum(p=>p.market.Value)),priced.Length+" von "+roster.Length+" mit gespeichertem Marktwert",
    ()=>{var x=Stack();foreach(var z in priced.OrderByDescending(p=>p.market))Note(x,z.name,Money(z.market)+" · keiner geschätzten Ablöse gleichzusetzen",Sky);return x;});
   Card("VEREINSENTWICKLUNG",info?.renown.HasValue==true?"Reputation "+F0(info.renown):"Reputation nicht belegt","Vereinskatalog "+(info?.date??"nicht belegt"),
    ()=>WolkeText("Stadionauslastung, Vorstandszufriedenheit, Saisonziele und Entwicklung zur Vorsaison werden ohne bestätigte Vergleichsdaten nicht angezeigt.",16,WolkeDim()));
   Card("LEO-HINWEIS",expiring.Length>0?"Vertragsliste prüfen":urgent.Length>0?"Sperren prüfen":"Kein belegter Alarm",
    "Hinweis aus dem gespeicherten Stand, nicht aus Live-Daten",
    ()=>{var x=Stack();if(expiring.Length>0)Note(x,"ZUERST","Nächste Vertragsfrist: "+expiring[0].name+" am "+expiring[0].end,Gold);
     if(urgent.Length>0)Note(x,"VERFÜGBARKEIT",String.Join(", ",urgent.Select(p=>p.name)),Coral);
     return x;});
   infoTiles.SizeChanged+=(o,a)=>{var w=a.NewSize.Width;if(w>250)foreach(FrameworkElement t in infoTiles.Children)t.Width=Math.Max(230,Math.Floor(w/Math.Max(1,Math.Floor(w/290)))-10);};
   return ScrollLeo(s);
  }
 }
}

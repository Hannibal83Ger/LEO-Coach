using System;
using System.Linq;
using System.Globalization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Media;
using System.Windows.Shapes;
namespace Leo {
 public partial class Board {
  UIElement WolkeHome(){
   var info=WolkeReadClub(); LoadHub();
   var games=(matches??new MatchView[0]).Where(g=>g!=null&&String.CompareOrdinal(g.day,model.day)<=0).OrderByDescending(g=>g.day).ToArray();
   var latest=games.FirstOrDefault();
   var roster=info?.players??new WolkeClubPlayer[0];
   var finance=(info?.finance??new WolkeFinance[0]).OrderBy(f=>f.month).ToArray();
   var last=finance.LastOrDefault();
   var next=(info?.future??new WolkeFixture[0]).Where(f=>!String.IsNullOrWhiteSpace(f.day)&&String.CompareOrdinal(f.day,model.day)>=0&&!games.Any(g=>g.day==f.day&&String.Equals(g.name,f.name,StringComparison.OrdinalIgnoreCase))).OrderBy(f=>f.day).ToArray();
   var scorer=roster.Where(p=>p.goals.HasValue).OrderByDescending(p=>p.goals).FirstOrDefault();
   var assist=roster.Where(p=>p.assists.HasValue).OrderByDescending(p=>p.assists).FirstOrDefault();
   var rating=roster.Where(p=>p.rating.HasValue&&p.minutes.GetValueOrDefault()>0).OrderByDescending(p=>p.rating).FirstOrDefault();
   string available="Nicht belegt";
   string Facility(WolkeFacility f)=>f==null||f.label==null||String.IsNullOrWhiteSpace(f.label.label)?available:f.label.label+" · gespeicherte Stufe";
   string N(double? value,string format="0")=>value.HasValue?value.Value.ToString(format,German):"—";
   var s=Stack(); var banner=Stack();
   banner.Children.Add(WolkeText("V E R E I N S Z E N T R A L E   /   KARRIERE",12,WolkeMint(),true));
   banner.Children.Add(WolkeText(model.club??available,38,WolkeInk(),true));
   banner.Children.Add(WolkeText("Spielstand "+model.day+"  ·  Klubdaten "+(info?.date??available)+(info?.revision==model.revision?" (gleiche geprüfte Revision)":" (keine aktuelle Katalogquelle)")+"  ·  Live separat",14,WolkeDim()));
   var headlines=new UniformGrid{Columns=5,Margin=new Thickness(0,15,0,0)};
   void Head(string label,string name,string detail){
    var inner=Stack();inner.Children.Add(WolkeText(label,11,WolkeMint(),true));inner.Children.Add(WolkeText(name,21,WolkeInk(),true));inner.Children.Add(WolkeText(detail,12,WolkeDim()));
    var t=B(inner,C("#251B40"),9,12);t.Margin=new Thickness(0,0,6,0);headlines.Children.Add(t);
   }
   Head("LETZTER ARCHIVBERICHT",latest==null?available:latest.gf+" : "+latest.ga+"  "+latest.name,latest==null?"—":latest.day+"  •  "+(latest.competition??"Wettbewerb offen"));
   Head("NÄCHSTE PARTIE",next.Length==0?available:FixtureName(next[0]),next.Length==0?"—":next[0].day+"  •  "+FixtureVenue(next[0]));
   Head("TORJÄGER*",scorer?.name??available,scorer==null?"—":N(scorer.goals)+" Tore");
   Head("VORLAGEN*",assist?.name??available,assist==null?"—":N(assist.assists)+" Vorlagen");
   Head("BESTE NOTE*",rating?.name??available,rating==null?"—":N(rating.rating,"0.00")+"  •  "+N(rating.minutes)+" Min.");
   banner.Children.Add(headlines);
   banner.Children.Add(WolkeText("* Gespeicherter Kader-Leistungsstand: "+(info?.minute_scope??"Wettbewerbsabdeckung nicht belegt"),12,WolkeDim()));
   var hero=WolkeCard(banner,22);hero.Background=new LinearGradientBrush(Color.FromRgb(57,25,90),Color.FromRgb(20,15,37),0);s.Children.Add(hero);Gap(s,10);
   var tools=new WrapPanel();
   tools.Children.Add(Btn("Nächster Gegner",true,OpenNextOpponent465));
   tools.Children.Add(Btn("Mannschaftskompass",true,()=>OpenTeamCompass46()));
   tools.Children.Add(CoachPlannerButton45());tools.Children.Add(CoachProfileButton45());tools.Children.Add(KiHistoryButton45());tools.Children.Add(CoachChatButton45());tools.Children.Add(KiMemoryButton45());
   tools.Children.Add(Btn("Forschung (CPU)",false,()=>Pin("Taktikforschung - CPU",ResearchPanel46)));
   tools.Children.Add(Btn("Weitere Klubdetails ↗",false,()=>Pin("Klubdetails – "+model.club,WolkeHomeDetails)));
   s.Children.Add(tools);Gap(s,10);
   var board=new UniformGrid{Columns=4};
   s.Children.Add(board);
   board.SizeChanged+=(o,e)=>{int cols=e.NewSize.Width>=1240?4:e.NewSize.Width>=680?2:1;if(board.Columns!=cols){board.Columns=cols;headlines.Columns=cols==1?1:cols==2?2:5;}};
   StackPanel Column(string title,string subtitle){
    var col=Stack();col.Margin=new Thickness(0,0,10,0);col.Children.Add(WolkeText(title,19,WolkeInk(),true));col.Children.Add(WolkeText(subtitle,11,WolkeDim()));Gap(col,10);board.Children.Add(col);return col;
   }
   StackPanel Card(StackPanel col,string title){
    var box=Stack();box.Children.Add(WolkeText(title,13,WolkeMint(),true));Gap(box,9);var card=WolkeCard(box,13);card.Margin=new Thickness(0,0,0,9);col.Children.Add(card);return box;
   }
   void Row(StackPanel p,string label,string value){
    var row=new Grid{Margin=new Thickness(0,2,0,3)};
    row.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(5,GridUnitType.Star)});row.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(4,GridUnitType.Star)});
    var l=WolkeText(label,12,WolkeDim());var v=WolkeText(value,13,WolkeInk(),true);v.TextAlignment=TextAlignment.Right;Add(row,l,0);Add(row,v,0,1);p.Children.Add(row);
   }
   var club=Column("01   VEREIN","Profil • Spielplan • Form");
   var profile=Card(club,"VEREINSDATEN");
   Row(profile,"Verein",model.club??available);Row(profile,"Wettbewerb (letztes Archivspiel)",latest?.competition??available);Row(profile,"Aktueller Tabellenplatz",info?.league_table?.position?.ToString()??available);Row(profile,"Punkte / Spiele",info?.league_table!=null?N(info.league_table.points)+" / "+N(info.league_table.played):available);Row(profile,"Historischer Rang (Katalog)",info?.historical_rank?.ToString()??available);
   Row(profile,"Reputation",N(info?.renown));profile.Children.Add(ClubFactsPanel48());Row(profile,"Nachwuchstraining",Facility(info?.facility?.academy_coaching));Row(profile,"Nachwuchsrekrutierung",Facility(info?.facility?.youth_recruitment));Row(profile,"Vereinseinrichtungen",Facility(info?.facility?.corporate_facilities));Row(profile,"Titel / Rivalen",available);
   profile.Children.Add(WolkeText("Nur verifizierte Stammdaten; fehlende Vereinswerte sind nicht geschätzt.",11,WolkeDim()));
   var schedule=Card(club,"NÄCHSTE TERMINE");
   foreach(var f in next.Take(7))Row(schedule,f.day+" · "+FixtureName(f),FixtureVenue(f));
   if(next.Length==0)schedule.Children.Add(WolkeText(available,14,WolkeDim()));
   var form=Card(club,"LETZTE ARCHIVSPIELE");
   foreach(var g in games.Take(7))Row(form,g.day+" · "+g.name,g.gf+":"+g.ga);
   if(latest==null)form.Children.Add(WolkeText(available,14,WolkeDim()));
   if(latest!=null)form.Children.Add(Btn("Letzten Bericht öffnen",false,()=>{matchIndex=Array.IndexOf(matches,latest);Insights(10);}));
   var squad=Column("02   MANNSCHAFT","Aufstellung • Kaderqualität");
   var lineup=Card(squad,"GESPEICHERTE AUFSTELLUNG");
   var selected=(model.tactics!=null&&marked>=0&&marked<model.tactics.Length)?model.tactics[marked]:null;
   var spots=selected?.mb??new Spot[0];
   if(selected!=null&&spots.Count(p=>p.x.HasValue&&p.y.HasValue)==11){
    var field=new Canvas{Width=440,Height=510,Background=C("#173C36"),ClipToBounds=true};
    var outline=new Rectangle{Width=414,Height=484,Stroke=C("#7DAA95"),StrokeThickness=1};Canvas.SetLeft(outline,13);Canvas.SetTop(outline,13);field.Children.Add(outline);
    Seg(field,13,255,427,255,C("#7DAA95"),1);Oval(field,180,215,80,80,null,C("#7DAA95"),1);
    foreach(var q in spots.Where(p=>p.x.HasValue&&p.y.HasValue)){
      var uid=(q.identity>0&&model.xi_uid!=null&&q.identity<=model.xi_uid.Length)?model.xi_uid[q.identity-1]:0;
      var p=uid>0?roster.FirstOrDefault(z=>z.uid==uid):null;var who=p?.name??q.starter??q.pos??"Offen";
      var marker=Stack();var text=WolkeText(who,14,WolkeInk(),true);text.TextWrapping=TextWrapping.NoWrap;text.TextTrimming=TextTrimming.CharacterEllipsis;text.TextAlignment=TextAlignment.Center;
      marker.Children.Add(text);var pos=WolkeText((q.provisional?"? ":"")+(q.pos??"—"),11,WolkeMint());pos.TextAlignment=TextAlignment.Center;marker.Children.Add(pos);
      var tag=B(marker,C("#16243C"),6,4);tag.Width=102;tag.ToolTip=who+" · UID "+(uid>0?uid.ToString():"nicht belegt")+" · "+(q.role??"Rolle nicht belegt");
      Canvas.SetLeft(tag,Math.Max(3,Math.Min(335,14+q.x.Value*412-51)));Canvas.SetTop(tag,Math.Max(3,Math.Min(456,22+q.y.Value*456-20)));field.Children.Add(tag);
    }
    lineup.Children.Add(new Viewbox{Height=315,Child=field,Stretch=Stretch.Uniform});lineup.Children.Add(WolkeText(selected.name+" · mit Ball, lokal markiert",12,WolkeDim()));
   }else{
    lineup.Children.Add(WolkeText("Keine vollständig belegte, lokal markierte Taktik; gespeicherte Startelf:",12,WolkeDim()));
    foreach(var who in (model.xi??new string[0]))lineup.Children.Add(WolkeText(who,13,WolkeInk()));
   }
   var table=Card(squad,"KADER · "+roster.Length+" SPIELER");
   Row(table,"Durchschnittsalter",N(info?.age,"0.0"));
   foreach(var p in roster.OrderByDescending(x=>x.minutes??-1).Take(13))Row(table,p.name??"Unbekannt",(p.positions??"—")+" · "+N(p.rating,"0.00"));
   if(roster.Length>13)table.Children.Add(WolkeText("Weitere "+(roster.Length-13)+" im Kaderdetail.",12,WolkeDim()));
   var staff=Column("03   SPORTLICHE LEITUNG","Trainer • Schlüsselspieler • Entwicklung");
   var coach=Card(staff,"TRAINER");
   Row(coach,"Trainer",info?.manager??available);Row(coach,"Archivspiele",games.Length.ToString());Row(coach,"Siege / Remis / Niederlagen",games.Count(g=>g.gf>g.ga)+" / "+games.Count(g=>g.gf==g.ga)+" / "+games.Count(g=>g.gf<g.ga));
   Row(coach,"Siegquote im Archiv",games.Length==0?"—":(100.0*games.Count(g=>g.gf>g.ga)/games.Length).ToString("0.0",German)+" %");
   coach.Children.Add(WolkeText("Archivstichprobe, keine vollständige Trainerkarriere.",11,WolkeDim()));
   var key=Card(staff,"SCHLÜSSELFIGUREN");
   key.Children.Add(ClubFiguresPanel48());
   Row(key,"Meiste Spielminuten",roster.Any(p=>p.minutes.HasValue)?roster.OrderByDescending(p=>p.minutes??-1).First().name:available);
   var demands=Card(staff,"HANDLUNGSBEDARF");
   DateTime baseDate;DateTime.TryParseExact(info?.date,"yyyy-MM-dd",CultureInfo.InvariantCulture,DateTimeStyles.None,out baseDate);
   var expiring=roster.Where(p=>DateTime.TryParseExact(p.end,"yyyy-MM-dd",CultureInfo.InvariantCulture,DateTimeStyles.None,out var end)&&baseDate!=DateTime.MinValue&&end>=baseDate&&end<=baseDate.AddMonths(6)).OrderBy(p=>p.end).ToArray();
   Row(demands,"Verträge ≤ 6 Monate",baseDate==DateTime.MinValue?available:expiring.Length.ToString());
   foreach(var p in expiring.Take(5))Row(demands,p.name,p.end);
   Row(demands,"Gespeicherte Sperren",roster.Length==0?available:roster.Count(p=>p.suspensions>0).ToString());
   var finances=Column("04   FINANZEN","Budget • Entwicklung • Transferlage");
   var cash=Card(finances,"FINANZÜBERSICHT");
   cash.Children.Add(WolkeText(Money(info?.balance??last?.balance),26,WolkeInk(),true));cash.Children.Add(WolkeText("Kontostand · Save-Währung",12,WolkeDim()));Gap(cash,6);
   Row(cash,"Transferbudget",Money(last?.transfer_budget_remaining));Row(cash,"Gehaltsbudget / Woche",Money(last?.wage_budget_weekly));Row(cash,"Gehälter / Woche",Money(last?.wage_payroll_weekly));
   Row(cash,"Finanzmonat",last?.month??available);
   var trend=Card(finances,"KONTOENTWICKLUNG");
   var series=finance.Where(f=>f.balance.HasValue).Reverse().Take(8).Reverse().ToArray();
   if(series.Length>=2){
    var trendline=new Canvas{Width=270,Height=75};double min=series.Min(f=>f.balance.Value),diff=Math.Max(1,series.Max(f=>f.balance.Value)-min);
    for(int i=1;i<series.Length;i++)Seg(trendline,10+250.0*(i-1)/(series.Length-1),65-50*(series[i-1].balance.Value-min)/diff,10+250.0*i/(series.Length-1),65-50*(series[i].balance.Value-min)/diff,WolkeMint(),2);
    trend.Children.Add(new Viewbox{Height=70,Child=trendline});Row(trend,series.First().month,Money(series.First().balance));Row(trend,series.Last().month,Money(series.Last().balance));
   }else trend.Children.Add(WolkeText("Kein belegter Vergleichszeitraum.",12,WolkeDim()));
   var transfers=Card(finances,"TRANSFERÜBERSICHT");
   var prices=roster.Where(p=>p.market.HasValue).ToArray();
   Row(transfers,"Kaderwert (erfasste Spieler)",prices.Length==0?available:Money(prices.Sum(p=>p.market.Value)));Row(transfers,"Wertabdeckung",prices.Length+" / "+roster.Length);
   Row(transfers,"Verpflichtungen / Abgänge",available);transfers.Children.Add(WolkeText("Marktwert ist keine Ablöse. Transferhistorie hier nicht verifiziert.",11,WolkeDim()));
   return ScrollLeo(s);
  }
 }
}
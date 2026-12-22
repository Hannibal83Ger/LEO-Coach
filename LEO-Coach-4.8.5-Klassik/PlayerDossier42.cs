
using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Diagnostics;
using System.Collections.Generic;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
using Path=System.IO.Path;
namespace Leo {
 [DataContract] public class Dossier42 {
  [DataMember] public string error,day,reader,name,club,birth_date,positions,contract_start,contract_end,squad_status;
  [DataMember] public double? age,height_cm,left_foot,right_foot,ability,potential,wage,market,suspensions;
  [DataMember] public Dictionary<string,int> attrs;
  [DataMember] public DossierTrait42[] traits;
  [DataMember] public AbilityCompassScore46[] compass;
  [DataMember] public DossierSeason42[] season,history;
 }
 [DataContract] public class DossierTrait42 {
  [DataMember] public int? code;
  [DataMember] public string name;
 }
 [DataContract] public class DossierSeason42 {
  [DataMember] public string label,club_name,kind;
  [DataMember] public int? season_year;
  [DataMember] public double? starts,substitute_appearances,minutes,average_rating,player_of_the_match,goals,assists,expected_goals,non_penalty_expected_goals,expected_assists,shots,shots_on_target,penalties_taken,penalties_scored,key_passes,clear_cut_chances_created,progressive_passes,passes_attempted,passes_completed,crosses_attempted,crosses_completed,dribbles,offsides,distance_km,high_intensity_sprints,possession_won,possession_lost,blocks,shots_blocked,clearances,interceptions,aerial_challenges_attempted,headers_won,key_headers,tackles_attempted,tackles_completed,key_tackles,fouls_made,fouls_against,yellow_cards,red_cards,mistakes_leading_to_goal,clean_sheets,goals_allowed,saves_held,saves_parried,saves_tipped,shots_on_target_faced;
 }
 public partial class Board {
  readonly Dictionary<string,Task<Dossier42>> dossierCache42=new Dictionary<string,Task<Dossier42>>();
  static Dossier42 FetchDossier42(int uid) {
   try {
    var b=Start.Backend();var p=Path.Combine(Start.AppRoot,"player_dossier42.py");
    var args="-B -X utf8 \""+p+"\" \""+Path.Combine(b,"Daten")+"\" "+uid.ToString(System.Globalization.CultureInfo.InvariantCulture);
    var cfg=new ProcessStartInfo(Path.Combine(b,@"Programm\runtime\python.exe"),args){
      UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,
      RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8};
    using(var proc=Process.Start(cfg)){
     var stdout=proc.StandardOutput.ReadToEndAsync();var stderr=proc.StandardError.ReadToEndAsync();
     if(!proc.WaitForExit(6000)){proc.Kill();return new Dossier42{error="Der lokale Katalog antwortet nicht."};}
     if(proc.ExitCode!=0)return new Dossier42{error="Der lokale Katalog konnte nicht gelesen werden."};
     using(var mem=new MemoryStream(Encoding.UTF8.GetBytes(stdout.Result)))
       return (Dossier42)new DataContractJsonSerializer(typeof(Dossier42),new DataContractJsonSerializerSettings{UseSimpleDictionaryFormat=true}).ReadObject(mem);
    }
   }catch(Exception){return new Dossier42{error="Spielerkatalog nicht erreichbar."};}
  }
  UIElement PlayerDossier42(MatchView match,PlayerCard pl,bool big=false){
   var s=Stack();s.Children.Add(WolkeText("SPIELERDOSSIER   /   SAISON & KARRIERE",12,WolkeMint(),true));
   if(big)s.Children.Add(WolkeText(pl.name,29,WolkeInk(),true));
   s.Children.Add(PlayerDevelopmentButton45(pl.uid));s.Children.Add(Btn("Soll-Ist-Kompass",false,()=>OpenSollCompass46(pl.uid)));
   var host=Stack();s.Children.Add(host);Gap(s,7);
   if(!big)s.Children.Add(Btn("Dossier groß öffnen & anpinnen",false,()=>Pin(pl.name+"  /  Dossier",()=>ScrollLeo(PlayerDossier42(match,pl,true)))));
   host.Children.Add(WolkeText("Prüfe den lokalen Katalog für diesen Spieler.",13,WolkeDim()));
   bool rendered=false;
   s.Loaded+=async (sender,e)=>{
    if(rendered)return;
    rendered=true;
    string key=(model.revision??model.day)+"|"+pl.uid;
    if(!dossierCache42.TryGetValue(key,out var work)){
     if(dossierCache42.Count>=64)dossierCache42.Clear();
     work=Task.Run(()=>FetchDossier42(pl.uid));dossierCache42[key]=work;
    }
    var day=await work;
    host.Children.Clear();
    if(day==null||day.error!=null){dossierCache42.Remove(key);Note(host,"SAISON & KARRIERE",day?.error??"Nicht belegt.",Gold);return;}
    DossierDetails42(host,day,big);
   };
   return WolkeCard(s,14);
  }
  static string F42(double? n)=>n.HasValue?n.Value.ToString("0.##",German):"–";
  static double? Per9042(double? n,double? min)=>n.HasValue&&min.GetValueOrDefault()>0?n.Value*90/min.Value:(double?)null;
  internal void TestPlayerDossier42(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
  void DossierDetails42(StackPanel host,Dossier42 d,bool big) {
   Gap(host,8);
   host.Children.Add(WolkeText("Katalogstand "+d.day+"  ·  "+d.reader+"  /  getrennt vom Spielbericht",13,WolkeDim()));
   var summary=d.club+"   ·   "+(d.positions??"Position offen")+"   ·   "+F42(d.age)+" Jahre   ·   "+F42(d.height_cm)+" cm";
   var cards=new WrapPanel{Margin=new Thickness(0,8,0,8)};
   void Fact(string title,string body) {
    var p=Stack();p.Children.Add(WolkeText(title,11,WolkeDim(),true));p.Children.Add(WolkeText(body,16,WolkeInk(),true));
    var card=WolkeCard(p,10);card.Margin=new Thickness(0,0,7,5);cards.Children.Add(card);
   }
   host.Children.Add(WolkeText(summary,16,WolkeInk(),true));
   Fact("MARKTWERT IM SAVE",Money(d.market));
   Fact("VERTRAGSENDE",d.contract_end??"Nicht belegt");
   Fact("GEHALT / WOCHE",Money(d.wage));
   Fact("CA / PA · KEINE FM-STERNE",F42(d.ability)+" / "+F42(d.potential));
   Fact("FUSS · LINKS / RECHTS",F42(d.left_foot)+" / "+F42(d.right_foot));
   if(d.suspensions.HasValue)Fact("GESPEICHERTE SPERREINTRÄGE",F42(d.suspensions));
   host.Children.Add(cards);
   host.Children.Add(Compass46(d,false));
   var pane=Stack();var nav=new WrapPanel();host.Children.Add(nav);host.Children.Add(pane);
   int view=0,comp=0;
   string[] labels={"Wettbewerbswerte","Profil & Attribute","Karriere"};
   void DrawTab(){
    nav.Children.Clear();
    for(int i=0;i<labels.Length;i++){int j=i;nav.Children.Add(Btn(labels[i],i==view,()=>{view=j;DrawTab();}));}
    pane.Children.Clear();Gap(pane,10);
    if(view==0)SeasonDossier42(pane,d,comp,index=>{comp=index;DrawTab();});
    else if(view==1)AttributeDossier42(pane,d,big);
    else HistoryDossier42(pane,d);
   }
   DrawTab();
  }
  void SeasonDossier42(StackPanel p,Dossier42 doc,int selected,Action<int> select){
   var rows=doc.season??Array.Empty<DossierSeason42>();
   if(rows.Length==0){Note(p,"SAISON","Keine Saisonzeile belegt.",Gold);return;}
   int i=Math.Min(selected,rows.Length-1);
   var labels=new[]{"Wettbewerbsart · Team","Start + Einw.","Tore","Vorlagen","xG","xA","Pass %","Ø Note"};
   var data=rows.Select(z=>new[]{z.label+(string.IsNullOrEmpty(z.club_name)?"":" · "+z.club_name),
      F42(z.starts)+" + "+F42(z.substitute_appearances),F42(z.goals),F42(z.assists),F42(z.expected_goals),F42(z.expected_assists),F42(Rate(z.passes_completed,z.passes_attempted)),F42(z.average_rating)}).ToArray();
   p.Children.Add(DossierTable42(labels,data,i,select));
   Gap(p,8);
   var x=rows[i];var group=new WrapPanel();
   string Shows(string label,double? total,double? per90=null)=>label+"  "+F42(total)+(per90.HasValue?"  ·  "+F42(per90)+"/90":"");
   void Card(string label,params string[] lines){
    var t=Stack();t.Children.Add(WolkeText(label,13,WolkeMint(),true));Gap(t,5);
    foreach(var l in lines)t.Children.Add(WolkeText(l,14,WolkeInk()));
    var b=WolkeCard(t,12);b.Margin=new Thickness(0,0,7,7);group.Children.Add(b);
   }
   var m=x.minutes;
   Card("ABSCHLUSS",Shows("Tore",x.goals,Per9042(x.goals,m)),Shows("xG",x.expected_goals,Per9042(x.expected_goals,m)),
      Shows("xG ohne Elfmeter",x.non_penalty_expected_goals,Per9042(x.non_penalty_expected_goals,m)),
      Shows("Schüsse",x.shots,Per9042(x.shots,m))+"  ·  aufs Tor "+F42(x.shots_on_target),
      "Elfmeter "+F42(x.penalties_scored)+" / "+F42(x.penalties_taken));
   Card("KREATIVITÄT & AUFBAU",Shows("xA",x.expected_assists,Per9042(x.expected_assists,m)),
     Shows("Entscheidende Pässe",x.key_passes,Per9042(x.key_passes,m)),
     Shows("Progressive Pässe",x.progressive_passes,Per9042(x.progressive_passes,m)),
     Shows("Großchancen kreiert",x.clear_cut_chances_created),"Passquote "+F42(Rate(x.passes_completed,x.passes_attempted))+" %",
     "Flanken angekommen "+F42(x.crosses_completed)+" / "+F42(x.crosses_attempted));
   Card("BALLGEWINN & DUELLE",Shows("Gewonnene Kopfbälle",x.headers_won,Per9042(x.headers_won,m)),
     Shows("Tacklings gewonnen",x.tackles_completed,Per9042(x.tackles_completed,m)),
     Shows("Abgefangen",x.interceptions,Per9042(x.interceptions,m)),Shows("Klärungen",x.clearances),
     Shows("Ballgewinne",x.possession_won,Per9042(x.possession_won,m)),
     Shows("Ballverluste",x.possession_lost,Per9042(x.possession_lost,m)),Shows("Fehler mit Torfolge",x.mistakes_leading_to_goal));
   Card("EINSATZ & BELASTUNG",Shows("Minuten",m),Shows("Spieler des Spiels",x.player_of_the_match),
     Shows("Sprints",x.high_intensity_sprints,Per9042(x.high_intensity_sprints,m)),
     Shows("Distanz in km",x.distance_km,Per9042(x.distance_km,m)),
     Shows("Dribblings",x.dribbles,Per9042(x.dribbles,m)),Shows("Abseits",x.offsides),
     "Karten  "+F42(x.yellow_cards)+" gelb / "+F42(x.red_cards)+" rot");
   if(x.saves_held.HasValue||x.saves_tipped.HasValue||x.saves_parried.HasValue||x.shots_on_target_faced.HasValue)
    Card("TORWART",Shows("Gegentore",x.goals_allowed),Shows("Schüsse aufs eigene Tor",x.shots_on_target_faced),
     Shows("Festgehalten",x.saves_held),Shows("Abgewehrt",x.saves_parried),Shows("Abgelenkt",x.saves_tipped),Shows("Zu null",x.clean_sheets));
   p.Children.Add(group);
   p.Children.Add(WolkeText("Liga/Pokal sind gespeicherte Wettbewerbsarten, keine erratenen Wettbewerbsnamen. Gesamtzeilen überschneiden sich mit Teilzeilen. „–“ ist nicht null.",12,WolkeDim()));
  }
  UIElement DossierTable42(string[] headers,string[][] rows,int selected=-1,Action<int> change=null){
   var table=Stack();
   var weights=headers.Select((h,i)=>i==0?2.45:1.0).ToArray();
   var hdr=SplitLeo(weights);
   for(int i=0;i<headers.Length;i++)Add(hdr,WolkeText(headers[i],10,WolkeDim(),true),0,i);
   hdr.Margin=new Thickness(9,3,7,5);table.Children.Add(hdr);
   for(int j=0;j<rows.Length;j++){
    int k=j;var line=SplitLeo(weights);
    for(int i=0;i<headers.Length;i++)Add(line,WolkeText(rows[j][i]??"–",12,selected==j?WolkeMint():WolkeInk(),i==0),0,i);
    if(change==null){table.Children.Add(WolkeCard(line,7));continue;}
    var btn=Btn("",selected==j,()=>change(k));btn.Content=line;btn.HorizontalContentAlignment=HorizontalAlignment.Stretch;btn.Margin=new Thickness(0,0,0,3);
    btn.ToolTip="Details für "+rows[j][0];table.Children.Add(btn);
   }
   return table;
  }
  Tuple<string,string>[] AttributeKeys42(params string[] axes)=>axes.Select(axis=>{
    var a=axis.Split('|');return Tuple.Create(a[0],a[1]);}).ToArray();
  void AttributeDossier42(StackPanel p,Dossier42 d,bool big){
   if(d.attrs==null||d.attrs.Count==0){Note(p,"ATTRIBUTE","Keine bestätigten Werte in dieser Quelle.",Gold);return;}
   var raw=d.positions??"";
   var axis=raw.Contains("GK")?AttributeKeys42("reflexes|Reflexe","handling|Halten","one_on_ones|Eins gegen eins","aerial_reach|Luftraum","passing|Passen","communication|Kommunikation"):
             raw.Contains("ST")?AttributeKeys42("finishing|Abschluss","off_the_ball|Ohne Ball","anticipation|Antizipation","heading|Kopfball","pace|Tempo","composure|Nervenstärke"):
             raw.Contains("DC")?AttributeKeys42("positioning|Stellungsspiel","tackling|Tackling","heading|Kopfball","strength|Kraft","passing|Passen","anticipation|Antizipation"):
             AttributeKeys42("passing|Passen","vision|Übersicht","first_touch|Ballannahme","decisions|Entscheidungen","work_rate|Einsatzfreude","stamina|Ausdauer");
   var chart=new Canvas{Width=410,Height=350};var legend=Stack();
   double cx=205,cy=167;
   Point At(double angle,double r)=>new Point(cx+r*Math.Cos(angle),cy+r*Math.Sin(angle));
   foreach(int r in new[]{30,60,90,120})Oval(chart,cx-r,cy-r,r*2,r*2,null,Line,1);
   var brushes=new[]{WolkeMint(),Sky,Lilac,Gold,Coral,Ice};
   for(int i=0;i<axis.Length;i++){
    var def=axis[i];double a=2*Math.PI*i/axis.Length-Math.PI/2;
    var ink=brushes[i];var brush=ink;var show=d.attrs.TryGetValue(def.Item1,out int value);
    if(show){
     var wedge=new Polygon{Fill=brush,Opacity=.81,ToolTip=def.Item2+" "+value+" / 20"};wedge.Points.Add(At(a,11));
     for(int j=-12;j<=12;j++)wedge.Points.Add(At(a+j*.036,value*6));
     chart.Children.Add(wedge);
    }
    var pt=At(a,139);var tag=WolkeText((i+1).ToString(),14,show?ink:WolkeDim(),true);
    Canvas.SetLeft(tag,pt.X-4);Canvas.SetTop(tag,pt.Y-10);chart.Children.Add(tag);
    legend.Children.Add(WolkeText((i+1)+"   "+def.Item2+"   "+(show?value.ToString():"–"),15,show?ink:WolkeDim(),true));Gap(legend,7);
   }
   var center=WolkeText("20",12,WolkeDim(),true);Canvas.SetLeft(center,197);Canvas.SetTop(center,34);chart.Children.Add(center);
   var split=SplitLeo(1.3,1);Add(split,new Viewbox{Child=chart,MaxHeight=big?350:270},0);Add(split,legend,0,1);
   p.Children.Add(WolkeText("POSITIONSPROFIL  /  FM-ATTRIBUTSKALA 1–20",13,WolkeMint(),true));p.Children.Add(split);
   Gap(p,5);
   var groups=new[]{
    new[]{"Technisch","finishing|Abschluss","first_touch|Ballannahme","crossing|Flanken","heading|Kopfball","dribbling|Dribbling","passing|Passen","technique|Technik","tackling|Tackling","marking|Deckung","long_shots|Weitschüsse","corners|Ecken","free_kick_taking|Freistöße","penalty_taking|Elfmeter","long_throws|Weite Einwürfe"},
    new[]{"Mental","anticipation|Antizipation","composure|Nervenstärke","concentration|Konzentration","decisions|Entscheidungen","determination|Zielstrebigkeit","off_the_ball|Ohne Ball","positioning|Stellungsspiel","teamwork|Teamwork","vision|Übersicht","work_rate|Einsatzfreude","aggression|Aggressivität","bravery|Mut","leadership|Führungsstärke","flair|Kreativität"},
    new[]{"Athletisch","acceleration|Antritt","pace|Schnelligkeit","agility|Beweglichkeit","balance|Balance","jumping_reach|Sprunghöhe","natural_fitness|Grundfitness","stamina|Ausdauer","strength|Kraft"},
    new[]{"Torwart","handling|Halten","reflexes|Reflexe","aerial_reach|Luftraum","command_of_area|Strafraumbeherrschung","communication|Kommunikation","one_on_ones|Eins gegen eins","rushing_out|Herauslaufen","kicking|Abschlag","throwing|Abwurf"}};
   var wrap=new WrapPanel();
   foreach(var group in groups.Where(k=>k[0]!="Torwart"||raw.Contains("GK"))){
    var card=Stack();card.Children.Add(WolkeText(group[0],13,WolkeMint(),true));Gap(card,5);
    foreach(var key in AttributeKeys42(group.Skip(1).ToArray())){
     var line=new DockPanel();var v=WolkeText(d.attrs.TryGetValue(key.Item1,out int n)?n.ToString():"–",14,n>=15?WolkeMint():WolkeInk(),true);
     DockPanel.SetDock(v,Dock.Right);line.Children.Add(v);line.Children.Add(WolkeText(key.Item2,13,WolkeDim()));card.Children.Add(line);
    }
    var tile=WolkeCard(card,10);tile.MinWidth=145;tile.Margin=new Thickness(0,0,7,6);wrap.Children.Add(tile);
   }
   p.Children.Add(wrap);
   p.Children.Add(Compass46(d,true));
   if(d.traits?.Length>0)Note(p,"SPIELERMERKMALE",string.Join("  ·  ",d.traits.Select(t=>t.name==null||t.name=="UNKNOWN"?"Unbekannt (Code "+t.code+")":
     t.name=="LIKES_TO_TRY_TO_BEAT_OFFSIDE_TRAP"?"Versucht die Abseitsfalle zu knacken":
     t.name=="KNOCKS_BALL_PAST_OPPONENT"?"Legt den Ball am Gegner vorbei":t.name.Replace('_',' '))),Lilac);
   Note(p,"NUR BELEGTE QUELLEN","Assistentenbericht, Zufriedenheit, Trainingsnoten und taktische Effektivität sind in diesem Katalog nicht bestätigt. Kein Schluss aus PA oder Attributen.",Gold);
  }
  void HistoryDossier42(StackPanel p,Dossier42 d){
   var rows=d.history??Array.Empty<DossierSeason42>();
   if(rows.Length==0){Note(p,"KARRIERE","Keine benannten Archivstationen belegt.",Gold);return;}
   p.Children.Add(DossierTable42(new[]{"Jahr · Team","Art","Start + Einw.","Min.","Tore","Vorlagen","Ø Note"},
    rows.Select(z=>new[]{z.season_year+" · "+z.club_name,z.label,F42(z.starts)+" + "+F42(z.substitute_appearances),F42(z.minutes),F42(z.goals),F42(z.assists),F42(z.average_rating)}).ToArray()));
   Note(p,"QUELLENTRENNUNG","Archivzeilen je Jahr, Team und Wettbewerbsart. Nicht zur aktuellen Saison addiert. Historischer Wettbewerbsname nur mit eindeutiger Zuordnung.",Lilac);
  }
 }
}

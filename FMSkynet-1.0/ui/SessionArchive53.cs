using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
namespace Leo {
 [DataContract] public class SessionScope53 {
  [DataMember] public string career,date,revision,freshness,source_state,proof;
  [DataMember] public int club,team_id;
 }
 [DataContract] public class SessionMeta53 {
  [DataMember] public string id,career,state,opened,closed;
  [DataMember] public int club;
 }
 [DataContract] public class SessionAsset53 {
  [DataMember] public string kind;
  [DataMember(Name="count(*)")] public long count;
  [DataMember(Name="sum(bytes)")] public long bytes;
 }
 [DataContract] public class SessionSummary53 {
  [DataMember] public long matches,frames,events,retained_fixtures,retained_events;
  [DataMember] public string integrity;
  [DataMember] public SessionAsset53[] assets;
 }
 [DataContract] public class SessionMetric53 { [DataMember] public string label; [DataMember] public double? home,away; }
 [DataContract] public class SessionNativePlayer53 { [DataMember] public int uid; [DataMember] public string name; }
 [DataContract] public class SessionHeatmap53 { [DataMember] public string schema,status,error,note,side; [DataMember] public int[] counts; [DataMember] public int frames,samples,skipped; }
 [DataContract] public class SessionCombo53 { [DataMember] public int[] ids; [DataMember] public string[] names; [DataMember] public int count; }
 [DataContract] public class SessionMatch53 {
  [DataMember] public string match_id,sha,day,home_name,away_name,goal_coverage;
  [DataMember] public int? home_goals,away_goals;
  [DataMember] public int home_uid,away_uid;
  [DataMember] public long frames,event_count;
  [DataMember] public SessionMetric53[] native_stats;
  [DataMember] public SessionNativePlayer53[] native_players;
  [DataMember] public SessionCombo53[] duo_combos,trio_combos;
 }
 [DataContract] public class SessionGoal53 {
  [DataMember] public string match_id,day,home_name,away_name,goal_coverage,side,name;
  [DataMember] public int? period,seq;
  [DataMember] public long? tick,display_tick;
 }
  [DataContract] public class SessionRetainedFixture53 { [DataMember] public string source_sha,fixture,day,opponent,event_coverage; [DataMember] public int? gf,ga; }
 [DataContract] public class SessionRetainedGoal53 { [DataMember] public string source_sha,fixture,day,opponent,event_coverage,side; [DataMember] public int? gf,ga,minute,second,ordinal; [DataMember] public long? native_clock; }
  [DataContract] public class SessionScore53 { [DataMember] public string match_id,day,side,link_status,name; [DataMember] public int? period,before_goals,after_goals,home_goals,away_goals,linked_seq; [DataMember] public long? tick,display_tick; }
 [DataContract] public class SessionReply53 {
  [DataMember] public string schema,status,message,selection_mode,coordinator_status,coordinator_reason;
  [DataMember] public SessionScope53 scope;
  [DataMember] public SessionMeta53 current,selected;
  [DataMember] public SessionMeta53[] history;
  [DataMember] public SessionSummary53 summary;
  [DataMember] public SessionMatch53[] matches;
  [DataMember] public SessionGoal53[] goals;
  [DataMember] public SessionRetainedFixture53[] retained_fixtures;
  [DataMember] public SessionRetainedGoal53[] retained_goals;
  [DataMember] public SessionScore53[] score_timeline;
 }
 public partial class Board {
  int sessionRequestedView53=-1;Action sessionLegacyAction53;string sessionViewLabel53;
  string sessionReplayMode53,sessionReplayDay53,sessionReplayOpponent53;int[] sessionReplayIds53=Array.Empty<int>();int sessionReplayGf53=-1,sessionReplayGa53=-1,sessionReplayLow53=0,sessionReplayHigh53=120;
  bool sessionPulseBusy53;DateTime sessionPulseAt53=DateTime.MinValue;
  internal async void SessionServicePulse53(){
   if(!SaveAutoRefreshAllowed53()||sessionPulseBusy53||(DateTime.UtcNow-sessionPulseAt53).TotalSeconds<45)return;
   sessionPulseBusy53=true;sessionPulseAt53=DateTime.UtcNow;
   try{await Task.Run(()=>{
    var lab=Path.Combine(new DirectoryInfo(Start.AppRoot).Parent.Parent.FullName,"LEO-Eigenmodell-Labor");var svc=Path.Combine(Start.AppRoot,"KI","SkynetRuntime","leo_session_service.py");var archive=Path.Combine(lab,"SessionArchiv-Labor");var scope=Path.Combine(Start.Backend(),"Daten","datawatch-status.json");var py=Path.Combine(Start.Backend(),@"Programm\runtime\python.exe");if(!File.Exists(svc)||!File.Exists(scope))return;
    var witnessRoot=Path.Combine(Start.Backend(),"Daten","live-witness");var cw=Path.Combine(witnessRoot,"live-career-witness.json");var ws=Path.Combine(witnessRoot,"datawatch-status.json");bool witnessed=File.Exists(cw)&&File.Exists(ws)&&File.Exists(Path.Combine(witnessRoot,"verified-club.json"));var args="-B -X utf8 \""+svc+"\" pulse --scope \""+(witnessed?ws:scope)+"\" --backlog-limit 4"+(witnessed?" --career-witness \""+cw+"\"":"");
    var info=new ProcessStartInfo(py,args){UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,RedirectStandardOutput=true,RedirectStandardError=true};info.EnvironmentVariables["LEO_SESSION_ARCHIVE_AUTHORIZED"]="1";info.EnvironmentVariables.Remove("LEO_REFRESH_AUTHORIZED");info.EnvironmentVariables.Remove("LEO_CAREER_RAM_AUTHORIZED");info.EnvironmentVariables.Remove("LEO_SESSION_ARCHIVE_ASSET_AUTHORIZED");using(var child=Process.Start(info)){var o=child.StandardOutput.ReadToEndAsync();var e=child.StandardError.ReadToEndAsync();if(!child.WaitForExit(120000))child.Kill();}
   });}catch{}finally{sessionPulseBusy53=false;}
  }
  internal void OpenSessionArchive53(int requested=13,Action legacy=null,string label=null,string replay=null,int[] replayIds=null,string replayDay=null,string replayOpponent=null,int replayGf=-1,int replayGa=-1,int low=0,int high=120){sessionRequestedView53=requested;sessionLegacyAction53=legacy;sessionViewLabel53=label;sessionReplayMode53=replay;sessionReplayIds53=replayIds??Array.Empty<int>();sessionReplayDay53=replayDay;sessionReplayOpponent53=replayOpponent;sessionReplayGf53=replayGf;sessionReplayGa53=replayGa;sessionReplayLow53=low;sessionReplayHigh53=high;navOpen466["data"]=true;navOpen466["data-general"]=true;EndEmbedded();home=hub=training=roster=labOpen=false;embeddedPage="sessionarchive53";Build();}
  internal void OpenSessionMap53(string replay,int[] ids,string day,string opponent,int gf,int ga,int low,int high){OpenSessionArchive53(-1,null,MapLabel53(replay),replay,ids,day,opponent,gf,ga,low,high);}
  static bool SessionId53(string x)=>!String.IsNullOrEmpty(x)&&Regex.IsMatch(x,"^[a-f0-9]{32}$");
  static bool CareerId53(string x)=>!String.IsNullOrEmpty(x)&&Regex.IsMatch(x,"^[a-f0-9]{64}$");
  static bool SameSessionScope53(SessionMeta53 m,SessionScope53 s)=>m!=null&&s!=null&&SessionId53(m.id)&&m.career==s.career&&m.club==s.club&&new[]{"ACTIVE","SEALED","LEGACY"}.Contains(m.state);
  static void ValidateSessionReply53(SessionReply53 p,string career,string selected){
   if(p==null||p.schema!="leo.session.ui.v1")throw new IOException("Unbekannte Session-Archiv-Antwort.");
   if(p.status=="BLOCKED")return;
   if(p.scope==null||p.scope.career!=career||p.scope.club<=0||!CareerId53(p.scope.revision))throw new IOException("Sitzungsquelle stimmt nicht mit der Karriere überein.");
   var history=p.history??Array.Empty<SessionMeta53>();
   if(history.Any(x=>!SameSessionScope53(x,p.scope))||history.Select(x=>x.id).Distinct().Count()!=history.Length)throw new IOException("Historien-Scope ist nicht eindeutig.");
   if(p.current!=null&&(!SameSessionScope53(p.current,p.scope)||p.current.state!="ACTIVE"||!history.Any(x=>x.id==p.current.id&&x.state=="ACTIVE")))throw new IOException("Aktuelle Sitzung nicht bestätigt.");
   if(p.selected!=null){
    if(!SameSessionScope53(p.selected,p.scope)||!history.Any(x=>x.id==p.selected.id)||p.summary?.integrity!="ok")throw new IOException("Ausgewählte Sitzung nicht eindeutig oder beschädigt.");
    if(selected==null&&(p.selection_mode!="CURRENT_ONLY"||p.current==null||p.current.id!=p.selected.id))throw new IOException("Historische Sitzung darf nicht automatisch als laufend angezeigt werden.");
    if(selected!=null&&(p.selection_mode!="EXPLICIT_HISTORY"||p.selected.id!=selected))throw new IOException("Falsche historische Sitzung erhalten.");
   }else if(p.summary!=null||(p.matches?.Length??0)>0||(p.goals?.Length??0)>0||(p.retained_fixtures?.Length??0)>0||(p.retained_goals?.Length??0)>0||(p.score_timeline?.Length??0)>0)throw new IOException("Archivdaten ohne explizite Session-Bindung.");
   var rows=p.matches??Array.Empty<SessionMatch53>();var ids=rows.Select(x=>x.match_id).ToArray();
   if(ids.Any(String.IsNullOrEmpty)||ids.Distinct().Count()!=ids.Length||(p.goals??Array.Empty<SessionGoal53>()).Any(g=>!ids.Contains(g.match_id)))throw new IOException("Match-/Torzuteilung nicht eindeutig.");
   if((p.score_timeline??Array.Empty<SessionScore53>()).Any(g=>!ids.Contains(g.match_id)))throw new IOException("Spielstandskurve ohne Matchbindung.");
   var retained=p.retained_fixtures??Array.Empty<SessionRetainedFixture53>();if((p.retained_goals??Array.Empty<SessionRetainedGoal53>()).Any(g=>!retained.Any(r=>r.source_sha==g.source_sha&&r.fixture==g.fixture)))throw new IOException("SQL-Tor ohne exakte Quellbindung.");
  }
  static SessionReply53 ReadSessionArchive53(string career,string selected=null,bool fixture=false){
   if(!fixture&&(!CareerId53(career)||selected!=null&&!SessionId53(selected)))throw new IOException("Keine bestätigte Karriere / Sitzungs-ID.");
   var root=Start.AppRoot;var script=Path.Combine(root,"session_archive_ui.py");var py=Path.Combine(Start.Backend(),@"Programm\runtime\python.exe");
   if(!Start.IsolatedRuntime||!File.Exists(script)||!File.Exists(py))throw new IOException("Isolierter Session-Archiv-Anschluss fehlt.");
   string a=fixture?" --fixture":" --career "+career+(selected==null?"":" --session "+selected);
   var psi=new ProcessStartInfo(py,"-B -X utf8 \""+script+"\""+a){UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,RedirectStandardOutput=true,RedirectStandardError=true};
   psi.EnvironmentVariables.Remove("LEO_SESSION_ARCHIVE_AUTHORIZED");
   using(var child=Process.Start(psi)){
    var data=child.StandardOutput.ReadToEndAsync();var err=child.StandardError.ReadToEndAsync();
    if(!child.WaitForExit(45000)){child.Kill();throw new IOException("Zeitlimit beim lokalen Sitzungsarchiv.");}
    if(child.ExitCode!=0)throw new IOException("Lokales Sitzungsarchiv nicht lesbar.");
    using(var mem=new MemoryStream(Encoding.UTF8.GetBytes(data.Result))){
     var p=(SessionReply53)new DataContractJsonSerializer(typeof(SessionReply53),new DataContractJsonSerializerSettings{MaxItemsInObjectGraph=150000}).ReadObject(mem);
     ValidateSessionReply53(p,fixture?new string('a',64):career,selected);return p;
    }
   }
  }
  static string SessionTime53(string s){DateTimeOffset d;return DateTimeOffset.TryParse(s,out d)?d.ToLocalTime().ToString("dd.MM.yyyy HH:mm"):"–";}
  static string SessionLabel53(SessionMeta53 s)=> (s.state=="ACTIVE"?"Laufend":s.state=="SEALED"?"Abgeschlossen":"Legacy / Altarchiv")+"  |  "+SessionTime53(s.opened)+(String.IsNullOrEmpty(s.closed)?"":" bis "+SessionTime53(s.closed));
  static string GoalCoverage53(string s)=>s=="MATCHED_SCORE"?"Tore und Endstand abgeglichen":s=="OPEN_SCORE_EVENT_MISMATCH"?"Torereignisse unvollständig – Endstand separat":"Torabdeckung nicht belegt";
  static string MapLabel53(string k){switch(k){case "pass":return "Passkarte";case "cross":return "Flankenkarte";case "duo":return "Duo-Labor";case "trio":return "Trio-Labor";case "defense":return "Defensivszene";case "midfield":return "Mittelfeldszene";case "offense":return "Offensivszene";case "offside":return "Abseitsreferenz";case "goal":return "Tor / Spielstandsänderung";case "heatmap":return "Positions-Heatmap";default:return "Szenen-Labor";}}
  string RouteMode53(){
   if(sessionReplayMode53!=null)return sessionReplayMode53;
   string label=(sessionViewLabel53??"").ToLowerInvariant();
   if(label.Contains("trio"))return "trio";if(label.Contains("duo"))return "duo";if(label.Contains("kombination"))return "combo";if(label.Contains("last game")||label.Contains("szene"))return "scene";
   switch(sessionRequestedView53){case 2:return "heatmap";case 3:return "pass";case 4:case 14:return "cross";case 8:return "duo";case 11:return "offside";case 16:case 19:return "offense";case 18:case 20:return "defense";case 17:return "goal";case 1:case 5:case 9:case 15:case 12:return "scene";default:return "overview";}
  }
  UIElement ReplayPanel53(SessionReply53 p,SessionMatch53 m,string kind,int[] ids=null,int seq=-1,bool opp=false){
   if(p.selected==null||!SessionId53(p.selected.id)||!CareerId53(p.scope.career)||m==null||String.IsNullOrEmpty(m.match_id))return T("Keine eindeutig gebundene native Partie.",13,Gold);
   return new MapReplay50(Start.AppRoot,kind,ids??Array.Empty<int>(),null,null,-1,-1,sessionReplayLow53,sessionReplayHigh53,p.selected.id,p.scope.career,m.match_id,p.scope.club,seq,opp);
  }
  UIElement ScenePanel53(SessionReply53 p,SessionMatch53 m,string route){
   var outer=Stack();var bar=new WrapPanel();var area=Stack();outer.Children.Add(bar);outer.Children.Add(area);
   var modes=route=="scene"?new[]{"defense","midfield","offense","offside","goal"}:new[]{route};
   var selector=DarkSelect(260,modes.Select(MapLabel53).ToArray(),0);bar.Children.Add(selector);
   var people=(m.native_players??Array.Empty<SessionNativePlayer53>()).Where(q=>q.uid>0).GroupBy(q=>q.uid).Where(q=>q.Count()==1).Select(q=>q.First()).ToArray();
   var player=DarkSelect(260,new[]{"Alle eigenen Spieler"}.Concat(people.Select(q=>q.name??"Spieler")).ToArray(),0);
   if(route=="pass"||route=="cross")bar.Children.Add(player);
   void Paint(){area.Children.Clear();int n=Math.Max(0,selector.SelectedIndex);var ids=sessionReplayIds53.Length>0?sessionReplayIds53:player.SelectedIndex>0&&player.SelectedIndex<=people.Length?new[]{people[player.SelectedIndex-1].uid}:Array.Empty<int>();area.Children.Add(ReplayPanel53(p,m,modes[n],ids));}
   selector.SelectionChanged+=(s,e)=>Paint();player.SelectionChanged+=(s,e)=>{sessionReplayIds53=Array.Empty<int>();Paint();};bar.Children.Add(Btn("Szenenwiedergabe anheften",false,()=>{var k=modes[Math.Max(0,selector.SelectedIndex)];Pin(MapLabel53(k)+" · "+m.day,()=>ReplayPanel53(p,m,k,player.SelectedIndex>0&&player.SelectedIndex<=people.Length?new[]{people[player.SelectedIndex-1].uid}:sessionReplayIds53));}));
   Paint();return outer;
  }
  UIElement ComboPanel53(SessionReply53 p,SessionMatch53 m,string route){
   var outer=Stack();Note(outer,"NATIVE KOMBINATIONEN","Duo: angekommene Pässe zwischen exakt identifizierten Spielern. Trio: zwei lückenlos belegte Pässe A → B → C (Empfänger, Tick und End-/Startort stimmen überein). Keine geschätzten Synergiewerte.",Sky);
   var g=new Grid();g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(290)});g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(14)});g.ColumnDefinitions.Add(new ColumnDefinition());var left=Stack();var right=Stack();Add(g,left,0);Add(g,right,0,2);outer.Children.Add(g);
   var kinds=route=="combo"?new[]{"duo","trio"}:new[]{route};var choose=DarkSelect(250,kinds.Select(MapLabel53).ToArray(),0);left.Children.Add(choose);var rank=Stack();left.Children.Add(rank);var manual=Stack();left.Children.Add(manual);var players=(m.native_players??Array.Empty<SessionNativePlayer53>()).Where(q=>q.uid>0).GroupBy(q=>q.uid).Where(q=>q.Count()==1).Select(q=>q.First()).ToArray();var names=new[]{"Spieler wählen"}.Concat(players.Select(q=>q.name??"Spieler")).ToArray();var a=DarkSelect(250,names,0);var b=DarkSelect(250,names,0);var c=DarkSelect(250,names,0);manual.Children.Add(T("Eigene Auswahl",15,Sky,true));manual.Children.Add(a);manual.Children.Add(b);manual.Children.Add(c);
   string Kind()=>kinds[Math.Max(0,choose.SelectedIndex)];
   void Show(string k,int[] ids){right.Children.Clear();right.Children.Add(ReplayPanel53(p,m,k,ids));right.Children.Insert(0,Btn(MapLabel53(k)+" anheften",false,()=>Pin(MapLabel53(k)+" · "+m.day,()=>ReplayPanel53(p,m,k,ids))));}
   void DrawRanks(){rank.Children.Clear();right.Children.Clear();var k=Kind();var rows=(k=="duo"?m.duo_combos:m.trio_combos)??Array.Empty<SessionCombo53>();var good=rows.Where(x=>x.ids!=null&&x.names!=null&&x.ids.Length==(k=="duo"?2:3)&&x.ids.Length==x.names.Length&&x.ids.Distinct().Count()==x.ids.Length&&x.ids.All(id=>players.Any(q=>q.uid==id))&&x.count>0).ToArray();c.Visibility=k=="trio"?Visibility.Visible:Visibility.Collapsed;
    rank.Children.Add(T(k=="duo"?"Rangliste · angekommene Pässe":"Rangliste · belegte A-B-C-Ketten",15,Mint,true));foreach(var row in good){var v=row;var bt=Btn(String.Join(" → ",v.names)+" · "+v.count,true,()=>Show(k,v.ids));bt.ToolTip="Native Verbindungen in dieser Partie, keine taktische Fit-Garantie.";rank.Children.Add(bt);}
    if(good.Length==0)Note(rank,"OFFEN","Keine eindeutig identifizierten Kombinationen in dieser Partie.",Gold);
    if(sessionReplayIds53.Length==(k=="duo"?2:3)&&sessionReplayIds53.All(id=>players.Any(q=>q.uid==id)))Show(k,sessionReplayIds53);else if(good.Length>0)Show(k,good[0].ids);
   }
   manual.Children.Add(Btn("Originalszenen der Auswahl",false,()=>{var k=Kind();var v=new[]{a.SelectedIndex,b.SelectedIndex,c.SelectedIndex}.Take(k=="duo"?2:3).ToArray();if(v.Any(i=>i<=0||i>players.Length)||v.Distinct().Count()!=v.Length){Note(manual,"AUSWAHL","Bitte verschiedene, exakt gebundene Spieler wählen.",Gold);return;}Show(k,v.Select(i=>players[i-1].uid).ToArray());}));
   choose.SelectionChanged+=(s,e)=>DrawRanks();DrawRanks();return outer;
  }
  void DrawSessionArchive53(StackPanel target,SessionReply53 p){
   target.Children.Clear();
   if(p.scope!=null)Note(target,"QUELLE / READER-DATENSTAND",p.scope.date+" · bestätigter App-Spielstand, nicht Live-Beweis. Session-Archiv und Spielstand sind getrennte Quellen.",Sky);
   Note(target,"SESSION-KOORDINATION",(p.message??"Keine Bestätigung")+"\nStatus: "+(p.coordinator_status??"nicht verfügbar")+". "+(p.coordinator_reason??""),p.status=="READY"?Mint:Gold);
   if(p.selected==null||p.summary==null){Note(target,"KEINE AKTUELLE PARTIE","Die laufende Sitzung ist noch nicht bestätigt. Keine Altspiele als aktueller Verlauf.",Gold);return;}
   bool historical=p.selection_mode=="EXPLICIT_HISTORY";var route=RouteMode53();
   Note(target,historical?"AUSDRÜCKLICH GEWÄHLTE HISTORIE":"AKTUELLE SITZUNG",SessionLabel53(p.selected)+(DebugUiEnabled()?"\nID: "+p.selected.id:""),historical?Gold:Mint);
   var counts=new WrapPanel();foreach(var pair in new[]{Tuple.Create("Partien",p.summary.matches.ToString("N0")),Tuple.Create("Frames",p.summary.frames.ToString("N0")),Tuple.Create("Ereignisse",p.summary.events.ToString("N0")),Tuple.Create("Integrität",p.summary.integrity??"offen")}){
    var t=Stack();t.Children.Add(T(pair.Item1,12,Muted,true));t.Children.Add(T(pair.Item2,23,Mint,true));var box=B(t,Panel,9,10);box.Width=180;box.Margin=new Thickness(0,0,8,7);counts.Children.Add(box);
   }target.Children.Add(counts);
   var assets=p.summary.assets??Array.Empty<SessionAsset53>();if(assets.Length>0)Note(target,"GESICHERTE QUELLEN",String.Join("  |  ",assets.Select(x=>x.kind+": "+x.count.ToString("N0"))),Sky);
   if(route=="overview")DrawRetainedSession53(target,p);
   var matches=p.matches??Array.Empty<SessionMatch53>();if(matches.Length==0){Note(target,"KEINE NATIV AUFGEZEICHNETE PARTIE","Für diese Sitzung keine finalisierten Originalframes. Retained Save-Berichte sind getrennt und nicht animierbar.",Gold);if(route!="overview")DrawRetainedSession53(target,p);return;}
   target.Children.Add(T("Partien dieser Sitzung",19,Text,true));Gap(target,7);
   var pick=DarkSelect(560,matches.Select(x=>x.day+"  |  "+x.home_name+"  "+(x.home_goals?.ToString()??"?")+":"+(x.away_goals?.ToString()??"?")+"  "+x.away_name).ToArray(),0);target.Children.Add(pick);
   if(sessionReplayDay53!=null){var hits=matches.Select((m,i)=>new{m,i}).Where(z=>z.m.day==sessionReplayDay53&&(z.m.home_uid==p.scope.club?z.m.away_name:z.m.home_name)==sessionReplayOpponent53&&(z.m.home_uid==p.scope.club?z.m.home_goals:z.m.away_goals)==sessionReplayGf53&&(z.m.home_uid==p.scope.club?z.m.away_goals:z.m.home_goals)==sessionReplayGa53).ToArray();pick.SelectedIndex=hits.Length==1?hits[0].i:-1;if(hits.Length!=1)Note(target,"SPIEL NICHT EINDEUTIG","Die aufgerufene Partie ist nicht exakt in dieser Sitzung belegt. Andere Partie nur ausdrücklich auswählen.",Gold);}
   var detail=Stack();target.Children.Add(detail);
   void ShowMatch(){detail.Children.Clear();if(pick.SelectedIndex<0||pick.SelectedIndex>=matches.Length)return;var m=matches[pick.SelectedIndex];
    Note(detail,"SPIELBERICHT",m.day+"  |  "+m.home_name+" - "+m.away_name+"\n"+m.frames.ToString("N0")+" Originalframes · "+m.event_count.ToString("N0")+" Ereignisse\n"+GoalCoverage53(m.goal_coverage),m.goal_coverage=="MATCHED_SCORE"?Mint:Gold);
    if(route=="duo"||route=="trio"||route=="combo")detail.Children.Add(ComboPanel53(p,m,route));
    else if(route=="heatmap")detail.Children.Add(HeatmapPanel53(p,m));
    else if(route!="overview")detail.Children.Add(ScenePanel53(p,m,route));
    else{
     var replayButtons=new WrapPanel();foreach(var kind in new[]{"pass","cross","defense","midfield","offense","offside","goal","duo","trio","heatmap"}){var k=kind;replayButtons.Children.Add(Btn(MapLabel53(k),false,()=>Pin("Session · "+m.day+" · "+MapLabel53(k),()=>k=="heatmap"?HeatmapPanel53(p,m):(k=="duo"||k=="trio")?ComboPanel53(p,m,k):ReplayPanel53(p,m,k))));}detail.Children.Add(replayButtons);
     var statGrid=new WrapPanel();foreach(var z in m.native_stats??Array.Empty<SessionMetric53>()){var card=Stack();card.Children.Add(T(z.label,12,Muted,true));card.Children.Add(T((z.home?.ToString("0.##")??"-")+" : "+(z.away?.ToString("0.##")??"-"),18,Mint,true));var box=B(card,Panel,7,8);box.Width=180;box.Margin=new Thickness(0,0,6,6);statGrid.Children.Add(box);}if(statGrid.Children.Count>0){detail.Children.Add(T("Native Mannschaftsstatistiken (Heim : Auswärts)",16,Sky,true));detail.Children.Add(statGrid);}
    }
    var timeline=(p.score_timeline??Array.Empty<SessionScore53>()).Where(g=>g.match_id==m.match_id).OrderBy(g=>g.period).ThenBy(g=>g.tick).ToArray();
    if(timeline.Length>0){detail.Children.Add(T("Direkt beobachtete Spielstandsänderungen",17,Sky,true));foreach(var g in timeline){var score=(g.home_goals?.ToString()??"?")+":"+(g.away_goals?.ToString()??"?");var phase=g.period.HasValue?"Abschnitt "+g.period.Value:"Abschnitt unbekannt";var link=g.linked_seq.HasValue&&!String.IsNullOrWhiteSpace(g.name)?" · "+g.name:" · Ereignisverknüpfung offen";Note(detail,score,phase+link+(g.after_goals<g.before_goals?" · Korrektur":""),Sky);if(g.linked_seq.HasValue&&g.link_status=="UNIQUE_NATIVE_EVENT"){var seq=g.linked_seq.Value;bool opponent=(g.side=="home"?m.home_uid:m.away_uid)!=p.scope.club;detail.Children.Add(Btn("Tor-Originalszene "+score,false,()=>Pin("Tor · "+score,()=>ReplayPanel53(p,m,"goal",Array.Empty<int>(),seq,opponent))));}}}
    else if(route=="goal")Note(detail,"TORABDECKUNG","Keine eindeutig belegte native Spielstandsänderung. Keine geschätzte Toranimation.",Muted);
   }pick.SelectionChanged+=(s,e)=>ShowMatch();ShowMatch();
   if(p.summary.matches>matches.Length)target.Children.Add(T("Anzeige auf die letzten "+matches.Length+" Partien begrenzt; Gesamtarchiv bleibt erhalten.",13,Muted));
  }
  void DrawRetainedSession53(StackPanel target,SessionReply53 p){
   var rows=p.retained_fixtures??Array.Empty<SessionRetainedFixture53>();if((p.summary?.retained_fixtures??0)==0&&rows.Length==0)return;
   Note(target,"SEPARAT: SAVE-/SQL-ARCHIV",p.summary.retained_fixtures.ToString("N0")+" archivierte Spielstände/Fixtures · "+p.summary.retained_events.ToString("N0")+" Ereignisse. Keine nativen Lens-Frames; Revisionen werden nicht als einzigartige Spiele addiert.",Gold);
   if(rows.Length==0)return;
   var pick=DarkSelect(560,rows.Select((x,i)=>x.day+"  |  "+x.opponent+"  "+(x.gf?.ToString()??"?")+":"+(x.ga?.ToString()??"?")+"  |  Eintrag "+(i+1)).ToArray(),0);target.Children.Add(pick);
   var detail=Stack();target.Children.Add(detail);
   void Show(){detail.Children.Clear();if(pick.SelectedIndex<0||pick.SelectedIndex>=rows.Length)return;var m=rows[pick.SelectedIndex];Note(detail,"SQL-SPIELREPORT",GoalCoverage53(m.event_coverage)+"; keine erfundenen Zeitpunkte oder Spielerzuordnungen.",Gold);foreach(var g in (p.retained_goals??Array.Empty<SessionRetainedGoal53>()).Where(x=>x.source_sha==m.source_sha&&x.fixture==m.fixture)){string minute=g.minute.HasValue?g.minute.Value+"'":"Zeit nicht belegt";if(g.second.HasValue)minute+=" · "+g.second.Value+"s";Note(detail,g.side=="own"?"Eigenes Tor":g.side=="other"?"Gegentor":"Seite nicht belegt",minute,Muted);}}
   pick.SelectionChanged+=(s,e)=>Show();Show();
  }
  UIElement HeatmapPanel53(SessionReply53 p,SessionMatch53 m){
   var outer=Stack();outer.Children.Add(T("NATIVE POSITIONS-HEATMAP",22,Mint,true));Note(outer,"QUELLE",m.day+" · Originalframes dieser exakt ausgewählten Session. Rohachsen ohne Angriffsrichtungsnormalisierung; keine Ballkontakte oder interpolierten Wege.",Sky);var bar=new WrapPanel();outer.Children.Add(bar);var target=Stack();outer.Children.Add(target);
   var side=DarkSelect(220,new[]{"Eigene Mannschaft","Gegner"},0);bar.Children.Add(side);var people=(m.native_players??Array.Empty<SessionNativePlayer53>()).Where(q=>q.uid>0).GroupBy(q=>q.uid).Where(q=>q.Count()==1).Select(q=>q.First()).ToArray();var player=DarkSelect(230,new[]{"Alle Spieler"}.Concat(people.Select(q=>q.name??"Spieler")).ToArray(),0);bar.Children.Add(player);int generation=0;
   string Q(string s){if(String.IsNullOrEmpty(s)||s.Contains('"')||s.Any(Char.IsControl))throw new IOException("Ungültige Replay-Quelle.");return "\""+s+"\"";}
   async void Load(){int g=++generation;bool opp=side.SelectedIndex==1;player.IsEnabled=!opp;int id=!opp&&player.SelectedIndex>0&&player.SelectedIndex<=people.Length?people[player.SelectedIndex-1].uid:0;target.Children.Clear();Note(target,"POSITIONEN","Lese originale Spielerframes …",Sky);try{var x=await Task.Run(()=>{
    if(p.selected==null||!SessionId53(p.selected.id)||!CareerId53(p.scope.career)||!CareerId53(m.sha))throw new IOException("Session-/Match-Hash nicht bestätigt.");var root=Start.AppRoot;var py=Path.Combine(Start.Backend(),@"Programm\runtime\python.exe");var helper=Path.Combine(root,"Labs","LEO-LastGame-Labor","map_replay50.py");var store=Path.Combine(new DirectoryInfo(root).Parent.Parent.FullName,"LEO-Eigenmodell-Labor","SessionArchiv-Labor");var arg="-B -X utf8 "+Q(helper)+" heatmap --store "+Q(store)+" --club "+p.scope.club+" --side "+(opp?"opp":"own")+" --session "+Q(p.selected.id)+" --career "+Q(p.scope.career)+" --match "+Q(m.match_id)+" --sha "+m.sha+(id>0?" --ids "+id:"");var info=new ProcessStartInfo(py,arg){UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,RedirectStandardOutput=true,RedirectStandardError=true};using(var child=Process.Start(info)){var o=child.StandardOutput.ReadToEndAsync();var e=child.StandardError.ReadToEndAsync();if(!child.WaitForExit(45000)){child.Kill();throw new IOException("Heatmap: Zeitlimit.");}if(child.ExitCode!=0)throw new IOException("Heatmap-Adapter fehlgeschlagen.");using(var ms=new MemoryStream(Encoding.UTF8.GetBytes(o.Result)))return (SessionHeatmap53)new DataContractJsonSerializer(typeof(SessionHeatmap53)).ReadObject(ms);}
   });if(g!=generation)return;target.Children.Clear();if(x==null||x.schema!="leo.map.replay.v1"||x.status!="OK"||x.counts?.Length!=80||x.counts.Any(z=>z<0)||x.counts.Sum()!=x.samples){Note(target,"HEATMAP OFFEN",x?.error??"Keine belegte Positionsdichte.",Gold);return;}target.Children.Add(T(x.frames.ToString("N0")+" Frames · "+x.samples.ToString("N0")+" Positionsbelege · "+x.skipped.ToString("N0")+" unbekannte Punkte",14,Muted));var pitch=new Grid{MinHeight=420};for(int i=0;i<8;i++)pitch.RowDefinitions.Add(new RowDefinition());for(int i=0;i<10;i++)pitch.ColumnDefinitions.Add(new ColumnDefinition());double top=Math.Max(1,x.counts.Max());for(int i=0;i<80;i++){var n=x.counts[i];var heat=n/top;var color=Color.FromRgb((byte)(30+heat*210),(byte)(65+heat*122),(byte)(50+heat*40));var cell=B(T(n.ToString("N0"),12,Text,true),new SolidColorBrush(color),2,3);cell.Margin=new Thickness(1);Add(pitch,cell,i/10,i%10);}target.Children.Add(pitch);
   }catch(Exception e){if(g!=generation)return;target.Children.Clear();Note(target,"HEATMAP OFFEN",e.Message,Gold);}}
   side.SelectionChanged+=(s,e)=>Load();player.SelectionChanged+=(s,e)=>Load();bar.Children.Add(Btn("Positionsdichte aktualisieren",false,Load));Load();return outer;
  }
  UIElement SessionArchivePanel53(){
   var outer=Stack();outer.Children.Add(T("SESSION-ARCHIV / SQL-LEO",12,Mint,true));Gap(outer,5);outer.Children.Add(T(sessionViewLabel53??(sessionRequestedView53>=0&&sessionRequestedView53!=13?Labels[sessionRequestedView53]:"Sitzungsarchiv"),30,Text,true));
   outer.Children.Add(T("Aktuelle Sitzung standardmäßig. Frühere Sitzungen und Legacy-Archive nur nach ausdrücklicher Auswahl.",13,Muted));if(sessionRequestedView53>=0&&sessionRequestedView53!=13||sessionViewLabel53!=null)outer.Children.Add(T("Gewählte Analyse: "+(sessionViewLabel53??Labels[sessionRequestedView53])+" · native Berichtsdaten und Pass-/Flankenszenen, weitere historische Spezialkarten nur ausdrücklich.",13,Gold));Gap(outer,10);
   var buttons=new WrapPanel();outer.Children.Add(buttons);var selector=DarkSelect(460,new[]{"Aktuelle Sitzung (nur bestätigt)"},0);buttons.Children.Add(selector);
   var target=Stack();outer.Children.Add(target);string career=model.career;string selected=null;string[] options=new string[]{null};int generation=0;bool updating=false;
   async void Load(){int g=++generation;var requested=selected;target.Children.Clear();Note(target,"DATEN LESEN","Prüfe bestätigte Session- und Quellenidentität …",Sky);
    try{var p=await Task.Run(()=>ReadSessionArchive53(career,requested));if(g!=generation||embeddedPage!="sessionarchive53"||career!=model.career)return;
     updating=true;try{var h=p.history??Array.Empty<SessionMeta53>();options=new[]{(string)null}.Concat(h.Select(x=>x.id)).ToArray();selector.Items.Clear();selector.Items.Add("Aktuelle Sitzung (nur bestätigt)");foreach(var s in h)selector.Items.Add(SessionLabel53(s)+(DebugUiEnabled()?"  ·  "+s.id:""));selector.SelectedIndex=Math.Max(0,Array.IndexOf(options,requested));}finally{updating=false;}
     DrawSessionArchive53(target,p);
    }catch(Exception e){if(g==generation&&embeddedPage=="sessionarchive53"){target.Children.Clear();Note(target,"SESSION-ARCHIV",e.Message,Gold);}}
   }
   selector.SelectionChanged+=(s,e)=>{if(updating||selector.SelectedIndex<0||selector.SelectedIndex>=options.Length)return;selected=options[selector.SelectedIndex];Load();};
   buttons.Children.Add(Btn("Aktualisieren / Koordinator prüfen",false,Load));buttons.Children.Add(Btn("Aktuelle Sitzung",false,()=>{if(selector.SelectedIndex!=0)selector.SelectedIndex=0;else{selected=null;Load();}}));
   if(sessionRequestedView53>=0||sessionLegacyAction53!=null)buttons.Children.Add(Btn("Alte QA-Ansicht (historisch): "+(sessionViewLabel53??Labels[Math.Max(0,sessionRequestedView53)]),false,()=>{if(sessionLegacyAction53!=null)sessionLegacyAction53();else Insights(sessionRequestedView53>=0?sessionRequestedView53:13);}));
   Load();return ScrollLeo(outer);
  }
  internal static void TestSessionArchive53(){
   var p=ReadSessionArchive53(null,null,true);if(p.selected?.state!="ACTIVE"||p.history.Length!=2||p.summary.matches!=1||p.goals.Length!=1)throw new IOException("Fixture-Abdeckung fehlt.");
   p.selected=p.history.Single(x=>x.state=="LEGACY");bool blocked=false;try{ValidateSessionReply53(p,p.scope.career,null);}catch(IOException){blocked=true;}if(!blocked)throw new IOException("Historischer Fallback nicht blockiert.");
   p.selection_mode="EXPLICIT_HISTORY";ValidateSessionReply53(p,p.scope.career,p.selected.id);
   blocked=false;try{ValidateSessionReply53(p,p.scope.career,new string('d',32));}catch(IOException){blocked=true;}if(!blocked)throw new IOException("Fremde Sitzungs-ID nicht blockiert.");
  }
 }
}

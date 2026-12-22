using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Text;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 [DataContract] public class DefensivePacket44 {
  [DataMember] public string schema,quality;
  [DataMember] public DefensiveCoverage44 coverage;
  [DataMember] public DefensiveFixture44[] fixtures;
  [DataMember] public DefensiveScene44[] scenes;
  [DataMember] public DefensiveGroup44[] zones,origins,recurring;
  [DataMember] public DefensiveParticipant44[] participants;
  [DataMember] public DefensiveRecommendation44[] recommendations;
  [DataMember] public string[] limitations;
 }
 [DataContract] public class DefensiveCoverage44 {
  [DataMember] public int window,fixtures,with_result,with_opponent_shots,with_located_opponent_shots,with_classified_origins;
  [DataMember] public int? goals_against,goals_with_unique_evidence,goals_with_zone,goals_with_origin,goals_with_associated_loss;
 }
 [DataContract] public class DefensiveFixture44 {
  [DataMember] public long fixture_id;
  [DataMember] public string name,day;
  [DataMember] public int? gf,ga,shots_against,goals_observed,goal_chain_count;
 }
 [DataContract] public class DefensiveScene44 {
  [DataMember] public long fixture_id;
  [DataMember] public string source_id,origin,zone;
  [DataMember] public int? minute;
  [DataMember] public bool linked_sequence,linked_own_loss;
  [DataMember] public DefensiveParticipant44[] participants;
 }
 [DataContract] public class DefensiveParticipant44 {
  [DataMember] public string role,name;
  [DataMember] public int count,matches;
 }
 [DataContract] public class DefensiveGroup44 {
  [DataMember] public string label;
  [DataMember] public int count,matches;
 }
 [DataContract] public class DefensiveBaseline44 {
  [DataMember] public int matches,shots;
  [DataMember] public double rate;
 }
 [DataContract] public class DefensiveRecommendation44 {
  [DataMember] public string id,focus,reason,measure,target;
  [DataMember] public string[] source_ids;
  [DataMember] public DefensiveBaseline44 baseline;
 }
 public partial class Board {
  static DefensivePacket44 ReadDefense44(){
   var p=Path.Combine(Start.Backend(),"Programm");
   string data=Path.Combine(Start.Backend(),"Daten");
   var info=new ProcessStartInfo(Path.Combine(p,"runtime","python.exe"),
      "-B -X utf8 \""+Path.Combine(p,"defense44.py")+"\" \""+data+"\""){
      UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,
      RedirectStandardOutput=true,RedirectStandardError=true};
   using(var child=Process.Start(info)){
    var output=child.StandardOutput.ReadToEndAsync();var error=child.StandardError.ReadToEndAsync();
    if(!child.WaitForExit(9000)){child.Kill();throw new IOException("Zeitlimit für das lokale Archiv.");}
    if(child.ExitCode!=0)throw new IOException("Das lokale Spielarchiv konnte nicht ausgewertet werden.");
    using(var m=new MemoryStream(Encoding.UTF8.GetBytes(output.Result))){
     var packet=(DefensivePacket44)new DataContractJsonSerializer(typeof(DefensivePacket44)).ReadObject(m);
     if(packet?.schema!="leo.defensive.v1"||packet.coverage==null)throw new IOException("Ungültiges Defensive-Schema.");
     return packet;
    }
   }
  }
  UIElement Defense44Panel(Action goTraining){
   var s=Stack();s.Children.Add(WolkeText("DEFENSIVE  /  SPIELÜBERGREIFEND",13,Coral,true));
   s.Children.Add(WolkeText("Was wiederholt sich?",28,WolkeInk(),true));Gap(s,7);
   s.Children.Add(KiAnalysisButton45("defensive"));
   var panel=Stack();s.Children.Add(panel);
   var pending=T("Lese das lokale Archiv …",13,Muted);panel.Children.Add(pending);
   var stamp=model.revision;
   Task.Run(()=>ReadDefense44()).ContinueWith(work=>{
    if(Dispatcher.HasShutdownStarted||Dispatcher.HasShutdownFinished)return;
    Dispatcher.BeginInvoke(new Action(()=>{
     panel.Children.Clear();
     if(model.revision!=stamp){Note(panel,"NICHT VERFÜGBAR","Der akzeptierte Stand wurde gewechselt. Ansicht neu öffnen.",Gold);return;}
     if(work.Status!=TaskStatus.RanToCompletion){
      var ignored=work.Exception;
      Note(panel,"NICHT VERFÜGBAR","Die Archivquelle ist nicht lesbar. Keine Muster oder Empfehlungen abgeleitet.",Gold);return;
     }
     DrawDefense44(panel,work.Result,goTraining);
    }));
   });
   return ScrollLeo(s);
  }
  static string DefV44(int? n)=>n.HasValue?n.Value.ToString(CultureInfo.CurrentCulture):"offen";
  void DrawDefense44(StackPanel s,DefensivePacket44 p,Action goTraining){
   var c=p.coverage;
   Note(s,"DATENABDECKUNG  /  "+p.quality,c.fixtures+" von "+c.window+" letzten Archivpartien • "+c.with_result+
       " mit Ergebnis • "+c.with_opponent_shots+" mit Gegnerschüssen\n"+DefV44(c.goals_against)+
       " Gegentore laut Ergebnis • "+DefV44(c.goals_with_unique_evidence)+" eindeutige Szenen • "+
       DefV44(c.goals_with_origin)+" mit geklärter Entstehung • "+DefV44(c.goals_with_zone)+" mit Zone",Mint);
   if(c.fixtures==0){
    Note(s,"NICHT VERFÜGBAR","Kein abgeschlossenes Spiel in diesem aktiven Archivzweig.",Gold);return;
   }
   foreach(var f in p.fixtures??Array.Empty<DefensiveFixture44>()){
    var dayName=f.day+" • "+(f.name??"Gegner offen");
    string score="Ergebnis "+DefV44(f.gf)+":"+DefV44(f.ga)+" • Gegnerschüsse "+DefV44(f.shots_against)+
                 " • archivierte Gegentore "+DefV44(f.goals_observed)+" • belegte Folgen "+DefV44(f.goal_chain_count);
    var scenes=(p.scenes??Array.Empty<DefensiveScene44>()).Where(r=>r.fixture_id==f.fixture_id).OrderBy(r=>r.minute).ToArray();
    var lines=scenes.Select(r=>(r.minute.HasValue?r.minute+"′":"Zeit offen")+"  |  "+(r.zone??"Ort offen")+"  |  "+
             (r.origin??"Entstehung offen")+(r.linked_own_loss?"  |  Ballverlust zugeordnet, keine Schuldzuschreibung":"")+
             "\n"+String.Join(" · ",(r.participants??Array.Empty<DefensiveParticipant44>()).Select(x=>x.role+": "+x.name)));
    Note(s,dayName,score+(scenes.Length>0?"\n"+String.Join("\n",lines):""),Coral);
    var links=(matches??Array.Empty<MatchView>()).Where(m=>m.day==f.day && m.name==f.name && m.gf==f.gf && m.ga==f.ga).Take(2).ToArray();
    if(scenes.Length>0 && links.Length==1) {
     var b=Btn("Einzelszenen ansehen",false,()=>Max42("Defensive / "+links[0].name,()=>Defense42(links[0],true)));
     b.HorizontalAlignment=HorizontalAlignment.Left;s.Children.Add(b);Gap(s,7);
    }
   }
   void Groups(string title,DefensiveGroup44[] list){
    var values=(list??Array.Empty<DefensiveGroup44>()).Take(8).ToArray();
    Note(s,title,values.Length==0?"Keine ausreichenden Archivbelege.":
      String.Join("\n",values.Select(q=>q.label+" • "+q.count+" Szenen / "+q.matches+" Partien")),values.Length==0?Gold:Lilac);
   }
   Groups("ABSCHLUSSZONEN  /  BERECHNET",p.zones);
   Groups("ENTSTEHUNGSART  /  BERECHNET",p.origins);
   Groups("IN MEHREREN SPIELEN BEOBACHTET  /  BERECHNET",p.recurring);
   foreach(var r in (p.recommendations??Array.Empty<DefensiveRecommendation44>()).Take(6))
    Note(s,"TRAININGSIDEE  /  BERECHNET",r.focus+"\n"+r.reason+"\nMesswert: "+r.measure+
     "\nBasis: "+r.baseline.shots+" Abschlüsse / "+r.baseline.matches+" Partien. "+r.target+
     "\nQuellen: "+String.Join(", ",r.source_ids??Array.Empty<string>()),Sky);
   if((p.recommendations?.Length??0)>0)
    s.Children.Add(Btn("Zur Trainingswerkstatt",false,goTraining));
   Note(s,"EINORDNUNG",String.Join("\n",p.limitations??Array.Empty<string>()),Gold);
  }
  void OpenDefense44Pane(){
   Window win=null;
   win=CreatePinned("Defensive / Letzte fünf Spiele",()=>Defense44Panel(()=>{win.Close();SetTraining();OpenTrainingProposal42();}),true);
   win.WindowState=WindowState.Maximized;win.Show();
  }
  void TestDefense44(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

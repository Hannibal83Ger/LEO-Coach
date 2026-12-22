
using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Diagnostics;
using System.Windows;
using System.Windows.Controls;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Threading.Tasks;

namespace Leo {
 [DataContract] public class PilotRequest44{
  [DataMember] public string team,focus;
  [DataMember] public bool[] fixtures;
  [DataMember] public bool recovery;
 }
 [DataContract] public class PilotSlot44{
  [DataMember] public int index;
  [DataMember] public string unit,quality,reason,benefit,criterion;
  [DataMember] public string[] source_ids;
 }
 [DataContract] public class PilotSource44{
  [DataMember] public string id,label,quality,url;
 }
 [DataContract] public class PilotContext44{
  [DataMember] public string date,team;
  [DataMember] public string[] missing;
  [DataMember] public PilotSource44[] sources;
 }
 [DataContract] public class PilotReply44 {
  [DataMember] public string schema,origin,error,model_error,revision;
  [DataMember] public PilotSlot44[] slots;
  [DataMember] public PilotContext44 context;
  [DataMember] public bool[] fixtures;
  [DataMember] public bool recovery,configured;
 }
 public partial class Board {
  string aiStatus44="Nicht verbunden";
  static TRes Read44<TRes>(string file,string mode,byte[] input=null,int timeout=55000) {
   var pg=Path.Combine(Start.Backend(),"Programm");
   var info=new ProcessStartInfo(Path.Combine(pg,"runtime","python.exe"),
    "-B -X utf8 \""+Path.Combine(pg,file)+"\" \""+Path.Combine(Start.Backend(),"Daten")+"\" "+mode) {
    UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,
    RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true };
   using(var p=Process.Start(info)){
    var output=p.StandardOutput.ReadToEndAsync();var errors=p.StandardError.ReadToEndAsync();
    if(input!=null)p.StandardInput.BaseStream.Write(input,0,input.Length);
    p.StandardInput.Close();
    if(!p.WaitForExit(timeout)){p.Kill();throw new IOException("Zeitlimit für lokale Analyse.");}
    if(p.ExitCode!=0||output.Result.Length>350000)throw new IOException("Lokale Analyse nicht verfügbar.");
    using(var m=new MemoryStream(Encoding.UTF8.GetBytes(output.Result)))
      return (TRes)new DataContractJsonSerializer(typeof(TRes)).ReadObject(m);
   }
  }
  static PilotReply44 LoadPilot44(PilotRequest44 req,bool model=false){
   using(var m=new MemoryStream()){
    new DataContractJsonSerializer(typeof(PilotRequest44)).WriteObject(m,req);
    return Read44<PilotReply44>(req.team=="Erste"?"app_ki_bridge44.py":"training44.py",(model&&Start.ModelAllowed)?"model":"preview",m.ToArray());
   }
  }
  static TrainingDraft BuildPilotDraft44(PilotRequest44 asked,PilotReply44 received,string revision){
   if(received==null||received.schema!="leo.training.preview.v1"||received.revision!=revision||
      received.context?.team!=asked.team||received.recovery!=asked.recovery||
      received.fixtures==null||!received.fixtures.SequenceEqual(asked.fixtures)||
      received.slots==null||received.slots.Length!=21||
      !(received.origin=="evidence_rules"||received.origin=="local_model"))
      throw new IOException("Vorschau passt nicht zum aktuellen Spielstand und zu dieser Mannschaft.");
   var p=new TrainingDraft{fixtures=(bool[])asked.fixtures.Clone(),recoveryMonday=asked.recovery};
   for(int i=0;i<21;i++){
    var s=received.slots[i];int day=i/3,slot=i%3;
    if(s==null||s.index!=i||s.source_ids==null||s.source_ids.Length==0)throw new IOException("Unvollständige Einheiten.");
    if(Blocked(p,day,slot)||p.fixtures[day]&&slot==1){
     var expected=Blocked(p,day,slot)?"Erholung":"Partie";
     if(s.unit!=expected)throw new IOException("Plan verletzt die feste Spiel- oder Erholungsregel.");
     p.slots[i]="Frei";continue;
    }
    if(!Sessions.Contains(s.unit)||s.unit=="Erholung"||p.fixtures[day]&&s.unit!="Frei")
      throw new IOException("Einheit nicht erlaubt.");
    p.slots[i]=s.unit;
   }
   return p;
  }
  UIElement PilotEvidence44(PilotReply44 reply){
   var s=Stack(); s.Children.Add(T(reply.origin=="local_model"?"KI-EMPFEHLUNG · lokal validiert":"BERECHNET · Belegbasierter Vorschlag",15,Mint,true));
   if(!String.IsNullOrEmpty(reply.model_error))s.Children.Add(T(reply.model_error,12,Gold));
   foreach(var gap in reply.context?.missing??Array.Empty<string>())
    s.Children.Add(T("NICHT VERFÜGBAR · "+gap,11,Muted));
   var e=new Expander{Header="Quellen und Datengrenzen",Foreground=Text};
   var es=Stack();
   foreach(var source in reply.context?.sources??Array.Empty<PilotSource44>())
      es.Children.Add(T(source.quality+" · "+source.label+(source.url!=null?" · "+source.url:""),11,Muted));
   e.Content=es;s.Children.Add(e);
   for(int d=0;d<7;d++){
    var day=Stack();
    foreach(var row in reply.slots.Skip(3*d).Take(3)){
     day.Children.Add(T(row.quality+" · "+row.unit+" · "+row.benefit,12,Mint,true));
     day.Children.Add(T("Warum: "+row.reason+"\nMessen: "+row.criterion,11,Muted));
    }
    s.Children.Add(new Expander{Header=Days[d]+" · Gründe und Erfolgskriterien",Foreground=Text,Content=day});
   }
   return B(s,Panel,9,10);
  }
  internal void TestTrainingPilot44(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

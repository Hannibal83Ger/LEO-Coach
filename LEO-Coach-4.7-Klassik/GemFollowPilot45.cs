using System;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 [DataContract] public class GemFollowAsk45{
  [DataMember] public string op,revision;
  [DataMember(EmitDefaultValue=false)] public string source_revision;
  [DataMember(EmitDefaultValue=false)] public long? n;
 }
 [DataContract] public class GemFollowNow45{
  [DataMember] public string checked_at,club;
  [DataMember] public int? ca,pa,age,ca_change;
  [DataMember] public long? market;
 }
 [DataContract] public class GemFollowCheck45{
  [DataMember] public int months;
  [DataMember] public string due,state;
  [DataMember] public GemFollowNow45 current;
 }
 [DataContract] public class GemFollowRow45{
  [DataMember] public string player,pos,based_on,base_club;
  [DataMember] public int? base_ca,base_pa,base_age;
  [DataMember] public long? base_market;
  [DataMember] public GemFollowCheck45[] checks;
 }
 [DataContract] public class GemFollowReply45{
  [DataMember] public string schema,revision,index_date,error;
  [DataMember] public GemFollowRow45[] rows;
  [DataMember] public int captures;
 }
 public partial class Board{
  GemFollowReply45 ReadGemFollow45(GemFollowAsk45 req){
   using(var m=new MemoryStream()){
    new DataContractJsonSerializer(typeof(GemFollowAsk45)).WriteObject(m,req);
    var result=Read44<GemFollowReply45>("app_gem_follow45.py","follow",m.ToArray(),9000);
    if(result?.schema!="leo.gem.followup.v1"||result.revision!=req.revision||result.rows==null)
      throw new IOException(result?.error??"Keine passende Wiedervorlage.");
    return result;
   }
  }
  void DrawGemFollow45(StackPanel panel,GemFollowReply45 packet){
   panel.Children.Clear();
   Note(panel,"6 · 12 · 24 SPIELMONATE","Aktueller Index: "+(packet.index_date??"nicht belegt")+
     ". Ein späterer Index ist eine heutige Momentaufnahme, kein nachträglicher Wert für den exakten Stichtag.",Mint);
   if(packet.rows.Length==0)Note(panel,"NOCH KEINE BEOBACHTUNGEN","Gehe in Scouting & GEM zum Einkaufskritiker und wähle bei einem externen Kandidaten „Weiter beobachten“.",Gold);
   foreach(var row in packet.rows){
    var box=Stack();box.Children.Add(T("Ausgangspunkt "+row.based_on+" · "+row.pos+" · "+row.base_club+
      " · CA "+(row.base_ca?.ToString()??"offen")+" · Marktwert "+Money45(row.base_market),12,Muted));
    foreach(var c in row.checks??Array.Empty<GemFollowCheck45>()){
     var now=c.current;
     string state;
     switch(c.state){
      case "retained_observation":
      case "comparable_now":
       state=(c.state=="retained_observation"?"Gemerkt vom ":"Indexvergleich vom ")+now.checked_at+" · CA "+(now.ca?.ToString()??"offen")+" · Änderung "+
             (now.ca_change?.ToString("+#;-#;0")??"offen")+" · "+now.club+" · Marktwert "+Money45(now.market);break;
      case "not_due":state="noch nicht fällig";break;
      case "new_index_missing":state="fällig, neuer Index fehlt";break;
      case "player_unavailable":state="Spieler in diesem Index nicht eindeutig verfügbar";break;
      default:state="Indexdatum nicht belegt";break;
     }
     Note(box,c.months+" Monate · "+c.due,state,c.state=="comparable_now"?Sky:Gold);
    }
    panel.Children.Add(new Expander{Header=row.player,Content=box,Foreground=Text});
   }
  }
  void OpenGemFollow45(){
   var w=new Window{Owner=this,Title="GEM-Wiedervorlage",Width=850,Height=690,Background=BG,Foreground=Text,
       WindowStartupLocation=WindowStartupLocation.CenterOwner};
   var s=Stack();s.Margin=new Thickness(16);
   s.Children.Add(WolkeText("GEM-Wiedervorlage",24,WolkeInk(),true));var body=Stack();s.Children.Add(body);
   void Fetch(){
    try{CheckOfflineSnapshot();DrawGemFollow45(body,ReadGemFollow45(new GemFollowAsk45{op="report",revision=model.revision}));}
    catch(Exception){body.Children.Clear();Note(body,"NICHT VERFÜGBAR","Für die aktive Karriere fehlt eine bestätigte Quelle.",Gold);}
   }
   s.Children.Add(Btn("Mit aktuellem Index vergleichen",false,Fetch));
   s.Children.Add(Btn("Fällige Beobachtungen merken",false,()=>{
    try{
     CheckOfflineSnapshot();var packet=ReadGemFollow45(new GemFollowAsk45{op="capture",revision=model.revision});
     DrawGemFollow45(body,packet);
     Note(body,"WIEDERVORLAGE",packet.captures+" neue datierte Beobachtung(en) gespeichert.",Mint);
    }catch(Exception){Note(body,"NICHT GESPEICHERT","Nur ein bestätigter aktueller Index kann Beobachtungen liefern.",Gold);}
   }));
   Fetch();w.Content=ScrollLeo(s);w.ShowDialog();
  }
  internal void TestGemFollowRead45(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

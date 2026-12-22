using System;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 [DataContract] public class KiMemoryAsk45{
  [DataMember] public string op,revision;
  [DataMember(EmitDefaultValue=false)] public string domain,subject,origin,decision,id,outcome,note;
 }
 [DataContract] public class KiMemoryRow45{
  [DataMember] public string id,game_date,domain,subject,origin,decision,outcome,note,observed_date;
 }
 [DataContract] public class KiMemoryReply45{
  [DataMember] public string schema,revision,current_date,error;
  [DataMember] public int total,accepted,rejected,deferred,observations,pending,improved,unchanged,worsened,not_assessable;
  [DataMember] public KiMemoryRow45[] rows;
 }
 public partial class Board {
  KiMemoryReply45 KiMemory45(KiMemoryAsk45 request){
   using(var m=new MemoryStream()){
    new DataContractJsonSerializer(typeof(KiMemoryAsk45)).WriteObject(m,request);
    var result=Read44<KiMemoryReply45>("app_decision_memory45.py","ledger",m.ToArray(),7000);
    if(!String.IsNullOrEmpty(result?.error))throw new IOException(result.error);
    if(result?.schema!="leo.memory.v1"||result.revision!=request.revision||result.rows==null)throw new IOException("Gedächtnis nicht verfügbar.");
    return result;
   }
  }
  UIElement KiMemoryButton45()=>Btn("Was hat LEO gelernt?",false,OpenKiMemory45);
  void OpenKiMemory45(){
   var w=new Window{Owner=this,Title="Was hat LEO gelernt?",Width=900,Height=690,Background=BG,Foreground=Text,
       WindowStartupLocation=WindowStartupLocation.CenterOwner};
   var s=Stack();s.Margin=new Thickness(16);
   s.Children.Add(WolkeText("Was hat LEO gelernt?",25,WolkeInk(),true));
   var status=T("Nur von dir gemerkte Entscheidungen dieser Karriere. Beobachtungen werden nicht als Modelltraining ausgegeben.",12,Muted);
   s.Children.Add(status);var body=Stack();s.Children.Add(body);
   void Draw(){
    body.Children.Clear();
    KiMemoryReply45 packet;
    try{CheckOfflineSnapshot();packet=KiMemory45(new KiMemoryAsk45{op="report",revision=model.revision});}
    catch(Exception){Note(body,"NICHT VERFÜGBAR","Lokales Gedächtnis ist für diese Karriere nicht zugänglich.",Gold);return;}
    Note(body,"ENTSCHEIDUNGEN",packet.total+" gemerkt · "+packet.accepted+" angenommen · "+packet.rejected+
     " abgelehnt · "+packet.deferred+" vertagt",Mint);
    Note(body,"SPÄTERE MANUELLE BEOBACHTUNGEN",packet.improved+" verbessert · "+packet.unchanged+
     " unverändert · "+packet.worsened+" verschlechtert · "+packet.not_assessable+
     " nicht auswertbar · "+packet.pending+" noch offen. Das sind keine nachgewiesenen Ursachen.",Gold);
    foreach(var item in packet.rows)
     Note(body,item.game_date+" · "+item.subject,DecisionName45(item.decision)+(item.outcome==null?"":" · "+OutcomeName45(item.outcome)+
          " am "+item.observed_date+"\n"+item.note),Sky);
    var eligible=packet.rows.Where(x=>x.decision=="accepted"&&String.CompareOrdinal(x.game_date,packet.current_date)<0).ToArray();
    if(eligible.Length==0)return;
    const string headline="Beobachtung zu einem späteren Spielstand eintragen";
    body.Children.Add(T(headline,15,Mint,true));
    var picker=DarkSelect(350,eligible.Select(x=>x.game_date+" · "+x.subject).ToArray(),0);
    var labels=new[]{"Verbessert","Unverändert","Verschlechtert","Nicht auswertbar"};
    var values=new[]{"improved","unchanged","worsened","not_assessable"};
    var state=DarkSelect(190,labels,0);
    var memo=new TextBox{MaxLength=300,MinWidth=260,Margin=new Thickness(6)};
    body.Children.Add(picker);body.Children.Add(state);body.Children.Add(T("Beobachtung / Beleg kurz notieren",12,Muted));body.Children.Add(memo);
    body.Children.Add(Btn("Beobachtung speichern",true,()=>{
      if(String.IsNullOrWhiteSpace(memo.Text)){status.Text="Beschreibe kurz, woran du das Ergebnis gemessen hast.";return;}
      try{
       KiMemory45(new KiMemoryAsk45{op="outcome",revision=packet.revision,id=eligible[picker.SelectedIndex].id,
                 outcome=values[state.SelectedIndex],note=memo.Text.Trim()});
       status.Text="Beobachtung in dieser Karriere gespeichert.";Draw();
      }catch(Exception){status.Text="Nicht gespeichert. Prüfe den aktuellen Spielstand und die Eingabe.";}
    }));
   }
   Draw();w.Content=ScrollLeo(s);w.ShowDialog();
  }
  static string DecisionName45(string x)=>x=="accepted"?"Angenommen":x=="rejected"?"Abgelehnt":"Vertagt";
  static string OutcomeName45(string x)=>x=="improved"?"Verbessert":x=="unchanged"?"Unverändert":x=="worsened"?"Verschlechtert":"Nicht auswertbar";
  internal void TestKiMemoryRead45(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

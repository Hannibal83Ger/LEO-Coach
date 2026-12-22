using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Globalization;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 [DataContract] public class ScoutReq45{
  [DataMember] public bool model;
  [DataMember] public string position,query;
  [DataMember] public long ceiling;
  [DataMember] public int age;
 }
 [DataContract] public class ScoutPerson45 {
  [DataMember] public string name,club,position,contract_end;
  [DataMember] public int? age,minutes;
  [DataMember] public long? value_low,value_high,n;
 }
 [DataContract] public class ScoutCritic45 {
  [DataMember] public bool internal_checked,youth_squad_verified,tactical_cause_verified,actual_fee_verified,candidate_wage_verified;
  [DataMember] public string[] checks;
 }
 [DataContract] public class ScoutReply45 {
  [DataMember] public string schema,revision,date,origin,position,initial,verdict,action,financial_month,model_error,source_revision;
  [DataMember] public long? wage_headroom,transfer_catalogue,total_raw;
  [DataMember] public ScoutPerson45[] @internal,@external;
  [DataMember] public ScoutCritic45 critic;
 }
 public partial class Board {
  static ScoutReply45 ReadKiScout45(ScoutReq45 req){
   if(!Start.ModelAllowed)req.model=false;
   using(var m=new MemoryStream()){
    new DataContractJsonSerializer(typeof(ScoutReq45)).WriteObject(m,req);
    return Read44<ScoutReply45>("app_scout_bridge45.py","scout",m.ToArray());
   }
  }
  static string Money45(long? n)=>n.HasValue?n.Value.ToString("N0",CultureInfo.GetCultureInfo("de-DE")):"nicht belegt";
  void DrawKiScout45(StackPanel panel,ScoutReply45 r){
   if(r?.schema!="leo.scout.preview.v1"||r.revision!=model.revision||r.critic==null||r.@internal==null||r.@external==null||
      !new[]{"internal","scout","wait"}.Contains(r.verdict))throw new IOException("Keine passende Scouting-Auswertung.");
   panel.Children.Clear();
   var title=r.verdict=="internal"?"Erst intern prüfen":r.verdict=="scout"?"Beobachten, nicht kaufen":"Vorläufig nicht kaufen";
   Note(panel,(r.origin=="local_model_critic"?"KI-EINKAUFSKRITIKER · ":"REGELBASIERT · ")+title,r.action,Mint);
   Note(panel,"QUELLENSTAND · "+r.date,"Monatsbudget ("+(r.financial_month??"nicht belegt")+") "+Money45(r.transfer_catalogue)+
     " · Gehaltsspielraum "+Money45(r.wage_headroom)+". Kein Nachweis für heutige Ablöse, Gehalt oder aktuelle Verfügbarkeit.",Gold);
   if(r.model_error!=null)Note(panel,"REGELVORSCHLAG",r.model_error,Gold);
   foreach(var x in r.@internal)
     Note(panel,"INTERN · "+x.name,(x.age?.ToString()??"Alter offen")+" J. · "+(x.minutes?.ToString()??"Minuten offen")+
       " Min. · Vertrag bis "+(x.contract_end??"nicht belegt")+". Positionsnachweis; Rollenfit offen.",Sky);
   foreach(var x in r.@external){
     Note(panel,"BEOBACHTEN · "+x.name,(x.club??"Verein offen")+" · "+(x.position??r.position)+" · "+(x.age?.ToString()??"?")+
       " J. · Marktwert "+Money45(x.value_low)+" bis "+Money45(x.value_high)+". Keine Ablöse.",Lilac);
     if(x.n.HasValue&&r.source_revision!=null)
       panel.Children.Add(Btn("Weiter beobachten: "+x.name,false,()=>{
        try{
         CheckOfflineSnapshot();if(model.revision!=r.revision)throw new IOException();
         ReadGemFollow45(new GemFollowAsk45{op="add",n=x.n,revision=r.revision,source_revision=r.source_revision});
         MessageBox.Show("Für diese Karriere gemerkt. Wiedervorlage nach 6, 12 und 24 Spielmonaten.","GEM-Wiedervorlage");
        }catch(Exception){MessageBox.Show("Nicht vorgemerkt. Scouting-Index oder Spieler-ID ist nicht eindeutig.","GEM-Wiedervorlage");}
       }));
   }
   Note(panel,"PRÜFLISTE",String.Join(" · ",r.critic.checks??Array.Empty<string>())+
       ". Jugendkader und taktischer Bedarf sind nicht vollständig geprüft. Höchstens erste Seite des Indexes.",Gold);
  }
  void OpenKiScout45(){
   var w=new Window{Owner=this,Title="GEM · Einkaufskritiker",Width=900,Height=690,Background=BG,Foreground=Text,
       WindowStartupLocation=WindowStartupLocation.CenterOwner};
   var s=Stack();s.Margin=new Thickness(16);
   s.Children.Add(WolkeText("Vergleiche interne und externe Optionen, ohne zu verpflichten",22,WolkeInk(),true));
   var choices=new[]{"GK","DL","DC","DR","WBL","WBR","DM","ML","MC","MR","AML","AMC","AMR","STC"};
   s.Children.Add(T("Position · Marktwert-Obergrenze in ganzen Euro · Maximalalter · optionaler Namensfilter",12,Muted));
   var inputs=new WrapPanel();var pos=DarkSelect(95,choices,2);
   var limit=new TextBox{Width=150,MaxLength=11,Margin=new Thickness(6)};
   var age=new TextBox{Width=60,Text="25",MaxLength=2,Margin=new Thickness(6)};
   var q=new TextBox{Width=195,MaxLength=80,Margin=new Thickness(6)};
   inputs.Children.Add(pos);inputs.Children.Add(limit);inputs.Children.Add(age);inputs.Children.Add(q);s.Children.Add(inputs);
   var buttons=new WrapPanel();s.Children.Add(buttons);var status=T("",12,Muted);s.Children.Add(status);var r=Stack();s.Children.Add(r);
   var feedback=new WrapPanel();s.Children.Add(feedback);
   bool busy=false,closed=false;w.Closed+=(o,e)=>closed=true;
   async void Run(bool ask){
    ask=ask&&Start.ModelAllowed;
    if(busy)return;
    if(!Int64.TryParse(limit.Text,out var max)||max<1||max>10000000000||
       !Int32.TryParse(age.Text,out var a)||a<16||a>45){status.Text="Marktwert-Obergrenze in Euro und Alter 16–45 angeben.";return;}
    if(ask&&MessageBox.Show(w,"Qwen einmalig lokal für Vorschlag und kritische Gegenprüfung starten?", "Lokale KI",
        MessageBoxButton.YesNo,MessageBoxImage.Question)!=MessageBoxResult.Yes)return;
    var request=new ScoutReq45{model=ask,position=(string)pos.SelectedItem,ceiling=max,age=a,query=q.Text.Trim()};
    busy=true;feedback.Children.Clear();status.Text="Lese Kader und Scouting-Index …";
    try{
     var packet=await Task.Run(()=>ReadKiScout45(request));
     if(closed)return;
     CheckOfflineSnapshot();DrawKiScout45(r,packet);status.Text="Prüfbericht bereit. Nichts gespeichert.";
     foreach(var decision in new[]{"accepted","rejected","deferred"}){
      feedback.Children.Add(Btn("Merken: "+DecisionName45(decision),false,()=>{
       try{
        KiMemory45(new KiMemoryAsk45{op="record",revision=packet.revision,domain="scout",
            subject="Scout: "+packet.position+" · "+packet.verdict+" · Suchgrenze "+request.ceiling,
            origin=packet.origin,decision=decision});
        status.Text="Entscheidung für diese Karriere gemerkt.";
       }catch(Exception){status.Text="Dieses Ergebnis konnte in der aktuellen Karriere nicht gemerkt werden.";}
      }));
     }
    }catch(Exception){if(!closed)status.Text="Keine belastbare Auswertung für den aktiven Index verfügbar.";}
    finally{busy=false;}
   }
   buttons.Children.Add(Btn("Mit Daten prüfen",false,()=>Run(false)));
   if(Start.ModelAllowed)buttons.Children.Add(Btn("Lokale KI und Kritiker",true,()=>Run(true)));
   w.Content=ScrollLeo(s);w.ShowDialog();
  }
  internal void TestScoutKi45(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

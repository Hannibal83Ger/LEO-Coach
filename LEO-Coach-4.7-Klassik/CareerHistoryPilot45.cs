using System;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 [DataContract] public class HistoryAsk45{[DataMember] public string revision;}
 [DataContract] public class HistoryGame45{
  [DataMember] public string day,competition;
  [DataMember] public int gf,ga;
 }
 [DataContract] public class HistoryZone45{[DataMember] public string name;[DataMember] public int count;}
 [DataContract] public class HistoryOpponent45{
  [DataMember] public string name;
  [DataMember] public int wins,draws,losses,goals_for,goals_against,evidence_matches;
  [DataMember] public HistoryGame45[] fixtures;
  [DataMember] public HistoryZone45[] zones;
 }
 [DataContract] public class HistoryTactic45{
  [DataMember] public string id,name,style,mentality,first,last;
  [DataMember] public int days,marked_days;
  [DataMember] public bool current;
 }
 [DataContract] public class CareerHistory45{
  [DataMember] public string schema,revision,day,error;
  [DataMember] public int opponent_window,tactic_window;
  [DataMember] public HistoryOpponent45[] opponents;
  [DataMember] public HistoryTactic45[] tactics;
  [DataMember] public string[] limits;
 }
 public partial class Board{
  UIElement KiHistoryButton45()=>Btn("Gegnerakten & Taktikbibliothek",false,OpenCareerHistory45);
  CareerHistory45 ReadCareerHistory45(string stamp){
   using(var m=new MemoryStream()){
    new DataContractJsonSerializer(typeof(HistoryAsk45)).WriteObject(m,new HistoryAsk45{revision=stamp});
    var r=Read44<CareerHistory45>("app_career_archive45.py","history",m.ToArray(),18000);
    if(r?.schema!="leo.history.v1"||r.revision!=stamp||r.opponents==null||r.tactics==null)throw new IOException("Keine passende Archivquelle.");
    return r;
   }
  }
  void DrawCareerHistory45(StackPanel panel,CareerHistory45 r){
   panel.Children.Clear();
   var tabs=new TabControl{MaxHeight=690,Background=BG,Foreground=Text};
   var foes=Stack();foes.Margin=new Thickness(10);
   foes.Children.Add(T("Gegnerakten · bis zu "+r.opponent_window+" abgeschlossene Partien",20,WolkeInk(),true));
   if(r.opponents.Length>0){
    var pick=DarkSelect(340,r.opponents.Select(x=>x.name).ToArray(),0);
    foes.Children.Add(pick);var chosen=Stack();foes.Children.Add(chosen);
    void DrawOpponent(){
     if(pick.SelectedIndex<0)return;
     var o=r.opponents[pick.SelectedIndex];chosen.Children.Clear();
     Note(chosen,o.name,o.fixtures.Length+" belegte Begegnungen · "+o.wins+" Siege · "+o.draws+" Remis · "+
           o.losses+" Niederlagen · Tore "+o.goals_for+":"+o.goals_against,Mint);
     foreach(var game in o.fixtures)Note(chosen,game.day,game.gf+":"+game.ga+" · "+game.competition,Sky);
     if(o.zones.Length>0)Note(chosen,"BELEGTE GEGENTOR-ZONEN",String.Join(" · ",o.zones.Select(x=>x.name+" ("+x.count+")"))+
          " · aus "+o.evidence_matches+" aktuellen Begegnungen mit Zonenbelegen.",Gold);
     else Note(chosen,"DATENGRENZE","Keine passenden Zonenbelege in den letzten fünf Archivpartien.",Gold);
    }
    pick.SelectionChanged+=(o,e)=>DrawOpponent();DrawOpponent();
   }else Note(foes,"NICHT VERFÜGBAR","Keine Begegnungen in dieser Karriere belegt.",Gold);
   tabs.Items.Add(new TabItem{Header="Gegnerakten",Content=ScrollLeo(foes)});
   var tact=Stack();tact.Margin=new Thickness(10);
   Note(tact,"BIBLIOTHEK · "+r.day,"Maximal "+r.tactic_window+" Save-Revisionen dieser Karriere. Markierung ist kein Match-Einsatznachweis.",Gold);
   foreach(var row in r.tactics)Note(tact,(row.current?"AKTUELL MARKIERT · ":"")+row.name,
     row.style+" · Mentalität "+row.mentality+" · "+row.first+" bis "+row.last+" · an "+row.days+
     " Save-Tagen belegt · an "+row.marked_days+" Save-Tagen manuell markiert · Fassung "+row.id,row.current?Mint:Sky);
   if(r.tactics.Length==0)Note(tact,"NICHT VERFÜGBAR","Keine belegten Taktikfassungen.",Gold);
   tabs.Items.Add(new TabItem{Header="Taktikbibliothek",Content=ScrollLeo(tact)});
   panel.Children.Add(tabs);
  }
  async void OpenCareerHistory45(){
   var w=new Window{Owner=this,Title="Gegnerakten und Taktikbibliothek",Width=1000,Height=760,
        Background=BG,Foreground=Text,WindowStartupLocation=WindowStartupLocation.CenterOwner};
   var s=Stack();s.Margin=new Thickness(16);w.Content=s;
   var msg=T("Lese das lokale Karrierearchiv …",13,Muted);s.Children.Add(msg);
   string stamp=model.revision;bool closed=false;w.Closed+=(o,e)=>closed=true;w.Show();
   try{
    var packet=await Task.Run(()=>ReadCareerHistory45(stamp));
    if(closed)return;
    CheckOfflineSnapshot();if(model.revision!=stamp)throw new IOException();
    DrawCareerHistory45(s,packet);
   }catch(Exception){if(!closed)msg.Text="Archiv oder Taktikquelle für diese Karriere nicht verfügbar.";}
  }
  internal void TestCareerHistoryKi45(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

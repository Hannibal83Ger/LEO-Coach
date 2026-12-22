using System;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Windows;
using System.Windows.Controls;
using System.Threading.Tasks;
using System.Windows.Threading;

namespace Leo {
 [DataContract] public class PlayerDevelopmentReq45 {
  [DataMember] public int uid;
  [DataMember] public string op,revision,expected_source;
 }
 [DataContract] public class PlayerChange45 {
  [DataMember] public string key;
  [DataMember] public int before,after,delta;
 }
 [DataContract] public class PlayerProgress45 {
  [DataMember] public string state,first,last,build;
  [DataMember] public int compared,proven_days,sample_days,conflicting_days;
  [DataMember] public PlayerChange45[] changes;
 }
 [DataContract] public class PlayerPlayed45 {
  [DataMember] public string day,source_day,opponent,competition,position;
  [DataMember] public int fixture;
  [DataMember] public bool? starter;
  [DataMember] public double? minutes,goals,assists,rating;
 }
 [DataContract] public class PlayerDevelopment45 {
  [DataMember] public string schema,revision,date,player,catalogue_date,catalogue_source,error;
  [DataMember] public int uid,attributes,stored,covered,archive_window;
  [DataMember] public bool catalogue_saved,just_saved;
  [DataMember] public PlayerProgress45 progress;
  [DataMember] public PlayerPlayed45[] played;
 }
 public partial class Board {
  static PlayerDevelopment45 ReadPlayerDevelopment45(int uid,string rev,bool remember,string expectedSource){
   var req=new PlayerDevelopmentReq45{uid=uid,op=remember?"remember":"read",revision=rev,expected_source=expectedSource};
   using(var m=new MemoryStream()){
    new DataContractJsonSerializer(typeof(PlayerDevelopmentReq45)).WriteObject(m,req);
    return Read44<PlayerDevelopment45>("app_player_development45.py","player-development",m.ToArray(),12000);
   }
  }
  Button PlayerDevelopmentButton45(int uid,bool selftest=false)=>Btn("Entwicklungsakte öffnen",false,()=>OpenPlayerDevelopment45(uid,selftest));
  void DrawPlayerDevelopment45(StackPanel panel,int uid,PlayerDevelopment45 r){
   if(r?.schema!="leo.player.development.v1"||r.revision!=model.revision||r.uid!=uid||r.played==null||
      r.progress?.changes==null||r.covered>r.archive_window||r.played.Length>r.covered)throw new IOException("Keine passende Entwicklungsakte.");
   panel.Children.Clear();
   panel.Children.Add(WolkeText(r.player,28,WolkeInk(),true));
   Note(panel,"ATTRIBUTSTAND",(r.catalogue_date==null?"Kein geprüfter Katalogstand verfügbar.":
    r.catalogue_date+" · "+r.attributes+" belegte Attribute · "+(r.catalogue_saved?"vorgemerkt":"noch nicht vorgemerkt")+"." )+
    " "+r.stored+" lokal vorgemerkte Beobachtung(en).",Mint);
   var p=r.progress;
   if(p.state=="comparable"){
    Note(panel,"VERGLEICH "+p.first+" → "+p.last,p.compared+" gemeinsame Attribute · "+p.sample_days+" Messtage im Build "+p.build+
      ". Veränderungen belegen keine Trainingswirkung.",Mint);
    if(p.changes.Length==0)Note(panel,"KEINE ÄNDERUNG","Die gemeinsam belegten Attribute sind unverändert.",Muted);
    else panel.Children.Add(DossierTable42(new[]{"Attribut","Vorher","Nachher","Differenz"},p.changes.Select(x=>new[]{
      AttrLabel45(x.key),x.before.ToString(),x.after.ToString(),x.delta.ToString("+0;-0;0",German)}).ToArray()));
   }else Note(panel,"KEIN ATTRIBUTTREND",p.state=="no_common_attributes"?"Keine gemeinsamen Attribute in den belegten Ständen.":
              "Zwei verschiedene, eindeutige Spieltage im selben FM-Build nötig.",Gold);
   if(p.conflicting_days>0)Note(panel,"WIDERSPRUCH",p.conflicting_days+" Tage mit abweichenden Katalogwerten wurden nicht verglichen.",Gold);
   Gap(panel,8);
   Note(panel,"EINSÄTZE AUS SPIELBERICHTEN",r.played.Length+" belegte Einsätze · "+r.covered+" verwertbare Spielerbögen aus "+
     r.archive_window+" Archivpartien. Fehlende Bögen zählen nicht als Nichteinsatz. Matchposition ist keine Rolle.",Sky);
   if(r.played.Length>0)panel.Children.Add(DossierTable42(
     new[]{"Gegner","Spieltag","Position","Start","Min.","Tore","Vorlagen","Note","Beleg"},
     r.played.Select(x=>new[]{x.opponent??"Nicht belegt",x.day,x.position??"–",
       x.starter.HasValue?(x.starter.Value?"Ja":"Nein"):"–",F42(x.minutes),F42(x.goals),F42(x.assists),F42(x.rating),"#"+x.fixture+" · "+x.source_day}).ToArray()));
  }
  static string AttrLabel45(string k){
   switch(k){
    case "finishing":return "Abschluss";
    case "passing":return "Passen";
    case "heading":return "Kopfball";
    case "technique":return "Technik";
    case "first_touch":return "Ballannahme";
    case "pace":return "Schnelligkeit";
    case "anticipation":return "Antizipation";
    case "stamina":return "Ausdauer";
    case "strength":return "Kraft";
    case "off_the_ball":return "Ohne Ball";
    case "positioning":return "Stellungsspiel";
    case "tackling":return "Tackling";
    default:return k.Replace('_',' ');
   }
  }
  void OpenPlayerDevelopment45(int uid,bool selftest){
   var w=new Window{Owner=this,Title="Entwicklungsakte · LEO",Width=1080,Height=760,MinWidth=860,MinHeight=570,Background=BG,
    Foreground=Text,WindowStartupLocation=WindowStartupLocation.CenterOwner};
   var s=Stack();s.Margin=new Thickness(16);
   s.Children.Add(WolkeText("SPIELERENTWICKLUNG  /  LOKALES ARCHIV",12,WolkeMint(),true));
   var status=T("",13,Muted);s.Children.Add(status);
   var panel=Stack();s.Children.Add(panel);
   var remember=Btn("Datierten Attributstand merken",true,()=>{});s.Children.Add(remember);
   remember.IsEnabled=false;
   bool busy=false,closed=false;
   PlayerDevelopment45 last=null;
   remember.Click+=(o,e)=>Run(true);
   w.Closed+=(o,e)=>closed=true;
   async void Run(bool save){
    if(busy||closed)return;
    CheckOfflineSnapshot();string rev=model.revision;
    if(save&&(last?.revision!=rev||last.catalogue_saved||last.catalogue_date==null)){
     status.Text="Der Stand ist bereits gemerkt oder nicht mehr aktuell.";return;
    }
    busy=true;remember.IsEnabled=false;status.Text="Lese Katalog und vorhandene Spielberichte.";
    try{
     string source=save?last.catalogue_source:null;
     var r=await Task.Run(()=>ReadPlayerDevelopment45(uid,rev,save,source));
     if(closed)return;
     CheckOfflineSnapshot();
     DrawPlayerDevelopment45(panel,uid,r);last=r;
     remember.IsEnabled=r.catalogue_date!=null&&!r.catalogue_saved;
     status.Text=save?(r.just_saved?"Attributstand lokal gemerkt.":"Attributstand war schon gemerkt."):"Datenstand "+r.date+" · Nur Lesen. Kein Modell gestartet.";
    }catch(Exception){
     if(!closed){status.Text="Keine eindeutige Entwicklungsakte für den aktuellen Spielstand.";panel.Children.Clear();}
    }finally{busy=false;}
   }
   w.Content=ScrollLeo(s);string fail=null;
   if(selftest){
    w.ShowInTaskbar=false;w.ShowActivated=false;w.Opacity=0;
    var limit=DateTime.UtcNow.AddSeconds(22);
    var timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(100)};
    timer.Tick+=(o,e)=>{
     if(busy&&DateTime.UtcNow<limit)return;
     if(busy||String.IsNullOrWhiteSpace(last?.player)||last.played.Length<2||last.catalogue_date==null||panel.Children.Count<5)
      fail="Entwicklungsakte UI: "+status.Text;
     w.Close();
    };
    w.Loaded+=(o,e)=>timer.Start();w.Closed+=(o,e)=>timer.Stop();
   }
   w.Loaded+=(o,e)=>Run(false);w.ShowDialog();if(fail!=null)throw new IOException(fail);
  }
  internal void TestPlayerDevelopment45(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

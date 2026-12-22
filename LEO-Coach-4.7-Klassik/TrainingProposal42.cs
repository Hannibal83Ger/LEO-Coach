using System.IO;
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 public partial class Board {
  static readonly string[] TrainingFocus42={"Kader ausbalancieren","Taktisches Zusammenspiel","Spielerentwicklung","Belastung reduzieren"};
  static DateTime? TrainingDay42(string value){
   return DateTime.TryParseExact(value,"yyyy-MM-dd",CultureInfo.InvariantCulture,DateTimeStyles.None,out var d)?d:(DateTime?)null;
  }
  static DateTime TrainingMonday42(DateTime day){
   return day.Date.AddDays((8-(int)day.DayOfWeek)%7);
  }
  static WolkeFixture[] TrainingFixtures42(int team,DateTime monday,DateTime saveDay,WolkeClubData info){
   var datum=TrainingDay42(info?.date);
   if(team!=0||!datum.HasValue||datum.Value>saveDay)return Array.Empty<WolkeFixture>();
   return (info.future??Array.Empty<WolkeFixture>()).Where(f=>f!=null&&TrainingDay42(f.day) is DateTime d&&
     d>=saveDay&&d>=monday.AddDays(-1)&&d<monday.AddDays(7)).OrderBy(f=>f.day).ToArray();
  }
  static string TrainingFocusDefault42(int team)=>team==1?TrainingFocus42[1]:team>=2?TrainingFocus42[2]:TrainingFocus42[0];
  static TrainingDraft BuildTrainingProposal42(int team,string focus,bool[] fixtureFlags,bool previousSunday){
   if(fixtureFlags==null||fixtureFlags.Length!=7)throw new ArgumentException("Sieben Spieltagsmarkierungen erforderlich.");
   var p=new TrainingDraft{fixtures=(bool[])fixtureFlags.Clone(),recoveryMonday=previousSunday};
   string[] primary;
   switch(focus){
    case "Taktisches Zusammenspiel":primary=new[]{"Taktik MB/OB","Spielaufbau","Defensivform","Taktik MB/OB","Ballbesitz","Standards","Technik"};break;
    case "Spielerentwicklung":primary=new[]{"Technik","Ballbesitz","Abschlüsse","Technik","Spielaufbau","Technik","Frei"};break;
    case "Belastung reduzieren":primary=new[]{"Regeneration leicht","Technik","Regeneration leicht","Taktik MB/OB","Technik","Regeneration leicht","Frei"};break;
    default:primary=new[]{"Spielaufbau","Technik","Defensivform","Taktik MB/OB","Standards","Abschlüsse","Frei"};break;
   }
   for(int d=0;d<7;d++){
    var i=d*3;
    bool recovery=d==0?previousSunday:p.fixtures[d-1];
    bool prep=d<6&&p.fixtures[d+1];
    if(p.fixtures[d]){
     p.slots[i]="Frei";p.slots[i+2]="Frei"; // Partie and locked recovery are rendered independently.
    }else if(recovery){
     p.slots[i+2]="Frei";
    }else if(prep){
     p.slots[i]="Spielvorbereitung";p.slots[i+1]="Standards";p.slots[i+2]="Frei";
    }else{
     p.slots[i]=primary[d];
     p.slots[i+1]=focus==TrainingFocus42[3]||d==6?"Frei":
       focus==TrainingFocus42[2]?(d%2==0?"Technik":"Ballbesitz"):
       d%2==0?"Standards":"Taktik MB/OB";
     p.slots[i+2]="Frei";
    }
   }
   return p;
  }
  void OpenTrainingProposal42(){
   var team=trainingTeam;
   var prior=plans[team];
   var save=TrainingDay42(model.day);
   var monday=save.HasValue?TrainingMonday42(save.Value):(DateTime?)null;
   var info=WolkeReadClub();
   var fixtures=monday.HasValue?TrainingFixtures42(team,monday.Value,save.Value,info):Array.Empty<WolkeFixture>();
   var options=(bool[])prior.fixtures.Clone();
   bool incoming=prior.recoveryMonday;
   if(monday.HasValue)foreach(var f in fixtures){
    var d=(TrainingDay42(f.day).Value-monday.Value).Days;
    if(d==-1)incoming=true;else options[d]=true;
   }
   var w=new Window{Owner=this,Title="Trainingsvorschlag · "+Teams[team],Width=Math.Min(1100,Math.Max(820,ActualWidth-60)),Height=760,
     MinWidth=790,MinHeight=590,WindowStartupLocation=WindowStartupLocation.CenterOwner,Background=BG,Foreground=Text};
   var s=Stack();s.Margin=new Thickness(18);
   s.Children.Add(T("TRAININGSVORSCHLAG   /   "+Teams[team].ToUpperInvariant(),11,Mint,true));Gap(s,7);
   s.Children.Add(T("Woche planen, ohne den Entwurf zu überschreiben",25,Text,true));Gap(s,6);
   s.Children.Add(T((monday.HasValue?"Mo–So ab "+monday.Value.ToString("dd.MM.yyyy",German)+" · ":"Wochendatum nicht belegt · ")+
     (fixtures.Length>0?"Erstmannschaftstermine aus dem Katalog vom "+info.date+" vorausgewählt; manuelle Spieltage bleiben.":"Keine belegten Termine dieser Mannschaft für diese Woche. Nur markierte Tage zählen."),12,Gold));
   if(fixtures.Length>0)s.Children.Add(T(String.Join(" · ",fixtures.Select(f=>TrainingDay42(f.day).Value.ToString("dd.MM.",German)+" "+FixtureName(f))),12,Muted));
   s.Children.Add(T("Tagesform, Belastung und Trainingsbedarf der Mannschaft sind nicht im Kalender belegt. Der Vorschlag nutzt deinen gewählten Schwerpunkt.",12,Muted));
   Gap(s,9);
   var ctl=new WrapPanel();s.Children.Add(ctl);
   var focus=DarkSelect(220,TrainingFocus42,Array.IndexOf(TrainingFocus42,TrainingFocusDefault42(team)));
   ctl.Children.Add(focus);
   var recovery=new CheckBox{Content="Spiel am vorherigen Sonntag",IsChecked=incoming,Foreground=Text,Margin=new Thickness(10,8,2,6)};ctl.Children.Add(recovery);
   var mark=new WrapPanel{Margin=new Thickness(0,7,0,9)};s.Children.Add(mark);
   var ticks=new CheckBox[7];for(int i=0;i<7;i++){
    var c=new CheckBox{Content=Days[i]+" Spiel",IsChecked=options[i],Foreground=Text,Margin=new Thickness(0,4,12,4)};
    ticks[i]=c;mark.Children.Add(c);
   }
   var strip=new ContentControl();s.Children.Add(strip);Gap(s,8);
   var actions=new WrapPanel();s.Children.Add(actions);
   TrainingDraft preview=null;
   PilotReply44 lastMemoryPilot=null;
   var detailPilot=new ContentControl();s.Children.Add(detailPilot);
   var pilotNotice=T("",12,Muted);s.Children.Add(pilotNotice);
   int generation44=0;bool pilotBusy=false,dialogClosed=false;
   w.Closed+=(o,e)=>{dialogClosed=true;generation44++;};
   PilotRequest44 Request44()=>new PilotRequest44{team=Teams[team], focus=(string)focus.SelectedItem,
       fixtures=ticks.Select(c=>c.IsChecked==true).ToArray(),recovery=recovery.IsChecked==true};
   async void RunPilot44(bool requestModel){
    requestModel=requestModel&&Start.ModelAllowed;
    if(pilotBusy)return;
    if(requestModel&&MessageBox.Show(w,"Den Trainingsentwurf einmalig mit dem lokalen Modell erstellen? LEO startet Qwen bei Bedarf auf diesem PC. Ohne gültige Modellantwort bleibt der Regelplan erhalten.","Lokales Modell",MessageBoxButton.YesNo,MessageBoxImage.Question)!=MessageBoxResult.Yes)return;
    pilotBusy=true;var run=++generation44;var ask=Request44();string revision=model.revision;
    pilotNotice.Text=requestModel?"Lokale Modellanfrage läuft...":"Prüfe Matcharchiv, Kalender und bestätigte Kaderdaten...";
    try{
     var packet=await System.Threading.Tasks.Task.Run(()=>LoadPilot44(ask,requestModel));
     if(dialogClosed||run!=generation44)return;
     CheckOfflineSnapshot();
     var updated=BuildPilotDraft44(ask,packet,model.revision);
     if(model.revision!=revision)throw new IOException("Der bestätigte Save hat sich während der Anfrage geändert.");
     preview=updated;lastMemoryPilot=packet;
     var view=Stack();view.Children.Add(Calendar(preview,false));
     if(preview.fixtures[6]) view.Children.Add(T("Nach Sonntagsspiel folgen Montag zwei feste Erholungseinheiten.",12,Gold));
     strip.Content=WolkeCard(view,11);
     detailPilot.Content=PilotEvidence44(packet);
     pilotNotice.Text=packet.model_error??"Vorschau bereit. Nichts gespeichert.";
     if(requestModel)aiStatus44=packet.origin=="local_model"?"Lokaler Entwurf validiert":String.IsNullOrEmpty(packet.model_error)?"Regelplan ohne Modell":"Keine gültige Modellantwort";
    }catch(Exception e){
     if(!dialogClosed&&run==generation44)pilotNotice.Text=e is IOException?e.Message:"Vorschau nicht lesbar. Der Offline-Plan bleibt erhalten.";
     if(requestModel)aiStatus44="Keine bestätigte Modellantwort";
    }finally{pilotBusy=false;}
   }
   actions.Children.Add(Btn("Mit Daten begründen",false,()=>RunPilot44(false)));
   if(Start.ModelAllowed)actions.Children.Add(Btn("Lokale KI anfragen",false,()=>RunPilot44(true)));
   void PaintProposal(){
    generation44++;lastMemoryPilot=null;detailPilot.Content=null;pilotNotice.Text="";
    preview=BuildTrainingProposal42(team,(string)focus.SelectedItem,ticks.Select(c=>c.IsChecked==true).ToArray(),recovery.IsChecked==true);
    var view=Stack();view.Children.Add(Calendar(preview,false));
    if(preview.fixtures[6])view.Children.Add(T("Sonntagsspiel → zwei Erholungseinheiten am Montag der Folgewoche. In der neuen Woche den vorherigen Sonntag markieren, falls er nicht vorausgewählt wurde.",12,Gold));
    strip.Content=WolkeCard(view,11);
   }
   foreach(var c in ticks)c.Click+=(o,e)=>PaintProposal();
   recovery.Click+=(o,e)=>PaintProposal();focus.SelectionChanged+=(o,e)=>PaintProposal();PaintProposal();
   actions.Children.Add(Btn("Als Entwurf übernehmen",true,()=>{if(pilotBusy){pilotNotice.Text="Bitte warte auf die Vorschau oder brich ab.";return;}plans[team]=preview;pickedDay=-1;dayClipboard=null;w.DialogResult=true;}));
   actions.Children.Add(Btn("Übernehmen und merken",false,()=>{
     if(pilotBusy||lastMemoryPilot==null){pilotNotice.Text="Erst eine belegte Vorschau berechnen.";return;}
     try{
      var rr=Request44();
      var subject="Training: "+rr.team+" · "+rr.focus+" · Spiele "+String.Concat(rr.fixtures.Select(x=>x?"1":"0"))+(rr.recovery?" + Sonntag":"");
      KiMemory45(new KiMemoryAsk45{op="record",revision=lastMemoryPilot.revision,domain="training",subject=subject,
                  origin=lastMemoryPilot.origin,decision="accepted"});
      plans[team]=preview;pickedDay=-1;dayClipboard=null;w.DialogResult=true;
     }catch(Exception){pilotNotice.Text="Nicht gemerkt. Die normale Entwurfsübernahme bleibt möglich.";}
   }));
   actions.Children.Add(Btn("Abbrechen",false,()=>w.DialogResult=false));
   w.Content=ScrollLeo(s);
   if(w.ShowDialog()==true){saveNotice="Vorschlag als bearbeitbarer Entwurf übernommen; nicht gespeichert.";Build();}
  }
  static void TestTrainingProposal42(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

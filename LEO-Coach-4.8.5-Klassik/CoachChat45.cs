using System;
using System.IO;
using System.Linq;
using System.Globalization;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Threading;

namespace Leo {
 public partial class Board {
  const string CoachHelp45="Beispiele: Training · Defensive · Offensive · Suche IV bis 5 Mio unter 26";
  sealed class CoachChatAsk45 {
   internal string area, focus, error;
   internal ScoutReq45 scout;
  }
  static CoachChatAsk45 ParseCoach45(string raw){
   var p=new CoachChatAsk45();
   if(String.IsNullOrWhiteSpace(raw)||raw.Length>240){p.error=CoachHelp45;return p;}
   var q=Regex.Replace(raw.Trim().ToLowerInvariant(),@"\s+"," ").TrimEnd('?','!','.');
   // Nur bekannte Aufträge; der eingegebene Text wird nie an das Modell weitergereicht.
   var off=Regex.IsMatch(q,@"\b(offensive|angriff|chancenverwertung|abschlüsse)\b");
   var def=Regex.IsMatch(q,@"\b(defensive|abwehr|gegentor(?:e|en)?)\b");
   var train=Regex.IsMatch(q,@"\b(training|trainingsplan|wochenplan)\b");
   var scout=Regex.IsMatch(q,@"\b(suche|scout(?:ing|e)?|gem|einkauf|transfer)\b");
   if(new[]{off,def,train,scout}.Count(x=>x)!=1){
    p.error="Bitte einen Bereich pro Frage nennen. "+CoachHelp45;return p;
   }
   if(!scout && Regex.IsMatch(q,@"\b(letzte[nr]?|gestern|heute|morgen|saison|monat|vorige[nr]?|jugend|u18|u21|zweite[nr]?)\b|\d")){
    p.error="Dieser Zeitraum oder diese Mannschaft ist im Chat nicht auswählbar. Analyse nutzt das jüngste belegte Archivfenster; Training plant die angezeigte Woche der Ersten.";return p;
   }
   if(off||def){p.area=off?"offensive":"defensive";return p;}
   if(train){
    p.area="training";
    p.focus=q.Contains("belastung")||q.Contains("regeneration")?TrainingFocus42[3]:
     q.Contains("entwicklung")||q.Contains("technik")?TrainingFocus42[2]:
     q.Contains("taktik")||q.Contains("zusammenspiel")?TrainingFocus42[1]:TrainingFocus42[0];
    return p;
   }
   var m=Regex.Match(q,@"^(?:suche|scoute|scout|scouting|gem|einkauf|transfer) (?<pos>[a-zäöüß]+) bis (?<value>[0-9]{1,11}(?:[.,][0-9]{1,2})?)\s*(?<scale>mio\.?|millionen|tsd\.?|k)?\s*(?:eur|€)? (?:alter )?(?<ageop>unter|max(?:imal)?|bis) (?<age>[0-9]{2})(?: jahre)?$");
   if(m.Success){
    var a=m.Groups["pos"].Value; string pos=a.ToUpperInvariant();
    if(a=="iv"||a=="innenverteidiger")pos="DC";
    if(a=="tw"||a=="torwart")pos="GK";
    if(a=="zm")pos="MC"; if(a=="om")pos="AMC"; if(a=="st"||a=="stürmer")pos="STC";
    var scale=m.Groups["scale"].Value;
    if(decimal.TryParse(m.Groups["value"].Value.Replace(',','.'),NumberStyles.AllowDecimalPoint,CultureInfo.InvariantCulture,out var amount)){
     if(scale.StartsWith("mio")||scale=="millionen")amount*=1000000;
     if(scale.StartsWith("tsd")||scale=="k")amount*=1000;
     int age=int.Parse(m.Groups["age"].Value,CultureInfo.InvariantCulture)-(m.Groups["ageop"].Value=="unter"?1:0);
     if(1<=amount&&amount<=10000000000M&&amount==Decimal.Truncate(amount)&&age>=16&&age<=45&&
        new[]{"GK","DL","DC","DR","WBL","WBR","DM","ML","MC","MR","AML","AMC","AMR","STC"}.Contains(pos)){
      p.area="scout";p.scout=new ScoutReq45{position=pos,query="",ceiling=(long)amount,age=age};return p;
     }
    }
   }
   p.error="Für Scouting brauche ich Position, Marktwertgrenze und Höchstalter. Beispiel: Suche IV bis 5 Mio unter 26. Bei mehreren Positionen bitte VL/VR als DL/DR, Flügel als AML/AMR angeben.";
   return p;
  }
  UIElement CoachChatButton45()=>Btn("LEO fragen",true,()=>OpenCoachChat45());
  void OpenCoachChat45(bool selftest=false,bool expectModel=false){
   var w=new Window{Owner=this,Title="LEO fragen · Lokaler Co-Trainer",Width=920,Height=760,
    MinWidth=720,MinHeight=570,Background=BG,Foreground=Text,WindowStartupLocation=WindowStartupLocation.CenterOwner};
   var s=Stack();s.Margin=new Thickness(16);
   s.Children.Add(WolkeText("LEO fragen",26,WolkeInk(),true));
   s.Children.Add(T("Training der Ersten, Spielarchiv und Scouting. "+CoachHelp45,13,Muted));
   var box=new TextBox{MaxLength=240,FontSize=17,Margin=new Thickness(0,10,0,6),Padding=new Thickness(9)};
   s.Children.Add(box);
   var mode=new CheckBox{Content="Lokales Modell für diese Anfrage verwenden (sonst belegbasierte Regeln)",
    Foreground=Text,Margin=new Thickness(0,4,0,4)};
   mode.IsEnabled=Start.ModelAllowed;
   if(!Start.ModelAllowed)mode.Content="Lokale KI pausiert - regelbasierte Auswertung";
   s.Children.Add(mode);
   var controls=new WrapPanel();s.Children.Add(controls);
   var status=T("",13,Muted);s.Children.Add(status);
   var mark=Stack();s.Children.Add(mark);
   var output=Stack();s.Children.Add(output);
   bool busy=false,closed=false;
   w.Closed+=(o,e)=>closed=true;
   async Task Run(CoachChatAsk45 ask,PilotRequest44 trainingRequest=null){
    if(busy||closed)return;
    var useModel=Start.ModelAllowed&&mode.IsChecked==true;
    busy=true;box.IsEnabled=false;mode.IsEnabled=false;controls.IsEnabled=false;
    mark.Children.Clear();output.Children.Clear();
    CheckOfflineSnapshot();string rev=model.revision,career=model.career;
    status.Text=useModel?"Lokale Modellprüfung läuft.":"Prüfe vorhandene LEO-Daten.";
    try{
     if(ask.area=="training"){
      var reply=await Task.Run(()=>LoadPilot44(trainingRequest,useModel));
      if(closed)return;
      CheckOfflineSnapshot();if(rev!=model.revision||career!=model.career)throw new IOException();
      var draft=BuildPilotDraft44(trainingRequest,reply,rev);
      output.Children.Add(Calendar(draft,false));
      output.Children.Add(PilotEvidence44(reply));
      if(draft.fixtures[6])output.Children.Add(T("Nach dem Sonntagsspiel folgen Montag zwei feste Erholungseinheiten.",12,Gold));
      output.Children.Add(Btn("Als Entwurf im Training öffnen",true,()=>{
       CheckOfflineSnapshot();
       if(rev!=model.revision||career!=model.career){status.Text="Datenstand gewechselt. Bitte neu fragen.";return;}
       LoadDrafts();trainingTeam=0;plans[0]=draft;pickedDay=-1;dayClipboard=null;
       saveNotice="LEO-Chat: Vorschlag als Entwurf übernommen; nicht gespeichert.";w.Close();SetTraining();
      }));
      status.Text=reply.origin=="local_model"?"KI-Vorschlag geprüft. Nichts gespeichert.":"Regelbasierter Wochenplan. Nichts gespeichert."+(String.IsNullOrEmpty(reply.model_error)?"":" "+reply.model_error);
     }else if(ask.area=="scout"){
      ask.scout.model=useModel;
      var reply=await Task.Run(()=>ReadKiScout45(ask.scout));
      if(closed)return;
      CheckOfflineSnapshot();if(rev!=model.revision||career!=model.career||reply?.position!=ask.scout.position)throw new IOException();
      DrawKiScout45(output,reply);
      status.Text=(reply.origin=="local_model_critic"?"KI-Kritiker":"Regelbasierte Prüfung")+" · "+ask.scout.position+" · Marktwert bis "+Money45(ask.scout.ceiling)+" € · höchstens "+ask.scout.age+" Jahre. Vorschau, kein Transfer.";
     }else{
      var reply=await Task.Run(()=>ReadKiReview45(ask.area,useModel));
      if(closed)return;
      CheckOfflineSnapshot();if(rev!=model.revision||career!=model.career)throw new IOException();
      DrawKiReview45(output,reply,ask.area);
      status.Text=(ask.area=="offensive"?"Offensive":"Defensive")+" · "+(reply.origin=="local_model"?"KI-Priorität":"Belegbasierte Auswertung");
     }
    }catch(Exception){
     if(!closed){
      output.Children.Clear();status.Text="Keine belastbare Antwort aus dem aktuellen Datenstand. Bitte erneut versuchen oder das Fachmodul öffnen.";
     }
    }finally{
     if(!closed){mode.IsChecked=false;box.IsEnabled=true;mode.IsEnabled=Start.ModelAllowed;controls.IsEnabled=true;}
     busy=false;
    }
   }
   void Submit(){
    if(busy)return;
    CheckOfflineSnapshot();mark.Children.Clear();output.Children.Clear();
    var req=ParseCoach45(box.Text);
    if(req.error!=null){status.Text=req.error;return;}
    if(req.area!="training"){_ = Run(req);return;}
    var date=TrainingDay42(model.day);
    if(!date.HasValue){status.Text="Datum des aktuellen Spielstands nicht belegt.";return;}
    LoadDrafts();var mo=TrainingMonday42(date.Value);var info=WolkeReadClub();
    var flags=(bool[])plans[0].fixtures.Clone();bool prev=plans[0].recoveryMonday;
    foreach(var item in TrainingFixtures42(0,mo,date.Value,info)){
     int d=(TrainingDay42(item.day).Value-mo).Days;if(d<0)prev=true;else flags[d]=true;
    }
    status.Text="Erste Mannschaft · Woche ab "+mo.ToString("dd.MM.yyyy",German)+" · "+req.focus;
    mark.Children.Add(T("Spieltage bitte prüfen und bestätigen. Markierungen aus Kalender und bestehendem Entwurf sind vorausgewählt.",12,Gold));
    var row=new WrapPanel();mark.Children.Add(row);
    var ticks=flags.Select((state,i)=>new CheckBox{Content=Days[i]+" Spiel",IsChecked=state,Foreground=Text,Margin=new Thickness(0,5,12,5)}).ToArray();
    foreach(var k in ticks)row.Children.Add(k);
    var previous=new CheckBox{Content="Spiel am vorherigen Sonntag",IsChecked=prev,Foreground=Text,Margin=new Thickness(0,5,12,5)};
    mark.Children.Add(previous);
    string planningRev=model.revision,planningCareer=model.career;
    mark.Children.Add(Btn("Spieltage bestätigen und Plan bauen",true,()=>{
     CheckOfflineSnapshot();
     if(model.revision!=planningRev||model.career!=planningCareer){mark.Children.Clear();status.Text="Datenstand gewechselt. Bitte neu fragen.";return;}
     _ = Run(req,new PilotRequest44{team="Erste",focus=req.focus,fixtures=ticks.Select(k=>k.IsChecked==true).ToArray(),recovery=previous.IsChecked==true});
    }));
   }
   var send=Btn("Fragen",true,Submit);controls.Children.Add(send);
   box.KeyDown+=(o,e)=>{if(e.Key==Key.Enter){e.Handled=true;Submit();}};
   w.Content=ScrollLeo(s);
   string failure=null;
   if(selftest){
    w.ShowActivated=false;w.ShowInTaskbar=false;w.Opacity=0;
    var timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(70)};
    int step=0;
    var limit=DateTime.UtcNow.AddSeconds(expectModel?215:115);
    var tests=new[]{"Was ist in der Defensive auffällig?","Offensive","Suche IV bis 5 Mio unter 26",expectModel?"Training":"Training Belastung reduzieren","Training und Defensive"};
    timer.Tick+=(o,e)=>{
     try{
      if(DateTime.UtcNow>limit)throw new IOException("Zeitlimit: "+status.Text);
      if(busy)return;
      if(step%2==0){
       box.Text=tests[step/2];mode.IsChecked=expectModel;
       send.RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
       if(step==6){
        var b=mark.Children.OfType<Button>().Single();
        var week=mark.Children.OfType<WrapPanel>().Single().Children.OfType<CheckBox>().ToArray();
        for(int i=0;i<7;i++)week[i].IsChecked=i==1||i==2||i==6; mark.Children.OfType<CheckBox>().Single().IsChecked=true;
        b.RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
       }
      }else if(step==9){
       if(!status.Text.StartsWith("Bitte einen Bereich")||output.Children.Count!=0)throw new IOException(status.Text);
       w.Close();
      }else{
       var expected=(expectModel?new[]{"Defensive · KI-Priorität","Offensive · KI-Priorität","KI-Kritiker · DC","KI-Vorschlag geprüft"}:new[]{"Defensive · Belegbasierte Auswertung","Offensive · Belegbasierte Auswertung","Regelbasierte Prüfung · DC","Regelbasierter Wochenplan"})[(step-1)/2];
       if(!status.Text.StartsWith(expected)||output.Children.Count<2)throw new IOException(status.Text);
       if(step==7&&!output.Children.OfType<Button>().Any())throw new IOException("Bearbeitbarer Entwurf fehlt.");
      }
      step++;
     }catch(Exception ex){failure=ex.Message;w.Close();}
    };
    w.Loaded+=(o,e)=>timer.Start();w.Closed+=(o,e)=>timer.Stop();
   }
   w.ShowDialog();
   if(failure!=null)throw new IOException(failure);
  }
  internal void TestCoachChat45(bool expectModel){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

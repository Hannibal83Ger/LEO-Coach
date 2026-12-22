using System;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 [DataContract] public class CoachFields45{
  [DataMember(EmitDefaultValue=false)] public string scope;
  [DataMember] public string style,risk,transfer,youth,profiles,aging,wage;
  public string[] Values()=>new[]{style,risk,transfer,youth,profiles,aging,wage};
 }
 [DataContract] public class CoachAsk45{
  [DataMember] public string op,revision;
  [DataMember(EmitDefaultValue=false)] public string scope;
  [DataMember(EmitDefaultValue=false)] public CoachFields45 profile;
 }
 [DataContract] public class CoachExpiring45{
  [DataMember] public string name,contract_end;
  [DataMember] public int? age,minutes;
 }
 [DataContract] public class CoachPosition45{
  [DataMember] public string position,label;
  [DataMember] public CoachExpiring45[] expires,younger_options;
  [DataMember] public int retained,unknown;
  [DataMember] public bool confirmed_gap;
 }
 [DataContract] public class CoachHorizon45{
  [DataMember] public string until;
  [DataMember] public int years,wage_players;
  [DataMember] public long? confirmed_contract_weekly_wages;
  [DataMember] public CoachPosition45[] positions;
 }
 [DataContract] public class CoachCoverage45{
  [DataMember] public int total,age_30_plus,missing_age,missing_contract,missing_wage;
 }
 [DataContract] public class CoachReply45{
  [DataMember] public string schema,revision,day,catalogue_date,error;
  [DataMember] public CoachFields45 profile;
  [DataMember] public CoachCoverage45 coverage;
  [DataMember] public CoachHorizon45[] horizons;
  [DataMember] public string[] limits;
 }
 public partial class Board{
  static readonly string[] CoachLabels45={"Spielprinzipien und Systeme","Risikobereitschaft","Transferphilosophie",
      "Nachwuchsförderung","Spielerprofile","Umgang mit alternden Spielern","Gehaltsrahmen"};
  CoachReply45 ReadCoach45(CoachAsk45 req){
   using(var m=new MemoryStream()){
    new DataContractJsonSerializer(typeof(CoachAsk45)).WriteObject(m,req);
    var result=Read44<CoachReply45>("app_coach_plan45.py","plan",m.ToArray(),7000);
    if(result?.revision!=req.revision||!String.IsNullOrEmpty(result.error))throw new IOException("Keine passende Kaderquelle.");
    return result;
   }
  }
  UIElement CoachPlannerButton45()=>Btn("Kader-Vorschau · 3 Jahre",false,OpenCoachPlan45);
  UIElement CoachProfileButton45()=>Btn("Trainerprofil bearbeiten",false,OpenCoachProfile45);
  void DrawCoachPlan45(StackPanel panel,CoachReply45 x){
   if(x.schema!="leo.squad.horizon.v1"||x.coverage==null||x.horizons==null||x.horizons.Length!=3)throw new IOException("Kaderhorizont unvollständig.");
   var c=x.coverage;
   Note(panel,"KADER · KATALOGSTAND "+x.catalogue_date,c.total+" Spieler · "+c.age_30_plus+
        " ab 30 · "+c.missing_contract+" ohne bestätigtes Vertragsende · "+c.missing_wage+" ohne Gehaltswert.",Mint);
   if(x.profile!=null&&x.profile.scope!="none"){
    var visible=x.profile.Values().Select((v,i)=>new{v,i}).Where(y=>!String.IsNullOrEmpty(y.v)).Select(y=>CoachLabels45[y.i]+": "+y.v).ToArray();
    if(visible.Length>0)Note(panel,"DEIN TRAINERRAHMEN",String.Join(" · ",visible),Gold);
   }
   foreach(var h in x.horizons){
    Note(panel,"IN "+h.years+" JAHR(E) · BIS "+h.until,h.positions.Length+" Positionen mit Vertragsenden in diesem Abschnitt. Vertragsgebundene Wochenbezüge: "+
      Money45(h.confirmed_contract_weekly_wages)+" bei "+h.wage_players+" belegten Verträgen.",Lilac);
    foreach(var p in h.positions.OrderByDescending(g=>g.confirmed_gap)){
     var end=String.Join(", ",p.expires.Select(e=>e.name+" ("+e.contract_end+")"));
     var younger=String.Join(", ",p.younger_options.Select(e=>e.name));
     Note(panel,p.label+(p.confirmed_gap?" · Nachfolge prüfen":""),end+" · danach "+p.retained+
        " belegte Verträge auf der Position · "+p.unknown+" offen."+(younger.Length==0?"":" Jüngere interne Optionen: "+younger+"."),p.confirmed_gap?Coral:Sky);
    }
   }
   foreach(var limit in x.limits??Array.Empty<string>())Note(panel,"GRENZE",limit,Gold);
  }
  void OpenCoachPlan45(){
   var w=new Window{Owner=this,Title="Kader-Vorschau",Width=950,Height=700,Background=BG,Foreground=Text,
       WindowStartupLocation=WindowStartupLocation.CenterOwner};
   var s=Stack();s.Margin=new Thickness(16);
   s.Children.Add(WolkeText("Verträge und interne Nachfolge",24,WolkeInk(),true));
   try{CheckOfflineSnapshot();DrawCoachPlan45(s,ReadCoach45(new CoachAsk45{op="forecast",revision=model.revision}));}
   catch(Exception){Note(s,"NICHT VERFÜGBAR","Kein datierbarer Kaderstand für diese Karriere.",Gold);}
   w.Content=ScrollLeo(s);w.ShowDialog();
  }
  void OpenCoachProfile45(){
   var w=new Window{Owner=this,Title="Trainerprofil",Width=820,Height=660,Background=BG,Foreground=Text,
       WindowStartupLocation=WindowStartupLocation.CenterOwner};
   var s=Stack();s.Margin=new Thickness(16);
   s.Children.Add(WolkeText("Dein Trainerrahmen",24,WolkeInk(),true));
   s.Children.Add(T("Standard: nur diese Karriere. Die karriereübergreifende Variante musst du ausdrücklich wählen.",12,Muted));
   var pick=DarkSelect(250,new[]{"Nur diese Karriere","Karriereübergreifend"},0);s.Children.Add(pick);
   var boxes=CoachLabels45.Select(label=>{
    s.Children.Add(T(label,13,Mint,true));var box=new TextBox{MaxLength=240,Margin=new Thickness(0,4,0,9)};
    s.Children.Add(box);return box;}).ToArray();
   var status=T("",12,Muted);s.Children.Add(status);
   string Target()=>pick.SelectedIndex==1?"global":"career";
   string revision=model.revision;
   void Fetch(){
    try{
     var r=ReadCoach45(new CoachAsk45{op="profile",revision=revision,scope=Target()});
     for(int i=0;i<boxes.Length;i++)boxes[i].Text=r.profile.Values()[i]??"";
     status.Text="Profil geladen. Nichts gespeichert.";
    }catch(Exception){status.Text="Kein Trainerprofil verfügbar.";}
   }
   pick.SelectionChanged+=(o,e)=>Fetch();
   s.Children.Add(Btn("Trainerprofil speichern",true,()=>{
    try{
     CheckOfflineSnapshot();if(revision!=model.revision)throw new IOException();
     if(Target()=="global"&&MessageBox.Show(w,"Dieses Profil für weitere Karrieren übernehmen?", "Karriereübergreifendes Profil",
       MessageBoxButton.YesNo,MessageBoxImage.Question)!=MessageBoxResult.Yes)return;
     var v=boxes.Select(b=>b.Text.Trim()).ToArray();
     ReadCoach45(new CoachAsk45{op="save",revision=revision,scope=Target(),
            profile=new CoachFields45{style=v[0],risk=v[1],transfer=v[2],youth=v[3],profiles=v[4],aging=v[5],wage=v[6]}});
     status.Text="Profil gespeichert. Es wird in der Kader-Vorschau angezeigt.";
    }catch(Exception){status.Text="Nicht gespeichert. Prüfe den aktiven Spielstand.";}
   }));
   Fetch();w.Content=ScrollLeo(s);w.ShowDialog();
  }
  internal void TestCoachPlanner45(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

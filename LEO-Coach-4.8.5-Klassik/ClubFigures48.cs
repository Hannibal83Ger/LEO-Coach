using System;
using System.IO;
using System.Diagnostics;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Text;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 [DataContract] public class ClubPerson48 {
  [DataMember] public int uid,value;
  [DataMember] public string name,birth_date;
 }
 [DataContract] public class ClubFigures48 {
  [DataMember] public string schema,date,source;
  [DataMember] public int club_uid,team_id;
  [DataMember] public ClubPerson48 captain,vice,key_candidate,talent_candidate;
  [DataMember] public ClubFacts48 facts;
 }
 [DataContract] public class ClubStadium48{
  [DataMember] public string name;
  [DataMember] public int capacity,seating,used,expansion;
 }
 [DataContract] public class ClubRival48{
  [DataMember] public int uid,strength;
  [DataMember] public string name;
 }
 [DataContract] public class ClubFacts48{
  [DataMember] public ClubStadium48 stadium;
  [DataMember] public ClubRival48[] rivals;
  [DataMember] public int? founded,season_tickets,senior_count;
  [DataMember] public double? height_avg,age_avg;
  [DataMember] public ClubPerson48 height_min,height_max,caps_max;
 }
 public partial class Board {
  static ClubFigures48 LoadClubFigures48(string club){
   var procs=Process.GetProcessesByName("fm");
   int pid=0;try{if(procs.Length==1)pid=procs[0].Id;}finally{foreach(var p in procs)p.Dispose();}
   if(pid==0)return null;
   var cfg=new ProcessStartInfo(Path.Combine(Start.Backend(),@"Programm\runtime\python.exe"),"-B -X utf8 \""+Path.Combine(Start.AppRoot,"club_figures48.py")+"\" "+pid+" \""+(club??"").Replace("\"","")+"\""){
     UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,RedirectStandardOutput=true,RedirectStandardError=true};
   using(var p=Process.Start(cfg)){
    var output=p.StandardOutput.ReadToEndAsync();var err=p.StandardError.ReadToEndAsync();
    if(!p.WaitForExit(12000)){p.Kill();return null;}if(p.ExitCode!=0||output.Result.Length>10000)return null;
    using(var ms=new MemoryStream(Encoding.UTF8.GetBytes(output.Result))){
     var res=(ClubFigures48)new DataContractJsonSerializer(typeof(ClubFigures48)).ReadObject(ms);
     return res!=null&&res.schema=="leo.club-figures48.v1"&&res.club_uid>0&&res.team_id>0?res:null;
    }
   }
  }
  UIElement ClubFactsPanel48(){
   var s=Stack();var info=Stack();s.Children.Add(info);info.Children.Add(T("Stadion / Rivalen / Kaderfakten: Live-Quelle getrennt.",12,Muted));bool busy=false;
   async void Probe(){
    if(busy)return;busy=true;info.Children.Clear();info.Children.Add(T("Prüfe Vereinsdaten…",13,Mint));
    try{
     var d=await Task.Run(()=>LoadClubFigures48(model.club));info.Children.Clear();var f=d?.facts;
     if(f==null){info.Children.Add(T("Keine eindeutigen Live-Fakten verfügbar.",13,Gold));return;}
     info.Children.Add(T("Live "+d.date+" | TEST / COMMUNITY, eigenes Quell-Datum",11,Muted));
     if(f.stadium!=null){var st=f.stadium;info.Children.Add(T(st.name,16,Mint,true));info.Children.Add(T(st.capacity.ToString("N0",German)+" Plätze, "+st.seating.ToString("N0",German)+" Sitzplätze",13,Text));}
     if(f.founded.HasValue)info.Children.Add(T("Gründung: "+f.founded,13,Text));
     if(f.season_tickets.HasValue)info.Children.Add(T("Dauerkarten: "+f.season_tickets.Value.ToString("N0",German),13,Text));
     if(f.senior_count.HasValue)info.Children.Add(T("Berechnet aus "+f.senior_count+" Profis",11,Muted));
     if(f.height_avg.HasValue)info.Children.Add(T("Größe Ø "+f.height_avg.Value.ToString("0.0",German)+" cm",13,Text));
     if(f.height_min!=null&&f.height_max!=null)info.Children.Add(T(f.height_min.name+" "+f.height_min.value+" cm / "+f.height_max.name+" "+f.height_max.value+" cm",12,Muted));
     if(f.age_avg.HasValue)info.Children.Add(T("Alter Ø "+f.age_avg.Value.ToString("0.0",German),13,Text));
     if(f.caps_max!=null)info.Children.Add(T("Meiste Länderspiele: "+f.caps_max.name+" ("+f.caps_max.value+")",13,Text));
     if(f.rivals!=null&&f.rivals.Length>0){var list=Stack();foreach(var rr in f.rivals)list.Children.Add(T(rr.name+" • Stärke "+rr.strength+" / 100 • UID "+rr.uid,12,Text));info.Children.Add(new Expander{Header="Rivalen (native Rohwerte)",Content=list,Foreground=Mint});}
    }catch(Exception){info.Children.Clear();info.Children.Add(T("Live-Vereinsdaten nicht verfügbar.",13,Gold));}
    finally{busy=false;}
   }
   s.Children.Add(Btn("Vereinsdaten live prüfen",false,Probe));return s;
  }
  UIElement ClubFiguresPanel48(){
   var s=Stack();var cap=T("Kapitän: —",14,Text,true);var vice=T("Vizekapitän: —",14,Text,true);
   var stamp=T("Kein Live-Abgleich. Save-Zuordnung nicht belegt.",11,Muted);s.Children.Add(cap);s.Children.Add(vice);s.Children.Add(stamp);
   var key=T("Schlüsselspieler (FM): nicht belegt",13,Muted);var talent=T("Bestes Talent (FM): nicht belegt",13,Muted);s.Children.Add(key);s.Children.Add(talent);
   var busy=false;
   async void Probe(){
    if(busy)return;busy=true;var club=model.club;stamp.Text="Live-Reader prüft…";cap.Text="Kapitän: —";vice.Text="Vizekapitän: —";key.Text="Schlüsselspieler (FM): nicht belegt";talent.Text="Bestes Talent (FM): nicht belegt";
    try{
     var d=await Task.Run(()=>LoadClubFigures48(club));
     if(d==null){stamp.Text="Keine bestätigte Live-Kapitänszuordnung.";return;}
     string display(ClubPerson48 x)=>x==null?"nicht belegt":x.name+"  (UID "+x.uid+")";
     cap.Text="Kapitän: "+display(d.captain);vice.Text="Vizekapitän: "+display(d.vice);
     key.Text=d.key_candidate==null?"Schlüsselspieler (FM): nicht belegt":"TEST • LEO Schlüsselspieler-Kandidat: "+d.key_candidate.name+" (höchste Profi-CA "+d.key_candidate.value+")"; talent.Text=d.talent_candidate==null?"Bestes Talent (FM): nicht belegt":"TEST • LEO Talent-Kandidat: "+d.talent_candidate.name+" (höchste PA außerhalb der Profis "+d.talent_candidate.value+")";
     stamp.Text="Live-Stand "+d.date+" | TEST / COMMUNITY. Separate Quelle, Karriere nicht gebunden.";
    }catch(Exception){stamp.Text="Live-Kapitänszuordnung nicht verfügbar.";}
    finally{busy=false;}
   }
   s.Children.Add(Btn("Schlüsselfiguren live prüfen",false,Probe));
   return s;
  }
 }
}

using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Diagnostics;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Data;
using System.Windows.Input;
using System.Windows.Media;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Collections.Generic;
using System.Threading.Tasks;
namespace Leo {
 [DataContract] public class SquadReport48 {
  [DataMember] public string error,career,day,live_day,build,revision,snapshot,scope;
  [DataMember] public int missing_selected;
  [DataMember] public SquadRow48[] rows;
 }
 [DataContract] public class SquadRow48 {
  [DataMember] public long uid;
  [DataMember] public string name,positions,nation,selection,contract_end;
  [DataMember] public int? slot;
  [DataMember] public double? age,ca,pa,market,wage,minutes,starts,subs,goals,assists,rating;
  public long UID=>uid; public string Name=>name; public string Pos=>positions; public string Nation=>nation; public string Auswahl=>selection;
  public string MB{get;set;} public string OB{get;set;}
  public double? Alter=>age;public double? CA=>ca;public double? PA=>pa;public double? Markt=>market;public double? Gehalt=>wage;
  public double? Minuten=>minutes;public double? Start=>starts;public double? Einw=>subs;public double? Tore=>goals;public double? Vorlagen=>assists;public double? Note=>rating;
  public string Ende=>contract_end;public double? FormValue{get;set;}public int FormCount{get;set;}public string FormEnd{get;set;}public string Form=>FormValue.HasValue?FormValue.Value.ToString("N2")+" ("+FormCount+") · "+FormEnd:null;public double? Fitness{get;set;}public double? Schaerfe{get;set;}public string Muedigkeit=>null;public double? Moral{get;set;}public string Taktik=>null;
 }
 [DataContract] public class SquadDetails48 {
  [DataMember] public string error,career,snapshot,day,build,status,scope,reader;
  [DataMember] public SquadExtra48[] rows;
 }
 [DataContract] public class SquadExtra48 {
  [DataMember] public long uid;
  [DataMember] public string name,form_end;
  [DataMember] public int form_count;
  [DataMember] public double? fitness,sharpness,morale,starts,subs,rating,minutes,goals,assists,form;
 }
 public partial class Board {
  Task<SquadDetails48> squadExtraTask48;string squadExtraStamp48;
  static SquadDetails48 FetchSquadDetails48(){
   try{
    var backend=Start.Backend();var p=Path.Combine(Start.AppRoot,"squad_save_details48.py");
    var cfg=new ProcessStartInfo(Path.Combine(backend,@"Programm\runtime\python.exe"),"-B -X utf8 \""+p+"\" \""+Path.Combine(backend,"Daten")+"\"") {UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8};
    using(var proc=Process.Start(cfg)) {var a=proc.StandardOutput.ReadToEndAsync();var b=proc.StandardError.ReadToEndAsync();if(!proc.WaitForExit(90000)){proc.Kill();return new SquadDetails48{error="Zeitlimit des Save-Lesers."};}if(proc.ExitCode==0)using(var m=new MemoryStream(Encoding.UTF8.GetBytes(a.Result)))return (SquadDetails48)new DataContractJsonSerializer(typeof(SquadDetails48)).ReadObject(m);}
   }catch(IOException){}catch(System.ComponentModel.Win32Exception){}catch(SerializationException){}
   return new SquadDetails48{error="Erweiterte Save-Daten nicht erreichbar."};
  }
  static int MergeSquadDetails48(SquadReport48 data,SquadDetails48 extra){
   if(extra==null||extra.error!=null||extra.career!=data.career||extra.snapshot!=data.snapshot||extra.day!=data.day||extra.build!=data.build)return -1;
   var by=(extra.rows??Array.Empty<SquadExtra48>()).GroupBy(r=>r.uid).Where(g=>g.Count()==1).ToDictionary(g=>g.Key,g=>g.Single());int found=0;
   foreach(var row in data.rows??Array.Empty<SquadRow48>())if(by.TryGetValue(row.uid,out var r)&&string.Equals(row.name,r.name,StringComparison.Ordinal)){
    found++;row.Fitness=r.fitness;row.Schaerfe=r.sharpness;row.Moral=r.morale;row.FormValue=r.form;row.FormCount=r.form_count;row.FormEnd=r.form_end;
    if(r.starts.HasValue)row.starts=r.starts;if(r.subs.HasValue)row.subs=r.subs;if(r.rating.HasValue)row.rating=r.rating;
    // Same exact club/team/save league counters; disagreement is not silently overridden.
    if(r.minutes.HasValue&&row.minutes==null)row.minutes=r.minutes;if(r.goals.HasValue&&row.goals==null)row.goals=r.goals;if(r.assists.HasValue&&row.assists==null)row.assists=r.assists;
   }return found;
  }
  async void LoadSquadDetails48(SquadReport48 data,DataGrid grid,TextBlock status){
   var stamp=data.career+"|"+data.snapshot;if(squadExtraTask48==null||squadExtraStamp48!=stamp){squadExtraStamp48=stamp;squadExtraTask48=Task.Run(()=>FetchSquadDetails48());}
   var task=squadExtraTask48;var extra=await task;
   if(data!=squad48||model.revision!=data.snapshot||model.career!=data.career)return;
   var count=MergeSquadDetails48(data,extra);if(count<0){status.Text=extra?.error??"Zusatzdaten nicht eindeutig verknüpft.";return;}
   grid.Items.Refresh();status.Text=$"Save-Details: {count}/{data.rows.Length} | Start/Einw./Ø Note: Liga | Form: bis zu 5 retained Vereinsnoten, mit Datum | Fitness/Schärfe/Moral (1–20): TEST / COMMUNITY, Save {data.day} | Live weiterhin getrennt.";
  }
  SquadReport48 squad48; string squadStamp48;
  static SquadReport48 FetchSquad48(){
   try{
    var backend=Start.Backend();var p=Path.Combine(Start.AppRoot,"squad_overview48.py");
    var cfg=new ProcessStartInfo(Path.Combine(backend,@"Programm\runtime\python.exe"),"-B -X utf8 \""+p+"\" \""+Path.Combine(backend,"Daten")+"\"") {UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8};
    using(var proc=Process.Start(cfg)) {var a=proc.StandardOutput.ReadToEndAsync();var b=proc.StandardError.ReadToEndAsync();if(!proc.WaitForExit(7000)){proc.Kill();return new SquadReport48{error="Zeitlimit des Kaderindex."};}if(proc.ExitCode==0)using(var m=new MemoryStream(Encoding.UTF8.GetBytes(a.Result)))return (SquadReport48)new DataContractJsonSerializer(typeof(SquadReport48)).ReadObject(m);}
   }catch(IOException){}catch(System.ComponentModel.Win32Exception){}catch(SerializationException){}
   return new SquadReport48{error="Lokaler Kaderindex nicht erreichbar."};
  }
  void OpenSquad48(){
   CheckOfflineSnapshot();string stamp=model.career+"|"+model.revision;
   if(squadStamp48!=stamp||squad48==null||squad48.error!=null){squad48=FetchSquad48();squadStamp48=stamp;}
   EndEmbedded();home=hub=training=roster=labOpen=false;embeddedPage="squad48";Build();
  }
  static string SquadRole48(Spot p){return p==null?null:string.Join(" · ",new[]{p.pos,p.role}.Where(s=>!string.IsNullOrWhiteSpace(s)))+(p.provisional?" ?":"");}
  void AssignSquad48(SquadReport48 report){
   if(report.rows==null)return;
   bool scoped=report.career==model.career&&report.day==model.day&&report.build==model.build&&report.snapshot==model.revision;
   foreach(var row in report.rows){row.MB=row.OB=null;if(!scoped||marked<0||model.tactics==null||marked>=model.tactics.Length||!row.slot.HasValue||row.selection!="Startelf"||model.xi_uid==null||!model.xi_uid.Contains((int)row.uid))continue;
    var t=model.tactics[marked];var m=(t.mb??new Spot[0]).Where(s=>s.identity==row.slot.Value).ToArray();var o=(t.ob??new Spot[0]).Where(s=>s.identity==row.slot.Value).ToArray();
    if(m.Length==1)row.MB=SquadRole48(m[0]);if(o.Length==1)row.OB=SquadRole48(o[0]);}
  }
  UIElement SquadOverview48(){
   var data=squad48;var host=new Grid();host.RowDefinitions.Add(new RowDefinition{Height=GridLength.Auto});host.RowDefinitions.Add(new RowDefinition{Height=new GridLength(1,GridUnitType.Star)});
   var head=Stack();head.Margin=new Thickness(10,4,10,8);head.Children.Add(WolkeText("VEREIN  /  KADER",13,WolkeMint(),true));head.Children.Add(WolkeText("Mannschaftsübersicht",32,WolkeInk(),true));Gap(head,5);Add(host,head,0);
   if(data==null||data.error!=null||data.career!=model.career||data.day!=model.day||data.build!=model.build||data.snapshot!=model.revision){head.Children.Add(WolkeText(data?.error??"Datenstand nicht eindeutig verknüpft. Bitte neu laden.",14,Gold));head.Children.Add(Btn("Neu laden",false,()=>{squad48=null;squadExtraTask48=null;OpenSquad48();}));return host;}
   AssignSquad48(data);var rows=data.rows??new SquadRow48[0];
   var ribbon=new WrapPanel();ribbon.Children.Add(WolkeText(rows.Length+" Spieler  ·  "+model.club+"   |   Save: "+data.day+"   |   Live: "+(data.live_day??"nicht verknüpft")+"   |   MB/OB: "+(marked>=0?"aktive Taktik":"nicht bestätigt"),13,WolkeMint()));ribbon.Children.Add(Btn("Neu laden",false,()=>{squad48=null;squadExtraTask48=null;OpenSquad48();}));head.Children.Add(ribbon);
   head.Children.Add(WolkeText("Umfang: "+data.scope+". Tore, Vorlagen und Minuten: A-Team-Ligasaison; Vertragswerte aus dem Save. — = nicht verfügbar. Doppelklick: Spielerkarte. "+(data.missing_selected>0?"Nicht zugeordnet: "+data.missing_selected:""),12,WolkeDim()));
   var detailStatus=WolkeText("Zusatzwerte werden im Hintergrund aus dem akzeptierten Save gelesen …",12,WolkeDim());head.Children.Add(detailStatus);
   var grid=new DataGrid{Tag="SquadOverview48",ItemsSource=rows,AutoGenerateColumns=false,IsReadOnly=true,CanUserAddRows=false,CanUserDeleteRows=false,CanUserSortColumns=true,CanUserResizeColumns=true,RowHeight=31,ColumnHeaderHeight=35,HeadersVisibility=DataGridHeadersVisibility.Column,GridLinesVisibility=DataGridGridLinesVisibility.Horizontal,HorizontalGridLinesBrush=Line,Background=BG,Foreground=Text,RowBackground=Panel,AlternatingRowBackground=BG,AlternationCount=2,BorderBrush=Line,BorderThickness=new Thickness(1),SelectionMode=DataGridSelectionMode.Single,SelectionUnit=DataGridSelectionUnit.FullRow,FontSize=12,Margin=new Thickness(7,0,7,5)};
   var hs=new Style(typeof(DataGridColumnHeader));hs.Setters.Add(new Setter(Control.BackgroundProperty,Panel));hs.Setters.Add(new Setter(Control.ForegroundProperty,Mint));hs.Setters.Add(new Setter(Control.PaddingProperty,new Thickness(5,2,5,2)));grid.ColumnHeaderStyle=hs;
   void Col(string label,string prop,double width,string format=null){var binding=new Binding(prop){TargetNullValue="—"};if(format!=null)binding.StringFormat=format;grid.Columns.Add(new DataGridTextColumn{Header=label,Binding=binding,SortMemberPath=prop,Width=new DataGridLength(width),MinWidth=35,CanUserSort=true});}
   Col("Auswahl","Auswahl",90);Col("Spieler","Name",180);Col("Pos.","Pos",76);Col("Mit Ball","MB",163);Col("Ohne Ball","OB",163);Col("Nation","Nation",80);Col("Alter","Alter",52);Col("CA","CA",49);Col("PA","PA",49);Col("Start","Start",52);Col("Einw.","Einw",52);Col("Min.","Minuten",66,"N0");Col("Tore","Tore",53);Col("Vorl.","Vorlagen",53);Col("Ø Note","Note",59,"N2");Col("Form Ø (Anz.) · Stand","Form",140);grid.Columns.Last().SortMemberPath="FormValue";Col("Fitness %","Fitness",68,"N1");Col("Schärfe %","Schaerfe",68,"N1");Col("Müdigk.","Muedigkeit",65);Col("Moral 1–20","Moral",77,"N0");Col("Takt. Eff.","Taktik",70);Col("Marktwert","Markt",104,"N0");Col("Gehalt (Save)","Gehalt",104,"N0");Col("Vertrag bis","Ende",93);Col("UID","UID",106);grid.FrozenColumnCount=2;
   grid.LoadingRow+=(s,e)=>{var r=e.Row.Item as SquadRow48;if(r!=null&&r.uid>0&&r.uid<=int.MaxValue)e.Row.ToolTip=LineupTip45(r.name,(int)r.uid,model.revision,r.selection);else e.Row.ToolTip=null;};
   grid.MouseDoubleClick+=(s,e)=>{var r=grid.SelectedItem as SquadRow48;if(r!=null&&r.uid>0&&r.uid<=int.MaxValue)OpenLineupDossier45(r.name,(int)r.uid,model.revision,r.selection);};
   Add(host,grid,1);if(!Environment.GetCommandLineArgs().Any(arg=>arg.StartsWith("--selftest")))grid.Loaded+=(sender,args)=>LoadSquadDetails48(data,grid,detailStatus);else detailStatus.Text="UI-Selbsttest: Zusatzleser separat geprüft.";return host;
  }
  internal void TestSquad48(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}


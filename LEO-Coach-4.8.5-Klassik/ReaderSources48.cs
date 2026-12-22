using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Windows;
using System.Windows.Controls;
using Microsoft.Win32;

namespace Leo {
 [DataContract] public class ReaderSource48 {
  [DataMember] public string status,detail;
  [DataMember] public string[] rows;
 }
 [DataContract] public class ReaderSources48 {
  [DataMember] public string schema;
  [DataMember] public ReaderSource48 saved,menu,match,archive;
 }
 public partial class Board {
  static ReaderSources48 ReadSources48(string club,int pid,string archive=null,bool fixture=false){
   var root=Start.AppRoot;
   string quote(string s)=>"\""+s.Replace("\"","")+"\"";
   var cfg=new ProcessStartInfo(Path.Combine(Start.Backend(),@"Programm\runtime\python.exe"),
    "-B -X utf8 "+quote(Path.Combine(root,"reader_sources48.py"))+" --club "+quote(club??"")+(pid>0?" --pid "+pid:"")+
    (String.IsNullOrEmpty(archive)?"":" --archive "+quote(archive))+(fixture?" --fixture":"")) {
     UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,RedirectStandardOutput=true,RedirectStandardError=true};
   using(var p=Process.Start(cfg)){
    var output=p.StandardOutput.ReadToEndAsync();var err=p.StandardError.ReadToEndAsync();
    if(!p.WaitForExit(35000)){p.Kill();throw new IOException("Zeitlimit der Quellenprüfung.");}
    if(p.ExitCode!=0||output.Result.Length>500000)throw new IOException("Quelldaten konnten nicht gelesen werden.");
    using(var ms=new MemoryStream(Encoding.UTF8.GetBytes(output.Result))){
     var res=(ReaderSources48)new DataContractJsonSerializer(typeof(ReaderSources48)).ReadObject(ms);
     if(res==null||res.schema!="leo.reader-sources.48.v1"||res.saved==null||res.menu==null||res.match==null||res.archive==null)throw new IOException("Ungültiges Quellformat.");
     return res;
    }
   }
  }
  UIElement SourceCard48(string heading,ReaderSource48 source){
   var content=Stack();content.Children.Add(T(heading,18,Mint,true));Gap(content,4);
   content.Children.Add(T(source.status??"NICHT VERFÜGBAR",12,source.status!=null&&source.status.StartsWith("BELEGT")?Mint:Gold,true));
   content.Children.Add(T(source.detail??"",12,Text));Gap(content,5);
   if(source.rows!=null&&source.rows.Length>0){
    var list=Stack();foreach(var row in source.rows)list.Children.Add(T(row,12,Muted));
    var exp=new Expander{Header="Details / Rohbelege ("+source.rows.Length+")",Content=list,Foreground=Mint,IsExpanded=heading.Contains("Menü")};
    content.Children.Add(exp);
   }
   return B(content,Panel,12,12);
  }
  UIElement RenderReaderSources48(ReaderSources48 d){
   var s=Stack();s.Children.Add(T("DATENQUELLEN / GETRENNTE IDENTITÄTEN",16,Mint,true));Gap(s,7);
   s.Children.Add(T("Keine Spieländerung, kein automatisches Zusammenführen. Jede Quelle besitzt ihren eigenen Zeitpunkt und Gültigkeitsbereich.",12,Muted));Gap(s,7);
   foreach(var item in new[]{SourceCard48("01  Save-Puffer",d.saved),SourceCard48("02  Menü-Reader 2.0",d.menu),SourceCard48("03  Live-MatchLens",d.match),SourceCard48("04  Matcharchiv",d.archive)}){s.Children.Add(item);Gap(s,8);}
   return s;
  }
  void OpenReaderSources48(){
   var w=new Window{Owner=this,Title="LEO 4.8 • Datenquellen",Width=1080,Height=820,Background=BG,Foreground=Text,WindowStartupLocation=WindowStartupLocation.CenterOwner};
   var s=Stack();s.Margin=new Thickness(18);var row=new WrapPanel();s.Children.Add(row);
   var panel=Stack();s.Children.Add(panel);panel.Children.Add(T("Bereit zur getrennten, lesenden Prüfung.",14,Muted));
   string archive=null;bool busy=false,closed=false;w.Closed+=(o,e)=>closed=true;
   async void Probe(){
    if(busy)return;busy=true;panel.Children.Clear();panel.Children.Add(T("Quellen werden unabhängig geprüft…",14,Mint));
    try{
     var club=model.club;var path=archive;
     var report=await Task.Run(()=>{var procs=Process.GetProcessesByName("fm");try{return ReadSources48(club,procs.Length==1?procs[0].Id:0,path);}finally{foreach(var p in procs)p.Dispose();}});
     if(!closed){panel.Children.Clear();panel.Children.Add(RenderReaderSources48(report));}
    }catch(Exception e){if(!closed){panel.Children.Clear();panel.Children.Add(T(e.Message,14,Gold));}}
    finally{busy=false;}
   }
   row.Children.Add(Btn("Live-Quellen prüfen",true,Probe));
   row.Children.Add(Btn("Matcharchiv öffnen (nur lesen)",false,()=>{if(busy)return;var dlg=new OpenFileDialog{Filter="FMMatchLens (*.fmlens)|*.fmlens",CheckFileExists=true,Multiselect=false};if(dlg.ShowDialog(w)==true){archive=dlg.FileName;Probe();}}));
   row.Children.Add(Btn("Archiv abwählen",false,()=>{if(!busy){archive=null;Probe();}}));Gap(s,8);
   w.Content=ScrollLeo(s);w.ShowDialog();
  }
  internal void TestReaderSources48(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

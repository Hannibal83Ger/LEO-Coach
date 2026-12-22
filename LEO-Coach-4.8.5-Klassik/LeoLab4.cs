using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Text;
using System.Threading.Tasks;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Threading;
namespace Leo{
 [DataContract] public class LabProfile{
  [DataMember] public string domain="Spielerrollen",phase="beide",setting="",before="",after="",position="";
  [DataMember] public int slot=-1,tactic;
  [DataMember] public bool control;
 }
 [DataContract] public class LabRequest{
  [DataMember] public string id,file,filter,preview_hash;
  [DataMember] public int stage;
  [DataMember] public LabProfile profile;
 }
 [DataContract] public class LabReply{
  [DataMember] public string status,id,report,technical,overview,message,preview_hash,preview_text;
  [DataMember] public int stage;
  [DataMember] public LabProfile profile;
 }
 public partial class Board{
  static readonly string[] LabDomains={"Positionen","Spielerrollen","Mentalitäten","Mannschaftsanweisungen","Spieleranweisungen","Aktive Taktik","Aufstellung und Ersatzbank"};
  static readonly string[] LabPhases={"beide","mb","ob"};
  bool labOpen,labBusy,labAuto;
  int armed=-1;
  string labNotice="Ein gespeicherter FM-Stand pro Messung. LEO verändert nichts in FM.",labFilter="",labIdText="";
  LabProfile labProfile=new LabProfile();
  LabReply labReply;
  DispatcherTimer labTimer;
  static string LabPreference {get{return Path.Combine(Start.Backend(),"Daten","show-leo-lab.flag");}}
  bool LabEnabled(){return File.Exists(LabPreference);}
  void LabSettings(){
   var p=Stack();
   p.Children.Add(T("LEO-Einstellungen",22,Text,true));Gap(p,10);
   var enabled=new CheckBox{Content="Developer-Tab LEO LAB anzeigen",Foreground=Text,IsChecked=LabEnabled()};
   p.Children.Add(enabled);Gap(p,12);
   var w=new Window{Owner=this,Title="Einstellungen",Width=420,Height=205,Background=BG,WindowStartupLocation=WindowStartupLocation.CenterOwner};
   p.Children.Add(Btn("Speichern",true,()=>{
    try{
     if(enabled.IsChecked==true)File.WriteAllText(LabPreference,"on");
     else if(File.Exists(LabPreference))File.Delete(LabPreference);
     if(!LabEnabled()){labOpen=false;armed=-1;}
     w.Close();Build();
    }catch(IOException){MessageBox.Show("Einstellungen konnten nicht gespeichert werden.",Title);}
   }));
   w.Content=B(p,Panel);w.ShowDialog();
  }
  void OpenLab(){
   EndEmbedded();home=false;training=false;hub=false;roster=false;labOpen=true;Build();
   if(labTimer==null){
    labTimer=new DispatcherTimer{Interval=TimeSpan.FromSeconds(7)};
    labTimer.Tick+=(o,e)=>{if(labOpen&&armed>=0&&!labBusy)CaptureLab(armed,true);};
    Closed+=(o,e)=>labTimer.Stop();
    labTimer.Start();
   }
   if(labReply==null)RunLab("last",new LabRequest());
  }
  TextBox LabText(string text,Action<string> changed,int max=160){
   var box=new TextBox{Text=text??"",MaxLength=max,Foreground=Text,Background=BG,BorderBrush=Line,Padding=new Thickness(6),MinWidth=105};
   box.TextChanged+=(o,e)=>changed(box.Text);return box;
  }
  ComboBox LabSelect(string[] choices,int ix,Action<int> change){
   var box=new ComboBox{ItemsSource=choices,SelectedIndex=ix,MinWidth=100,Padding=new Thickness(4)};
   box.SelectionChanged+=(o,e)=>{if(box.SelectedIndex>=0)change(box.SelectedIndex);};return box;
  }
  UIElement LabField(string name,UIElement control){
   var p=Stack();p.Margin=new Thickness(0,0,9,7);p.Children.Add(T(name,10,Muted,true));Gap(p,3);p.Children.Add(control);return p;
  }
  UIElement LabBody(){
   var all=Stack();all.Children.Add(T("LEO LAB · Offline-Lernversuch",26,Text,true));
   all.Children.Add(T(labNotice,13,Gold));Gap(all,12);
   all.Children.Add(DevApiPanel());Gap(all,12);
   var form=new WrapPanel();
   string[] slots=new[]{"Alle Slots"}.Concat(Enumerable.Range(1,11).Select(i=>i.ToString())).ToArray();
   form.Children.Add(LabField("Lernbereich",LabSelect(LabDomains,Array.IndexOf(LabDomains,labProfile.domain),i=>labProfile.domain=LabDomains[i])));
   form.Children.Add(LabField("Spielphase",LabSelect(LabPhases,Array.IndexOf(LabPhases,labProfile.phase),i=>labProfile.phase=LabPhases[i])));
   form.Children.Add(LabField("MB-Identität",LabSelect(slots,labProfile.slot+1,i=>labProfile.slot=i-1)));
   form.Children.Add(LabField("Taktik-Speicherplatz",LabSelect(Enumerable.Range(1,9).Select(i=>i.ToString()).ToArray(),labProfile.tactic,i=>labProfile.tactic=i)));
   form.Children.Add(LabField("Position (Notiz)",LabText(labProfile.position,v=>labProfile.position=v)));
   form.Children.Add(LabField("Geänderte Einstellung",LabText(labProfile.setting,v=>labProfile.setting=v)));
   form.Children.Add(LabField("Vorher",LabText(labProfile.before,v=>labProfile.before=v)));
   form.Children.Add(LabField("Nachher",LabText(labProfile.after,v=>labProfile.after=v)));
   form.IsEnabled=!HasTrial()||labReply.stage==3;
   all.Children.Add(form);
   var flags=new WrapPanel();
   var control=new CheckBox{Content="Kontrolllauf ohne Soll-Änderung",IsChecked=labProfile.control,Foreground=Text,Margin=new Thickness(0,3,14,9)};
   control.IsEnabled=!HasTrial()||labReply.stage==3;
   control.Click+=(o,e)=>labProfile.control=control.IsChecked==true;flags.Children.Add(control);
   var auto=new CheckBox{Content="B/A2 nach neuem Speichern automatisch erfassen (pro Phase einschalten)",IsChecked=labAuto,Foreground=Text,Margin=new Thickness(0,3,0,9)};
   auto.Click+=(o,e)=>{labAuto=auto.IsChecked==true;if(!labAuto)armed=-1;};flags.Children.Add(auto);
   all.Children.Add(flags);
   var caps=new WrapPanel{Margin=new Thickness(0,0,0,9)};
   caps.Children.Add(LabBtn("Ausgangszustand erfassen",()=>StartLabTrial(),!labBusy&&(!HasTrial()||labReply.stage==0||labReply.stage==3)));
   caps.Children.Add(LabBtn("Änderung erfassen",()=>CaptureLab(1,false),!labBusy&&labReply!=null&&labReply.stage==1));
   caps.Children.Add(LabBtn("Rückänderung erfassen",()=>CaptureLab(2,false),!labBusy&&labReply!=null&&labReply.stage==2));
   caps.Children.Add(LabBtn("Lernversuch wiederholen",()=>RunLab("repeat",new LabRequest{id=labReply.id}),!labBusy&&HasTrial()));
   caps.Children.Add(LabBtn("Neuer Versuch",()=>{armed=-1;labReply=null;Build();},!labBusy&&HasTrial()));
   all.Children.Add(caps);
   var share=new WrapPanel{Margin=new Thickness(0,0,0,9)};
   share.Children.Add(LabBtn("Für Astra kopieren",()=>CopyLab(labReply.report),HasTrial()));
   share.Children.Add(LabBtn("Für Wölkchen kopieren",()=>CopyLab(labReply.technical),HasTrial()));
   share.Children.Add(LabBtn("Gesamten Lernversuch für Astra exportieren",()=>ExportLab(),HasTrial()&&!labBusy));
   share.Children.Add(LabBtn("Wörterbuch importieren…",()=>ImportLab(),!labBusy));
   share.Children.Add(LabBtn("Letzten Wörterbuchimport rückgängig",()=>UndoLab(),!labBusy));all.Children.Add(share);
   var filter=new WrapPanel();filter.Children.Add(LabField("Suche / Filter",LabText(labFilter,v=>labFilter=v,80)));
   filter.Children.Add(LabBtn("Filtern",()=>RunLab("list",new LabRequest{filter=labFilter}),!labBusy));
   filter.Children.Add(LabField("Versuch-ID",LabText(labIdText,v=>labIdText=v,32)));
   filter.Children.Add(LabBtn("Versuch öffnen",()=>RunLab("open",new LabRequest{id=labIdText}),!labBusy));all.Children.Add(filter);
   if(HasTrial()){
    all.Children.Add(T(labReply.report,13,Text));Gap(all,8);
    var detail=new Expander{Header="Technische Rohwert-Differenzen",Foreground=Text,Content=T(labReply.technical,12,Muted)};
    all.Children.Add(detail);
   }
   Gap(all,10);all.Children.Add(T(labReply==null?"Noch kein Lernversuch geöffnet.":labReply.overview??"",12,Muted));
   return B(new ScrollViewer{Content=all,VerticalScrollBarVisibility=ScrollBarVisibility.Auto},Panel);
  }
  bool HasTrial(){return labReply!=null&&!String.IsNullOrEmpty(labReply.id);}
  Button LabBtn(string caption,Action action,bool on){
   var b=Btn(caption,false,action);b.IsEnabled=on;b.Margin=new Thickness(0,0,6,6);return b;
  }
  void CopyLab(string s){try{if(!String.IsNullOrEmpty(s))Clipboard.SetText(s);}catch(Exception){labNotice="Zwischenablage ist gerade belegt.";Build();}}
  async void StartLabTrial(){
   // A repeated attempt is allocated first and gets its own ID. Its blank A can be read here.
   if(HasTrial()&&labReply.stage==0){
    await RunLab("capture",new LabRequest{id=labReply.id,stage=0});
   }else{
    var t=await RunLab("new",new LabRequest{profile=labProfile});
    if(t!=null&&t.status=="ok")await RunLab("capture",new LabRequest{id=t.id,stage=0});
   }
  }
  async void CaptureLab(int phase,bool automatic){
   if(!HasTrial()||labBusy||labReply.stage!=phase)return;
   if(labAuto&&!automatic){armed=phase;labNotice="Phase wartet auf den nächsten vollständigen FM-Speichervorgang.";Build();return;}
   var a=await RunLab("capture",new LabRequest{id=labReply.id,stage=phase},automatic);
   if(a!=null&&(a.status=="ok"||(!NeedsNewSave(a.message))))armed=-1;
  }
  static bool NeedsNewSave(string message){
   return message!=null&&(message.StartsWith("Kein neuer vollständiger")||message.StartsWith("FM schreibt")||message.StartsWith("FM hat beim"));
  }
  async Task<LabReply> RunLab(string action,LabRequest q,bool quiet=false){
   if(labBusy)return null;
   labBusy=true;
   if(!quiet){labNotice="LEO LAB arbeitet offline…";if(labOpen)Build();}
   try{
    var res=await Task.Run(()=>CallLab(action,q));
    if(res.status=="ok"){
     if(res.id!=null){labReply=res;if(res.profile!=null)labProfile=res.profile;labIdText=res.id;}
     else if(res.overview!=null){if(labReply==null)labReply=new LabReply();labReply.overview=res.overview;}
     labNotice=res.message??(HasTrial()?"Versuch "+labReply.id+" · "+labReply.stage+"/3 Messungen":"LEO LAB bereit.");
    }else if(!quiet||!NeedsNewSave(res.message)){labNotice=res.message??"LAB-Aufruf fehlgeschlagen.";}
    return res;
   }catch(Exception e){labNotice="LEO LAB: "+e.Message;return null;}
   finally{labBusy=false;if(labOpen&&(!quiet||armed<0||!NeedsNewSave(labNotice)))Build();}
  }
  void ExportLab(){
   var dlg=new Microsoft.Win32.SaveFileDialog{Title="Gesamten Lernversuch für Astra exportieren",FileName="LEO-LAB-"+labReply.id.Substring(0,8),
       Filter="ZIP-Analysepaket|*.zip",DefaultExt=".zip",AddExtension=true};
   if(dlg.ShowDialog(this)==true)RunLab("export",new LabRequest{id=labReply.id,file=dlg.FileName});
  }
  async void ImportLab(){
   var dlg=new Microsoft.Win32.OpenFileDialog{Title="LEO-Wörterbuch auswählen",Filter="Wörterbuch-JSON|*.json",CheckFileExists=true};
   if(dlg.ShowDialog(this)!=true)return;
   var pre=await RunLab("dict_preview",new LabRequest{file=dlg.FileName});
   if(pre==null||pre.status!="ok")return;
   if(MessageBox.Show(pre.preview_text, "Vorschau · Wörterbuch",MessageBoxButton.OKCancel)==MessageBoxResult.OK)
     await RunLab("dict_apply",new LabRequest{file=dlg.FileName,preview_hash=pre.preview_hash});
  }
  void UndoLab(){
   if(MessageBox.Show("Letzten lokalen Wörterbuchimport deaktivieren?",Title,MessageBoxButton.OKCancel)==MessageBoxResult.OK)
    RunLab("dict_undo",new LabRequest());
  }
  internal void TestLabBridge(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
  static LabReply CallLab(string command,LabRequest arg){
   var backend=Start.Backend();var p=Path.Combine(backend,"Programm");
   var info=new ProcessStartInfo(Path.Combine(p,"runtime","python.exe"),
     "-B -X utf8 \""+Path.Combine(p,"leo_lab4.py")+"\" \""+Path.Combine(backend,"Daten")+"\" "+command);
   info.UseShellExecute=false;info.CreateNoWindow=true;info.WindowStyle=ProcessWindowStyle.Hidden;
   info.RedirectStandardOutput=true;info.RedirectStandardError=true;info.RedirectStandardInput=true;
   using(var child=Process.Start(info)){
     var output=child.StandardOutput.ReadToEndAsync();var errors=child.StandardError.ReadToEndAsync();
     using(var mem=new MemoryStream()){
      new DataContractJsonSerializer(typeof(LabRequest)).WriteObject(mem,arg);
      var bytes=mem.ToArray();var input=child.StandardInput.BaseStream;input.Write(bytes,0,bytes.Length);
     }
     child.StandardInput.Close();
     if(!child.WaitForExit(90000)){child.Kill();throw new IOException("Zeitlimit bei der lokalen Messung.");}
     if(child.ExitCode!=0)throw new IOException("LAB-Prozess konnte die Anfrage nicht abschließen.");
     using(var mem=new MemoryStream(Encoding.UTF8.GetBytes(output.Result)))
       return (LabReply)new DataContractJsonSerializer(typeof(LabReply)).ReadObject(mem);
   }
  }
 }
}

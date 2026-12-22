using System;
using System.IO;
using System.Diagnostics;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Text;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Threading;
namespace Leo{
 [DataContract] public class ShadowResult{
  [DataMember] public string state,message,day,working,tactics,archive_error;
 }
 public partial class Board{
  DispatcherTimer saveTimer;
  bool saveBusy;
  string saveNotice="Offline · nur bereits gespeicherte Dateien";
  internal void StartShadowWatcher(){
   if(saveTimer!=null)return; if(File.Exists(Path.Combine(Start.AppRoot,"isolated-test.flag"))){saveNotice="Klassik-Abnahme: Testdaten eingefroren; kein Import.";return;}
   saveTimer=new DispatcherTimer{Interval=TimeSpan.FromSeconds(12)};
   saveTimer.Tick+=(o,e)=>RunShadow(false);
   Closed+=(o,e)=>saveTimer.Stop();
   saveTimer.Start();
   RunShadow(false);
  }
  void WolkeChooseSave(){
   if(saveBusy)return;
   var pick=new Microsoft.Win32.OpenFileDialog{Title="FM27-Spielstand wählen",Filter="Football Manager (*.fm)|*.fm",CheckFileExists=true};
   if(pick.ShowDialog(this)==true)RunShadow(true,pick.FileName);
  }
  async void RunShadow(bool force,string selection=null){
   if(File.Exists(Path.Combine(Start.AppRoot,"isolated-test.flag"))||File.Exists(Path.Combine(Start.Backend(),@"Daten\freeze-design-test.flag"))){saveNotice="Astra-Teststand: eingefrorenes Archiv, kein Import.";if(force)Build();return;}
   if(saveBusy)return;
   saveBusy=true;
   if(force){saveNotice="Prüfe die gespeicherte Datei…";Build();}
   try{
    var status=await Task.Run(()=>ReadShadow(selection!=null?"choose":force?"now":"tick",selection));
    if(status.state=="ok"){
     CheckOfflineSnapshot();archiveStamp=null;if(hub)LoadHub();
     saveNotice="Save "+status.day+" · "+status.message+
       (status.archive_error!=null?" Archivierung für diese Revision nicht bestätigt.":"");
     Build();
    }else if(status.state=="unchanged"&&!force){
     var old=model.revision;CheckOfflineSnapshot();
     if(model.revision!=old){archiveStamp=null;if(hub)LoadHub();Build();}
    }else if(force||status.state=="rejected"){
     var msg=String.IsNullOrWhiteSpace(status.message)?"Letzter guter Stand bleibt aktiv.":status.message;
     if(saveNotice!=msg){saveNotice=msg;Build();}
    }
   }catch(Exception e){
    if(force){saveNotice="Offline-Import nicht abgeschlossen: "+e.Message;Build();}
   }finally{saveBusy=false;}
  }
  static ShadowResult ReadShadow(string mode,string selection){
   var backend=Start.Backend();var p=Path.Combine(backend,"Programm");
   var info=new ProcessStartInfo(Path.Combine(p,"runtime","python.exe"),
     "-B -X utf8 \""+Path.Combine(p,"shadow_save4.py")+"\" \""+Path.Combine(backend,"Daten")+"\" "+mode+(selection==null?"":" \""+selection+"\""));
   info.UseShellExecute=false;info.CreateNoWindow=true;info.WindowStyle=ProcessWindowStyle.Hidden;
   info.RedirectStandardOutput=true;info.RedirectStandardError=true;
   using(var child=Process.Start(info)){
     var output=child.StandardOutput.ReadToEndAsync();var errors=child.StandardError.ReadToEndAsync();
     if(!child.WaitForExit(600000)){child.Kill();throw new IOException("Zeitlimit beim lokalen Import.");}
     if(child.ExitCode!=0)throw new IOException("Lokaler Import konnte nicht starten.");
     using(var mem=new MemoryStream(Encoding.UTF8.GetBytes(output.Result)))
       return (ShadowResult)new DataContractJsonSerializer(typeof(ShadowResult)).ReadObject(mem);
   }
  }
 }
}

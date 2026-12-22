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
 [DataContract] public class SaveWatchSelection49{ [DataMember] public string active; }
 public partial class Board{
  DispatcherTimer saveTimer;
  bool saveBusy;
  FileSystemWatcher saveEventWatcher;
  DispatcherTimer saveEventDebounce;
  string saveEventDirectory;
  bool saveWatcherClosing;
  string saveNotice="Offline · nur bereits gespeicherte Dateien";
  static bool SaveWatchFrozen49(){
   if(File.Exists(Path.Combine(Start.Backend(),"Daten", "freeze-design-test.flag")))return true;
   if(!File.Exists(Path.Combine(Start.AppRoot,"isolated-test.flag")))return false;
   // A working test must have both its explicit marker and its own backend.
   // Do not change any other isolated-test gates (API/MCP/ASTRA).
   return !File.Exists(Path.Combine(Start.AppRoot,"working-test.flag"))||
      !String.Equals(Path.GetFullPath(Start.Backend()).TrimEnd(Path.DirectorySeparatorChar),
                     Path.GetFullPath(Path.Combine(Start.AppRoot,"Backend")).TrimEnd(Path.DirectorySeparatorChar),
                     StringComparison.OrdinalIgnoreCase);
  }
  internal void StartShadowWatcher(){
   if(saveTimer!=null)return; if(SaveWatchFrozen49()){saveNotice="Klassik-Abnahme: Testdaten eingefroren; kein Import.";return;}
   saveTimer=new DispatcherTimer{Interval=TimeSpan.FromSeconds(12)};
   saveTimer.Tick+=(o,e)=>{RefreshSaveEventWatcher();RunShadow(false);};
   Closed+=(o,e)=>{saveWatcherClosing=true;saveTimer.Stop();saveEventDebounce?.Stop();DisposeSaveEventWatcher();};
   saveTimer.Start();
   RefreshSaveEventWatcher();
   RunShadow(false);
  }
  void DisposeSaveEventWatcher(){
   if(saveEventWatcher!=null){saveEventWatcher.EnableRaisingEvents=false;saveEventWatcher.Dispose();saveEventWatcher=null;}
   saveEventDirectory=null;
  }
  void RefreshSaveEventWatcher(){
   if(saveWatcherClosing)return;
   try{
    var watchFile=Path.Combine(Start.Backend(),@"Daten\save-shadows\watch.json");
    if(!File.Exists(watchFile)||new FileInfo(watchFile).Length>256000){DisposeSaveEventWatcher();return;}
    SaveWatchSelection49 choice;
    using(var fs=new FileStream(watchFile,FileMode.Open,FileAccess.Read,FileShare.ReadWrite|FileShare.Delete))
       choice=(SaveWatchSelection49)new DataContractJsonSerializer(typeof(SaveWatchSelection49)).ReadObject(fs);
    if(choice==null||String.IsNullOrWhiteSpace(choice.active)||!Path.IsPathRooted(choice.active)||!String.Equals(Path.GetExtension(choice.active),".fm",StringComparison.OrdinalIgnoreCase)){DisposeSaveEventWatcher();return;}
    var folder=Path.GetDirectoryName(Path.GetFullPath(choice.active));
    if(String.Equals(folder,saveEventDirectory,StringComparison.OrdinalIgnoreCase)&&saveEventWatcher!=null)return;
    DisposeSaveEventWatcher();if(!Directory.Exists(folder))return;
    if(saveEventDebounce==null){
      saveEventDebounce=new DispatcherTimer{Interval=TimeSpan.FromSeconds(1.5)};
      saveEventDebounce.Tick+=(o,e)=>{
        saveEventDebounce.Stop();if(saveWatcherClosing)return;
        if(saveBusy){saveEventDebounce.Start();return;}
        RunShadow(false);
      };
    }
    var w=new FileSystemWatcher(folder,"*.fm"){IncludeSubdirectories=false,NotifyFilter=NotifyFilters.Size|NotifyFilters.LastWrite|NotifyFilters.FileName|NotifyFilters.CreationTime};
    FileSystemEventHandler changed=(o,e)=>QueueSaveEvent49();
    w.Created+=changed;w.Changed+=changed;w.Renamed+=(o,e)=>QueueSaveEvent49();
    w.Error+=(o,e)=>Dispatcher.BeginInvoke(new Action(()=>{if(!saveWatcherClosing)DisposeSaveEventWatcher();}));
    saveEventWatcher=w;saveEventDirectory=folder;w.EnableRaisingEvents=true;
   }catch(IOException){DisposeSaveEventWatcher();}
    catch(UnauthorizedAccessException){DisposeSaveEventWatcher();}
    catch(ArgumentException){DisposeSaveEventWatcher();}
    catch(SerializationException){DisposeSaveEventWatcher();}
  }
  void QueueSaveEvent49(){
   Dispatcher.BeginInvoke(new Action(()=>{
    if(saveWatcherClosing||saveEventDebounce==null)return;
    saveEventDebounce.Stop();saveEventDebounce.Interval=TimeSpan.FromSeconds(1.5);saveEventDebounce.Start();
   }));
  }
  void WolkeChooseSave(){
   if(saveBusy)return;
   var pick=new Microsoft.Win32.OpenFileDialog{Title="FM27-Spielstand wählen",Filter="Football Manager (*.fm)|*.fm",CheckFileExists=true};
   if(pick.ShowDialog(this)==true)RunShadow(true,pick.FileName);
  }
  async void RunShadow(bool force,string selection=null){
   if(SaveWatchFrozen49()){saveNotice="Astra-Teststand: eingefrorenes Archiv, kein Import.";if(force)Build();return;}
   if(saveBusy)return;
   saveBusy=true;
   if(force){saveNotice="Prüfe die gespeicherte Datei…";Build();}
   try{
    var status=await Task.Run(()=>ReadShadow(selection!=null?"choose":force?"now":"tick",selection));
    if(status.state=="ok"){
     RefreshSaveEventWatcher();
     CheckOfflineSnapshot();archiveStamp=null;if(hub)LoadHub();
     saveNotice="Save "+status.day+" · "+status.message+
       (status.archive_error!=null?" Archivierung für diese Revision nicht bestätigt.":"");
     Build();
    }else if(status.state=="waiting"&&!force&&saveEventDebounce!=null){
     saveEventDebounce.Stop();saveEventDebounce.Interval=TimeSpan.FromSeconds(4.2);saveEventDebounce.Start();
    }else if(status.state=="unchanged"&&!force){
     var old=model.revision;var oldClub=model.club_info?.revision;CheckOfflineSnapshot();
     if(model.revision!=old||model.club_info?.revision!=oldClub){archiveStamp=null;if(hub)LoadHub();Build();}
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

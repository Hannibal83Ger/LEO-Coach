using System;
using System.IO;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 public partial class Board {
  Process devApiProcess;
  bool devApiClosingHook;
  string devApiNote="API ist optional. Sie startet nur auf diesem PC.";
  ProcessStartInfo DevApiCommand(string command, string extras=""){
   var p=Path.Combine(Start.Backend(),"Programm"); extras+=" --root \""+Path.Combine(Start.Backend(),"Daten")+"\""; if(File.Exists(Path.Combine(Start.AppRoot,"isolated-test.flag"))){if(extras.Contains("--astra"))throw new InvalidOperationException("Externe Astra-Verbindung im Teststand gesperrt.");extras+=" --discovery \""+Path.Combine(Start.AppRoot,"dev-api-test-lease.json")+"\"";if(command=="serve")extras+=" --port 0 --read-only";}
   if(command=="serve"){var fm=Process.GetProcessesByName("fm");if(fm.Length==1)extras+=" --live-pid "+fm[0].Id;foreach(var q in fm)q.Dispose();}
   return new ProcessStartInfo(Path.Combine(p,"runtime","python.exe"),
     "-B -X utf8 \""+Path.Combine(p,"leo_dev_server.py")+"\" "+command+" "+extras){
     UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,
     RedirectStandardOutput=true,RedirectStandardError=true,RedirectStandardInput=true};
  }
  TextBlock apiStatus42;
  Button apiButton42;
  bool apiBusy42,apiLinked42;
  UIElement DevApiHeader42(){
   var row=new StackPanel{Orientation=Orientation.Horizontal,VerticalAlignment=VerticalAlignment.Center};
   apiStatus42=T("",11,Muted,true);apiStatus42.Margin=new Thickness(10,0,9,0);
   apiStatus42.VerticalAlignment=VerticalAlignment.Center;row.Children.Add(apiStatus42);
   apiButton42=Btn("Verbinden",false,()=>ConnectDevApi42(true));row.Children.Add(apiButton42);
   row.Children.Add(Btn("Verbindungen",false,OpenConnections44));
   RefreshApi42();return row;
  }
  void RefreshApi42(){
   if(apiStatus42!=null){
    apiStatus42.Text=apiBusy42?"API · prüft":apiLinked42?"API · verbunden":(devApiNote.StartsWith("API ist optional")?"API · lokal":"API · nicht verbunden");
    apiStatus42.Foreground=apiLinked42?Mint:Muted;
    apiStatus42.ToolTip=devApiNote;
    System.Windows.Automation.AutomationProperties.SetHelpText(apiStatus42,devApiNote);
   }
   if(apiButton42!=null){apiButton42.IsEnabled=!apiBusy42;apiButton42.ToolTip=devApiNote;}
  }
  static (bool ok,string note) ApiResult42(bool ok,string note)=>(ok,note);
  (bool ok,string note) Probe42(){
   using(var p=Process.Start(DevApiCommand("check"))){
    p.StandardInput.Close();
    var line=p.StandardOutput.ReadToEndAsync();
    var why=p.StandardError.ReadToEndAsync();
    if(!p.WaitForExit(6000)){p.Kill();return ApiResult42(false,"API antwortet nicht (Zeitüberschreitung).");}
    if(p.ExitCode==0)return ApiResult42(true,"Verbunden: "+line.Result.Trim());
    var error=why.Result.Trim();
    return ApiResult42(false,String.IsNullOrEmpty(error)?"Keine lokale API erreichbar.":error);
   }
  }
  async void ConnectDevApi42(bool startIfNeeded){
   if(apiBusy42)return;
   apiBusy42=true;apiLinked42=false;devApiNote="Prüfe den lokalen Zugriff.";RefreshApi42();
   try{
    var status=await Task.Run(()=>Probe42());
    if(!status.ok&&startIfNeeded){
     if(devApiProcess==null||devApiProcess.HasExited){
      devApiProcess?.Dispose();
      devApiProcess=Process.Start(DevApiCommand("serve","--stdin-stop"));
      devApiProcess.BeginErrorReadLine();
      devApiProcess.BeginOutputReadLine();
      if(!devApiClosingHook){Closed+=(o,e)=>StopDevApi(false);devApiClosingHook=true;}
     }
     for(int i=0;i<5&&!status.ok;i++){
      await Task.Delay(280);
      status=await Task.Run(()=>Probe42());
      if(devApiProcess.HasExited&&!status.ok){
       status=ApiResult42(false,"Lokaler API-Start beendet (Code "+devApiProcess.ExitCode+"). Datenordner, Port oder Rechte prüfen.");break;
      }
     }
    }
    apiLinked42=status.ok;devApiNote=status.note;
   }catch(System.ComponentModel.Win32Exception){devApiNote="Lokaler Python-Start fehlgeschlagen: Programmdatei oder Rechte prüfen.";}
    catch(Exception e){devApiNote="Lokaler Verbindungstest fehlgeschlagen ("+e.GetType().Name+").";}
   finally{
    Action publish=()=>{apiBusy42=false;RefreshApi42();if(labOpen)Build();};
    if(Dispatcher.CheckAccess())publish();else if(!Dispatcher.HasShutdownStarted)Dispatcher.Invoke(publish);
   }
  }
  void CheckDevApi()=>ConnectDevApi42(false);
  void StartDevApi()=>ConnectDevApi42(true);
  void StopDevApi(bool redraw=true){
   var p=devApiProcess;devApiProcess=null;
   if(p!=null){
    try{if(!p.HasExited)p.StandardInput.Close();}catch(InvalidOperationException){}
    Task.Run(()=>{using(p){try{if(!p.WaitForExit(7000))p.Kill();}catch(InvalidOperationException){}}});
   }
   devApiNote=p==null?"Keine API aus diesem LEO-Fenster gestartet.":"API aus diesem LEO-Fenster gestoppt.";
   apiLinked42=false;RefreshApi42();if(redraw&&labOpen)Build();
  }
  UIElement DevApiPanel(){
   var p=Stack();
   p.Children.Add(T(devApiNote,12,Muted));
   p.Children.Add(T("MCP separat via stdio. Lese- und LAB-Rechte sind getrennt. Keine Verbindung ins Internet.",11,Muted));
   var row=new WrapPanel();
   row.Children.Add(LabBtn("API starten",StartDevApi,true));
   row.Children.Add(LabBtn("API stoppen",()=>StopDevApi(),devApiProcess!=null));
   row.Children.Add(LabBtn("Verbindung testen",CheckDevApi,true));
   row.Children.Add(LabBtn("Astra-MCP / KI / Datenstatus",OpenConnections44,true));
   row.Children.Add(LabBtn("Dokumentation öffnen",()=>{
    var file=Path.Combine(Start.Backend(),"Programm","LEO-Developer-API.md");
    try{Process.Start(new ProcessStartInfo(file){UseShellExecute=true});}
    catch(Exception){devApiNote="Dokumentation konnte nicht geöffnet werden.";if(labOpen)Build();}
   },true));
   p.Children.Add(row);
   return new Expander{Header="API & Verbindungen",Foreground=Text,Content=p};
  }
 }
}

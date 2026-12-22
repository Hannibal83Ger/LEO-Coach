
using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Runtime.Serialization;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 [DataContract] public class ConnectionProbe44{
  [DataMember] public bool handshake,data;
  [DataMember] public int tools;
 }
 public partial class Board{
  Process astraRead44;
  string mcpStatus44="Nicht verbunden";
  bool mcpBusy44;
  static string AstraLease44()=>Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"LEO-Coach-4.5-KI","LEO-Astra-READ.json");
  void OpenConnections44(){
   var w=new Window{Owner=this,Title="Verbindungen und Quellen",Width=660,Height=510,
     MinWidth=560,MinHeight=450,WindowStartupLocation=WindowStartupLocation.CenterOwner,Background=BG,Foreground=Text};
   var s=Stack();s.Margin=new Thickness(18);
   s.Children.Add(T("VERBINDUNGEN / QUELLEN",16,Mint,true));Gap(s,8);
   var panel=Stack();s.Children.Add(panel);
   bool closed=false;w.Closed+=(o,e)=>closed=true;
   void Paint44(){
    if(closed)return;panel.Children.Clear();
    Note(panel,"Lokale API",apiLinked42?"Letzte Prüfung erfolgreich. "+devApiNote:devApiNote,apiLinked42?Mint:Gold);
    Note(panel,"Astra-MCP (separat, nur lokal)",mcpStatus44,Gold);
    Note(panel,"KI (separater lokaler Modelladapter)",Start.ModelAllowed?aiStatus44+". Nur eine ausdrückliche Anfrage kann ein Modell verwenden.":"Pausiert in der Klassik-Abnahme. Kein Modellaufruf.",Gold);
    Note(panel,"Daten und letzte erfolgreiche Save-Übernahme",
     model.revision=="no_tactics"?"Kein akzeptierter Save-Puffer. Verbindung allein liefert keine Daten.":
       "Save-Stand "+model.day+" · Übernommen "+model.stamp+" · "+model.tactics.Length+" Taktiken / "+model.xi.Length+" Startplätze",Mint);
   }
   Paint44();
   var btns=new WrapPanel();s.Children.Add(btns);
   btns.Children.Add(Btn("Reader 2.0 / Matchquellen",true,OpenReaderSources48));
   async void PrepareAstra44(){
    if(mcpBusy44)return;
    if(MessageBox.Show(w,"Einen getrennten Nur-Lese-Dienst auf diesem PC starten? Dadurch wird Astra nicht automatisch verbunden und nichts in die Cloud gesendet.","Lokalen Astra-Zugriff vorbereiten",MessageBoxButton.YesNo,MessageBoxImage.Question)!=MessageBoxResult.Yes)return;
    mcpBusy44=true;mcpStatus44="Prüfe lokalen MCP-Handshake...";Paint44();
    try{
     if(astraRead44==null||astraRead44.HasExited){
      astraRead44?.Dispose();
      astraRead44=Process.Start(DevApiCommand("serve","--astra --stdin-stop"));
      astraRead44.BeginOutputReadLine();astraRead44.BeginErrorReadLine();
      var started=astraRead44;
      Closed+=(o,e)=>{if(astraRead44==started)StopAstra44();};
     }
     var probe=await Task.Run(()=>Read44<ConnectionProbe44>("connection44.py","mcp",null,12000));
     mcpStatus44=probe.handshake?"Lokal geprüft: "+probe.tools+" Lesewerkzeuge. "+
         (probe.data?"Save-Daten erreichbar. ":"Keine bestätigten Daten. ")+"Kein externer Astra-Host verbunden.":
         "Kein gültiger lokaler MCP-Handshake. Port und Nur-Lese-Dienst prüfen.";
    }catch(Exception){mcpStatus44="Lokaler MCP-Test fehlgeschlagen.";}
    finally{mcpBusy44=false;Paint44();}
   }
   if(Start.ModelAllowed)btns.Children.Add(Btn("Lokales Modell einstellen",false,()=>{
    ConfigureModel44(w);Paint44();
   }));
   btns.Children.Add(Btn("Astra-MCP lokal vorbereiten",false,PrepareAstra44));
   btns.Children.Add(Btn("MCP beenden",false,()=>{if(!mcpBusy44){StopAstra44();Paint44();}}));
   btns.Children.Add(Btn("MCP-Konfiguration kopieren",false,()=>{
    if(astraRead44==null||astraRead44.HasExited)return;
    var pg=Path.Combine(Start.Backend(),"Programm");
    var spec=new {mcpServers=new System.Collections.Generic.Dictionary<string,object>{
       {"leo-astra-read",new {command=Path.Combine(pg,"runtime","python.exe"),
        args=new[]{"-B",Path.Combine(pg,"leo_dev_mcp.py"),"--astra","--discovery",AstraLease44()}}}}};
    try{
#if ASTRA_DESIGN1_FRAMEWORK
     Clipboard.SetText(new System.Web.Script.Serialization.JavaScriptSerializer().Serialize(spec));
#else
     Clipboard.SetText(System.Text.Json.JsonSerializer.Serialize(spec));
#endif
    }catch(Exception){mcpStatus44="Zwischenablage nicht verfügbar.";Paint44();}
   }));
   w.Content=ScrollLeo(s);w.ShowDialog();
  }
  [DataContract] sealed class ModelSettings44 {
   [DataMember] public string port,name;
  }
  void ConfigureModel44(Window parent){
   var p=Path.Combine(Start.Backend(),"Daten","local-model44.json");
   ModelSettings44 old=null;
   try{if(File.Exists(p)&&new FileInfo(p).Length<1025)using(var f=File.OpenRead(p))
     old=(ModelSettings44)new System.Runtime.Serialization.Json.DataContractJsonSerializer(typeof(ModelSettings44)).ReadObject(f);
   }catch(IOException){}catch(SerializationException){}
   var w=new Window{Owner=parent,Title="Lokales KI-Modell",Width=470,Height=322,Background=BG,Foreground=Text,
     WindowStartupLocation=WindowStartupLocation.CenterOwner};
   var s=Stack();s.Margin=new Thickness(16);
   s.Children.Add(T("Nur 127.0.0.1. Kein Dienst wird gestartet oder verbunden. Nur einen Modellserver eintragen, der tatsächlich auf diesem PC rechnet.",12,Muted));
   var port=new TextBox{MaxLength=5,Text=old?.port??Environment.GetEnvironmentVariable("LEO44_MODEL_PORT")??""};
   var name=new TextBox{MaxLength=96,Text=old?.name??Environment.GetEnvironmentVariable("LEO44_MODEL_NAME")??""};
   s.Children.Add(T("Port",12,Mint));s.Children.Add(port);
   s.Children.Add(T("Modell-ID",12,Mint));s.Children.Add(name);Gap(s,8);
   var status=T("",12,Gold);s.Children.Add(status);
   var row=new WrapPanel();s.Children.Add(row);
   row.Children.Add(Btn("Lokal speichern",true,()=>{
    var n=name.Text.Trim();var q=port.Text.Trim();
    if(!Int32.TryParse(q,out var i)||i<1024||i>65535||
       !System.Text.RegularExpressions.Regex.IsMatch(n,@"\A[A-Za-z0-9][A-Za-z0-9_.:/-]{0,95}\z")){
      status.Text="Port 1024–65535 und eine gültige Modell-ID eingeben.";return;}
    var tmp=p+"."+Guid.NewGuid().ToString("N")+".tmp";
    try{
     using(var f=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write))
      new System.Runtime.Serialization.Json.DataContractJsonSerializer(typeof(ModelSettings44)).WriteObject(f,new ModelSettings44{port=i.ToString(),name=n});
     if(File.Exists(p))File.Replace(tmp,p,null);else File.Move(tmp,p);
     aiStatus44="Lokal eingerichtet, nicht geprüft";w.Close();
    }catch(IOException){status.Text="Lokale Einstellung konnte nicht gespeichert werden.";}
    finally{if(File.Exists(tmp))File.Delete(tmp);}
   }));
   row.Children.Add(Btn("Abbrechen",false,()=>w.Close()));
   w.Content=s;w.ShowDialog();
  }
  void StopAstra44(){
   var p=astraRead44;astraRead44=null;mcpStatus44="Nicht verbunden";
   if(p==null)return;
   try{if(!p.HasExited)p.StandardInput.Close();}catch(InvalidOperationException){}
   Task.Run(()=>{using(p){try{if(!p.WaitForExit(5000))p.Kill();}catch(InvalidOperationException){}}});
  }
 }
}

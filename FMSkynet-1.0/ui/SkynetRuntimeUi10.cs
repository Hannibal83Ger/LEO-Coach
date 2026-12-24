using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
namespace Leo {
 public partial class Board {
  static Dictionary<string,object> SkynetStatus10(){
   var path=Path.Combine(Start.AppRoot,"KI","fmskynet_runtime_status.py");
   var py=Path.Combine(Start.Backend(),"Programm","runtime","python.exe");
   if(!File.Exists(path))throw new IOException("Runtime-Inventar ist nicht vorhanden.");
   var psi=new ProcessStartInfo(py,"-B -X utf8 \""+path+"\" --status"){UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,RedirectStandardOutput=true,RedirectStandardError=true};
   using(var child=Process.Start(psi)){
    var a=child.StandardOutput.ReadToEndAsync();var b=child.StandardError.ReadToEndAsync();
    if(!child.WaitForExit(30000)){child.Kill();throw new IOException("Runtime-Status: Zeitlimit.");}
    if(child.ExitCode!=0||a.Result.Length>1000000)throw new IOException("Runtime-Status nicht lesbar: "+b.Result);
    return new JavaScriptSerializer{MaxJsonLength=1000000}.Deserialize<Dictionary<string,object>>(a.Result);
   }
  }
  UIElement SkynetRuntimePanel10(){
   var root=Stack();root.Children.Add(T("FMSKYNET 1.0 / SYSTEM & FACHLOGIK",23,Mint,true));Gap(root,8);
   Note(root,"BETRIEBSART",Start.Edition+" – CPU-Auswertung verfügbar. LEO- und Mini-LEO-Modell/Jobs AUS.",Sky);
   var details=Stack();root.Children.Add(details);
   async void Load(){
    details.Children.Clear();Note(details,"RUNTIME-PRÜFUNG","Lokale Registratur wird gelesen. Kein Modellaufruf.",Muted);
    try{
     var d=await Task.Run(()=>SkynetStatus10());details.Children.Clear();
     var serial=new JavaScriptSerializer{MaxJsonLength=1000000};
     foreach(var key in new[]{"core_version","reader","model","mini","sources"}){
      object value;if(!d.TryGetValue(key,out value)||value==null)continue;
      var text=value is string?(string)value:serial.Serialize(value);
      if(text.Length<4500)Note(details,key.ToUpperInvariant(),text,Muted);
     }
     object modules;if(d.TryGetValue("modules",out modules)&&modules is System.Collections.IEnumerable rows){
      var list=rows.Cast<object>().ToArray();details.Children.Add(T("FACHMODULE / "+list.Length,18,Mint,true));Gap(details,7);
      foreach(var item in list){var m=item as Dictionary<string,object>;if(m==null){details.Children.Add(T(Convert.ToString(item),13,Text));continue;}
       string Get(string k)=>m.ContainsKey(k)?Convert.ToString(m[k]):"";
       var title=new[]{Get("name"),Get("title"),Get("id"),Get("module")}.FirstOrDefault(x=>!String.IsNullOrWhiteSpace(x))??"Modul";
       var line=String.Join(" · ",new[]{Get("status"),Get("route"),Get("scope"),Get("mode")}.Where(x=>!String.IsNullOrWhiteSpace(x)));
       if(String.IsNullOrWhiteSpace(line)&&m.ContainsKey("tools")&&m["tools"] is System.Collections.IEnumerable calls){line=String.Join(" · ",calls.Cast<object>().OfType<Dictionary<string,object>>().Select(x=>x.ContainsKey("name")?Convert.ToString(x["name"]):"").Where(x=>x.Length>0));} if(String.IsNullOrWhiteSpace(line))line="Verfügbare Definition geprüft.";
       Note(details,title,line,Text);
      }
     }
    }catch(Exception e){details.Children.Clear();Note(details,"STATUS NICHT VERFÜGBAR",e.Message,Gold);}
   }
   root.Children.Add(Btn("Runtime und Werkzeugregister prüfen",true,Load));
   bool loaded=false;root.Loaded+=(o,e)=>{if(!loaded){loaded=true;Load();}};
   return ScrollLeo(root);
  }
  void OpenSkynetRuntime10()=>Pin("FMSkynet System",SkynetRuntimePanel10);
 }
}

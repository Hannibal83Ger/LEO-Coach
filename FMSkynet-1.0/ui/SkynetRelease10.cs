using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
using System.Web.Script.Serialization;
namespace Leo {
 public partial class Board {
  internal void TestSkynetCore10(){
   if(Start.ModelAllowed||!Start.IsolatedRuntime||!Start.UsesUnifiedSessionPipeline)throw new IOException("Incorrect release/runtime mode.");
   if(!String.Equals(new DirectoryInfo(Start.AppRoot).Parent.Name,"FMSkynet 1.0",StringComparison.OrdinalIgnoreCase))throw new IOException("Release root is not its own package.");
   if(Directory.GetFiles(Start.AppRoot,"*.flag",SearchOption.AllDirectories).Length!=0)throw new IOException("Retired flags remain.");
   var cfg=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(File.ReadAllText(Path.Combine(Start.AppRoot,"runtime-config.json")));
   if((bool)cfg["ai_enabled"]||(bool)cfg["mini_jobs_enabled"]||!(bool)cfg["auto_save_read"]||(bool)cfg["game_writes"]||(bool)cfg["production_writes"])throw new IOException("Invalid runtime config.");
   if(model.xi==null||model.xi.Length!=11||model.tactics==null||model.tactics.Length==0)throw new IOException("Last approved save payload is incomplete.");
   if(!Title.Contains("FMSkynet 1.0"))throw new IOException("Incorrect window title.");
   var names=new List<string>();
   int failed=0;Action<string,Action> run=(n,a)=>{try{a();names.Add("PASS "+n);}catch(Exception e){failed++;names.Add("FAIL "+n+" — "+e.Message);}};
   run("CPU model gate",TestClassicGate464);
   run("Reader source projection",TestReaderSources48);
   run("Workbook and language",TestQaWorkbook492);
   run("Navigation",TestNavigation466);
   run("Team compass",TestTeamCompass46);
   run("Training",TestTrainingPilot44);
   run("Defensive analysis",TestDefense42);
   run("Native handoff",TestNative46);
   File.WriteAllText(Path.Combine(Start.AppRoot,"FMSkynet-Core-"+(Start.ModelSupported?"KI":"Klassik")+".txt"),String.Join(Environment.NewLine,names)+"\nModel OFF; Mini jobs OFF; current source not assumed; edition="+Start.Edition+"; root="+Start.AppRoot);if(failed>0)throw new IOException(failed+" FMSkynet core test(s) failed; see release test log.");
  }
 }
}

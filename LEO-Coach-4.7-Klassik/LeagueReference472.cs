using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Windows.Threading;
namespace Leo {
 public partial class Board {
  DispatcherTimer leagueTimer472;
  Process leagueProcess472;
  void CheckLeagueReference472(){
   try{
    if(leagueProcess472!=null){
     if(!leagueProcess472.HasExited)return;
     leagueProcess472.Dispose();leagueProcess472=null;
    }
    var driver=new[]{Path.Combine(Start.AppRoot,@"..\Entwicklung\FM27-Liga-Datenbank\import_career_leagues.py"),Path.Combine(Start.AppRoot,@"..\..\Entwicklung\FM27-Liga-Datenbank\import_career_leagues.py")}.Select(Path.GetFullPath).FirstOrDefault(File.Exists);
    if(driver==null)return;
    var py=Path.Combine(Start.Backend(),@"Programm\runtime\python.exe");
    if(!File.Exists(py))return;
    var info=new ProcessStartInfo(py,"-B -X utf8 \""+driver+"\" --auto"){UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,WorkingDirectory=Path.GetDirectoryName(driver)};
    info.EnvironmentVariables["LEO_LEAGUE_PROGRAM"]=Path.Combine(Start.Backend(),"Programm"); leagueProcess472=Process.Start(info);
    try{leagueProcess472.PriorityClass=ProcessPriorityClass.BelowNormal;}catch(Exception){}
   }catch(IOException){}catch(System.ComponentModel.Win32Exception){}
  }
  internal void StartLeagueReference472(){
   if(leagueTimer472!=null)return;
   leagueTimer472=new DispatcherTimer{Interval=TimeSpan.FromMinutes(3)};
   leagueTimer472.Tick+=(o,e)=>CheckLeagueReference472();leagueTimer472.Start();
   Closed+=(o,e)=>{leagueTimer472.Stop();leagueTimer472=null;};
   CheckLeagueReference472();
  }
 }
}

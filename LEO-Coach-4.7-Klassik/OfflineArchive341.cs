using System;
using System.IO;
using System.Diagnostics;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Text;
using System.Threading.Tasks;
namespace Leo{
 [DataContract] public class ArchiveResult{
  [DataMember] public string state,message;
  [DataMember] public int new_matches,new_versions,available;
 }
 public partial class Board{
  static bool AstraArchiveFrozen => File.Exists(Path.Combine(Start.AppRoot,"isolated-test.flag")) || File.Exists(Path.Combine(Start.Backend(),@"Daten\freeze-design-test.flag"));
  async void ArchiveNow(){
   if(AstraArchiveFrozen||archiving)return;
   archiving=true;archiveNotice="Archivierung läuft im Hintergrund.";Build();
   try{
    var outcome=await Task.Run(()=>ReadArchive());
    archiveNotice=outcome.state=="ok" ? outcome.new_matches+" neue Partien, "+outcome.new_versions+" neue Datenstände."
      : outcome.message;
    if(outcome.state=="ok"){archiveStamp=null;if(hub)LoadHub();}
   }catch(Exception e){archiveNotice="Archivierung fehlgeschlagen: "+e.Message;}
   finally{archiving=false;if(hub)Build();}
  }
  static ArchiveResult ReadArchive(){
   var backend=Start.Backend();var p=Path.Combine(backend,"Programm");
   var info=new ProcessStartInfo(Path.Combine(p,"runtime","python.exe"),
     "-B -X utf8 \""+Path.Combine(p,"archive_341.py")+"\" \""+Path.Combine(backend,"Daten")+"\"");
   info.UseShellExecute=false;info.CreateNoWindow=true;info.WindowStyle=ProcessWindowStyle.Hidden;
   info.RedirectStandardOutput=true;info.RedirectStandardError=true;
   using(var child=Process.Start(info)){
     var a=child.StandardOutput.ReadToEndAsync();var b=child.StandardError.ReadToEndAsync();
     if(!child.WaitForExit(180000)){child.Kill();throw new IOException("Zeitlimit beim lokalen Archiv.");}
     if(child.ExitCode!=0)throw new IOException("Spielbericht konnte nicht archiviert werden.");
     using(var mem=new MemoryStream(Encoding.UTF8.GetBytes(a.Result)))
       return (ArchiveResult)new DataContractJsonSerializer(typeof(ArchiveResult)).ReadObject(mem);
   }
  }
 }
}

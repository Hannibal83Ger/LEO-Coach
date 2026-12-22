using System;
using System.IO;
using System.Linq;
using System.Windows;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using Path=System.IO.Path;
namespace Leo{
 [DataContract] public class NamedTrainingDraft{
  [DataMember] public string schema="leo.training-draft.v1",name,team,saved_at;
  [DataMember] public string[] effective_slots;
  [DataMember] public TrainingDraft draft;
 }
 public partial class Board{

   void LoadNamedTraining(){
    try{
     var folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
                         "Sports Interactive","Football Manager 27","schedules","LEO-Entwuerfe");
     var dlg=new Microsoft.Win32.OpenFileDialog{Title="Eigenen Trainingsplan öffnen",
      Filter="LEO-Trainingsentwurf (*.json)|*.json",InitialDirectory=Directory.Exists(folder)?folder:"",CheckFileExists=true};
     if(dlg.ShowDialog(this)!=true)return;
     var entry=ReadNamedTraining(dlg.FileName);int i=Array.IndexOf(Teams,entry.team);
     if(MessageBox.Show("Plan für "+entry.team+" öffnen? Der aktuelle Entwurf dieser Mannschaft wird im Editor ersetzt.",
         Title,MessageBoxButton.OKCancel)!=MessageBoxResult.OK)return;
     plans[i]=entry.draft;trainingTeam=i;pickedDay=-1;dayClipboard=null;Build();
    }catch(Exception e){MessageBox.Show("Öffnen fehlgeschlagen: "+e.Message,Title);}
   }
   void NewTraining(){
    if(MessageBox.Show("Leere Woche für "+Teams[trainingTeam]+" beginnen? Benannte gespeicherte Pläne bleiben erhalten.",
       Title,MessageBoxButton.OKCancel)!=MessageBoxResult.OK)return;
    plans[trainingTeam]=new TrainingDraft();pickedDay=-1;dayClipboard=null;Build();
   }
   static NamedTrainingDraft ReadNamedTraining(string source){
    using(var f=new FileStream(source,FileMode.Open,FileAccess.Read,FileShare.Read)){
     if(f.Length>65536)throw new IOException("Die Datei ist kein kompakter LEO-Trainingsentwurf.");
     var entry=(NamedTrainingDraft)new DataContractJsonSerializer(typeof(NamedTrainingDraft)).ReadObject(f);
     if(entry==null||entry.schema!="leo.training-draft.v1"||!Teams.Contains(entry.team)||entry.draft==null||
       entry.draft.slots==null||entry.draft.slots.Length!=21||entry.draft.fixtures==null||entry.draft.fixtures.Length!=7||
       entry.draft.slots.Any(n=>n!=null&&!Sessions.Contains(n)))
       throw new IOException("Kein gültiger LEO-Trainingsentwurf.");
     return entry;
    }
   }
   static void WriteNamedTraining(string dest, TrainingDraft plan, string team){
     var entry=new NamedTrainingDraft{name=Path.GetFileNameWithoutExtension(dest),team=team,
       saved_at=DateTimeOffset.UtcNow.ToString("o"),draft=plan,
       effective_slots=Enumerable.Range(0,21).Select(i=>Display(plan,i/3,i%3)).ToArray()};
     var tmp=dest+"."+Guid.NewGuid().ToString("N")+".tmp";
     try{
      using(var f=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write))new DataContractJsonSerializer(typeof(NamedTrainingDraft)).WriteObject(f,entry);
      if(File.Exists(dest))File.Replace(tmp,dest,null);else File.Move(tmp,dest);
     }finally{if(File.Exists(tmp))File.Delete(tmp);}
   }
   internal static void CheckTrainingRoundTrip(){
    var q=Path.Combine(Path.GetTempPath(),"leo341-"+Guid.NewGuid().ToString("N")+".json");
    try{
     var draft=new TrainingDraft();draft.slots[0]="Technik";draft.fixtures[1]=true;
     WriteNamedTraining(q,draft,"Erste");
     var loaded=ReadNamedTraining(q);
     if(loaded.draft.slots[0]!="Technik"||!loaded.draft.fixtures[1]||loaded.effective_slots[6]!="Erholung")
        throw new IOException("Trainingsentwurf: Speichern und Laden stimmen nicht überein.");
    }finally{if(File.Exists(q))File.Delete(q);}
   }

   void SaveNamedTraining(TrainingDraft plan){
    try{
     var fm=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
                         "Sports Interactive","Football Manager 27");
     if(!Directory.Exists(fm)){MessageBox.Show("Der FM27-Benutzerordner unter Dokumente wurde nicht gefunden.",Title);return;}
     var folder=Path.Combine(fm,"schedules","LEO-Entwuerfe");
     Directory.CreateDirectory(folder);
     var dlg=new Microsoft.Win32.SaveFileDialog{
       Title="Trainingsplan benennen und speichern (LEO-Entwurf)",
       Filter="LEO-Trainingsentwurf (*.json)|*.json",DefaultExt=".json",AddExtension=true,
       OverwritePrompt=true,InitialDirectory=folder,
       FileName="LEO - "+Teams[trainingTeam]+" - "+DateTime.Today.ToString("yyyy-MM-dd")+".json"
     };
     if(dlg.ShowDialog(this)!=true)return;
     var dest=Path.GetFullPath(dlg.FileName);
     if(!String.Equals(Path.GetExtension(dest),".json",StringComparison.OrdinalIgnoreCase))
        throw new IOException("Nur .json verwenden. Eine .fmf-Datei muss FM27 selbst erzeugen.");
     WriteNamedTraining(dest,plan,Teams[trainingTeam]);
     SaveTraining();
     MessageBox.Show("LEO-Entwurf gespeichert.\n\n"+dest+"\n\nFM27 kann diese JSON-Datei nicht direkt im Kalender laden. Für den Kalender brauchst du eine native FM27-Vorlage (.fmf).",Title);
    }catch(Exception e){MessageBox.Show("Speichern fehlgeschlagen: "+e.Message,Title);}
   }
 }
}

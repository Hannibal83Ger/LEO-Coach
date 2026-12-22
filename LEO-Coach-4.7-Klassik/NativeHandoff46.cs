using System;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Text;
using System.Collections.Generic;
using Path=System.IO.Path;
namespace Leo {
 public partial class Board {
  static string FmUserFolder46()=>Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"Sports Interactive","Football Manager 27");
  static bool NativeHeader46(string path){
   try { using(var f=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.ReadWrite)){
    var b=new byte[9]; if(f.Read(b,0,9)!=9)return false;
    string tag=Encoding.ASCII.GetString(b,2,4);
    return b[0]==2&&b[1]==1&&(tag=="afe."||tag=="fmf.");
   }}catch(IOException){return false;}catch(UnauthorizedAccessException){return false;}
  }
  static string[] NativeFiles46(string folder){
   if(!Directory.Exists(folder))return new string[0];
   return Directory.GetFiles(folder,"*.fmf",SearchOption.TopDirectoryOnly).Where(NativeHeader46).OrderBy(x=>Path.GetFileName(x),StringComparer.CurrentCultureIgnoreCase).ToArray();
  }
  void OpenNative46(bool standard,TrainingDraft plan=null){
   string dir=Path.Combine(FmUserFolder46(),standard?"set pieces":"schedules");
   Pin(standard?"FM-Standards: Übergabe":"FM-Training: Übergabe",()=>NativeBoard46(dir,standard,plan));
  }
  UIElement NativeBoard46(string dir,bool standard,TrainingDraft plan){
   var p=Stack();
   p.Children.Add(T("FM27  /  NATIVE DATEIBIBLIOTHEK",13,Mint,true));Gap(p,8);
   p.Children.Add(T("Vorhandene FMF-Dateien",25,Text,true));
   p.Children.Add(T("Header geprüft, Inhalt und FM-Import nicht bestätigt. Keine Datei wird verändert. Nicht jede FMF im Ordner ist eine passende Vorlage.",12,Gold));Gap(p,10);
   string[] files=NativeFiles46(dir);
   p.Children.Add(T(files.Length+" native Dateikandidaten im FM-Ordner",13,Mint,true));
   p.Children.Add(T(standard?"FM: Standards > betreffende Art wählen > vorhandene Routine laden > Rollen und Aufgaben prüfen.":"FM: Training > Trainingspläne > Vorlage laden > Woche im Kalender zuweisen > Erholung und Spieltage prüfen.",13,Text));
   if(plan!=null){
    Gap(p,6);p.Children.Add(T("Eigener LEO-Entwurf: 21 Slots (JSON ist kein FMF).",12,Muted));
    for(int d=0;d<7;d++)p.Children.Add(T(Days[d]+": "+String.Join(" · ",Enumerable.Range(0,3).Select(i=>Display(plan,d,i)??"offen")),12,Text));
    p.Children.Add(Btn("21 Slots in Zwischenablage",false,()=>CopySchedule(plan)));
   }
   Gap(p,8);
   var select=new ListBox{ItemsSource=files.Select(Path.GetFileName).ToArray(),Height=240,Background=Panel,Foreground=Text};
   p.Children.Add(select);
   var copy=Btn("Dateiname kopieren",false,()=>{if(select.SelectedIndex>=0)Clipboard.SetText(Path.GetFileName(files[select.SelectedIndex]));});
   p.Children.Add(copy);
   p.Children.Add(Btn("FM-Ordner im Explorer öffnen",false,()=>{if(Directory.Exists(dir))System.Diagnostics.Process.Start("explorer.exe","\""+dir+"\"");}));
   return new ScrollViewer{Content=p,VerticalScrollBarVisibility=ScrollBarVisibility.Auto};
  }
  internal static void TestNative46(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}
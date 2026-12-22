using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using Path = System.IO.Path;

namespace Leo {
 [DataContract] public class TrainingDraft {
   [DataMember] public string[] slots=new string[21];
   [DataMember] public bool[] fixtures=new bool[7];
   [DataMember] public bool recoveryMonday;
 }
 public partial class Board {
   bool training;
   int trainingTeam, pickedDay=-1;
   string[] dayClipboard;
   TrainingDraft[] plans;
   static readonly string[] Days={"Mo","Di","Mi","Do","Fr","Sa","So"};
   static readonly string[] Teams={"Erste","Zweite","U21","U18"};
   static readonly string[] Sessions={"Erholung","Regeneration leicht","Technik","Ballbesitz","Spielaufbau","Defensivform",
       "Taktik MB/OB","Abschlüsse","Standards","Spielvorbereitung","Athletik","Frei"};
   string trainingProbePath;
   string DraftPath {get{
    if(trainingProbePath!=null)return trainingProbePath;
    var key=model.career;
    if(key==null||key.Length!=64||!key.All(c=>Uri.IsHexDigit(c)))key="ungebunden";
    return Path.Combine(Start.Backend(),"Daten","Trainingsentwuerfe",key+".json");
   }}
   void SetTraining(){EndEmbedded();labOpen=false;home=false;training=true;hub=false;roster=false;LoadDrafts();Build();}
   void LoadDrafts(){
    if(plans!=null)return;
    try{
     if(File.Exists(DraftPath))using(var f=File.OpenRead(DraftPath))plans=(TrainingDraft[])new DataContractJsonSerializer(typeof(TrainingDraft[])).ReadObject(f);
    }catch(IOException){plans=null;}
    catch(SerializationException){plans=null;}
    if(plans==null||plans.Length!=Teams.Length||plans.Any(t=>t==null||t.slots==null||t.slots.Length!=21||t.fixtures==null||t.fixtures.Length!=7))
       plans=Teams.Select(_=>new TrainingDraft()).ToArray();
   }
   void SaveTraining(){
    var dest=DraftPath;Directory.CreateDirectory(Path.GetDirectoryName(dest));
    var tmp=dest+"."+Guid.NewGuid().ToString("N")+".tmp";
    try{
     using(var f=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write)){new DataContractJsonSerializer(typeof(TrainingDraft[])).WriteObject(f,plans);f.Flush(true);}
     if(File.Exists(dest))File.Replace(tmp,dest,null);else File.Move(tmp,dest);
    }finally{if(File.Exists(tmp))File.Delete(tmp);}
   }
   internal void TestCareerTrainingRoundTrip(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
   static bool Blocked(TrainingDraft p,int day,int slot){return (p.fixtures[day]?slot!=1:slot<2)&&(day==0?p.recoveryMonday:p.fixtures[day-1]);}
   static string Display(TrainingDraft p,int day,int slot){return Blocked(p,day,slot)?"Erholung":p.fixtures[day]&&slot==1?"Partie":p.slots[day*3+slot];}
   UIElement TrainingView(){
    LoadDrafts();var plan=plans[trainingTeam];var pane=new Grid();
    pane.RowDefinitions.Add(Auto());pane.RowDefinitions.Add(Auto());pane.RowDefinitions.Add(new RowDefinition());pane.RowDefinitions.Add(Auto());
    var title=Stack();title.Children.Add(T("TRAININGSWERKSTATT   /   LOKALER PLANENTWURF",11,Mint,true));Gap(title,5);
    title.Children.Add(T("Die Woche auf einen Blick",27,Text,true));
    title.Children.Add(T("Einheiten ziehen, Tage kopieren oder einen Spieltag markieren. Keine Übertragung an FM.",12,Muted));Gap(title,10);Add(pane,title,0);
    var buttons=new WrapPanel{Margin=new Thickness(0,0,0,10)};
    for(int i=0;i<Teams.Length;i++){var ix=i;buttons.Children.Add(Btn(Teams[ix],trainingTeam==ix,()=>{trainingTeam=ix;pickedDay=-1;Build();}));}
    buttons.Children.Add(Btn("Vorschlag bauen",true,OpenTrainingProposal42)); buttons.Children.Add(Btn("FMF-Bibliothek / Übergabe",false,()=>OpenNative46(false,plan)));
    buttons.Children.Add(Btn("FM-Kalender & Bibliothek",false,()=>OpenWolkeClassic("training")));
    buttons.Children.Add(Btn("Entwurf lokal sichern",true,()=>{try{SaveTraining();saveNotice="Aktive Trainingswoche lokal gesichert.";Build();}catch(IOException ex){MessageBox.Show(ex.Message,Title);}}));
    buttons.Children.Add(Btn("Woche als Text kopieren",false,()=>CopySchedule(plan)));
    buttons.Children.Add(Btn("Neue leere Woche",false,NewTraining));
    buttons.Children.Add(Btn("Eigene Woche öffnen…",false,LoadNamedTraining));
    buttons.Children.Add(Btn("Trainingsplan speichern…",false,()=>SaveNamedTraining(plan)));
    buttons.Children.Add(Btn("Fenster öffnen",false,()=>Pin("Training · "+Teams[trainingTeam],()=>FrozenTraining(plan,Teams[trainingTeam]))));
    Add(pane,buttons,1);
    var grid=new Grid();
    grid.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(196)});
    grid.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(12)});
    grid.ColumnDefinitions.Add(new ColumnDefinition());
    var palette=Stack();palette.Children.Add(T("EINHEITEN",12,Mint,true));Gap(palette,7);
    foreach(var s in Sessions) {
     var label=s;var b=Btn(label,false,()=>{});
     b.HorizontalContentAlignment=HorizontalAlignment.Left;b.Margin=new Thickness(0,0,0,5);
     b.PreviewMouseMove+=(o,a)=>{if(a.LeftButton==MouseButtonState.Pressed)DragDrop.DoDragDrop(b,new DataObject("LEO.TrainingUnit",label),DragDropEffects.Copy);};
     palette.Children.Add(b);
    }
    Add(grid,B(new ScrollViewer{Content=palette,VerticalScrollBarVisibility=ScrollBarVisibility.Auto},Panel),0);
    var week=Calendar(plan,true);Add(grid,B(week,Panel,13),0,2);Add(pane,grid,2);
    var foot=T("Regel: Nach einem markierten Spiel sind die zwei ersten Einheiten des Folgetags Erholung."
                  +(plan.fixtures[6]?" Montag der Folgewoche: Vormittag Erholung · Nachmittag Erholung (verbindlich).":""),12,Gold);
    foot.Margin=new Thickness(0,9,0,0);Add(pane,foot,3);
    return pane;
   }
   UIElement FrozenTraining(TrainingDraft plan,string tag){
    var p=Stack();p.Children.Add(T("TRAININGSENTWURF   /   "+tag.ToUpperInvariant(),17,Mint,true));Gap(p,9);
    p.Children.Add(Calendar(plan,false));
    p.Children.Add(T("Nur Vorschau; Änderungen im Hauptfenster bearbeiten.",12,Muted));return B(p,Panel);
   }
   Grid Calendar(TrainingDraft plan,bool edit){
    var week=new Grid();for(int i=0;i<7;i++)week.ColumnDefinitions.Add(new ColumnDefinition());
    week.RowDefinitions.Add(Auto());week.RowDefinitions.Add(new RowDefinition());week.RowDefinitions.Add(new RowDefinition());week.RowDefinitions.Add(new RowDefinition());week.RowDefinitions.Add(Auto());week.RowDefinitions.Add(Auto());
    for(int day=0;day<7;day++){
     var d=day;var header=Stack();var h=T(Days[d],16,Text,true);header.Children.Add(h);
     if(edit){
      var game=new CheckBox{Content="Spiel",IsChecked=plan.fixtures[d],Foreground=Muted,Margin=new Thickness(0,3,0,0)};
      game.Click+=(o,e)=>{plan.fixtures[d]=game.IsChecked==true;Build();};header.Children.Add(game);
     }else header.Children.Add(T(plan.fixtures[d]?"Spieltag":"Training",12,Muted));
     var hb=B(header,plan.fixtures[d]?C("#372C2B"):BG,8,7);hb.Margin=new Thickness(0,0,5,6);
     Add(week,hb,0,d);
     for(int slot=0;slot<3;slot++){
      var v=slot;bool protect=Blocked(plan,d,v)||(plan.fixtures[d]&&v==1);
      var text=Display(plan,d,v);
      var card=Stack();card.Children.Add(T(new[]{"VORMITTAG","NACHMITTAG","EXTRA"}[v],9,Mint,true));Gap(card,7);
      card.Children.Add(T(text??"Hier ablegen",13,text==null?Muted:Text,true));
      if(protect)card.Children.Add(T("Fest gesetzt",10,Gold));
      var b=B(card,protect?C("#163B34"):text==null?BG:C("#172D38"),7,8);b.Margin=new Thickness(0,0,5,6);
      if(edit&&!protect){
       b.AllowDrop=true;
       b.DragOver+=(o,args)=>{args.Effects=args.Data.GetDataPresent("LEO.TrainingUnit")||args.Data.GetDataPresent("LEO.TrainingMove")?DragDropEffects.Copy:DragDropEffects.None;args.Handled=true;};
       b.Drop+=(o,args)=>{
        var unit=args.Data.GetData("LEO.TrainingUnit") as string;
        var moved=args.Data.GetData("LEO.TrainingMove") as string;int from;
        if(Int32.TryParse(moved,out from)&&from>=0&&from<21&&from!=d*3+v){
          var prior=plan.slots[d*3+v];
          plan.slots[d*3+v]=plan.slots[from];
          plan.slots[from]=prior;
          Build();
        }else if(unit!=null&&Sessions.Contains(unit)){plan.slots[d*3+v]=unit;Build();}
        args.Handled=true;
       };
       b.PreviewMouseMove+=(o,a)=>{if(text!=null&&a.LeftButton==MouseButtonState.Pressed)DragDrop.DoDragDrop(b,new DataObject("LEO.TrainingMove",(d*3+v).ToString()),DragDropEffects.Copy);};
       var menu=new ContextMenu();
       var clear=new MenuItem{Header="Einheit löschen"};clear.Click+=(o,a)=>{plan.slots[d*3+v]=null;Build();};menu.Items.Add(clear);
       b.ContextMenu=menu;
      }
      Add(week,b,v+1,d);
     }
     if(edit){
      var copy=Btn("Kopieren",pickedDay==d,()=>{dayClipboard=plan.slots.Skip(d*3).Take(3).ToArray();pickedDay=d;Build();});
      var paste=Btn("Einfügen",false,()=>{if(dayClipboard!=null){for(int i=0;i<3;i++)if(!Blocked(plan,d,i)&&!(plan.fixtures[d]&&i==1))plan.slots[d*3+i]=dayClipboard[i];Build();}});
      paste.IsEnabled=dayClipboard!=null;Add(week,copy,4,d);Add(week,paste,5,d);
     }
    }
    return week;
   }
   static void CopySchedule(TrainingDraft data){
    var b=new StringBuilder("LEO-Trainingsentwurf\r\n");
    for(int d=0;d<7;d++)b.AppendLine(Days[d]+": "+String.Join(" · ",Enumerable.Range(0,3).Select(i=>Display(data,d,i)??"offen")));
    Clipboard.SetText(b.ToString());
   }
   void TestTraining(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

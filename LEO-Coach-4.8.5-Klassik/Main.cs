using System;
using System.IO;
using Path = System.IO.Path;
using System.Linq;
using System.Reflection;
using System.Diagnostics;
using System.Text;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Shapes;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;

[assembly: AssemblyTitle("LEO Coach 4.8.5 - Woelkchen Design")]
[assembly: AssemblyVersion("4.8.5.0")]
[assembly: AssemblyFileVersion("4.8.5.0")]
namespace Leo {
 [DataContract] public class Payload {
  [DataMember] public string club,day,stamp,build,revision,career;
  [DataMember] public WolkeClubData club_info;
  [DataMember] public int chosen;
  [DataMember] public string[] xi,bench;
  [DataMember] public int[] xi_uid,bench_uid;
  [DataMember] public Tactic[] tactics;
 }
 [DataContract] public class Tactic {
  [DataMember] public string name,mentality;
  [DataMember] public Spot[] mb,ob;
  [DataMember] public Hint[] data;
  [DataMember] public string[] synergies;
 }
 [DataContract] public class Spot {
  [DataMember] public int slot,identity;
  [DataMember] public bool provisional;
  [DataMember] public string[] candidates;
  [DataMember] public double? x,y;
  [DataMember] public string pos,role,starter,role_note;
 }
 [DataContract] public class Hint {
  [DataMember] public string title,candidate,phase,badge;
 }
 public static class Start {
  public static readonly string AppRoot=ResolveAppRoot();
  static readonly string Root=AppRoot;
  static string ResolveAppRoot(){
   var baseDir=AppDomain.CurrentDomain.BaseDirectory;
   var runtime=Path.Combine(baseDir,"Programm");
   var test=Environment.GetCommandLineArgs().Any(a=>a.StartsWith("--selftest")&&a!="--selftest-production");
   var candidates=new[]{Path.Combine(baseDir,"LEO-Coach-4.8.5-Klassik"),Path.GetFullPath(Path.Combine(baseDir,@"..\LEO-Coach-4.8.5-Klassik")),Path.GetFullPath(Path.Combine(baseDir,@"..\..\LEO-Coach-4.8.5-Klassik"))};
   if(!test && !File.Exists(Path.Combine(baseDir,"isolated-test.flag")))foreach(var production in candidates)if(File.Exists(Path.Combine(production,"production-runtime.flag")) && File.Exists(Path.Combine(production,"bridge.py")) && Directory.Exists(Path.Combine(production,"Backend")))return production;
   if(test){var stage=Path.Combine(baseDir,"LEO-Coach-4.6-Klassik-Abnahme");if(File.Exists(Path.Combine(stage,"isolated-test.flag"))&&File.Exists(Path.Combine(stage,"bridge.py")))return stage;}
   return File.Exists(Path.Combine(runtime,"bridge.py")) && File.Exists(Path.Combine(runtime,"isolated-test.flag")) && Directory.Exists(Path.Combine(runtime,"Backend")) ? runtime : baseDir;
  }
  public static bool ModelAllowed {get {
#if LEO_CLASSIC_NO_LLM
   return false;
#else
   return true;
#endif
  }}
  public static string Backend() {return Path.Combine(Root,"Backend");}
  public static string SharedHome() {
 #if ASTRA_DESIGN1_FRAMEWORK
   return Root;
 #else
   var data=new DirectoryInfo(Path.Combine(Backend(),"Daten"));
   if(!data.Exists)return Root;
   var target=data.ResolveLinkTarget(true);
   return target is DirectoryInfo canonical && canonical.Parent?.Parent!=null
       ?canonical.Parent.Parent.FullName:Root;
 #endif
  }
  public static Payload Read(string arguments="") {
   var stable=Backend();
   var py=Path.Combine(stable,@"Programm\runtime\python.exe");
   var db=Path.Combine(stable,@"Daten\fm-save-snapshots.sqlite3");
   var cfg=new ProcessStartInfo(py,"-B -X utf8 \""+Path.Combine(Root,"bridge.py")+"\" \""+db+"\""+arguments);
   cfg.UseShellExecute=false;cfg.CreateNoWindow=true;cfg.WindowStyle=ProcessWindowStyle.Hidden;
   cfg.RedirectStandardOutput=true;cfg.RedirectStandardError=true;
   using(var p=Process.Start(cfg)){
    var a=p.StandardOutput.ReadToEndAsync();var b=p.StandardError.ReadToEndAsync();
    if(!p.WaitForExit(7000)){p.Kill();throw new InvalidOperationException("Zeitlimit beim lokalen Save-Puffer.");}
    if(p.ExitCode!=0)throw new IOException(b.Result);
    using(var m=new MemoryStream(Encoding.UTF8.GetBytes(a.Result)))
     return (Payload)new DataContractJsonSerializer(typeof(Payload)).ReadObject(m);
   }
  }
  [STAThread] public static int Main(string[] args) {
   var defensiveSmoke=args.Contains("--selftest-defense");
   var kaderSmoke=args.Contains("--selftest-kader");
   var chatSmoke=args.Contains("--selftest-coach-chat");
   var playerDev=args.Contains("--selftest-player-development");
   var lineupCards=args.Contains("--selftest-lineup-cards");
   var smoke=args.Contains("--selftest"); if(args.Contains("--selftest-native-handoff")){Board.TestNative46();return 0;} var researchSmoke=args.Contains("--selftest-research");
   try{
    var model=Read(); var app=new Application();WolkeTheme.Apply(app);var w=new Board(model); if(args.Contains("--selftest-reader48")){w.TestReaderSources48();return 0;} if(args.Contains("--selftest-new-ui")){w.TestNewUi48();return 0;} if(args.Contains("--selftest-production")){if(File.Exists(Path.Combine(Root,"isolated-test.flag"))||model.xi==null||model.xi.Length!=11||model.tactics==null||model.tactics.Length==0)throw new IOException("Produktivdaten fehlen."); File.WriteAllText(Path.Combine(Root,"Production-UI-Test.txt"),model.club+" | "+model.day+" | "+model.xi.Length+" | "+model.tactics.Length+" | "+model.revision);w.Close();return 0;}
    if(researchSmoke){w.TestResearch46();File.WriteAllText(Path.Combine(Root,"Research-UI-Test.txt"),"OK: CPU research source, controls, robust ranking, uncertainty.");return 0;} if(chatSmoke){w.TestCoachChat45(false);return 0;}
    if(playerDev){w.TestPlayerDevelopment45();return 0;}
    if(lineupCards){w.TestLineupCards45();return 0;}
    if(defensiveSmoke){w.TestDefense42();return 0;}
    if(kaderSmoke){w.TestKader42();return 0;}
    if(smoke){
      if(!Start.ModelAllowed)w.TestClassicGate464();
      Board.CheckTrainingRoundTrip(); Board.TestNative46();
      w.Test();
      w.TestLabBridge();
      w.TestWolkeEmbed();
      w.TestCareerTrainingRoundTrip();
      w.TestPlayerDossier42();
      w.TestApiHeader42();
      w.TestKader42();
      w.TestDefense42();
      w.TestFinalExtras42();
      w.TestTrainingPilot44();
      w.TestOffense44();w.TestResearch46();w.TestCoverage46();w.TestTeamCompass46();w.TestNextOpponent465();w.TestNavigation466();w.TestSynergy467();
      File.WriteAllText(Path.Combine(Root,"Native-Layouttest.txt"),"OK: LEO 4.6; FMF catalog and CPU research; KI-Trainingsvertrag, lokale Quellen, Pflicht-Erholung, Abschlusssaldo und Defensive-5; Kaderatmosphäre, Gegentorszenen, Reaktionsfenster und Kabinenzettel; native launch; LAB-WPF-Brücke; named blank-plan training roundtrip; Eigenes Team 11+9; current tactic snapshot and archive; six Classic views embedded in one window; career training storage verified; Wölkchen cross map and patterns; Astra layer, minute and player filters, duo count, data gaps, effect player selection and reversible bench swap; player drag identity; individual maps; Zipper Duo and Fingerprint; training recovery including consecutive fixtures; pin and resize toggles; compact and 3440x1440 render; Analyse gallery, goals & assists reports, local API connect, verified shot types and preserved FM/LEO progressive distinction.");
      return 0;
    }
    w.ContentRendered+=(sender,eventArgs)=>{w.StartShadowWatcher();w.StartLeagueReference472();};
    app.Run(w);
    return 0;
   }catch(Exception e){
    File.WriteAllText(Path.Combine(Root,kaderSmoke?"Kaderatmosphaere-Test.txt":defensiveSmoke?"Defensive-Test.txt":"Native-Layouttest.txt"),e.ToString());
    if(!researchSmoke&&!lineupCards&&!playerDev&&!chatSmoke&&!smoke&&!defensiveSmoke&&!kaderSmoke)MessageBox.Show("Der lokale Save-Stand konnte nicht geöffnet werden.","LEO Studio");
    return 1;
   }
  }
 }
 public partial class Board:Window {
  Payload model;
  string snapshotStamp;
  void CheckOfflineSnapshot(){
   try{
    string db=Path.Combine(Start.Backend(),@"Daten\fm-save-snapshots.sqlite3");
    string stamp=FileStamp(db)+"|"+FileStamp(Path.Combine(Start.Backend(),@"Daten\save-shadows\watch.json"))+"|"+FileStamp(Path.Combine(Start.Backend(),@"Daten\woelkchen-club.json"));
    if(stamp==snapshotStamp)return;
    var current=Start.Read();
    if(current.tactics==null)return;
    bool changed=current.revision!=model.revision;
    if(model.career!=current.career){plans=null;trainingTeam=0;dayClipboard=null;pickedDay=-1;}
    model=current;marked=current.chosen;snapshotStamp=stamp;
    if(changed){matches=null;tactic=marked>=0?marked:0;}
    else tactic=Math.Max(0,Math.Min(tactic,current.tactics.Length-1));
   }catch(IOException){}catch(InvalidOperationException){}catch(SerializationException){}
  }
  static string FileStamp(string p){
   return String.Join("|",new[]{p,p+"-wal"}.Select(q=>{
     var f=new FileInfo(q);return f.Exists?f.LastWriteTimeUtc.Ticks+":"+f.Length:"-";
   }));
  }
  readonly Grid shell=new Grid();
  Grid work;
  bool averaged, defending, combined, roster;
  int tactic,marked;
  static readonly Brush BG=WolkeTheme.BrushFor("background","#0C0A19"), Panel=WolkeTheme.BrushFor("panel","#171229"),
    Line=WolkeTheme.BrushFor("edge","#322755"), Text=WolkeTheme.BrushFor("text","#F8F6FF"),
    Muted=WolkeTheme.BrushFor("muted","#B3AACC"), Mint=WolkeTheme.BrushFor("mint","#43F2D5"),
    Gold=WolkeTheme.BrushFor("amber","#FFC96B"), Moss=WolkeTheme.BrushFor("soft","#211B37");
  static Brush C(string s){return (Brush)new BrushConverter().ConvertFromString(s);}
  static TextBlock T(string s,double n,Brush b,bool bold=false) {
   var t=new TextBlock{Text=s,Foreground=b,FontSize=n,TextWrapping=TextWrapping.Wrap};
   if(bold)t.FontWeight=FontWeights.SemiBold; return t;
  }
  static Border B(UIElement child,Brush background,double radius=12,double p=14){
    return new Border{Child=child,Background=background,BorderBrush=Line,BorderThickness=new Thickness(1),
                      CornerRadius=new CornerRadius(radius),Padding=new Thickness(p)};
  }
  static ControlTemplate buttonTemplate;
  static Button Btn(string name,bool active,Action act) {
    if(buttonTemplate==null)buttonTemplate=(ControlTemplate)System.Windows.Markup.XamlReader.Parse(@"<ControlTemplate xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml' TargetType='Button'>
       <Border x:Name='surface' Background='{TemplateBinding Background}' BorderBrush='{TemplateBinding BorderBrush}' BorderThickness='1' CornerRadius='6' Padding='{TemplateBinding Padding}'>
        <ContentPresenter HorizontalAlignment='{TemplateBinding HorizontalContentAlignment}' VerticalAlignment='Center' RecognizesAccessKey='True'/>
       </Border>
       <ControlTemplate.Triggers>
        <Trigger Property='IsMouseOver' Value='True'><Setter TargetName='surface' Property='BorderBrush' Value='#67F0C1'/></Trigger>
        <Trigger Property='IsPressed' Value='True'><Setter TargetName='surface' Property='Opacity' Value='.75'/></Trigger>
        <Trigger Property='IsEnabled' Value='False'><Setter TargetName='surface' Property='Opacity' Value='.42'/></Trigger>
       </ControlTemplate.Triggers>
    </ControlTemplate>");
    var b=new Button{Content=name,FontSize=14,FontWeight=FontWeights.SemiBold,Foreground=active?Mint:Text,
      Background=active?Moss:Panel,BorderBrush=active?Mint:Line,Padding=new Thickness(10,7,10,7),Margin=new Thickness(0,0,9,0),
      HorizontalContentAlignment=HorizontalAlignment.Center,Cursor=System.Windows.Input.Cursors.Hand};
    b.Template=buttonTemplate;b.ToolTip=name;b.Click+=(o,e)=>act();return b;
  }
  static void Add(Grid g,UIElement e,int row,int col=0){Grid.SetRow(e,row);Grid.SetColumn(e,col);g.Children.Add(e);}
  static RowDefinition Auto(){return new RowDefinition{Height=GridLength.Auto};}
  static void Gap(Panel p,double h){p.Children.Add(new Border{Height=h});}
  static StackPanel Stack(){return new StackPanel();}
  public Board(Payload data){
    model=data;marked=data.chosen;tactic=marked<0?0:marked; snapshotStamp=FileStamp(Path.Combine(Start.Backend(),@"Daten\fm-save-snapshots.sqlite3")); snapshotStamp=FileStamp(Path.Combine(Start.Backend(),@"Daten\fm-save-snapshots.sqlite3"));
    Title=Start.ModelAllowed?"LEO Coach 4.8.5 - Woelkchen Design":"LEO Coach 4.8.5 - Klassik (KI pausiert)";Width=1450;Height=970;MinWidth=1060;MinHeight=780;
    Background=BG;Foreground=Text;FontFamily=new FontFamily("Segoe UI");Content=shell;
    Build();
  }
  void Build(){
   if(embeddedPage==null&&!home&&!hub&&!training&&!labOpen)CheckOfflineSnapshot();
   shell.Children.Clear();shell.RowDefinitions.Clear();shell.ColumnDefinitions.Clear();
   shell.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(217)});shell.ColumnDefinitions.Add(new ColumnDefinition());
   var stage=new Grid();Add(shell,Rail(),0);Add(shell,stage,0,1);
   stage.Children.Clear();stage.RowDefinitions.Clear();stage.Margin=new Thickness(16,10,16,12);
   stage.RowDefinitions.Add(Auto());stage.RowDefinitions.Add(Auto());stage.RowDefinitions.Add(new RowDefinition());stage.RowDefinitions.Add(Auto());
   var header=new Grid{Margin=new Thickness(0,0,0,16)};
   header.ColumnDefinitions.Add(new ColumnDefinition());header.ColumnDefinitions.Add(new ColumnDefinition{Width=GridLength.Auto});
   var identity=Stack();identity.Children.Add(T("L E O    C O A C H   /   "+(hub?(AnalysisMode466(this.mode)?"A N A L Y S E":"D A T A   C E N T E R"):training?"T R A I N I N G":roster?"A U F S T E L L U N G":home?"K L U B Z E N T R A L E":embeddedPage=="dynamics"?"K A D E R":embeddedPage=="opponent465"?"N Ä C H S T E R   G E G N E R":embeddedPage=="combo467"?"K O M B I N A T I O N E N":"S T U D I O"),11,Mint,true));Gap(identity,5);
   identity.Children.Add(T(model.club,33,Text,true));Add(header,identity,0);
   var s=Stack();s.Children.Add(T("●  BESTÄTIGTER SPIELSTAND",11,Mint,true));Gap(s,4);
   s.Children.Add(T("FM-Datum "+model.day+"  ·  übernommen "+model.stamp,12,Muted));
   Add(header,B(s,Panel,9,11),0,1);if(!home)Add(stage,header,0);
   var actions=new DockPanel{Margin=new Thickness(0,0,0,16)};
   var mode=new WrapPanel{Orientation=Orientation.Horizontal};
   if(home)mode.Children.Add(Btn("Save aktualisieren",false,()=>RunShadow(true)));
   if(home)mode.Children.Add(Btn("Spielstand wählen",false,WolkeChooseSave));
   if(embeddedPage==null&&!labOpen&&!home&&!training&&!hub&&(roster||model.tactics.Length>0))mode.Children.Add(Btn("Fenster öffnen",false,()=>{if(roster)Pin("Startelf · "+model.club,()=>ListCard("STARTELF",model.xi,"01"));else Pin("Taktikboard · "+model.club,PitchPanel);}));
   if(embeddedPage==null&&!labOpen&&!home&&!hub&&!training)mode.Children.Add(Btn(roster?"Mannschaftskompass":"Bereichskompass",false,()=>OpenTeamCompass46(roster?-1:tactic)));
   if(embeddedPage==null&&!labOpen&&!home&&!roster&&!hub&&!training){
    if(model.tactics.Length>0)mode.Children.Add(Btn("Details ↗",false,()=>Pin("Taktik · "+model.tactics[tactic].name,Sidebar)));
    mode.Children.Add(Btn("Mit Ball",!defending&&!combined,()=>{combined=false;defending=false;Build();}));
    mode.Children.Add(Btn("Ohne Ball",defending&&!combined,()=>{combined=false;defending=true;Build();}));
    mode.Children.Add(Btn("MB + OB",combined&&!averaged,()=>{combined=true;averaged=false;Build();}));
    mode.Children.Add(Btn("Kombiniert",combined&&averaged,()=>{combined=averaged=true;tacticZoneOverlay=false;tacticAnchorView=false;tacticRoleZones=false;Build();}));
   }
   var api=DevApiHeader42();DockPanel.SetDock(api,Dock.Right);actions.Children.Add(api);
   actions.Children.Add(mode);Add(stage,actions,1);
   work=new Grid();
   work.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(roster?1:1.75,GridUnitType.Star)});
   work.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(20)});
   work.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(1,GridUnitType.Star)});
   if(embeddedPage==null&&!labOpen&&!home&&!training&&!hub){
   if(roster)DraftLeo(work);
   else if(model.tactics.Length>0){var tacticUi=TacticWorkspaceLeo();Grid.SetColumnSpan(tacticUi,3);Add(work,tacticUi,0);}
   else Add(work,B(T("Für diese Karriere ist noch keine Aufstellung oder Taktik bestätigt. Andere Module bleiben verfügbar.",16,Muted),Panel),0);
   }
   Add(stage,embeddedPage=="squad48"?SquadOverview48():embeddedPage=="combo467"?SynergyPanel467("combo"):embeddedPage=="opponent465"?NextOpponentPanel465():embeddedPage=="dynamics"?KaderAtmosphaere42(kader42):embeddedPage!=null?EmbeddedBody():labOpen?LabBody():home?WolkeHome():training?TrainingView():hub?HubBody():(UIElement)work,2);
   var footer=T(saveNotice+"  /  FM "+model.build+"  /  Save-Stand, kein Live-Menü. Unbekannte Werte werden nicht geraten.",11,Muted);
   footer.Margin=new Thickness(0,12,0,0);Add(stage,footer,3);
  }
  UIElement ListCard(string caption,string[] names,string chapter) {
   var items=Stack();items.Children.Add(T(chapter+"    KADER",11,Mint,true));Gap(items,8);
   items.Children.Add(T(caption+"  ·  "+names.Length,26,Text,true));Gap(items,12);
   for(int i=0;i<names.Length;i++){
    var row=new DockPanel{LastChildFill=true};
    var number=T((i+1).ToString("00"),12,Mint,true);number.Width=37;DockPanel.SetDock(number,Dock.Left);row.Children.Add(number);
    row.Children.Add(T(names[i],16,Text,true));
    var card=B(row,i%2==0?C("#16262F"):Panel,7,9);card.Margin=new Thickness(0,0,0,5);items.Children.Add(card);
   }
   return B(new ScrollViewer{Content=items,VerticalScrollBarVisibility=ScrollBarVisibility.Auto},Panel,14,18);
  }
  UIElement PitchPanel(){
   if(combined&&averaged)return PhasePitch(false,false);
   if(!combined)return PhasePitch(defending,false);
   var duo=new Grid();
   duo.ColumnDefinitions.Add(new ColumnDefinition());duo.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(8)});duo.ColumnDefinitions.Add(new ColumnDefinition());
   Add(duo,PhasePitch(false,true),0);Add(duo,PhasePitch(true,true),0,2);
   return duo;
  }
  UIElement PhasePitch(bool defending,bool linked){
   var wrap=new Grid();wrap.RowDefinitions.Add(Auto());wrap.RowDefinitions.Add(new RowDefinition());
   var title=Stack();title.Children.Add(T(combined&&averaged?"OB → MB    /    POSITIONEN BEI MAUSKONTAKT":defending?"02    OHNE BALL":"01    MIT BALL",11,Mint,true));Gap(title,4);
   title.Children.Add(T(combined&&averaged?"Mittelpunkt beider Phasen":defending?"Defensive Staffelung":"Ballbesitzstruktur",23,Text,true));Gap(title,7);
   Add(wrap,title,0);
   var view=new Viewbox{Stretch=Stretch.Uniform,StretchDirection=StretchDirection.Both,Margin=new Thickness(10,4,10,1)};
   var field=new Canvas{Width=610,Height=690,ClipToBounds=true,Background=Moss};view.Child=field;
   var ink=C("#6B9B89");
   for(int i=0;i<10;i++)Rect(field,61,24+i*64,488,64,i%2==0?C("#173C32"):C("#15362D"),null,0);
   Rect(field,61,24,488,640,null,ink,1.7);
   Seg(field,61,344,549,344,ink,1.4);Oval(field,245,284,120,120,null,ink,1.4);Oval(field,302,341,6,6,ink,null,0);
   Rect(field,174,24,262,94,null,ink,1.4);Rect(field,244,24,122,36,null,ink,1.4);
   Rect(field,174,570,262,94,null,ink,1.4);Rect(field,244,628,122,36,null,ink,1.4);
   Rect(field,267,11,76,13,null,ink,1.4);Rect(field,267,664,76,13,null,ink,1.4);
   var places=defending?model.tactics[tactic].ob:model.tactics[tactic].mb;
   var links=new Canvas{Width=610,Height=690,IsHitTestVisible=false};
   var current=model.tactics[tactic];
   if(combined&&averaged)places=current.mb.Select(a=>{
    var b=current.ob.SingleOrDefault(u=>u.identity==a.identity);
    return new Spot{identity=a.identity,x=(a.x+b?.x)/2,y=(a.y+b?.y)/2,starter=a.starter,pos=a.pos,provisional=a.provisional||b==null||b.provisional,role=(a.role??"?")+" / "+(b?.role??"?")};
   }).ToArray();
   foreach(var lane in places.Where(v=>v.x.HasValue&&v.y.HasValue).GroupBy(q=>Math.Round(q.y.Value,2))){
    var sorted=lane.OrderBy(q=>q.x.Value).ToArray();
    var w=Math.Min(132d,535d/sorted.Length-8d);
    var spread=w+9;var xs=sorted.Select(q=>61+q.x.Value*488).ToArray();
    for(int i=1;i<xs.Length;i++)xs[i]=Math.Max(xs[i],xs[i-1]+spread);
    double shift=Math.Max(0,xs[xs.Length-1]-(605-w/2));
    for(int i=0;i<xs.Length;i++)xs[i]-=shift;
    for(int i=0;i<sorted.Length;i++){
      var q=sorted[i];var x=xs[i];var y=24+q.y.Value*640;
      var anchor=61+q.x.Value*488;
      Seg(field,anchor,y,x,y,C("#86BBA8"),1);
      Oval(field,anchor-3,y-3,6,6,Mint,null,0);
      var chip=Stack();
      var who=marked==tactic&&q.starter!=null?q.starter:(q.pos??"Position offen");
      var whoText=T((linked?q.identity.ToString("00")+"  ":"")+who,12,Text,true);whoText.TextWrapping=TextWrapping.NoWrap;whoText.TextTrimming=TextTrimming.CharacterEllipsis;
      var roleText=T(q.role??"Unbekannt ?",10,q.provisional||(q.role??"").EndsWith("?")?Gold:Mint);roleText.TextWrapping=TextWrapping.NoWrap;roleText.TextTrimming=TextTrimming.CharacterEllipsis;
      chip.Children.Add(whoText);chip.Children.Add(roleText);
      var card=B(chip,C("#102529"),7,7);card.Width=w;card.BorderBrush=q.provisional?Gold:C("#59B19A");card.ToolTip=who+" · "+(q.role??"Rolle offen");
      if(!String.IsNullOrEmpty(q.role_note))card.ToolTip=(string)card.ToolTip+"\n"+q.role_note;
      if(q.candidates!=null&&q.candidates.Length>0)card.ToolTip=(string)card.ToolTip+"\n⚑ Testzuordnung · Spieleranweisungen:\n"+String.Join("\n",q.candidates);
      if(combined&&averaged){
       var a=current.mb.Single(u=>u.identity==q.identity);var b=current.ob.Single(u=>u.identity==q.identity);
       card.MouseEnter+=(o,e)=>{
        links.Children.Clear();var from=new Point(61+488*b.x.Value,24+640*b.y.Value);var to=new Point(61+488*a.x.Value,24+640*a.y.Value);
        if((to-from).Length>2)DrawArrow(links,from,to,Mint,3,who,true);
        Oval(links,from.X-8,from.Y-8,16,16,RedLeo,Text,2);Oval(links,to.X-6,to.Y-6,12,12,Mint,Text,2);
       };card.MouseLeave+=(o,e)=>links.Children.Clear();
      }
      var shirt=new System.Windows.Shapes.Path{Data=Geometry.Parse("M0,5 L7,0 11,3 15,0 22,5 19,10 17,9 17,20 5,20 5,9 3,10 Z"),Fill=q.identity==1?Gold:RedLeo,Stroke=Text,StrokeThickness=1,IsHitTestVisible=false};
      Canvas.SetLeft(shirt,x-11);Canvas.SetTop(shirt,y-40);field.Children.Add(shirt);
      Canvas.SetLeft(card,Math.Max(5,Math.Min(610-w-5,x-w/2)));Canvas.SetTop(card,y-18);field.Children.Add(card);
    }
   }
   field.Children.Add(links);Add(wrap,view,1);return B(wrap,Panel,14,17);
  }
  UIElement Sidebar(){
   var right=Stack();right.Children.Add(T("03    SPIELPLAN",11,Mint,true));Gap(right,5);
   right.Children.Add(T("Taktik auswählen",22,Text,true));Gap(right,8);
   for(int i=0;i<model.tactics.Length;i++){
      var j=i;var item=Btn(model.tactics[i].name,i==tactic,()=>{tactic=j;Build();});
      item.HorizontalContentAlignment=HorizontalAlignment.Left;item.Margin=new Thickness(0,0,0,7);right.Children.Add(item);
   }
   var tabs=new WrapPanel();right.Children.Add(tabs);
   foreach(string item in new[]{"Rollen","Team","Spieler","Vergleich"}){
    tabs.Children.Add(Btn(item,false,()=>Pin(item+" · "+model.club,()=>TacticDetailsLeo(item))));
   }
   var m=new CheckBox{Content="Diese Taktik als aktiv markieren",Foreground=Text,IsChecked=marked==tactic,Margin=new Thickness(0,4,0,5)};
   m.Click+=(o,e)=>{
    try{
     if(model.revision==null||model.revision.Length!=64||model.revision.Any(c=>!Uri.IsHexDigit(c)))throw new IOException();
     var updated=Start.Read(" --mark "+model.revision+" "+tactic+" "+(m.IsChecked==true?"1":"0"));
     model=updated;marked=updated.chosen;
    } catch {MessageBox.Show("Markierung konnte nicht gespeichert werden. Prüfe, ob der Save-Puffer inzwischen aktualisiert wurde.",Title);}
    Build();
   };right.Children.Add(m);
   right.Children.Add(T("Im lokalen Save-Puffer gespeichert, nicht aus FM erkannt.",11,Muted));Gap(right,9);
   right.Children.Add(Btn("Save-Puffer neu laden",false,()=>{
     try{model=Start.Read();marked=model.chosen;tactic=marked>=0?marked:Math.Min(tactic,model.tactics.Length-1);Build();}
     catch{MessageBox.Show("Der lokale Save-Puffer konnte nicht geladen werden.",Title);}
   }));Gap(right,12);
   var focus=Stack();focus.Children.Add(T("MENTALITÄT",11,Mint,true));Gap(focus,6);
   focus.Children.Add(T(model.tactics[tactic].mentality??"Nicht bestätigt",26,Text,true));
   right.Children.Add(B(focus,C("#16352D"),10));Gap(right,13);
   var arr=defending&&!combined?model.tactics[tactic].ob:model.tactics[tactic].mb;
   int omitted=arr.Count(q=>!q.x.HasValue||!q.y.HasValue);
   if(combined&&!averaged){right.Children.Add(T("Gleiche Slotnummer auf beiden Feldern = derselbe taktische Slot.",12,Muted));Gap(right,7);}
   if((combined||!defending)&&model.tactics[tactic].mb.Any(q=>q.provisional)){
    right.Children.Add(T("Außenpositionen in Gold: Seite vorläufig, Höhe schematisch aus der verbundenen Ohne-Ball-Position.",12,Gold));Gap(right,7);
   }
   right.Children.Add(T("11 TAKTIKSLOTS  ·  "+arr.Count(q=>q.role!=null&&!q.role.EndsWith("?"))+" BELEGTE ROLLEN",11,Mint,true));Gap(right,7);
   if(omitted>0){right.Children.Add(T(omitted+" Position(en) ohne sichere Feldzuordnung. Sie stehen in der Liste, nicht auf dem Spielfeld.",12,Gold));Gap(right,8);}
   foreach(var q in arr.OrderBy(q=>q.slot)){
    var l=T(String.Format("{0:00}   {1}  /  {2}",q.slot,q.pos??"Position offen",q.role??"Rolle offen"),12,Text);
    l.Margin=new Thickness(0,0,0,5);right.Children.Add(l);
    var other=combined?model.tactics[tactic].ob.SingleOrDefault(p=>p.identity==q.identity):null;
    var lines=new System.Collections.Generic.List<string>();
    if(q.candidates!=null)lines.AddRange(q.candidates.Select(v=>(combined?"MB: ":"")+v));
    if(other!=null&&other.candidates!=null)lines.AddRange(other.candidates.Select(v=>"OB: "+v));
    if(lines.Count>0){
     var section=new Expander{Header="⚑ Testzuordnung · Spieleranweisungen",Foreground=Gold,FontSize=11,Margin=new Thickness(4,0,0,6)};
     section.Content=T(String.Join("\n",lines),11,Muted);right.Children.Add(section);
    }
   }
   AddSynergyPanel(right,model.tactics[tactic]);
   var hints=model.tactics[tactic].data??new Hint[0];
   var phaseHints=hints.Where(h=>combined||h.phase==(defending?"oop":"ip")).ToArray();
   if(phaseHints.Length>0){Gap(right,9);right.Children.Add(T("⚑ TESTZUORDNUNG · TEAMANWEISUNGEN",11,Gold,true));
   foreach(var hint in phaseHints)right.Children.Add(T("⚑ "+(hint.phase=="ip"?"MB":"OB")+"  "+hint.title+" · "+hint.candidate,11,Gold));}
   return B(new ScrollViewer{Content=right,VerticalScrollBarVisibility=ScrollBarVisibility.Auto},Panel,14,17);
  }
  static void Rect(Canvas c,double x,double y,double w,double h,Brush f,Brush s,double z) {
    var q=new Rectangle{Width=w,Height=h,Fill=f,Stroke=s,StrokeThickness=z};Canvas.SetLeft(q,x);Canvas.SetTop(q,y);c.Children.Add(q);
  }
  static void Oval(Canvas c,double x,double y,double w,double h,Brush f,Brush s,double z) {
    var q=new Ellipse{Width=w,Height=h,Fill=f,Stroke=s,StrokeThickness=z};Canvas.SetLeft(q,x);Canvas.SetTop(q,y);c.Children.Add(q);
  }
  static void Seg(Canvas c,double x,double y,double u,double v,Brush s,double z) {
    c.Children.Add(new System.Windows.Shapes.Line{X1=x,Y1=y,X2=u,Y2=v,Stroke=s,StrokeThickness=z});
  }
  public void Test(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
  void Paint(string name,int width=1440,int height=940){
   var box=new Border{Background=BG,Child=null};
   Content=null;box.Child=shell;
   box.Measure(new Size(width,height));box.Arrange(new Rect(0,0,width,height));box.UpdateLayout();
   var image=new RenderTargetBitmap(width,height,96,96,PixelFormats.Pbgra32);
   image.Render(box);var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(image));
   using(var f=File.Create(Path.Combine(Start.AppRoot,name)))png.Save(f);
   box.Child=null;Content=shell;
  }
 }
}

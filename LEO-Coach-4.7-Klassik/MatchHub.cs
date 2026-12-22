using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Diagnostics;
using Path = System.IO.Path;
using WpfPath = System.Windows.Shapes.Path;
namespace Leo {
 [DataContract] public class MatchView {
  [DataMember] public int match_id;
  [DataMember] public Evidence42 evidence42;
  [DataMember] public ActionRow[] events; [DataMember] public int tracks;
  [DataMember] public string name,day,competition;
  [DataMember] public int gf,ga,total_passes,complete_passes,failed_passes,crosses,cross_left,cross_right,cross_completed,located;
  [DataMember] public double? xg;
  [DataMember] public int[] zones,shot_zones,shot_quality;
  [DataMember] public double[] xg_zones;
  [DataMember] public int within_pass_zone,within_cross_zone;
  [DataMember] public double[] heat;
  [DataMember] public Flow[] passes,cross_routes;
  [DataMember] public Mark[] pass_marks,cross_marks;
  [DataMember] public Play[] plays;
  [DataMember] public Metric[] metrics;
  [DataMember] public PlayerCard[] players;
  [DataMember] public ShotPoint[] timeline_own,timeline_other;
  [DataMember] public ActorMap[] actor_maps;
  [DataMember] public Duo[] duos;
  [DataMember] public int[] progression;
  [DataMember] public Leader[] pass_leaders,cross_leaders,shot_leaders;
 }
 [DataContract] public class Mark { [DataMember]public double[] start,end;[DataMember]public int? minute;[DataMember]public bool? completed;[DataMember]public string label; }
 [DataContract] public class Flow { [DataMember]public int a,b,count; }
 [DataContract] public class Play { [DataMember]public string title;[DataMember]public Segment[] segments;[DataMember]public double[] shot; }
 [DataContract] public class Segment { [DataMember]public double[] start,end;[DataMember]public string label; }
 [DataContract] public class ActorMap { [DataMember]public int uid;[DataMember]public string name;[DataMember]public MatchView view; }
 [DataContract] public class Metric { [DataMember]public string title,group,focus;[DataMember]public double? own,opponent; }
 [DataContract] public class Leader { [DataMember]public string name;[DataMember]public int total,good; }
 public partial class Board {
  bool hub;
  int mode,matchIndex,playIndex,zoneKind,actorIndex,markFilter;
  bool showIndividual;
  MatchView MapGame {get{return actorIndex==0?Game:Game.actor_maps[actorIndex-1].view;}}
  MatchView[] matches;
  string hubError,archiveStamp,archiveNotice;
  bool archiving;
  MatchView Game {get{return matches[matchIndex];}}
  static readonly string[] Labels={"Spielübersicht","Zonen","Heatmap","Passkarte","Flankenkarte","Spielzüge","Teamstatistik","Spielerstatistik","Duo-Labor","Fingerabdruck","Allgemeine Statistiken","Overlays","Taktische Effektivität","Spielarchiv","Flanken-Fingerabdruck","Spielmuster","Offensive","Tore & Vorlagen","Defensive","Offensive Statistiken","Defensive Statistiken"};
  static readonly Brush Sky=C("#57C9FF"), Coral=C("#FF897A"), Lilac=C("#BEA1FF"),
    Lava=C("#F77366"), Ice=C("#264357");
  static Brush[] InkSeries=>new Brush[]{Mint,Sky,Gold,Coral,Lilac,C("#83A6FF"),C("#F59BDD"),C("#A7E48E"),C("#AAF0FF")};

  void SetHub() {EndEmbedded();labOpen=false;CheckOfflineSnapshot();home=false;training=false;hub=true;LoadHub();Build();}
  void LoadHub(){
   string file=Path.Combine(Start.Backend(),@"Daten\LEO-Nachspiel.sqlite");
   string stamp=FileStamp(file)+":"+model.revision;
   if(matches!=null&&stamp==archiveStamp)return;
   try{
    string previous=(matches!=null&&matchIndex>=0&&matchIndex<matches.Length)?Game.day+" "+Game.name:null;
    string here=Start.AppRoot;
    string stable=Start.Backend();
    var cfg=new ProcessStartInfo(Path.Combine(stable,@"Programm\runtime\python.exe"),
      "-B -X utf8 \""+Path.Combine(here,"match_bridge.py")+"\" \""+Path.Combine(stable,@"Daten\LEO-Nachspiel.sqlite")+"\"");
    cfg.UseShellExecute=false;cfg.CreateNoWindow=true;cfg.WindowStyle=ProcessWindowStyle.Hidden;
    cfg.RedirectStandardOutput=true;cfg.RedirectStandardError=true;
    using(var p=Process.Start(cfg)){
     var output=p.StandardOutput.ReadToEndAsync();var error=p.StandardError.ReadToEndAsync();
     if(!p.WaitForExit(9000)){p.Kill();throw new IOException("Zeitlimit beim lokalen Matcharchiv.");}
     if(p.ExitCode!=0)throw new IOException(error.Result);
     using(var mem=new MemoryStream(Encoding.UTF8.GetBytes(output.Result)))
      matches=(MatchView[])new DataContractJsonSerializer(typeof(MatchView[]),new DataContractJsonSerializerSettings{MaxItemsInObjectGraph=int.MaxValue}).ReadObject(mem);
    }
    archiveStamp=stamp;hubError=null;
    if(matches.Length==0){hubError="Keine Partie im lokalen Archiv.";return;}
    int ix=previous!=null?Array.FindIndex(matches,r=>r.day+" "+r.name==previous):-1;
    if(ix<0)ix=Array.FindIndex(matches,r=>r.located>0);
    playIndex=actorIndex=playerIndex=duoIndex=0;
    matchIndex=ix>=0?ix:0;
   }catch(Exception e){hubError=e.Message;}
  }
  ComboBox DarkSelect(double width,string[] items,int selected){
   var box=new ComboBox{Width=width,MinHeight=36,ItemsSource=items,SelectedIndex=selected,
                       Foreground=Text,Background=Panel,BorderBrush=Line,FontSize=13};
   const string template=@"<ControlTemplate xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml' TargetType='ComboBox'>
    <Grid>
     <Border CornerRadius='6' Background='#13232D' BorderBrush='#34505C' BorderThickness='1'/>
     <ContentPresenter Margin='11,0,39,0' Content='{TemplateBinding SelectionBoxItem}' ContentTemplate='{TemplateBinding SelectionBoxItemTemplate}' VerticalAlignment='Center' IsHitTestVisible='False'/>
     <ToggleButton IsChecked='{Binding IsDropDownOpen, RelativeSource={RelativeSource TemplatedParent}, Mode=TwoWay}' Focusable='False'>
      <ToggleButton.Template><ControlTemplate TargetType='ToggleButton'><Border Background='Transparent'>
       <TextBlock Text='⌄' FontSize='21' Foreground='#67F0C1' HorizontalAlignment='Right' VerticalAlignment='Center' Margin='0,0,13,3'/>
      </Border></ControlTemplate></ToggleButton.Template>
     </ToggleButton>
     <Popup Placement='Bottom' IsOpen='{TemplateBinding IsDropDownOpen}' AllowsTransparency='True' MinWidth='{TemplateBinding ActualWidth}' Name='PART_Popup'>
      <Border Margin='0,4,0,0' Padding='4' CornerRadius='8' Background='#15262F' BorderBrush='#34505C' BorderThickness='1' MaxHeight='365'>
       <ScrollViewer VerticalScrollBarVisibility='Auto'><ItemsPresenter/></ScrollViewer>
      </Border>
     </Popup>
    </Grid>
   </ControlTemplate>";
   box.Template=(ControlTemplate)System.Windows.Markup.XamlReader.Parse(template);
   var style=new Style(typeof(ComboBoxItem));
   style.Setters.Add(new Setter(Control.PaddingProperty,new Thickness(9,7,9,7)));
   style.Setters.Add(new Setter(Control.ForegroundProperty,Text));
   style.Setters.Add(new Setter(Control.BackgroundProperty,Panel));
   box.ItemContainerStyle=style;
   return box;
  }
  internal void TestCoverage46(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
  UIElement HubBody(){
   if(!String.IsNullOrEmpty(hubError)){
     var empty=Stack();empty.Children.Add(T("Lokales Matcharchiv: "+hubError,16,Gold));Gap(empty,10);
     if(!AstraArchiveFrozen)empty.Children.Add(Btn("Gespeicherten Stand archivieren",false,ArchiveNow));
     if(archiveNotice!=null)empty.Children.Add(T(archiveNotice,12,Muted));
     return B(empty,Panel);
   }
   var m=Game;
   var top=new Grid();top.RowDefinitions.Add(Auto());top.RowDefinitions.Add(Auto());top.RowDefinitions.Add(Auto());top.RowDefinitions.Add(new RowDefinition());
   var h=new Grid{Margin=new Thickness(0,0,0,12)};h.ColumnDefinitions.Add(new ColumnDefinition());h.ColumnDefinitions.Add(new ColumnDefinition{Width=GridLength.Auto});
   var ht=Stack();ht.Children.Add(T((AnalysisMode466(mode)?"ANALYSE":"DATA CENTER")+"    /    "+Labels[mode].ToUpperInvariant(),11,Mint,true));Gap(ht,5);
   ht.Children.Add(T(model.club+"  "+m.gf+" : "+m.ga+"  "+m.name,29,Text,true));
   ht.Children.Add(T(m.day+" · Lokales Nachspielarchiv · "+(m.located==0?"keine verifizierten Aktionsorte":m.located+" verortete Aktionen"),12,Muted));
   ht.Children.Add(T("DATENABDECKUNG  •  "+matches.Count(z=>z.events!=null&&z.events.Length>0)+" / "+matches.Length+" Partien mit Ereignissen  •  "+matches.Count(z=>z.located>0)+" / "+matches.Length+" mit Aktionsorten",12,Mint,true)); if(m.events==null||m.events.Length==0)ht.Children.Add(T("Nur Spielbericht/Summen: keine verifizierten Einzelereignisse. Fehlende Werte sind keine Null.",12,Gold)); var archiveButton=Btn(archiving?"Archivierung läuft…":"Gespeicherten Stand archivieren",false,ArchiveNow);
   archiveButton.IsEnabled=!archiving;
   if(AstraArchiveFrozen)ht.Children.Add(T("Wölkchen-Archiv · eingefrorener Datenstand",11,Muted));
   else ht.Children.Add(archiveButton);
   if(archiveNotice!=null)ht.Children.Add(T(archiveNotice,11,Muted));
   Add(h,ht,0);
   var select=DarkSelect(324,matches.Select(q=>q.day+"  ·  "+q.name+"  "+q.gf+":"+q.ga+(q.events!=null&&q.events.Length>0?" | Ereignisse":" | Bericht")).ToArray(),matchIndex);select.VerticalAlignment=VerticalAlignment.Center;
   select.SelectionChanged+=(o,e)=>{if(select.SelectedIndex>=0){matchIndex=select.SelectedIndex;playIndex=0;actorIndex=0;playerIndex=0;duoIndex=0;Build();}};Add(h,select,0,1);Add(top,h,0);
   // Only contextual actions remain here; all page navigation is in the left rail.
   var tools=new WrapPanel{Orientation=Orientation.Horizontal,Margin=new Thickness(0,0,0,6)};
   if(m.match_id>0)tools.Children.Add(Btn("Gegnerkompass",false,()=>OpenOpponentCompass46(m.match_id)));
   if(m.events!=null&&m.events.Length>0&&mode>0&&mode<=5)tools.Children.Add(Btn("Vollbild",false,()=>OpenFull()));
   if(m.events!=null&&m.events.Length>0 || mode==6||mode==7||mode==13||mode==12||mode==16||mode==17||mode==18||mode==10||mode==19||mode==20)tools.Children.Add(Btn("Fenster öffnen",false,PinHub));
   Add(top,tools,1);
   if((m.events==null||m.events.Length==0)&&(mode==0||(mode>=1&&mode<=5)||mode==8||mode==9||mode==11||mode==14||mode==15)){var gap=Stack();gap.Children.Add(T("EINZELEREIGNISSE NICHT VERFÜGBAR",20,Gold,true));Gap(gap,8);gap.Children.Add(T("Für diese Partie liegen nur Berichtsdaten vor. Karten, Duos und Spielmuster sind nicht belastbar. Keine abgeleiteten Nullwerte.",14,Text));gap.Children.Add(Btn("Teamstatistik",false,()=>Insights(6)));gap.Children.Add(Btn("Spielarchiv",false,()=>Insights(13)));Add(top,B(gap,Panel),3);} else if(mode>=10)Add(top,DesignBody(m,mode),3);
   else if(mode==0)Add(top,Overview(m),3);
   else if(mode==6)Add(top,TeamAnalysis(m),3);
   else if(mode==7)Add(top,PlayerAnalysis(m),3);
   else if(mode==8)Add(top,DuoLab(m),3);
   else if(mode==9)Add(top,Fingerprint(m),3);
   else Add(top,Detail(MapGame,mode,false),3);
   return top;
  }
  UIElement Overview(MatchView m){
   var g=new Grid();g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(1.7,GridUnitType.Star)});
   g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(16)});g.ColumnDefinitions.Add(new ColumnDefinition());
   var cards=new Grid();for(int i=0;i<2;i++){cards.RowDefinitions.Add(new RowDefinition());cards.ColumnDefinitions.Add(new ColumnDefinition());}
   string[] summaries={"Aufbau · Mitte · Angriff","Verteilung der Aktionsorte","Passrichtungen und Quote","Herkunft und Erfolg"};
   for(int i=0;i<4;i++){
    var k=i+1;var p=new Grid{Margin=new Thickness(0,0,9,9)};p.RowDefinitions.Add(Auto());p.RowDefinitions.Add(new RowDefinition());
    var b=Btn(Labels[k]+"   ↗",false,()=>{Insights(k);});b.HorizontalContentAlignment=HorizontalAlignment.Left;Add(p,b,0);
    var vb=new Viewbox{Stretch=Stretch.Uniform,Child=Field(m,k,true),Margin=new Thickness(0,5,0,0)};Add(p,vb,1);
    var border=B(p,Panel,13,9);border.ToolTip=summaries[i];Add(cards,border,i/2,i%2);
   }
   Add(g,cards,0);
   Add(g,B(new ScrollViewer{Content=Stats(m,2),VerticalScrollBarVisibility=ScrollBarVisibility.Auto},Panel),0,2);
   return g;
  }
  UIElement Detail(MatchView m,int k,bool full){
   var g=new Grid();g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(full?2.45:1.75,GridUnitType.Star)});
   g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(18)});g.ColumnDefinitions.Add(new ColumnDefinition());
   var box=new Grid();box.RowDefinitions.Add(Auto());box.RowDefinitions.Add(new RowDefinition());
   var title=Stack();title.Children.Add(T(Labels[k].ToUpperInvariant(),17,Text,true));
   string[] detail={"","Anzahl verorteter Aktionen je Zone","Verteilung der verorteten Aktionen · keine Laufzeitkarte",
      "Häufigste Wege zwischen Feldzonen · Linienstärke = Anzahl",
      "Flanken nach Start- und Zielzone · links und rechts separat gezählt",
      "Nur eindeutig verknüpfte Aktionen vor belegten Toren"};
   title.Children.Add(T(detail[k]+(actorIndex>0?"  ·  "+Game.actor_maps[actorIndex-1].name:""),12,Muted));Gap(title,7);
   if(k==1&&!full){
    var toggles=new StackPanel{Orientation=Orientation.Horizontal};
    string[] units={"Aktionen","Schüsse","xG"};
    for(int i=0;i<units.Length;i++){int j=i;toggles.Children.Add(Btn(units[i],j==zoneKind,()=>{zoneKind=j;Build();}));}
    title.Children.Add(toggles);Gap(title,6);
   }
   if((k==3||k==4)&&actorIndex>0&&!full){
    var how=new StackPanel{Orientation=Orientation.Horizontal};
    how.Children.Add(Btn("Zonenwege",!showIndividual,()=>{showIndividual=false;Build();}));
    how.Children.Add(Btn("Einzelaktionen",showIndividual,()=>{showIndividual=true;Build();}));
    if(showIndividual){
     string[] filters={"Alle","Angekommen","Nicht angekommen"};
     for(int i=0;i<filters.Length;i++){int j=i;how.Children.Add(Btn(filters[j],j==markFilter,()=>{markFilter=j;Build();}));}
    }
    title.Children.Add(how);Gap(title,6);
   }
   if(k==5&&m.plays.Length>0&&!full){
    var choices=new StackPanel{Orientation=Orientation.Horizontal};
    for(int i=0;i<Math.Min(6,m.plays.Length);i++){int n=i;choices.Children.Add(Btn(m.plays[n].title,n==playIndex,()=>{playIndex=n;Build();}));}
    title.Children.Add(choices);Gap(title,4);
   }
   Add(box,title,0);
   var map=new Viewbox{Child=Field(m,k,false),Stretch=Stretch.Uniform};
   if(!full)EnableDrop(map);
   Add(box,map,1);
   Add(g,B(box,Panel,14,14),0);
   var side=Stack();
   if(!full)side.Children.Add(MapPlayers());
   side.Children.Add(Stats(m,k));
   Add(g,B(new ScrollViewer{Content=side,VerticalScrollBarVisibility=ScrollBarVisibility.Auto},Panel,14,16),0,2);
   return g;
  }
  void OpenFull(){
   var w=new Window{Title="LEO Analyse · "+Game.name+" · "+Labels[mode],Owner=this,
      WindowState=WindowState.Maximized,Background=BG,Foreground=Text,FontFamily=FontFamily};
   var g=new Grid{Margin=new Thickness(25)};g.RowDefinitions.Add(Auto());g.RowDefinitions.Add(new RowDefinition());
   Add(g,Btn("Zurück  ·  Esc",false,()=>w.Close()),0);
   Add(g,Detail(MapGame,mode,true),1);
   w.KeyDown+=(s,e)=>{if(e.Key==System.Windows.Input.Key.Escape)w.Close();};
   w.Content=g;w.ShowDialog();
  }
  StackPanel Stats(MatchView m,int k){
   var s=Stack();
   bool filtered=actorIndex>0&&mode>0&&mode<=5;
   s.Children.Add(T(filtered?"SPIELERKARTE   /   "+Game.actor_maps[actorIndex-1].name:"SPIELBERICHT    EIGENES TEAM / GEGNER",12,Mint,true));
   Gap(s,7);
   foreach(var met in filtered?new Metric[0]:m.metrics.Where(x=>new[]{"xG","Ballbesitz %","Schüsse","Aufs Tor","Pässe","Flanken","Ecken"}.Contains(x.title)).ToArray()){
    var a=new DockPanel();
    var n=T(Val(met.own)+"  :  "+Val(met.opponent),15,Text,true);DockPanel.SetDock(n,Dock.Right);a.Children.Add(n);
    a.Children.Add(T(met.title,12,Muted));a.Margin=new Thickness(0,2,0,2);s.Children.Add(a);
   }
   Gap(s,13);
   if(filtered){s.Children.Add(T(m.located+" verortete Eigenaktionen",16,Text,true));Gap(s,7);}
   if(k==4){
    s.Children.Add(T("FLANKEN NACH SEITE",12,Mint,true));Gap(s,4);
    s.Children.Add(Ring(m.cross_left,m.cross_right,Math.Max(0,m.crosses-m.cross_left-m.cross_right),new[]{"Links","Rechts","Nicht zugeordnet"}));
    s.Children.Add(T(m.cross_completed+" von "+m.crosses+" angekommen · "+m.within_cross_zone+" innerhalb einer Feldzone",12,Muted));Gap(s,14);
    Leaders(s,m.cross_leaders,"AKTIVSTE FLANKENGEBER","angekommen");
   }else{
    s.Children.Add(T("PASSQUOTE · EINZELEREIGNISSE",12,Mint,true));Gap(s,4);
    s.Children.Add(Ring(m.complete_passes,m.failed_passes,Math.Max(0,m.total_passes-m.complete_passes-m.failed_passes),new[]{"Angekommen","Nicht angekommen","Nicht zugeordnet"}));Gap(s,12);
    if(k==3){s.Children.Add(T(m.within_pass_zone+" Pässe innerhalb derselben Zone (nicht als Pfeil gezeichnet)",11,Muted));Gap(s,8);}
    if(k==5||(k==1&&zoneKind!=0))Leaders(s,m.shot_leaders,"ABSCHLÜSSE · BESTE SPIELER","aufs Tor");
    else Leaders(s,m.pass_leaders,"AKTIVSTE PASSSPIELER","angekommen");
   }
   return s;
  }
  static string Val(double? n){return n.HasValue?n.Value.ToString("0.##",System.Globalization.CultureInfo.GetCultureInfo("de-DE")):"–";}
  void Leaders(StackPanel s,Leader[] rows,string title,string suffix) {
   s.Children.Add(T(title,11,Mint,true));Gap(s,5);
   if(rows.Length==0){s.Children.Add(T("Keine eindeutige Spielerzuordnung.",12,Muted));return;}
   int max=Math.Max(1,rows[0].total);
   foreach(var r in rows){
    var p=new Grid{Margin=new Thickness(0,4,0,3)};
    p.ColumnDefinitions.Add(new ColumnDefinition());p.ColumnDefinitions.Add(new ColumnDefinition{Width=GridLength.Auto});
    Add(p,T(r.name,13,Text,true),0);Add(p,T(r.good+" / "+r.total+" "+suffix,12,Muted),0,1);
    s.Children.Add(p);
    var bar=new ProgressBar{Minimum=0,Maximum=max,Value=r.total,Height=5,Foreground=Mint,Background=Line,BorderThickness=new Thickness(0)};
    s.Children.Add(bar);
   }
  }
  UIElement Ring(int a,int b,int c,string[] names){
   var ring=new Canvas{Width=120,Height=127};
   var row=new DockPanel();DockPanel.SetDock(ring,Dock.Left);row.Children.Add(ring);
   Oval(ring,12,12,96,96,null,Line,14);
   var counts=new[]{a,b,c};var palette=new[]{Mint,Sky,Gold};int all=a+b+c;
   double theta=-90;
   for(int i=0;i<3;i++){
    double ratio=all==0?0:(double)counts[i]/all;
    if(ratio>=.9999)Oval(ring,12,12,96,96,null,palette[i],14);
    else if(ratio>0){
     var fig=new PathFigure{StartPoint=CircleP(theta)};
     fig.Segments.Add(new ArcSegment(CircleP(theta+ratio*360),new Size(48,48),0,ratio>.5,SweepDirection.Clockwise,true));
     var path=new WpfPath{Data=new PathGeometry(new[]{fig}),Stroke=palette[i],StrokeThickness=14};ring.Children.Add(path);
    }
    theta+=ratio*360;
   }
   var center=T(all>0?(100d*a/all).ToString("0")+" %":"–",22,Text,true);
   center.Width=120;center.TextAlignment=TextAlignment.Center;Canvas.SetTop(center,45);ring.Children.Add(center);
   var legend=Stack();legend.VerticalAlignment=VerticalAlignment.Center;
   for(int i=0;i<3;i++){if(i==2&&counts[i]==0)continue;legend.Children.Add(T("●  "+names[i]+"  "+counts[i]+(all>0?"  ·  "+(100d*counts[i]/all).ToString("0.#")+" %":""),12,palette[i],true));Gap(legend,5);}
   if(all==0)legend.Children.Add(T("Keine Einzelereignisse belegt",11,Muted));
   row.Children.Add(legend);return row;
  }
  static Point CircleP(double v){var t=v*Math.PI/180;return new Point(60+48*Math.Cos(t),60+48*Math.Sin(t));}

  Canvas Field(MatchView m,int k,bool mini){
   var c=new Canvas{Width=660,Height=448,ClipToBounds=true,Background=C("#171229")};
   for(int i=0;i<10;i++)Rect(c,35+i*59,28,59,392,i%2==0?C("#222449"):C("#191E3E"),null,0);
   if(k==1||k==2){
    int nx=k==1?3:12,ny=k==1?3:18;
    int zoneMode=mini?0:zoneKind;
    var activeZones=zoneMode==1?m.shot_zones: m.zones;
    double peak=zoneMode==2?Math.Max(0.01,m.xg_zones.Max()):Math.Max(1,activeZones.Max());
    for(int x=0;x<nx;x++)for(int y=0;y<ny;y++){
      int i=y*nx+x;
      double v=k==1?(zoneMode==2?m.xg_zones[i]:activeZones[i])/peak:m.heat[i];
      var intensity=(byte)Math.Round(Math.Min(1,v)*206);
      var color=Color.FromArgb(intensity,(byte)(45+200*v),(byte)(135-43*v),(byte)(220-177*v));
      double px=35+y*590/ny,py=28+(nx-1-x)*392/nx;
      Rect(c,px,py,(double)590/ny+1,(double)392/nx+1,new SolidColorBrush(color),null,0);
      if(k==1&&m.located>0){
       Rect(c,px,py,590d/ny,392d/nx,null,C("#668591"),.8);
       string value=zoneMode==2?(m.shot_quality[i]>0?Val(m.xg_zones[i]):"–"):activeZones[i].ToString();
       var b=T(value+(mini?"":zoneMode==2?" xG":zoneMode==1?" Schüsse":" Aktionen"),mini?33:19,Text,true);
       Canvas.SetLeft(b,px+12);Canvas.SetTop(b,py+10);c.Children.Add(b);
      }
    }
   }
   var ink=C("#A2C0B0");
   Rect(c,35,28,590,392,null,ink,1.3);Seg(c,330,28,330,420,ink,1.2);Oval(c,284,178,92,92,null,ink,1.1);
   Rect(c,35,122,103,204,null,ink,1.1);Rect(c,522,122,103,204,null,ink,1.1);
   Rect(c,35,171,38,106,null,ink,1.1);Rect(c,587,171,38,106,null,ink,1.1);
   Rect(c,24,193,11,62,null,ink,1.2);Rect(c,625,193,11,62,null,ink,1.2);
   if((k==3||k==4)&&actorIndex>0&&showIndividual&&!mini){
    var selected=(k==3?m.pass_marks:m.cross_marks).Where(a=>markFilter==0||(markFilter==1&&a.completed==true)||(markFilter==2&&a.completed==false)).ToArray();
    foreach(var a in selected){
     Brush color=a.completed==true?Mint:a.completed==false?Coral:Muted;
     var tip=(a.minute.HasValue?a.minute+"′  ·  ":"")+a.label;
     DrawArrow(c,FieldPoint(a.start),FieldPoint(a.end),color,1.9,tip,true);
    }
    var caption=T(selected.Length+" exakte Wege  ·  Grün: angekommen  /  Koralle: nicht angekommen",11,Muted,true);
    Canvas.SetLeft(caption,206);Canvas.SetTop(caption,427);c.Children.Add(caption);
   }else if(k==3||k==4){
    var flows=k==3?m.passes:m.cross_routes;
    int cap=mini?5:9;
    foreach(var item in flows.Take(cap).Reverse()){
      var a=ZonePoint(item.a);var b=ZonePoint(item.b);
      DrawArrow(c,a,b,InkSeries[Array.IndexOf(flows,item)],2+Math.Min(7,Math.Sqrt(item.count)),item.count.ToString(),mini);
    }
   }else if(k==5&&m.plays.Length>0){
    var play=m.plays[Math.Min(playIndex,m.plays.Length-1)];
    for(int i=0;i<play.segments.Length;i++){
      var a=play.segments[i];DrawArrow(c,FieldPoint(a.start),FieldPoint(a.end),InkSeries[i%InkSeries.Length],5,(i+1).ToString(),false);
    }
    if(play.shot!=null){var p=FieldPoint(play.shot);Oval(c,p.X-6,p.Y-6,12,12,Coral,Text,1);}
   }
   if((k<=2&&m.located==0)||(k==3&&m.passes.Length==0)||(k==4&&m.cross_routes.Length==0)||(k==5&&m.plays.Length==0)){
    var blank=B(T(k==5?"Keine belegte Torfolge":"Keine verifizierten Koordinaten",17,Gold,true),Panel,9);
    Canvas.SetLeft(blank,177);Canvas.SetTop(blank,196);c.Children.Add(blank);
   }
   var dir=T("ANGRIFF  →",11,Mint,true);Canvas.SetLeft(dir,35);Canvas.SetTop(dir,426);c.Children.Add(dir);
   if(k==2){
    var scale=T("relative Dichte: kühl → warm",10,Muted);Canvas.SetLeft(scale,448);Canvas.SetTop(scale,428);c.Children.Add(scale);
   }
   return c;
  }
  static Point FieldPoint(double[] a){return new Point(35+(1-a[1])*590,28+(1-a[0])*392);}
  static Point ZonePoint(int id){return FieldPoint(new[]{((id%3)+.5)/3,((id/3)+.5)/3});}
  static void DrawArrow(Canvas c,Point a,Point b,Brush color,double weight,string text,bool mini){
    Vector delta=b-a;
    Point head=b;
    var fig=new PathFigure{StartPoint=a};
    if(delta.Length<2){
     head=new Point(a.X+12,a.Y-11);
     fig.Segments.Add(new BezierSegment(new Point(a.X-54,a.Y-52),new Point(a.X+55,a.Y-66),head,true));
     delta=new Vector(-34,27);
    }else{
     var bend=new Point((a.X+b.X)/2-delta.Y*.19,(a.Y+b.Y)/2+delta.X*.19);
     fig.Segments.Add(new QuadraticBezierSegment(bend,b,true));
     delta=b-bend;
    }
    delta.Normalize();
    var path=new WpfPath{Data=new PathGeometry(new[]{fig}),Stroke=color,StrokeThickness=weight,Opacity=weight<2?.53:.87,ToolTip=text,
       StrokeStartLineCap=PenLineCap.Round,StrokeEndLineCap=PenLineCap.Round};c.Children.Add(path);
    var side=new Vector(-delta.Y,delta.X);
    var arrow=new Polygon{Fill=color,ToolTip=text,Points=new PointCollection{head,head-delta*14+side*7,head-delta*14-side*7}};
    c.Children.Add(arrow);
    if(!mini){
      var mid=fig.Segments[0] is QuadraticBezierSegment?((QuadraticBezierSegment)fig.Segments[0]).Point1:new Point(a.X-19,a.Y-39);
      var badge=B(T(text,11,Text,true),Panel,10,3);Canvas.SetLeft(badge,mid.X-7);Canvas.SetTop(badge,mid.Y-9);c.Children.Add(badge);
    }
  }
  void TestHub(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

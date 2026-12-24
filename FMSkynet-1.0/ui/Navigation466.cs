using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
namespace Leo {
 public partial class Board {
  readonly Dictionary<string,bool> navOpen466=new Dictionary<string,bool>{{"data",true},{"data-general",true},{"data-off",false},{"data-def",false},{"analysis",true}};
  static bool AnalysisMode466(int k)=>new[]{8,9,12,15,16,18}.Contains(k);
  static string DataGroup466(int k)=>new[]{1,3,4,5,14,17,19}.Contains(k)?"data-off":k==20?"data-def":"data-general";
  void RevealNav466(int k){if(AnalysisMode466(k))navOpen466["analysis"]=true;else{navOpen466["data"]=true;navOpen466[DataGroup466(k)]=true;}}
  StackPanel Group466(StackPanel parent,string key,string title,bool active){
   if(!navOpen466.ContainsKey(key))navOpen466[key]=false;
   var body=Stack();body.Tag="NavBody:"+key;body.Margin=new Thickness(key.StartsWith("data-")?5:12,0,0,3);
   Button head=null;void Update(){head.Content=(navOpen466[key]?"▾  ":"▸  ")+title;body.Visibility=navOpen466[key]?Visibility.Visible:Visibility.Collapsed;}
   head=Btn(title,active,()=>{navOpen466[key]=!navOpen466[key];Update();});head.Tag="NavGroup:"+key;
   head.HorizontalContentAlignment=HorizontalAlignment.Left;head.Margin=new Thickness(0,0,0,5);head.Padding=new Thickness(8,8,2,8);
   parent.Children.Add(head);parent.Children.Add(body);Update();return body;
  }
  void NavItem466(StackPanel s,int k){var b=Btn(k==13?"Session-Archiv":Labels[k],IsEmbedded("sessionarchive53")&&sessionRequestedView53==k||hub&&mode==k,()=>OpenSessionArchive53(k));b.Tag="NavPage:"+k;b.HorizontalContentAlignment=HorizontalAlignment.Left;b.Margin=new Thickness(0,0,0,4);b.Padding=new Thickness(7,6,2,6);b.FontSize=12;s.Children.Add(b);}
  void BuildAnalysisNav466(StackPanel parent){
   var data=Group466(parent,"data","Data Center",hub&&!AnalysisMode466(mode)||IsEmbedded("combo467")||IsEmbedded("sessionarchive53"));
   var gen=Group466(data,"data-general","Allgemein",hub&&!AnalysisMode466(mode)&&DataGroup466(mode)=="data-general"||IsEmbedded("sessionarchive53"));
   foreach(var k in new[]{10,0,6,2,11,7,13})NavItem466(gen,k);
   var off=Group466(data,"data-off","Offensiv",hub&&DataGroup466(mode)=="data-off"||IsEmbedded("combo467"));foreach(var k in new[]{19,1,3,4,14,5,17})NavItem466(off,k);
   var combo=Btn("Kombinationslabor",IsEmbedded("combo467"),()=>OpenSessionArchive53(-1,OpenComboLab467,"Kombinationslabor"));combo.Tag="NavPage:combo";combo.Margin=new Thickness(0,0,0,5);combo.Padding=new Thickness(7,6,2,6);combo.FontSize=12;combo.HorizontalContentAlignment=HorizontalAlignment.Left;off.Children.Add(combo);
   var def=Group466(data,"data-def","Defensiv",hub&&mode==20);NavItem466(def,20);
   var ana=Group466(parent,"analysis","Analyse",hub&&AnalysisMode466(mode)||IsEmbedded("opponent465")||IsEmbedded("trio50")||IsEmbedded("duo50"));
   foreach(var k in new[]{16,18,12,15,8,9}){NavItem466(ana,k);if(k==8){var duoRank=Btn("Duo-Rangliste (Archiv)",IsEmbedded("duo50"),()=>OpenSessionArchive53(-1,OpenDuoArchive491,"Duo-Rangliste"));duoRank.Tag="NavPage:duoarchive";duoRank.Margin=new Thickness(0,0,0,5);duoRank.Padding=new Thickness(7,6,2,6);duoRank.FontSize=12;duoRank.HorizontalContentAlignment=HorizontalAlignment.Left;ana.Children.Add(duoRank);var trio=Btn("Trio-Labor",IsEmbedded("trio50"),()=>OpenSessionArchive53(-1,OpenTrioLab50,"Trio-Labor"));trio.Tag="NavPage:trio";trio.Margin=new Thickness(0,0,0,5);trio.Padding=new Thickness(7,6,2,6);trio.FontSize=12;trio.HorizontalContentAlignment=HorizontalAlignment.Left;ana.Children.Add(trio);}} var last=Btn("Last Game / Live",IsEmbedded("lastgame49"),()=>OpenSessionArchive53(-1,OpenLastGame49,"Last Game / Live"));last.Tag="NavPage:lastgame49";last.HorizontalContentAlignment=HorizontalAlignment.Left;ana.Children.Insert(0,last);var scenes=Btn("Szenen-Labor (Original)",false,OpenOriginalScene50);scenes.Tag="NavPage:scene50";scenes.HorizontalContentAlignment=HorizontalAlignment.Left;ana.Children.Insert(1,scenes); var mem=Btn("Gegnergedächtnis (historisch) / Reverse",IsEmbedded("oppmemory49"),OpenOpponentMemory49);mem.Tag="NavPage:oppmemory49";mem.HorizontalContentAlignment=HorizontalAlignment.Left;ana.Children.Insert(1,mem);
   var next=Btn("Nächster Gegner",IsEmbedded("opponent465"),OpenNextOpponent465);next.Tag="NavPage:next";next.Margin=new Thickness(0,0,0,5);next.Padding=new Thickness(7,6,2,6);next.FontSize=12;next.HorizontalContentAlignment=HorizontalAlignment.Left;ana.Children.Insert(2,next);
  }
  void OpenDuoArchive491(){navOpen466["analysis"]=true;CheckOfflineSnapshot();EndEmbedded();home=hub=training=roster=labOpen=false;embeddedPage="duo50";Build();}
  static string MetricCategory466(Metric m){if(m.title=="Luftduelle"||m.title=="Kopfbälle gewonnen")return "Defensiv";return m.focus=="Offensiv"?"Offensiv":m.focus=="Defensiv"?"Defensiv":"Allgemein";}
  static string LayerCategory466(int j)=>new[]{4,5,6,9,15}.Contains(j)?"Offensiv":new[]{7,8,10}.Contains(j)?"Defensiv":"Allgemein";
  static string ChartCategory466(string name)=>new[]{"Angriffstiefe","Abschlussqualität","Angriffsprofil"}.Contains(name)?"Offensiv":new[]{"Lufthoheit","Defensivduelle"}.Contains(name)?"Defensiv":"Allgemein";
  static string StatsCategory466(int k)=>k==19?"Offensiv":k==20?"Defensiv":"Allgemein";
  internal void TestNavigation466(){
   var nav=Stack();BuildAnalysisNav466(nav);
   IEnumerable<FrameworkElement> Walk(DependencyObject o){if(o is FrameworkElement f)yield return f;foreach(var n in LogicalTreeHelper.GetChildren(o).OfType<DependencyObject>())foreach(var e in Walk(n))yield return e;}
   var all=Walk(nav).ToArray();var pages=all.OfType<Button>().Where(b=>b.Tag is string t&&t.StartsWith("NavPage:")).ToArray();
   if(pages.Length!=28||pages.Select(b=>b.Tag.ToString()).Distinct().Count()!=pages.Length)throw new IOException("Navigation fehlt oder doppelt: "+pages.Length);
   var group=all.OfType<Button>().Single(b=>Equals(b.Tag,"NavGroup:data-off"));var body=all.Single(b=>Equals(b.Tag,"NavBody:data-off"));var old=body.Visibility;
   group.RaiseEvent(new RoutedEventArgs(Button.ClickEvent));if(body.Visibility==old)throw new IOException("Submenü lässt sich nicht einklappen.");group.RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
   LoadHub();var save=mode;try{foreach(var k in new[]{10,19,20,16,18,13}){mode=k;var view=HubBody();if(Walk(view).OfType<WrapPanel>().Any(x=>Equals(x.Tag,"old-hub-navigation")))throw new IOException("Alte Navigation sichtbar");if(view==null)throw new IOException("Statistikseite fehlt");}}finally{mode=save;}
   if(MetricCategory466(new Metric{title="Kopfbälle gewonnen",focus="Neutral"})!="Defensiv"||MetricCategory466(new Metric{title="Ballbesitz %",focus="Neutral"})!="Allgemein")throw new IOException("Statistiksortierung falsch");
   File.WriteAllText(Path.Combine(Start.AppRoot,"Navigation-4.6.6-Test.txt"),"OK: 21 Data-/Analyseansichten + Gegner, eindeutige Routen, Gruppen einklappbar, Statistikseiten und Archiv.");
  }
 }
}

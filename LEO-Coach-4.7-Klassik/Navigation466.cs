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
  void NavItem466(StackPanel s,int k){var b=Btn(Labels[k],hub&&mode==k,()=>Insights(k));b.Tag="NavPage:"+k;b.HorizontalContentAlignment=HorizontalAlignment.Left;b.Margin=new Thickness(0,0,0,4);b.Padding=new Thickness(7,6,2,6);b.FontSize=12;s.Children.Add(b);}
  void BuildAnalysisNav466(StackPanel parent){
   var data=Group466(parent,"data","Data Center",hub&&!AnalysisMode466(mode)||IsEmbedded("combo467"));
   var gen=Group466(data,"data-general","Allgemein",hub&&!AnalysisMode466(mode)&&DataGroup466(mode)=="data-general");
   foreach(var k in new[]{10,0,6,2,11,7,13})NavItem466(gen,k);
   var off=Group466(data,"data-off","Offensiv",hub&&DataGroup466(mode)=="data-off"||IsEmbedded("combo467"));foreach(var k in new[]{19,1,3,4,14,5,17})NavItem466(off,k);
   var combo=Btn("Kombinationslabor",IsEmbedded("combo467"),OpenComboLab467);combo.Tag="NavPage:combo";combo.Margin=new Thickness(0,0,0,5);combo.Padding=new Thickness(7,6,2,6);combo.FontSize=12;combo.HorizontalContentAlignment=HorizontalAlignment.Left;off.Children.Add(combo);
   var def=Group466(data,"data-def","Defensiv",hub&&mode==20);NavItem466(def,20);
   var ana=Group466(parent,"analysis","Analyse",hub&&AnalysisMode466(mode)||IsEmbedded("opponent465"));
   foreach(var k in new[]{16,18,12,15,8,9})NavItem466(ana,k);
   var next=Btn("Nächster Gegner",IsEmbedded("opponent465"),OpenNextOpponent465);next.Tag="NavPage:next";next.Margin=new Thickness(0,0,0,5);next.Padding=new Thickness(7,6,2,6);next.FontSize=12;next.HorizontalContentAlignment=HorizontalAlignment.Left;ana.Children.Insert(2,next);
  }
  static string MetricCategory466(Metric m){if(m.title=="Luftduelle"||m.title=="Kopfbälle gewonnen")return "Defensiv";return m.focus=="Offensiv"?"Offensiv":m.focus=="Defensiv"?"Defensiv":"Allgemein";}
  static string LayerCategory466(int j)=>new[]{4,5,6,9,15}.Contains(j)?"Offensiv":new[]{7,8,10}.Contains(j)?"Defensiv":"Allgemein";
  static string ChartCategory466(string name)=>new[]{"Angriffstiefe","Abschlussqualität","Angriffsprofil"}.Contains(name)?"Offensiv":new[]{"Lufthoheit","Defensivduelle"}.Contains(name)?"Defensiv":"Allgemein";
  static string StatsCategory466(int k)=>k==19?"Offensiv":k==20?"Defensiv":"Allgemein";
  internal void TestNavigation466(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

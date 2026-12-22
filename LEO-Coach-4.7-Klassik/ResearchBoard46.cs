using System;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Runtime.Serialization;
using System.Linq;
namespace Leo{
 [DataContract] public class ResearchSource46{[DataMember] public string id,title,patch,protocol,url,limits;}
 [DataContract] public class ResearchUncertainty46{[DataMember] public int n_intervals_overlapping_top;[DataMember] public double median_home_minus_away_p38;}
 [DataContract] public class ResearchTactic46{
 [DataMember] public string id,title,weakest_opponent_group;
 [DataMember] public int n,rank;
 [DataMember] public double p38,unten38,oben38,heim38,auswaerts38,elite38,top38,mid38,bottom38,worst_group_p38,worst_venue_p38,home_minus_away_p38;
 }
 [DataContract] public class ResearchReply46{
 [DataMember] public string status,objective,limit;
 [DataMember] public ResearchSource46 source;
 [DataMember] public ResearchUncertainty46 uncertainty;
 [DataMember] public ResearchTactic46[] shortlist;
 }
 public partial class Board{
  static string ResearchMode46(int series,int objective)=> (series==0?"v5":"v4")+"-"+new[]{"balanced","group","venue"}[Math.Max(0,Math.Min(2,objective))];
  static ResearchReply46 LoadResearch46(int series,int objective)=>Read44<ResearchReply46>("research_ui46.py",ResearchMode46(series,objective),null,12000);
  UIElement ResearchPanel46(){
   var p=Stack();p.Children.Add(T("FORSCHUNG / CPU",15,Mint,true));Gap(p,8);
   p.Children.Add(T("Externe Simulationen getrennt von deinem Save. Keine automatisch übernommene Taktik oder Engine-Regel.",13,Muted));
   var controls=new WrapPanel();
   var series=new ComboBox{ItemsSource=new[]{"V5 · FM27 27.2.1","V4 · FM27 27.2.0"},SelectedIndex=0,Width=190,Margin=new Thickness(0,0,9,0)};
   var goal=new ComboBox{ItemsSource=new[]{"Durchschnitt","Robust gegen Gegnerstärke","Robust Heim/Auswärts"},SelectedIndex=0,Width=240};
   controls.Children.Add(series);controls.Children.Add(goal);p.Children.Add(controls);Gap(p,8);
   var data=Stack();p.Children.Add(data);
   void Render(){
    data.Children.Clear();
    try{
     var r=LoadResearch46(series.SelectedIndex,goal.SelectedIndex);
     if(r==null||r.shortlist==null||r.source==null)throw new IOException("Keine Forschungsserie.");
     data.Children.Add(T(r.status+" · "+r.source.patch,12,Gold,true));
     data.Children.Add(T(r.source.protocol,12,Muted));Gap(data,8);
     data.Children.Add(T("Punkterang und Unsicherheitsbereich",19,Text,true));
     if(r.uncertainty!=null)data.Children.Add(T(r.uncertainty.n_intervals_overlapping_top+" Profile überlappen das Intervall des Spitzenprofils. Kein Signifikanztest.",12,Gold));
     foreach(var q in r.shortlist){
      var card=Stack();card.Children.Add(T(q.title,16,Text,true));
      card.Children.Add(T(q.p38.ToString("0.00")+" Pkt/38 · Intervall "+q.unten38.ToString("0.00")+"–"+q.oben38.ToString("0.00")+" · "+q.n.ToString("N0")+" Simulationen",12,Muted));
      var l=new WrapPanel();
      foreach(var kv in new[]{Tuple.Create("Elite",q.elite38),Tuple.Create("Top",q.top38),Tuple.Create("Mid",q.mid38),Tuple.Create("Bottom",q.bottom38),Tuple.Create("Heim",q.heim38),Tuple.Create("Auswärts",q.auswaerts38)}){
       var x=Stack();x.MinWidth=84;x.Children.Add(T(kv.Item1,11,Muted));x.Children.Add(T(kv.Item2.ToString("0.0"),16,Mint,true));l.Children.Add(x);
      }
      card.Children.Add(l);card.Children.Add(T("Schwächste Gegnergruppe "+q.worst_group_p38.ToString("0.00")+" · Schwächster Spielort "+q.worst_venue_p38.ToString("0.00"),12,Gold));data.Children.Add(B(card,Panel));Gap(data,8);
     }
     data.Children.Add(T(r.limit,12,Muted));data.Children.Add(T(r.source.url,11,Muted));
    }catch(Exception e){data.Children.Add(T("Forschungsdaten nicht verfügbar: "+e.Message,12,Gold));}
   }
   series.SelectionChanged+=(o,e)=>Render();goal.SelectionChanged+=(o,e)=>Render();Render();return ScrollLeo(p);
  }
  internal void TestResearch46(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

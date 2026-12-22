using System;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace Leo {
 [DataContract] public class NextOpponentReq465 {
  [DataMember] public string revision,fixture_day,opponent;
  [DataMember] public int tactic_index=-1;
  [DataMember] public int? competition_id;
  [DataMember] public bool? home;
 }
 public partial class Board {
  void OpenNextOpponent465(){navOpen466["analysis"]=true;CheckOfflineSnapshot();EndEmbedded();home=hub=training=roster=labOpen=false;embeddedPage="opponent465";Build();}
  static TeamCompassReply46 ReadNextOpponent465(NextOpponentReq465 req){
   using(var m=new MemoryStream()){
    new DataContractJsonSerializer(typeof(NextOpponentReq465)).WriteObject(m,req);
    return Read44<TeamCompassReply46>("next_opponent465.py","next",m.ToArray(),45000);
   }
  }
  UIElement NextOpponentPanel465(bool pinned=false){
   var root=Stack();root.Children.Add(T("MATCHDAY  /  GEGNERANALYSE",13,Mint,true));Gap(root,6);
   root.Children.Add(T("Nächster Gegner",30,Text,true));
   root.Children.Add(T("Taktische Matchups, Handlungsideen und Risiken. CPU-berechnet; kein LLM, keine automatische FM-Änderung.",13,Muted));Gap(root,8);
   var schedule=(model.club_info?.future??Array.Empty<WolkeFixture>()).Where(f=>f!=null&&String.CompareOrdinal(f.day,model.day)>=0&&!String.IsNullOrEmpty(f.name)).OrderBy(f=>f.day).ThenBy(f=>f.name).ThenBy(f=>f.competition_id).ToArray();
   var options=new WrapPanel();options.Margin=new Thickness(0,0,0,7);root.Children.Add(options);
   var fi=DarkSelect(345,schedule.Length==0?new[]{"Kein zukünftiger Termin belegt"}:schedule.Select(f=>f.day+" | "+f.name+" | "+(f.neutral==true?"N":f.home?"H":"A")).ToArray(),0);
   var tac=DarkSelect(360,new[]{"Startelf / natürliche Positionen"}.Concat(model.tactics.Select(x=>x.name)).ToArray(),marked>=0&&marked<model.tactics.Length?marked+1:0);
   options.Children.Add(fi);options.Children.Add(tac);
   var panel=Stack();root.Children.Add(panel);
   int generation=0;string revision=model.revision;
   async void Load(){
    int token=++generation;var r=new NextOpponentReq465{revision=revision,tactic_index=tac.SelectedIndex-1};
    if(schedule.Length>0&&fi.SelectedIndex>=0){var f=schedule[fi.SelectedIndex];r.fixture_day=f.day;r.opponent=f.name;r.competition_id=f.competition_id;r.home=f.home;}
    panel.Children.Clear();Note(panel,"MATCHPLAN","Vergleiche Spielerprofile und historische Belege ...",Sky);
    try{
     var data=await Task.Run(()=>ReadNextOpponent465(r));if(token!=generation)return;
     panel.Children.Clear();
     if(data==null||data.error!=null||data.schema!="leo.compass.ui.v1"||data.revision!=revision||model.revision!=revision){Note(panel,"DATENSTAND",data?.error??"Bitte Gegnerseite nach aktualisiertem Save neu öffnen.",Gold);return;}
     panel.Children.Add(T(data.title,23,Text,true));panel.Children.Add(T("Spielerattribute: "+data.day,12,Muted));Gap(panel,8);
     Note(panel,"EINORDNUNG",data.note,Gold);Gap(panel,7);
     foreach(var s in data.sections??Array.Empty<TeamCompassSection46>()){
      var box=Stack();box.Children.Add(T(s.title,17,Mint,true));
      var cards=new WrapPanel();foreach(var row in s.rows??Array.Empty<TeamCompassRow46>())cards.Children.Add(TeamCompassCard46(row));
      if(!String.IsNullOrEmpty(s.action)){
       var compare=new Grid();
       compare.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(1,GridUnitType.Star),MinWidth=220});
       compare.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(310),MinWidth=260});
       compare.Children.Add(cards);
       var summary=Stack();
       var status=s.status??"";
       var color=status.Contains("VORTEIL")?Mint:status.Contains("NACHTEIL")?Coral:Gold;
       summary.Children.Add(T("TRAINERFAZIT",11,color,true));
       Gap(summary,6);
       var badge=T(status.Replace("MOEGLICHER","MÖGLICHER"),10,color,true);badge.TextWrapping=TextWrapping.Wrap;summary.Children.Add(badge);Gap(summary,6);
       var action=T(s.action,17,Text,true);action.TextWrapping=TextWrapping.Wrap;summary.Children.Add(action);Gap(summary,8);
       var reason=T("WARUM: "+s.reason,12,Muted);reason.TextWrapping=TextWrapping.Wrap;summary.Children.Add(reason);Gap(summary,8);
       var risk=T("BEACHTEN: "+s.risk,12,Gold);risk.TextWrapping=TextWrapping.Wrap;summary.Children.Add(risk);
       var conclusion=B(summary,Panel,13,12);conclusion.Tag="opponent-conclusion";conclusion.BorderBrush=color;conclusion.BorderThickness=new Thickness(2,0,0,0);conclusion.Margin=new Thickness(12,0,0,6);Grid.SetColumn(conclusion,1);compare.Children.Add(conclusion);
       box.Children.Add(compare);
      }else{
       var note=T(s.note??"",13,Muted);note.TextWrapping=TextWrapping.Wrap;box.Children.Add(note);Gap(box,5);box.Children.Add(cards);
      }
      var block=B(box,C("#182436"),12,12);block.Margin=new Thickness(0,0,0,9);panel.Children.Add(block);
     }
    }catch(Exception e){if(token==generation){panel.Children.Clear();Note(panel,"MATCHPLAN NICHT VERFÜGBAR",e.Message,Gold);}}
   }
   options.Children.Add(Btn("Matchplan berechnen",true,Load));if(!pinned)options.Children.Add(Btn("Anpinnen",false,()=>Pin("Nächster Gegner",()=>NextOpponentPanel465(true))));
   bool loaded=false;root.Loaded+=(o,e)=>{if(!loaded){loaded=true;Load();}};
   fi.SelectionChanged+=(o,e)=>{if(loaded)Load();};tac.SelectionChanged+=(o,e)=>{if(loaded)Load();};
   return ScrollLeo(root);
  }
  internal void TestNextOpponent465(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

using System;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace Leo{
 [DataContract] public class TeamCompassRequest46{
  [DataMember] public string revision,phase="ob",position="";
  [DataMember] public int tactic_index=-1,uid,other,match_id;
 }
 [DataContract] public class TeamCompassRow46{
  [DataMember] public string label,value,detail;
  [DataMember] public double? score;
 }
 [DataContract] public class TeamCompassSection46{
  [DataMember] public string title,note,action,status,reason,risk;
  [DataMember] public TeamCompassRow46[] rows;
 }
 [DataContract] public class TeamCompassReply46{
  [DataMember] public string schema,revision,day,title,note,error;
  [DataMember] public TeamCompassSection46[] sections;
  [DataMember] public string[] alternatives;
 }
 public partial class Board{
  static TeamCompassReply46 ReadTeamCompass46(string kind,TeamCompassRequest46 req){
   using(var m=new MemoryStream()){
    new DataContractJsonSerializer(typeof(TeamCompassRequest46)).WriteObject(m,req);
    return Read44<TeamCompassReply46>("team_compass_ui46.py",kind,m.ToArray(),45000);
   }
  }
  UIElement TeamCompassCard46(TeamCompassRow46 row){
   var p=Stack();
   p.Children.Add(T(row.label,12,Muted,true));
   var color=row.score.HasValue?(row.score>=70?Mint:row.score>=55?Sky:Gold):Text;
   if(row.score.HasValue){
    var g=new Grid{Width=64,Height=64,HorizontalAlignment=HorizontalAlignment.Center,Margin=new Thickness(0,4,0,4)};
    g.Children.Add(new System.Windows.Shapes.Ellipse{Stroke=Line,StrokeThickness=4,Margin=new Thickness(4)});
    var val=Math.Max(0,Math.Min(99.99,row.score.Value));
    double rad=27.5,ang=Math.PI*2*val/100;
    if(val>0){
     var geom=new StreamGeometry();
     using(var c=geom.Open()){c.BeginFigure(new Point(32,32-rad),false,false);c.ArcTo(new Point(32+rad*Math.Sin(ang),32-rad*Math.Cos(ang)),new Size(rad,rad),0,ang>Math.PI,SweepDirection.Clockwise,true,false);}
     g.Children.Add(new System.Windows.Shapes.Path{Data=geom,Stroke=color,StrokeThickness=4});
    }
    var t=T(row.value,16,color,true);t.HorizontalAlignment=HorizontalAlignment.Center;t.VerticalAlignment=VerticalAlignment.Center;g.Children.Add(t);p.Children.Add(g);
   }else p.Children.Add(T(row.value??"—",15,color,true));
   p.Children.Add(T(row.detail??"",11,Muted));
   var b=B(p,Panel,9,10);b.Width=row.score.HasValue?148:185;b.Margin=new Thickness(0,0,7,6);return b;
  }
  UIElement CompassPanel46(string kind,TeamCompassRequest46 req,string observed=null){
   var p=Stack();p.Children.Add(T("LEO  /  FACHLOGIK & KOMPASSE",13,Mint,true));Gap(p,7);
   p.Children.Add(T("Berechnete Fähigkeiten, belegte Leistung und Hypothesen bleiben getrennt.",13,Muted));
   if(observed!=null)Note(p,"DOKUMENTIERTE PASSVERBINDUNG",observed,Sky);
   var controls=new WrapPanel();controls.Margin=new Thickness(0,8,0,8);
   p.Children.Add(controls);
   ComboBox tacticBox=null,phaseBox=null,posBox=null;
   if(kind=="team"){
    tacticBox=DarkSelect(340,new[]{"Gesamte Startelf · keine Taktik"}.Concat(model.tactics.Select(x=>x.name)).ToArray(),req.tactic_index+1);
    phaseBox=DarkSelect(150,new[]{"Ohne Ball","Mit Ball"},0);
    controls.Children.Add(tacticBox);controls.Children.Add(phaseBox);
   }
   if(kind=="player"){
    posBox=DarkSelect(220,new[]{"Automatisch (nur eindeutig)"},0);
    controls.Children.Add(posBox);
   }
   var host=Stack();p.Children.Add(host);
   int token=0;
   async void Load(){
    int run=++token;
    req.tactic_index=tacticBox==null?-1:tacticBox.SelectedIndex-1;
    req.phase=phaseBox?.SelectedIndex==1?"mb":"ob";
    req.position=(posBox!=null&&posBox.SelectedIndex>0)?posBox.SelectedItem.ToString():"";
    var copy=new TeamCompassRequest46{revision=req.revision,tactic_index=req.tactic_index,phase=req.phase,position=req.position,uid=req.uid,other=req.other,match_id=req.match_id};
    host.Children.Clear();host.Children.Add(T("CPU prüft lokal die eindeutigen Quellen …",13,Muted));
    try{
     var r=await Task.Run(()=>ReadTeamCompass46(kind,copy));
     if(run!=token)return;
     host.Children.Clear();
     if(r==null||r.error!=null||r.schema!="leo.compass.ui.v1"||r.revision!=req.revision||model.revision!=req.revision){Note(host,"KOMPASS",r?.error??"Datenstand gewechselt.",Gold);return;}
     host.Children.Add(T(r.title,24,Text,true));host.Children.Add(T("Attributstand "+r.day,12,Muted));Gap(host,7);
     if(posBox!=null&&posBox.Items.Count<=1&&r.alternatives?.Length>1){posBox.ItemsSource=new[]{"Natürliches Positionsprofil auswählen"}.Concat(r.alternatives).ToArray();posBox.SelectedIndex=0;}
     foreach(var s in r.sections??Array.Empty<TeamCompassSection46>()){
      host.Children.Add(T(s.title,15,Mint,true));if(!String.IsNullOrEmpty(s.note))host.Children.Add(T(s.note,12,Muted));
      var cards=new WrapPanel();foreach(var row in s.rows??Array.Empty<TeamCompassRow46>())cards.Children.Add(TeamCompassCard46(row));
      host.Children.Add(cards);Gap(host,9);
     }
     Note(host,"BELEGLOGIK",r.note,Gold);
    }catch(Exception e){if(run==token){host.Children.Clear();Note(host,"KOMPASS NICHT VERFÜGBAR",e.Message,Gold);}}
   }
   controls.Children.Add(Btn("Berechnen",true,Load));
   bool loaded=false;p.Loaded+=(o,e)=>{if(!loaded){loaded=true;Load();}};
   return ScrollLeo(p);
  }
  void OpenTeamCompass46(int chosen=-1)=>Pin("Mannschafts- & Bereichskompass",()=>CompassPanel46("team",new TeamCompassRequest46{revision=model.revision,tactic_index=chosen}));
  void OpenOpponentCompass46(int mid){if(mid>0)Pin("Gegnerkompass · Spiel "+mid,()=>CompassPanel46("opponent",new TeamCompassRequest46{revision=model.revision,match_id=mid}));}
  void OpenDuoCompass46(int a,int b,string observed=null){if(a>0&&b>0&&a!=b)Pin("Duo-Kompass",()=>CompassPanel46("duo",new TeamCompassRequest46{revision=model.revision,uid=a,other=b},observed));}
  void OpenSollCompass46(int uid){if(uid>0)Pin("Soll-Ist-Kompass",()=>CompassPanel46("player",new TeamCompassRequest46{revision=model.revision,uid=uid}));}
  internal void TestTeamCompass46(){
   var team=ReadTeamCompass46("team",new TeamCompassRequest46{revision=model.revision,tactic_index=0,phase="ob"});
   if(team?.error!=null||team?.sections?.Length<5||team.sections[0].rows.Length<8||!team.sections.Any(x=>x.title.Contains("Restverteidigung")))throw new IOException("Mannschafts-/Bereichskompass fehlt.");
   LoadHub();var m=(matches??Array.Empty<MatchView>()).FirstOrDefault(x=>x.match_id>0&&x.events?.Length>0);
   if(m==null)throw new IOException("Keine Match-ID für Gegnerkompass.");
   var opp=ReadTeamCompass46("opponent",new TeamCompassRequest46{revision=model.revision,match_id=m.match_id});
   if(opp?.error!=null||opp?.sections?.Length<1)throw new IOException("Gegnerkompass fehlt.");
   var duo=ReadTeamCompass46("duo",new TeamCompassRequest46{revision=model.revision,uid=model.xi_uid[1],other=model.xi_uid[2]});
   if(duo?.error!=null||duo?.sections?.Length!=2)throw new IOException("Duo-Kompass fehlt.");
   var uid=model.xi_uid.Skip(1).FirstOrDefault(u=>u>0);
   if(uid<=0)throw new IOException("Keine belegte Spieler-ID für Soll-Ist-Kompass.");
   var player=ReadTeamCompass46("player",new TeamCompassRequest46{revision=model.revision,uid=uid});
   if(player!=null&&player.error==null&&player.alternatives?.Length>1)player=ReadTeamCompass46("player",new TeamCompassRequest46{revision=model.revision,uid=uid,position=player.alternatives[0]});
   if(player==null||player.error!=null||player.schema!="leo.compass.ui.v1"||player.revision!=model.revision||player.day!=team.day||player.sections==null)throw new IOException("Spieler-Soll-Ist-Kompass nicht im bestätigten Datenstand.");
   var ability=player.sections.SingleOrDefault(x=>x.status=="ATTRIBUTE_ONLY");
   if(ability?.rows==null||ability.rows.Count(x=>x.score.HasValue&&x.score.Value>=0&&x.score.Value<=100)<3)throw new IOException("Belegte Attributachsen des Spielers fehlen.");
   var comparison=player.sections.SingleOrDefault(x=>x.status=="COMPARABLE"||x.status=="NO_COMPARABLE_SAMPLE");
   if(comparison?.rows==null||String.IsNullOrWhiteSpace(comparison.note)||((comparison.status=="COMPARABLE")!=(comparison.rows.Length>0)))throw new IOException("Soll-Ist-Vergleich meldet die Liga-Stichprobe nicht korrekt.");
   var actual=player.sections.SingleOrDefault(x=>x.status=="DATED_CLUB_OBSERVATION");
   if(actual?.rows==null||!actual.rows.Any(x=>x.label=="Minuten"&&x.detail==team.day))throw new IOException("Datierte Vereinsleistung des bestätigten Spielers fehlt.");
   var card=TeamCompassCard46(team.sections[0].rows[0]);if(card==null)throw new IOException("Kompasskarte fehlt.");
   var panel=CompassPanel46("team",new TeamCompassRequest46{revision=model.revision,tactic_index=0});
   var window=new Window{Content=panel,Width=1240,Height=780,Left=-4000,Top=-3000,ShowActivated=false,ShowInTaskbar=false,Opacity=0};
   try{
    window.Show();
    PumpUntil(()=>AstraChildren((DependencyObject)panel).OfType<TextBlock>().Any(x=>x.Text.Contains("Nominelle Restverteidigung")));
   }finally{window.Close();}
  }
 }
}

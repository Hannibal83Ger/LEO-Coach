using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Collections.Generic;

namespace Leo{
 public partial class Board{
  UIElement GoalsReport42(MatchView match,int initRange=0,int initKind=0,bool full=false){
   var s=Stack();s.Children.Add(WolkeText("DATA CENTER  /  TORE, VORLAGEN & SCHUSSRÄUME",14,WolkeMint(),true));
   s.Children.Add(WolkeText("Wo Tore entstehen",32,WolkeInk(),true));Gap(s,8);
   var ctl=new WrapPanel();
   var range=DarkSelect(225,new[]{"Diese Partie","Letzte 5 Partien","Bis zu 50 Partien"},initRange);
   var what=DarkSelect(210,new[]{"Tore","Vorlagen","Schussbereiche","Spielpositionen"},initKind);
   ctl.Children.Add(range);ctl.Children.Add(what);ctl.Children.Add(Btn("Kombinationslabor",false,OpenComboLab467));
   if(!full)ctl.Children.Add(Btn("Vollbild & Anpinnen",false,()=>Max42("Tore & Vorlagen · "+match.name,()=>GoalsReport42(match,range.SelectedIndex,what.SelectedIndex,true))));
   s.Children.Add(ctl);Gap(s,12);
   var host=Stack();s.Children.Add(host);
   void Draw(){
    host.Children.Clear();
    var n=range.SelectedIndex==2?50:range.SelectedIndex==1?5:1;
    var list=n==1?new[]{match}:matches.Where(z=>String.CompareOrdinal(z.day,match.day)<=0)
        .OrderByDescending(z=>z.day).ThenBy(z=>z==match?0:1).Take(n).ToArray();
    var mode=Math.Max(0,what.SelectedIndex);
    var grid=SplitLeo(1,-14,1);host.Children.Add(grid);
    UIElement Side(bool against){
     var tone=against?Coral:Mint;var t=Stack();var statement=against?"GEGNER  /  ZUGELASSEN":model.club.ToUpperInvariant()+"  /  EIGENE AKTIONEN";
     t.Children.Add(WolkeText(statement,12,tone,true));Gap(t,4);
     var shotRows=list.SelectMany(q=>Events42(q,against).Where(z=>z.kind=="Schuss")).ToArray();
     var shotsAvailable=list.Count(q=>(against?q.evidence42?.other?.coverage?.shots:q.evidence42?.own?.coverage?.shots).HasValue);
     var scenarios=list.Select(q=>new{game=q,seq=Sequences42(q,against)}).ToArray();
     var seasonGoals=list.Sum(q=>against?q.ga:q.gf);
     var goals=shotRows.Where(z=>z.goal).ToArray();
     var assist=scenarios.SelectMany(q=>q.seq.Where(z=>z.shot?.goal==true&&z.assist!=null)
        .GroupBy(z=>z.shot.event_id).Where(g=>g.Key.HasValue&&g.Count()==1).Select(g=>g.First().assist)).ToArray();
     var selected=mode==0?goals:mode==1?assist:mode==2?shotRows:Array.Empty<ActionRow>();
     string header=mode==0?seasonGoals+" Tore laut Ergebnis":mode==1?assist.Length+" belegte Torvorlagen":mode==2?shotRows.Length+" archivierte Abschlüsse":"Positionen im Spielbericht";
     t.Children.Add(WolkeText(header,25,WolkeInk(),true));Gap(t,6);
     if(mode==3){
      var positions=against?Array.Empty<PlayerCard>():list.SelectMany(q=>q.players??Array.Empty<PlayerCard>()).Where(p=>!String.IsNullOrWhiteSpace(p.position)).ToArray();
      if(positions.Length==0)Note(t,"Positionen nicht belegt","Keine gesicherte Positionszuordnung für diese Seite im gewählten Bericht.",Gold);
      else{
       Note(t,"POSITIONEN",list.Count(q=>q.players?.Any(p=>!String.IsNullOrWhiteSpace(p.position))==true)+" von "+list.Length+" Spielen mit Positionsangaben. Keine aus Ereignissen erfundenen Formationen.",tone);
       foreach(var group in positions.GroupBy(z=>z.position).OrderByDescending(z=>z.Count()))
        Note(t,group.Key,group.Count()+" Einsätze · "+String.Join(", ",group.Select(z=>z.name).Distinct().Take(8)),tone);
      }
      return WolkeCard(t,14);
     }
     int located=selected.Count(q=>Spot42(q.start));
     string coverage=mode==1?scenarios.Count(q=>q.seq.Any(z=>z.shot?.goal==true&&z.assist!=null))+" / "+list.Length+" Spiele mit belegter Torvorlage":
       shotsAvailable+" / "+list.Length+" Spiele mit archivierten Schussdaten";
     Note(t,"DATENDECKUNG",coverage+" · "+located+" von "+selected.Length+" Ereignissen verortet. "+
      (mode==0?goals.Length+" von "+seasonGoals+" Ergebnis-Toren als Einzelereignis.":""),tone);
     if(located>0){
      var view=new Viewbox{Height=240,Child=ScoringZones42(match,selected,mode==2,tone)};
      t.Children.Add(view);t.SizeChanged+=(o,e)=>{if(e.WidthChanged)view.Height=Math.Max(190,Math.Min(full?555:465,e.NewSize.Width*.48));};
     }
     else Note(t,"Keine Zonenkarte","Keine passenden Koordinaten für diese Auswahl.",Gold);
     if(mode==0||mode==2){
      var known=selected.Where(q=>!String.IsNullOrWhiteSpace(q.subtype)).GroupBy(q=>q.subtype).OrderByDescending(q=>q.Count()).ToArray();
      var contact=known.Length>0?String.Join(" · ",known.Select(q=>q.Key+" "+q.Count())):"Keine Abschlussart verifiziert";
      var val=selected.Where(q=>q.xg.HasValue).ToArray();
      Note(t,mode==0?"ABSCHLUSSARTEN":"KONTAKT & CHANCENQUALITÄT",contact+" · "+(selected.Length-known.Sum(q=>q.Count()))+" ohne Typ"+
        (mode==2&&val.Length>0?"\n"+val.Sum(q=>q.xg.Value).ToString("0.00")+" xG aus "+val.Length+" Schüssen mit xG.":""),tone);
     }else{
      var kinds=assist.GroupBy(q=>String.IsNullOrWhiteSpace(q.restart)||q.restart=="Offenes Spiel"?q.kind:q.restart).OrderByDescending(q=>q.Count());
      if(assist.Length>0)Note(t,"VORLAGENARTEN",String.Join(" · ",kinds.Select(q=>q.Key+" "+q.Count()))+
        "\nKurzpass oder langer Ball nur bei belegtem Typ, nicht aus geschätzter Flugbahn.",tone);
     }
     if(mode==0&&goals.Any(q=>q.minute.HasValue)){
      t.Children.Add(new Viewbox{Height=104,Child=GoalTimes42(goals,tone)});
      var nknown=goals.Count(q=>q.minute.HasValue);
      t.Children.Add(WolkeText(nknown+" Torzeiten · pro 15 Minuten, 90+ separat · "+(goals.Length-nknown)+" Minutenangaben offen",12,WolkeDim()));
     }
     if(mode==1||mode==2){
      Gap(t,8);t.Children.Add(Btn("Szenen dieser Partie",false,()=>Max42("Abschlussfolgen · "+match.name,()=>SequenceScreen42(match,against))));
     }
     return WolkeCard(t,14);
    }
    Add(grid,Side(false),0);Add(grid,Side(true),0,2);
    Gap(host,8);
    if(mode==2&&(match.timeline_own?.Length>0||match.timeline_other?.Length>0)){
     host.Children.Add(WolkeText("KUMULIERTES xG  /  NUR DIE AUSGEWÄHLTE PARTIE",13,WolkeMint(),true));
     host.Children.Add(new Viewbox{MaxHeight=255,Child=XgCurve(match)});
    }
   }
   range.SelectionChanged+=(o,e)=>Draw();what.SelectionChanged+=(o,e)=>Draw();Draw();return ScrollLeo(s);
  }

  Canvas ScoringZones42(MatchView m,ActionRow[] rows,bool xg,Brush tone){
   var c=Field(m,6,false);
   var selected=rows.Where(q=>Spot42(q.start)).ToArray();
   double[] depth={0,5.5/105,16.5/105,1d/3,.5,1};
   var w=new[]{0.0, .20, .40,.60,.80,1.0};
   var piles=new List<(double x,double y,double width,double height,ActionRow[] rows)>();
   for(int a=0;a<depth.Length-1;a++)for(int b=0;b<w.Length-1;b++){
    var chunk=selected.Where(q=>q.start[1]>=depth[a]&&(q.start[1]<depth[a+1]||a==depth.Length-2&&q.start[1]==1)&&
       q.start[0]>=w[b]&&(q.start[0]<w[b+1]||b==w.Length-2&&q.start[0]==1)).ToArray();
    var tl=FieldPoint(new[]{w[b+1],depth[a+1]});var br=FieldPoint(new[]{w[b],depth[a]});
    piles.Add((tl.X,tl.Y,br.X-tl.X,br.Y-tl.Y,chunk));
   }
   int peak=Math.Max(1,piles.Max(z=>z.rows.Length));
   foreach(var q in piles){
    Rect(c,q.x,q.y,q.width,q.height,tone,Line,1);
    var item=(FrameworkElement)c.Children[c.Children.Count-1];
    item.Opacity=q.rows.Length==0?.09:.21+.64*q.rows.Length/peak;
    var xx=q.rows.Where(z=>z.xg.HasValue).ToArray();
    var heading=q.rows.Length+" Ereignisse"+(xg?" · "+(xx.Length==0?"xG nicht belegt":xx.Sum(z=>z.xg.Value).ToString("0.00")+" xG aus "+xx.Length):"");
    item.ToolTip=heading+(q.rows.Length>0?"\n"+String.Join("\n",q.rows.Take(6).Select(z=>Minute42(z)+" "+(z.actor??"")+" "+(z.subtype??""))):"");
    if(q.rows.Length>0){
     Label42(c,q.rows.Length.ToString(),q.x+5,q.y+q.height/2-13,13,Text);
     if(xg&&xx.Length>0&&q.width>55)Label42(c,xx.Sum(z=>z.xg.Value).ToString("0.00"),q.x+23,q.y+q.height/2-10,9,Text);
    }
   }
   return c;
  }

  Canvas GoalTimes42(ActionRow[] goals,Brush tone){
   var c=new Canvas{Width=650,Height=106};
   var bins=new int[7];for(int i=0;i<goals.Length;i++){
    var q=goals[i];if(!q.minute.HasValue)continue;int m=q.minute.Value;
    int x=q.period_end==45&&q.added>0?2:Math.Min(6,Math.Max(0,m-1)/15);
    bins[x]++;
   }
   Seg(c,35,46,621,46,Line,2);
   for(int i=0;i<7;i++){
    double x=47+91*i;
    Label42(c,i==6?"90+":(i*15+1)+"–"+(i+1)*15,x-12,65,11,Muted);
    if(bins[i]==0)continue;
    double size=19+Math.Sqrt(bins[i])*5;Oval(c,x-size/2,46-size/2,size,size,tone,BG,2);
    Label42(c,bins[i].ToString(),x-(bins[i]>=10?7:4),36,12,BG);
   }
   return c;
  }
 }
}

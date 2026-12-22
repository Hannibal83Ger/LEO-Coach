using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Threading;
using System.Collections.Generic;

namespace Leo{
 public partial class Board{
  UIElement WolkeLab(MatchView match)=>WolkeLab42(match,new HashSet<int>(),true,true,false,0);
  UIElement WolkeLab42(MatchView match,HashSet<int> selected,bool paths,bool heat,bool shots,int focus){
   var all=(match.events??Array.Empty<ActionRow>()).Where(r=>!r.duplicate&&r.kind!="Lauf").ToArray();
   if(all.Length==0)return WolkeCard(WolkeText("Für diese Partie gibt es keine belegten Einzelereignisse.",18,Gold));
   var host=SplitLeo(2,-12,7);var left=Stack();var gallery=Stack();
   Add(host,WolkeCard(ScrollLeo(left),14),0);Add(host,ScrollLeo(gallery),0,2);
   var header=WolkeText("SPIELMUSTER  /  LEO LAB",13,WolkeMint(),true);
   var title=WolkeText("Was hinter den Zahlen passiert",29,WolkeInk(),true);
   var status=WolkeText("",13,WolkeDim());
   gallery.Children.Add(header);gallery.Children.Add(title);gallery.Children.Add(status);Gap(gallery,12);
   var tiles=new WrapPanel();gallery.Children.Add(tiles);
   var arrows=new CheckBox{Content="Wege und Aktionsorte",IsChecked=paths,Foreground=Text,Margin=new Thickness(0,4,0,4)};
   var warm=new CheckBox{Content="Aktionsdichte",IsChecked=heat,Foreground=Text,Margin=new Thickness(0,4,0,4)};
   var finish=new CheckBox{Content="Abschlussorte darüber",IsChecked=shots,Foreground=Text,Margin=new Thickness(0,4,0,4)};
   bool Pass(ActionRow r)=>GoodLeo(r)&&WolkePitch.Route(r);
   bool Half(double q)=>(q>=.18&&q<.36)||(q>.64&&q<=.82);
   bool Box(double[] p)=>p[1]<=16.5/105&&Math.Abs(p[0]-.5)<=20.16/68;
   var descriptions=new[]{
    "Angekommene Pässe von einer Außenzone in die gegenüberliegende Außenzone.",
    "Passannahmen im inneren Außenkorridor. Das Feld zeigt Ziele, keine Laufwege.",
    "LEO-Regel: angekommene Pässe mit mindestens 9 % Feldlänge Vorwärtsgewinn. Nicht FMs Progressiv-Zählung.",
    "Pässe mit belegtem Ende im Strafraum. Flanken zusätzlich in der Flankenkarte prüfen.",
    "Ort belegter Ballverluste. Gegnerschüsse nur bei nachweisbarer Kette zurechnen.",
    "Ort belegter Ballgewinne. Kein automatischer Nachweis für Gegenpressing.",
    "Nur ausdrücklich als Eckbälle archivierte Flanken."};
   var names=new[]{"Seitenwechsel-Brücke","Halbraum-Türen","Aufbau mit Raumgewinn","Strafraum-Eingänge","Ballverlust-Orte","Rückgewinn-Orte","Flanken aus Ecken"};
   var predicates=new Func<ActionRow,bool>[]{
    r=>Pass(r)&&((r.start[0]<=.30&&r.end[0]>=.70)||(r.end[0]<=.30&&r.start[0]>=.70)),
    r=>Pass(r)&&!Half(r.start[0])&&Half(r.end[0]),r=>Pass(r)&&r.gain,
    r=>Pass(r)&&!Box(r.start)&&Box(r.end),r=>LossLeo(r)&&WolkePitch.PointOk(r.start),
    r=>WonLeo(r)&&WolkePitch.PointOk(r.start),r=>CrossLeo(r)&&(r.restart=="Ecke"||r.restart=="Corner")};
   left.Children.Add(WolkeText("SPIELER  /  MEHRFACHAUSWAHL",13,WolkeMint(),true));Gap(left,8);
   var choices=Stack();var roster=new List<CheckBox>();bool muted=false;
   foreach(var r in all.Where(r=>r.uid.HasValue&&!String.IsNullOrWhiteSpace(r.actor)).GroupBy(r=>r.uid.Value).OrderBy(g=>g.First().actor)){
    int id=r.Key;
    var check=new CheckBox{Tag=id,Content=r.First().actor,IsChecked=selected.Contains(id),Foreground=Text,Margin=new Thickness(0,4,0,4)};
    check.Click+=(o,e)=>{if(check.IsChecked==true)selected.Add(id);else selected.Remove(id);if(!muted)Paint();};
    choices.Children.Add(check);roster.Add(check);
   }
   WideBtn(left,"Gesamtes Team",false,()=>{
    muted=true;selected.Clear();foreach(var check in roster)check.IsChecked=false;muted=false;Paint();
   });
   left.Children.Add(choices);Gap(left,14);
   left.Children.Add(WolkeText("KARTENEBENEN",13,WolkeMint(),true));Gap(left,8);
   foreach(var check in new[]{arrows,warm,finish}){left.Children.Add(check);check.Click+=(o,e)=>Paint();}
   void Paint(){
    var rows=all.Where(r=>selected.Count==0||(r.uid.HasValue&&selected.Contains(r.uid.Value))).ToArray();
    status.Text=(selected.Count==0?"Gesamtes Team":selected.Count+" ausgewählte Spieler")+" · "+rows.Length+" archivierte Einzelereignisse · "+match.day;
    tiles.Children.Clear();
    for(int i=0;i<names.Length;i++){
     if(focus>0&&i!=focus-1)continue;
     int k=i;var sample=rows.Where(predicates[i]).ToArray();
     var tile=Stack();tile.Children.Add(WolkeText(names[i],focus==0?18:28,WolkeInk(),true));Gap(tile,5);
     tile.Children.Add(WolkeText(sample.Length+" belegte Aktionen",15,WolkeMint(),true));Gap(tile,7);
     var dots=warm.IsChecked==true?sample.Select(r=>k>=4?r.start:r.end).Where(WolkePitch.PointOk).Select(x=>new ActionRow{start=x}).ToArray():Array.Empty<ActionRow>();
     var overlay=finish.IsChecked==true?rows.Where(ShotLeo).ToArray():Array.Empty<ActionRow>();
     var activeLayers=new HashSet<int>();
     if(arrows.IsChecked==true){if(k==4)activeLayers.Add(8);else if(k==5)activeLayers.Add(7);else if(k==6)activeLayers.Add(5);else activeLayers.Add(1);}
     if(overlay.Length>0)activeLayers.Add(6);
     var picture=LayerPitch(match,sample.Concat(overlay).ToArray(),activeLayers);
     if(dots.Length>0)DensityLeo(picture,dots,5);
     tile.Children.Add(new Viewbox{Height=focus==0?144:475,Child=picture,Stretch=Stretch.Uniform});
     tile.Children.Add(WolkeText(descriptions[i],13,WolkeDim()));
     if(overlay.Length>0)tile.Children.Add(WolkeText("Abschluss-Ebene aus derselben Spielerauswahl; keine Verknüpfung zur dargestellten Sequenz.",12,Gold));
     if(focus==0){
      Gap(tile,8);tile.Children.Add(Btn("Groß öffnen ↗",false,()=>{
       var ids=new HashSet<int>(selected);bool p=arrows.IsChecked==true,h=warm.IsChecked==true,q=finish.IsChecked==true;
       Pin(names[k]+" · "+match.name,()=>WolkeLab42(match,ids,p,h,q,k+1));
      }));
     }
     var box=WolkeCard(tile,14);box.Width=focus==0?308:Double.NaN;box.Margin=new Thickness(0,0,12,12);tiles.Children.Add(box);
    }
    if(focus==0){
     var extras=Stack();extras.Children.Add(WolkeText("CHANCEN & VERBINDUNGEN",15,WolkeMint(),true));Gap(extras,8);
     extras.Children.Add(Btn("Chancenfilm ↗",false,()=>Pin("Chancenfilm · "+match.name,()=>WolkeReplay(match))));Gap(extras,7);
     extras.Children.Add(Btn("Duo-Labor ↗",false,()=>Pin("Duo · "+match.name,()=>DuoLab(match))));
     Gap(extras,8);extras.Children.Add(WolkeText("Eigene Filter in den Detailansichten.",12,WolkeDim()));tiles.Children.Add(WolkeCard(extras,14));
    }
   }
   Paint();return host;
  }

  UIElement WolkeReplay(MatchView match){
   var plays=match.plays??new Play[0];
   if(plays.Length==0)return WolkeCard(WolkeText("Keine belegte Sequenz für diese Partie.",18,Gold));
   var host=new Grid();
   host.RowDefinitions.Add(Auto());host.RowDefinitions.Add(Auto());host.RowDefinitions.Add(new RowDefinition());host.RowDefinitions.Add(Auto());
   var pick=DarkSelect(275,plays.Select(x=>x.title).ToArray(),0);
   var tools=new WrapPanel();tools.Children.Add(pick);
   var view=new Viewbox{Stretch=Stretch.Uniform,VerticalAlignment=VerticalAlignment.Center};
   var status=WolkeText("",14,WolkeDim());
   var speed=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(850)};
   int step=0;
   Play Active()=>plays[Math.Max(0,pick.SelectedIndex)];
   void Redraw(){
    var p=Active();var seg=p.segments??new Segment[0];
    var a=seg.Take(step).Select(z=>new ActionRow{start=z.start,end=z.end,actor=z.label,kind="Spielzug",completed=true}).ToArray();
    var dots=step>seg.Length&&WolkePitch.PointOk(p.shot)?new[]{p.shot}:new double[0][];
    view.Child=new WolkePitch(a,dots,true,new Dictionary<int,PlayerCard>());
    status.Text=step==0?"Start · keine unbekannten Zwischenwege ergänzt":step>seg.Length?"Abschlussort · "+p.title:
                "Kontakt "+step+" / "+seg.Length+" · "+(seg[step-1].label??"Aktion");
   }
   void Advance(){var n=(Active().segments?.Length??0)+1;if(step<n)step++;else speed.Stop();Redraw();}
   speed.Tick+=(x,e)=>Advance();
   pick.SelectionChanged+=(x,e)=>{speed.Stop();step=0;Redraw();};
   tools.Children.Add(Btn("▶ Abspielen",true,()=>{step=0;Redraw();speed.Start();}));
   tools.Children.Add(Btn("Pause",false,()=>speed.Stop()));
   tools.Children.Add(Btn("Ein Schritt",false,()=>{speed.Stop();Advance();}));
   host.Unloaded+=(s,e)=>speed.Stop();
   Add(host,WolkeText("CHANCENFILM  /  BELEGTE KONTAKTE",14,WolkeMint(),true),0);Add(host,tools,1);Add(host,view,2);Add(host,status,3);Redraw();
   return host;
  }
 }
}

using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace Leo {
 [System.Runtime.Serialization.DataContract] public class Duo {
  [System.Runtime.Serialization.DataMember] public string a,b;
  [System.Runtime.Serialization.DataMember] public int? auid,buid;
  [System.Runtime.Serialization.DataMember] public int ab,ba,keys;
  [System.Runtime.Serialization.DataMember] public Mark[] marks;
 }
 public partial class Board {
  int duoIndex;
  static bool Within42(int? minute,int low,int high,int max)=>minute.HasValue?minute>=low&&minute<=high:low==0&&high==max;
  static ActionRow[] DuoRows42(MatchView m,Duo p)=>!p.auid.HasValue||!p.buid.HasValue?Array.Empty<ActionRow>():
   (m.events??Array.Empty<ActionRow>()).Where(a=>GoodLeo(a)&&a.counted==true&&
    ((a.uid==p.auid&&a.rid==p.buid)||(a.uid==p.buid&&a.rid==p.auid))).ToArray();
  UIElement DuoLab(MatchView m)=>DuoLab42(m,duoIndex);
  UIElement DuoLab42(MatchView m,int chosen,int? from=null,int? until=null,bool paths=true,int density=2){
   if(m.duos==null||m.duos.Length==0){var empty=Stack();Note(empty,"Keine Pass-Duos für diese Partie","Das Synergie-Labor kann trotzdem den vorhandenen Kader und die belegte Historie prüfen.",Gold);empty.Children.Add(Btn("Synergie-Labor öffnen",true,()=>OpenSynergy467()));return B(empty,Panel);}
   int index=Math.Max(0,Math.Min(chosen,m.duos.Length-1));
   var grid=SplitLeo(2,-12,6,-12,2.4);var left=Stack();var right=Stack();var center=new Grid();
   center.RowDefinitions.Add(Auto());center.RowDefinitions.Add(new RowDefinition());center.RowDefinitions.Add(Auto());
   Add(grid,B(ScrollLeo(left),Panel),0);Add(grid,B(center,Panel),0,2);Add(grid,B(ScrollLeo(right),Panel),0,4);
   var title=T("",25,Text,true);var holder=new Viewbox{Stretch=Stretch.Uniform};var note=T("",12,Muted);
   Add(center,title,0);Add(center,holder,1);Add(center,note,2);
   var max=Math.Max(90,(m.events??Array.Empty<ActionRow>()).Select(x=>x.minute??0).DefaultIfEmpty(0).Max());
   var a=new Slider{Minimum=0,Maximum=max,TickFrequency=1,IsSnapToTickEnabled=true,Value=from??0};
   var b=new Slider{Minimum=0,Maximum=max,TickFrequency=1,IsSnapToTickEnabled=true,Value=until??max};
   var leftSelected=DarkSelect(250,m.duos.Select(q=>q.a+" ↔ "+q.b).ToArray(),index);
   var hm=DarkSelect(170,new[]{"Dichte aus","Startdichte","Zieldichte"},density);
   var arrows=new CheckBox{Content="Passwege",IsChecked=paths,Foreground=Mint,Margin=new Thickness(0,8,0,8)};
   var mins=T("",13,Muted);var info=Stack();
   void Paint(){
    if(leftSelected.SelectedIndex<0||hm.SelectedIndex<0)return;
    index=leftSelected.SelectedIndex;
    var p=m.duos[index];int lo=(int)Math.Min(a.Value,b.Value),hi=(int)Math.Max(a.Value,b.Value);
    var rows=DuoRows42(m,p).Where(r=>Within42(r.minute,lo,hi,max)).ToArray();
    var c=Field(m,6,false);
    if(hm.SelectedIndex>0)
     DensityLeo(c,rows.Select(r=>new ActionRow{start=hm.SelectedIndex==1?r.start:r.end}).ToArray(),5.3);
    if(arrows.IsChecked==true)foreach(var row in rows.Where(WolkePitch.Route))
     DrawArrow(c,FieldPoint(row.start),FieldPoint(row.end),row.uid==p.auid?Mint:Gold,2.3,InfoLeo(row),true);
    holder.Child=c;title.Text=p.a+" ↔ "+p.b;
    note.Text="Archivierte Passwege · Dichte aus belegten "+(hm.SelectedIndex==1?"Startorten":hm.SelectedIndex==2?"Zielorten":"Orten")+"; keine Laufdaten.";
    mins.Text=lo+"′ bis "+hi+"′";
    info.Children.Clear();
    Note(info,"RICHTUNG A → B",p.a+" → "+p.b+"   "+rows.Count(r=>r.uid==p.auid),Mint);
    Note(info,"RICHTUNG B → A",p.b+" → "+p.a+"   "+rows.Count(r=>r.uid==p.buid),Gold);
    Note(info,"ABDECKUNG",rows.Length+" angekommene, zugeordnete Einzelpässe · "+rows.Count(WolkePitch.Route)+" zeichnbare Wege · "+rows.Count(r=>r.key==true)+" als Schlüsselpass markiert.",Sky);
    if(p.auid.HasValue&&p.buid.HasValue)WideBtn(info,"Synergie-Labor / Prognose",true,()=>OpenSynergy467(p.auid.Value,p.buid.Value));
    if(p.auid.HasValue&&p.buid.HasValue)WideBtn(info,"Duo-Kompass / Attribute",false,()=>OpenDuoCompass46(p.auid.Value,p.buid.Value,"Archiv: "+m.day+" · "+m.name+" · Minuten "+lo+"–"+hi+" · "+rows.Length+" zugeordnete angekommene Pässe. Das belegt keine kausale Synergie."));
    if(rows.Length==0)Note(info,"KEINE BELEGTEN PÄSSE","Für diese Filter sind keine einzeln zugeordneten Pässe vorhanden.",Gold);
    WideBtn(info,"Duo mit denselben Filtern öffnen ↗",false,()=>Pin(p.a+" ↔ "+p.b,()=>DuoLab42(m,index,lo,hi,arrows.IsChecked==true,hm.SelectedIndex)));
   }
   left.Children.Add(T("PASSVERBINDUNGEN",12,Mint,true));Gap(left,8);left.Children.Add(leftSelected);left.Children.Add(Btn("Andere Duos prüfen",false,()=>OpenSynergy467()));
   Gap(left,12);left.Children.Add(mins);left.Children.Add(a);left.Children.Add(b);
   right.Children.Add(T("RICHTUNGEN & DICHTE",12,Mint,true));Gap(right,8);right.Children.Add(hm);right.Children.Add(arrows);right.Children.Add(info);
   a.ValueChanged+=(o,e)=>Paint();b.ValueChanged+=(o,e)=>Paint();hm.SelectionChanged+=(o,e)=>Paint();
   arrows.Click+=(o,e)=>Paint();leftSelected.SelectionChanged+=(o,e)=>{duoIndex=leftSelected.SelectedIndex;Paint();};
   Paint();return grid;
  }
  void FingerprintLegend42(StackPanel panel,ActionRow[] sample,int[] layers){
   var selected=new System.Collections.Generic.HashSet<int>(layers);
   var located=sample.Where(r=>WolkePitch.PointOk(r.start)).ToArray();
   var title=T("LEGENDE  /  WAS BEDEUTET DIE KARTE?",12,Mint,true);title.TextWrapping=TextWrapping.Wrap;panel.Children.Add(title);Gap(panel,5);
   var scale=new Border{Height=9,CornerRadius=new CornerRadius(4),Background=new LinearGradientBrush(new GradientStopCollection{new GradientStop(Color.FromRgb(0,235,153),0),new GradientStop(Colors.Yellow,.5),new GradientStop(Colors.OrangeRed,.8),new GradientStop(Colors.Crimson,1)},0)};
   panel.Children.Add(scale);
   var scaleText=T("Grün → Rot: relative Dichte der Startorte",11,Muted);scaleText.TextWrapping=TextWrapping.Wrap;panel.Children.Add(scaleText);
   var coverage=T(located.Length+" / "+sample.Length+" Aktionen verortet. Über eine Zone fahren: genaue Anzahl und Anteil.",12,Text);coverage.TextWrapping=TextWrapping.Wrap;panel.Children.Add(coverage);Gap(panel,9);
   void Item(string label,string body,Brush color){
    var block=Stack();var h=T(label,12,color,true);h.TextWrapping=TextWrapping.Wrap;block.Children.Add(h);
    var detail=T(body,11,Muted);detail.TextWrapping=TextWrapping.Wrap;block.Children.Add(detail);
    var card=B(block,C("#19253A"),6,7);card.Tag="finger-legend";card.ToolTip=label+"\n"+body;card.Margin=new Thickness(0,0,0,5);panel.Children.Add(card);
   }
   foreach(int k in layers.Where(i=>i!=0)){
    var a=sample.Where(r=>InLayer(r,k)).ToArray();
    if(k==12){
     var net=a.Where(r=>WolkePitch.PointOk(r.start)&&WolkePitch.PointOk(r.end)).ToArray();
     int pairs=net.GroupBy(r=>Tuple.Create(r.uid,r.rid)).Count();
     Item("Mint · Passnetz",net.Length+" zugeordnete angekommene Pässe, "+pairs+" Richtungsverbindungen. Bis zu 18 stärkste Pfeile; Breite = Anzahl, Hover = Paar und Anzahl. Mittlere Passorte, keine Laufwege.",Mint);continue;
    }
    var shown=a.Where(r=>VisibleFingerprintLayer(r,selected)==k&&DrawableFingerprint(r)).ToArray();
    if(k==6){
     string xg=a.Length>0&&a.All(r=>r.xg.HasValue)?a.Sum(r=>r.xg.Value).ToString("0.00")+" xG":"xG nicht vollständig";
     Item("Abschlüsse · "+a.Length,a.Count(r=>r.goal)+" Tore · "+xg+" · "+shown.Length+" verortet. Markergröße folgt xG; heller Rand = Tor.",Gold);
     Item("Gold · Kopf",shown.Count(r=>r.subtype=="Kopf")+" verortete Kopfabschlüsse.",Gold);
     Item("Hellblau · bekannte andere Art",shown.Count(r=>!String.IsNullOrWhiteSpace(r.subtype)&&r.subtype!="Kopf")+" mit belegter anderer Abschlussart (Hover zeigt Typ).",Sky);
     Item("Grau · Art unbekannt",shown.Count(r=>String.IsNullOrWhiteSpace(r.subtype))+" ohne belegte Abschlussart.",C("#B2ADC1"));continue;
    }
    string meaning=k==3?"Gelungene Pässe mit mindestens 9 % Feldlänge Raumgewinn (LEO-Regel).":k==11?"Gelungene Zuspiele über die Linie ins letzte Drittel.":k==5?"Flanken: "+a.Count(r=>r.completed==true)+" angekommen von "+a.Count(r=>r.completed.HasValue)+" mit bekanntem Ergebnis.":k==1?"Gelungene Pässe.":k==7?"Belegte Ballgewinne.":k==8?"Belegte Ballverluste, keine Schuldzuweisung.":k==10?"Tacklings und Luftduelle.":LayersLeo[k];
    Item(LayersLeo[k]+" · "+a.Length,shown.Length+" separat gezeichnet. "+meaning,C(ColorsLeo[k]));
   }
   var overlap=T("Ein Ereignis kann mehrere Kategorien erfüllen. Die Karte zeichnet die spezifischere Farbe zuerst; Summen nicht addieren.",11,Muted);overlap.TextWrapping=TextWrapping.Wrap;panel.Children.Add(overlap);
  }
  UIElement Fingerprint(MatchView m)=>Fingerprint42(m,0,null);
  UIElement Fingerprint42(MatchView m,int section,int? selected){
   var rows=(m.events??Array.Empty<ActionRow>()).Where(a=>!a.duplicate&&a.kind!="Lauf").ToArray();
   if(rows.Length==0)return B(T("Für diese Partie sind keine Einzelereignisse belegt.",16,Gold),Panel);
   var g=SplitLeo(2,-12,6,-12,2.4);var left=Stack();var center=new Grid();var right=Stack();
   center.RowDefinitions.Add(Auto());center.RowDefinitions.Add(new RowDefinition());center.RowDefinitions.Add(Auto());
   Add(g,B(ScrollLeo(left),Panel),0);Add(g,B(center,Panel),0,2);Add(g,B(ScrollLeo(right),Panel),0,4);
   var title=T("",23,Text,true);var pitch=new Viewbox{Stretch=Stretch.Uniform};var foot=T("",12,Muted);
   Add(center,title,0);Add(center,pitch,1);Add(center,foot,2);
   string[] titles={"Offensive","Mittelfeld","Defensive","Spielstil"};
   var choices=DarkSelect(168,titles,section);
   var ids=rows.Where(r=>r.uid.HasValue&&!String.IsNullOrEmpty(r.actor)).GroupBy(r=>r.uid.Value)
    .Select(z=>Tuple.Create((int?)z.Key,z.First().actor)).OrderBy(z=>z.Item2).Prepend(Tuple.Create((int?)null,"Gesamtes Team")).ToArray();
   var people=DarkSelect(205,ids.Select(x=>x.Item2).ToArray(),Math.Max(0,Array.FindIndex(ids,x=>x.Item1==selected)));
   left.Children.Add(T("FINGERABDRUCK",12,Mint,true));Gap(left,8);left.Children.Add(choices);Gap(left,8);left.Children.Add(people);
   var info=Stack();right.Children.Add(T("WAS INS AUGE FÄLLT",13,Mint,true));Gap(right,9);right.Children.Add(info);
   void Paint(){
    if(choices.SelectedIndex<0||people.SelectedIndex<0)return;
    int k=choices.SelectedIndex;int? uid=ids[people.SelectedIndex].Item1;
    var pool=rows.Where(r=>!uid.HasValue||r.uid==uid).ToArray();
    var passing=pool.Where(GoodLeo).ToArray();
    var middle=passing.Where(r=>WolkePitch.PointOk(r.start)&&r.start[1]>=1d/3&&r.start[1]<=2d/3).ToArray();
    ActionRow[] sample;int[] layers;string account;
    switch(k){
     case 1:
      sample=middle.Concat(pool.Where(r=>(WonLeo(r)||LossLeo(r))&&WolkePitch.PointOk(r.start)&&r.start[1]>=1d/3&&r.start[1]<=2d/3)).ToArray();
      layers=new[]{0,1,7,8};account="Dichte und Passwege aus dem mittleren Drittel; Ballgewinne und -verluste aus derselben Zone.";break;
     case 2:
      sample=pool.Where(r=>WonLeo(r)||LossLeo(r)||InLayer(r,10)).ToArray();
      layers=new[]{0,7,8,10};account="Diese Karte zeigt Orte belegter Defensivaktionen, keine automatisch unterstellte Ursache.";break;
     case 3:
      sample=passing;layers=new[]{0,12};account="Beobachtete Passwege, keine Zuschreibung zur gespeicherten Taktik oder zu Laufwegen.";break;
     default:
      sample=pool.Where(r=>r.entry||r.gain||CrossLeo(r)||ShotLeo(r)).ToArray();
      layers=new[]{0,11,3,5,6};account="Wege nach vorne, Eintritte ins letzte Drittel, Flanken und Abschlüsse.";break;
    }
    title.Text=titles[k]+" · "+ids[people.SelectedIndex].Item2;foot.Text=account;
    pitch.Child=LayerPitch(m,sample,new System.Collections.Generic.HashSet<int>(layers),5,true);
    info.Children.Clear();
    Note(info,"ARCHIVBASIS",sample.Length+" passende Einzelereignisse · "+sample.Count(r=>WolkePitch.PointOk(r.start))+" mit Ort.",Sky);
    if(k==3){
     var located=passing.Where(r=>WolkePitch.PointOk(r.end)).ToArray();
     int flank=located.Count(r=>r.end[0]<.20||r.end[0]>=.80);
     int middleTargets=located.Count(r=>r.end[0]>=.40&&r.end[0]<.60);
     var route=passing.Where(WolkePitch.Route).ToArray();
     Note(info,"BREITE UND ZENTRUM",flank+" von "+located.Length+" belegten Passzielen in der äußeren Spur; "+middleTargets+" im zentralen Fünftel.",Mint);
     Note(info,"VERTIKALITÄT",route.Count(r=>r.gain)+" von "+route.Length+" zeichnbaren Wegen gewinnen mindestens 9 % Feldlänge (LEO-Regel, nicht FMs Progressivzählung).",Gold);
    }else if(k==2)Note(info,"RÜCKGEWINN & DUELL",sample.Count(WonLeo)+" Ballgewinne · "+sample.Count(LossLeo)+" Ballverluste · "+sample.Count(r=>InLayer(r,10))+" Duellaktionen.",Mint);
    else if(k==1)Note(info,"MITTLERES DRITTEL",middle.Length+" angekommene Pässe ab Mittelfeld · "+sample.Count(WonLeo)+" Ballgewinne · "+sample.Count(LossLeo)+" Verluste.",Mint);
    else Note(info,"VERTIKALE GEFAHR",sample.Count(r=>r.entry)+" Drittel-Eintritte per Pass · "+sample.Count(CrossLeo)+" Flanken · "+sample.Count(ShotLeo)+" Abschlüsse.",Mint);
    FingerprintLegend42(info,sample,layers);
    WideBtn(info,"Mit Auswahl groß öffnen ↗",false,()=>Pin("Fingerabdruck · "+titles[k],()=>Fingerprint42(m,k,uid)));
   }
   choices.SelectionChanged+=(o,e)=>Paint();people.SelectionChanged+=(o,e)=>Paint();Paint();return g;
  }
 }
}

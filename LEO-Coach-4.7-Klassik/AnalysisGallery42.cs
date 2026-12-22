using System;
using System.Linq;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace Leo{
 public partial class Board{
  static bool Spot42(double[] p)=>WolkePitch.PointOk(p);
  static ActionRow[] Events42(MatchView m,bool opponent)=>opponent?
    m.evidence42?.other?.actions??Array.Empty<ActionRow>():
    m.evidence42?.own?.actions??m.events??Array.Empty<ActionRow>();
  static Sequence42[] Sequences42(MatchView m,bool opponent)=>
    (opponent?m.evidence42?.other?.sequences:m.evidence42?.own?.sequences)??Array.Empty<Sequence42>();
  void Max42(string label,Func<UIElement> draw){
   var win=CreatePinned(label,draw,true);win.WindowState=WindowState.Maximized;win.Show();
  }
  UIElement Gallery42(MatchView m){
   var s=Stack();s.Children.Add(WolkeText("OFFENSIVE  /  TRAINERBLICK",13,WolkeMint(),true));
   s.Children.Add(WolkeText("Was hinter dem Ergebnis steckt",34,WolkeInk(),true));Gap(s,6);
   var all=matches.Where(q=>String.CompareOrdinal(q.day,m.day)<=0).ToArray();
   int detailed=all.Count(q=>Events42(q,false).Any(z=>z.kind!="Lauf"));
   s.Children.Add(WolkeText(m.day+" · "+m.name+" · "+detailed+" von "+all.Length+" archivierten Partien mit eigenen Einzelereignissen",14,WolkeDim()));Gap(s,13);
   var rows=Events42(m,false);
   var hero=SplitLeo(1.6,-14,1);s.Children.Add(hero);
   var main=Stack();var rail=Stack();
   Add(hero,WolkeCard(main,17),0);Add(hero,rail,0,2);
   main.Children.Add(WolkeText("01  /  ANGRIFFSTIEFE",12,WolkeMint(),true));
   main.Children.Add(WolkeText("Wo brechen wir durch?",26,WolkeInk(),true));Gap(main,9);
   if(rows.Any(q=>q.entry&&Spot42(q.end))){
    var details=SplitLeo(2.2,-12,1);main.Children.Add(details);
    var pitch=new Viewbox{Height=330,Child=AttackLanes42(m,rows),HorizontalAlignment=HorizontalAlignment.Center};Add(details,pitch,0);
    details.SizeChanged+=(o,e)=>{pitch.Height=Math.Max(260,Math.Min(490,e.NewSize.Width*.39));};
    var side=Stack();Add(details,side,0,2);
    side.Children.Add(WolkeText("SPIELFELD-KORRIDORE",12,WolkeMint(),true));Gap(side,7);
    var located=rows.Where(r=>!r.duplicate&&r.completed==true&&WolkePitch.Route(r)&&(r.kind=="Pass"||r.kind=="Flanke")).ToArray();
    bool Box(double[] p)=>p[1]<=16.5/105&&Math.Abs(p[0]-.5)<=20.16/68;
    var keys=new[]{"Linke Außenbahn","Linker Halbraum","Zentrum","Rechter Halbraum","Rechte Außenbahn"};
    var entries=located.Where(r=>r.start[1]>1d/3&&r.end[1]<=1d/3).ToArray();
    var box=located.Where(r=>!Box(r.start)&&Box(r.end)).ToArray();
    for(int i=0;i<keys.Length;i++){
     int j=i;var line=Stack();int a=entries.Count(r=>Math.Min(4,(int)(r.end[0]*5))==j),b=box.Count(r=>Math.Min(4,(int)(r.end[0]*5))==j);
     line.Children.Add(WolkeText(a+"  /  "+b,19,b>0?WolkeMint():WolkeInk(),true));
     line.Children.Add(WolkeText(keys[i],11,WolkeDim()));side.Children.Add(WolkeCard(line,7));Gap(side,4);
    }
    main.Children.Add(WolkeText("Eintritte über erfolgreiche Pässe und Flanken: letztes Drittel / Strafraum. Keine geschätzten Ballführungen.",13,WolkeDim()));
    Gap(main,8);main.Children.Add(Btn("Zonen groß öffnen",false,()=>Max42("Angriffstiefe · "+m.name,()=>{
     var t=Stack();Note(t,"ANGRIFFSTIEFE",entries.Length+" Drittel-Eintritte · "+box.Length+" Strafraumeintritte · Pässe und Flanken mit belegten Endpunkten.",Mint);
     var layout=SplitLeo(2,-16,1);t.Children.Add(layout);
     Add(layout,new Viewbox{MaxHeight=780,Child=AttackLanes42(m,rows)},0);
     var e=Stack();Add(layout,e,0,2);
     foreach(var group in entries.Where(r=>r.uid.HasValue&&r.actor!=null).GroupBy(r=>r.actor).OrderByDescending(g=>g.Count()).Take(9))
      Note(e,group.Key,group.Count()+" ins letzte Drittel · "+box.Count(r=>r.actor==group.Key)+" in den Strafraum",Lilac);
     return ScrollLeo(t);
    })));
   }else Note(main,"Keine kuratierte Zonenkarte","Für diese Partie fehlen belegte Eintritte mit Koordinaten.",Gold);
   void Small(StackPanel host,string tag,string title,string body,Action open,Brush tone,UIElement preview=null){
    var t=Stack();t.Children.Add(WolkeText(tag,11,tone,true));Gap(t,4);t.Children.Add(WolkeText(title,21,WolkeInk(),true));Gap(t,5);
    t.Children.Add(WolkeText(body,14,WolkeDim()));
    if(open!=null){Gap(t,8);var btn=Btn("Groß öffnen",false,open);btn.HorizontalAlignment=HorizontalAlignment.Left;t.Children.Add(btn);}
    UIElement content=t;
    if(preview!=null){
     var panel=SplitLeo(1.05,-10,1);Add(panel,t,0);Add(panel,new Viewbox{MaxHeight=156,Height=136,Child=preview},0,2);content=panel;
    }
    host.Children.Add(WolkeCard(content,13));Gap(host,9);
   }
   var duos=(m.duos??Array.Empty<Duo>()).OrderByDescending(z=>z.ab+z.ba).ToArray();
   if(duos.Length>0){
    var z=duos[0];Small(rail,"02  /  VERBINDUNGEN",z.a+" ↔ "+z.b,z.ab+" hin · "+z.ba+" zurück · Passnetz und zuschaltbare Aktionsdichte.",
      ()=>Max42("Duo-Labor · "+m.name,()=>DuoLab42(m,Array.IndexOf(m.duos,z))),WolkeMint(),
      new WolkePitch(DuoRows42(m,z).Where(WolkePitch.Route).ToArray(),DuoRows42(m,z).Select(q=>q.end).Where(Spot42).ToArray(),true,new Dictionary<int,PlayerCard>()));
   }else Small(rail,"02  /  VERBINDUNGEN","Duo-Labor","Keine eindeutig zugeordneten Passverbindungen in dieser Partie.",null,Gold);
   var finishing=FinishingShots44(m);
   Small(rail,"ABSCHLUSSBILANZ  /  LEO 4.4","Chancenqualität und Verwertung",
    FinishingLine44(finishing)+" • "+finishing.Count(FinishingXg44)+"/"+finishing.Length+" mit xG.",
    ()=>Max42("Abschlussbilanz / "+m.name,()=>OffensiveFinishing44(m)),Gold,
    finishing.Any(r=>Spot42(r.start))?ScoringZones42(m,finishing,true,Gold):null);
   var passes=rows.Where(q=>q.kind=="Pass"&&!q.duplicate).ToArray();
   var heights=passes.Where(q=>!String.IsNullOrWhiteSpace(q.pass_height)).GroupBy(q=>q.pass_height).OrderByDescending(g=>g.Count()).ToArray();
   Small(rail,"03  /  CHANCENWEGE","Der Pass vor dem Abschluss",
    Sequences42(m,false).Length+" belegte Abschlussketten · "+
     (heights.Length==0?"Passhöhe nicht erfasst.":String.Join(" · ",heights.Select(g=>g.Key+" "+g.Count()))+" · "+heights.Sum(g=>g.Count())+"/"+passes.Length+" mit Passhöhe."),
    ()=>Max42("Chancenwege · "+m.name,()=>SequenceScreen42(m,false)),Lilac,
    m.timeline_own?.Length>0?XgCurve(m):null);
   Small(rail,"04  /  ABSCHLÜSSE","Tore und Vorlagen",
     "Zonen, Abschlussarten und Gegengefahr. Ereignisse und Ergebnisbericht bleiben getrennt.",()=>Max42("Tore & Vorlagen",()=>GoalsReport42(m)),Gold,
     rows.Any(r=>r.kind=="Schuss"&&Spot42(r.start))?ScoringZones42(m,rows.Where(r=>r.kind=="Schuss").ToArray(),true,Gold):null);
   Gap(s,12);
   var found=SplitLeo(1,-13,1);s.Children.Add(found);var left=Stack();var right=Stack();Add(found,left,0);Add(found,right,0,2);
   if(rows.Any(CrossLeo))Small(left,"05  /  FLÜGEL","Flanken-Fingerabdruck","Absender, tatsächliche Abnehmer und die Räume, in denen Flanken ankommen.",()=>OpenWolkeCrossFull(m),WolkeMint(),LayerPitch(m,rows,new HashSet<int>{5}));
   Small(right,"06  /  TAKTIK","Spielmuster & Fingerabdruck","Offensive, Mittelfeld, Defensive und beobachteter Spielstil. Einzelfälle gezielt filtern und als Karten öffnen.",()=>Max42("Spielmuster · "+m.name,()=>WolkeLab(m)),Lilac,rows.Length>0?LayerPitch(m,rows,new HashSet<int>{0,4}):null);
   var extra=SplitLeo(1,-13,1);s.Children.Add(extra);var plusA=Stack();var plusB=Stack();Add(extra,plusA,0);Add(extra,plusB,0,2);
   var led=Sequences42(m,false).Where(q=>q.shot!=null&&Spot42(q.shot.start)).ToArray();
   var triangles=led.Where(q=>{
    var a=q.chain??Array.Empty<ActionRow>();return a.Zip(a.Skip(1),(x,y)=>
        x.uid.HasValue&&x.rid.HasValue&&y.uid==x.rid&&y.rid.HasValue&&x.uid!=y.rid&&x.rid!=y.rid&&x.uid!=x.rid).Any(v=>v);
   }).ToArray();
   Small(plusA,"07  /  DRITTER MANN","Vom Verteiler zum dritten Spieler",
     triangles.Length+" Abschlussfolgen mit einer belegten A → B → C Passkette. Das zeigt die Verbindung, nicht ob C ungedeckt war.",
     triangles.Length>0?(Action)(()=>Max42("Dritter Mann · "+m.name,()=>SequenceScreen42(m,false,triangles))):null,WolkeMint(),
     triangles.Length>0?LayerPitch(m,triangles.SelectMany(q=>q.chain).ToArray(),new HashSet<int>{1}):null);
   var finish=led.Where(q=>q.shot.goal&&q.assist!=null&&(!String.IsNullOrWhiteSpace(q.assist.pass_height))).ToArray();
   var recover=led.Where(q=>q.recovery!=null).ToArray();
   Small(plusB,"08  /  UMSCHALTEN & PASSHÖHE","Wie die Chance beginnt",
     (recover.Length==0?"Keine eigene Ballgewinn→Abschluss-Folge eindeutig im Archiv verknüpft.":recover.Length+" belegte Ballgewinn→Abschluss-Folgen. ")+" "+
     (finish.Length==0?"Flache und hohe Torvorlagen nicht trennbar.":String.Join(" · ",finish.GroupBy(q=>q.assist.pass_height).Select(q=>q.Key+" "+q.Count()))+"."),
     recover.Length+finish.Length>0?(Action)(()=>Max42("Chancenbeginn · "+m.name,()=>SequenceScreen42(m,false,recover.Concat(finish).Distinct().ToArray()))):null,Lilac);
   Recommendations42(s,all);
   return ScrollLeo(s);
  }

  static string Minute42(ActionRow q){
   if(q.minute==null)return "Minute offen";
   if(q.added>0&&q.period_end.HasValue)return q.period_end+"+"+q.added+"′";
   return q.minute+"′";
  }
  UIElement SequenceScreen42(MatchView m,bool opponent,Sequence42[] restricted=null){
   var x=Stack();var rows=restricted??Sequences42(m,opponent);
   x.Children.Add(WolkeText(opponent?"GEGNER  /  ABSCHLUSSFOLGEN":"EIGENES TEAM  /  ABSCHLUSSFOLGEN",14,WolkeMint(),true));Gap(x,8);
   if(rows.Length==0){Note(x,"Keine belegten Verknüpfungen","Zeitliche Nähe allein verbindet Ballgewinn oder Ballverlust nicht mit einem Abschluss.",Gold);return ScrollLeo(x);}
   var ordered=rows.OrderByDescending(r=>r.shot?.goal??false).ThenBy(r=>r.shot?.minute).ToArray();
   var filter=DarkSelect(225,new[]{"Alle Folgen","Tore","Ballgewinn → Abschluss","Ballverlust → Abschluss"},0);
   x.Children.Add(filter);Gap(x,8);
   var list=Stack();x.Children.Add(list);
   void Draw(){
    list.Children.Clear();
    var shown=ordered.Where(q=>filter.SelectedIndex==0||
     filter.SelectedIndex==1&&q.shot?.goal==true||
     filter.SelectedIndex==2&&q.recovery!=null||
     filter.SelectedIndex==3&&q.loss!=null).ToArray();
    if(shown.Length==0){Note(list,"Nicht belegt","Keine bestätigte Folge für diesen Filter.",Gold);return;}
    foreach(var q in shown){
     if(q.shot==null)continue;var shot=q.shot;
     var info=(shot.actor??"Abschlussspieler offen")+" · "+Minute42(shot)+(shot.subtype==null?"":" · "+shot.subtype)+" · xG "+(shot.xg?.ToString("0.00")??"offen");
     var arr=(q.chain??Array.Empty<ActionRow>());
     var detail=Stack();
     Note(detail,shot.goal?"TOR":"ABSCHLUSS",info,shot.goal?Mint:Lilac);
     if(q.recovery!=null)Note(detail,"BALLGEWINN",InfoLeo(q.recovery),Mint);
     if(q.loss!=null)Note(detail,"BALLVERLUST",InfoLeo(q.loss),Coral);
     if(q.assist!=null)Note(detail,"BELEGTE VORLAGE",InfoLeo(q.assist),Mint);
     for(int i=0;i<arr.Length;i++){
      var r=arr[i];Note(detail,(i+1).ToString("00")+"  "+r.kind,InfoLeo(r)+(r.pass_height==null?"":" · "+r.pass_height),Lilac);
     }
     var coords=Spot42(shot.start)?new[]{shot.start}:Array.Empty<double[]>();
     detail.Children.Insert(1,new Viewbox{MaxHeight=395,Child=new WolkePitch(arr.Where(WolkePitch.Route).ToArray(),coords,true,new Dictionary<int,PlayerCard>())});
     list.Children.Add(new Expander{Header=(shot.goal?"Tor · ":"Abschluss · ")+info,Foreground=Text,Content=detail,Margin=new Thickness(0,0,0,7)});
    }
   }
   filter.SelectionChanged+=(o,e)=>Draw();Draw();return ScrollLeo(x);
  }

  void Recommendations42(StackPanel s,MatchView[] games){
   Gap(s,18);s.Children.Add(WolkeText("TRAINERHINWEISE",13,WolkeMint(),true));Gap(s,7);
   var pairs=(from m in games
      from a in Sequences42(m,false)
      where a.shot?.goal==true&&a.shot.uid.HasValue&&a.assist?.uid!=null&&a.shot.uid!=a.assist.uid
      let x=Math.Min(a.shot.uid.Value,a.assist.uid.Value)
      let y=Math.Max(a.shot.uid.Value,a.assist.uid.Value)
      group new { m,a } by new {x,y} into p
      let supports=p.Select(z=>z.m).Distinct().Count()
      where supports>=2
      orderby p.Count() descending
      select new {p,supports}).Take(3).ToArray();
   foreach(var q in pairs){
    var v=q.p.First();
    var windows=games.Where(m=>m.players!=null&&new[]{q.p.Key.x,q.p.Key.y}.All(id=>m.players.Any(p=>p.uid==id&&p.minutes>0))).ToArray();
    int? overlap=0;
    foreach(var m in windows){
     var a=m.players.First(p=>p.uid==q.p.Key.x);var b=m.players.First(p=>p.uid==q.p.Key.y);
     if((a.starter!=true&&!a.entry.HasValue)||(b.starter!=true&&!b.entry.HasValue)||!a.minutes.HasValue||!b.minutes.HasValue||a.minutes<=0||b.minutes<=0||!a.exit.HasValue||!b.exit.HasValue){overlap=null;break;}
     overlap+=Math.Max(0,Math.Min(a.exit.Value,b.exit.Value)-Math.Max(a.entry??0,b.entry??0));
    }
    Note(s,"⚑ DUO AUSPROBIEREN  /  "+v.a.assist.actor+" ↔ "+v.a.shot.actor,
     q.p.Count()+" belegte gemeinsame Treffer in "+q.supports+" Partien. "+windows.Length+" Partien mit Einsätzen beider"+
     (overlap.HasValue&&overlap.Value>0?" · "+overlap+" eindeutig gemeinsame Minuten.":", gemeinsame Minuten nicht vollständig belegt.")+
     " Kein Nachweis einer besseren Paarung.",Mint);
    foreach(var item in q.p.Take(3))s.Children.Add(Btn(item.m.day+" · "+item.m.name+" · "+Minute42(item.a.shot),false,
       ()=>Max42("Torfolge · "+item.m.name,()=>SequenceScreen42(item.m,false))));
   }
   var danger=(from m in games from a in Sequences42(m,true)
       where a.shot?.goal==true&&a.loss?.uid!=null group new{m,a} by a.loss.uid into g
       let fixtures=g.Select(v=>v.m).Distinct().Count()
       where fixtures>=2
       orderby g.Count() descending select new {g,fixtures}).Take(3).ToArray();
   foreach(var d in danger){
    var first=d.g.First().a.loss;var review=d.g.Count()>=3&&d.fixtures>=3;
    Note(s,(review?"VERKAUF PRÜFEN":"BALLVERLUSTMUSTER")+"  /  "+(first.actor??"Spieler"),
     d.g.Count()+" eindeutig verknüpfte Gegentore in "+d.fixtures+" Spielen. "+
     (review?"Rolle und Absicherung in den Szenen prüfen. Wenn das Muster trotz Anpassung bleibt, wiegt es schwerer als PA.":"Zuerst Auslöser, Anspieloptionen und Absicherung prüfen."),Coral);
    foreach(var item in d.g.Take(3))s.Children.Add(Btn(item.m.day+" · "+item.m.name,false,()=>Max42("Gegentor · "+item.m.name,()=>SequenceScreen42(item.m,true))));
   }
   if(danger.Length==0&&pairs.Length==0)Note(s,"Keine belastbare Personalempfehlung",
     "Keine wiederholte belegte Kombination oder Ballverlust-Gegentor-Kette im gewählten Archivzeitraum. Fehlende Ereignisse sind keine Entlastung und kein Vorwurf.",Gold);
  }
 }
}

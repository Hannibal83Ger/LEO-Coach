using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Diagnostics;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace Leo {
 [DataContract] public class KaderReport42{
  [DataMember] public string error,day,save_day,build;
  [DataMember] public int roster_total;
  [DataMember] public bool mentoring;
  [DataMember] public KaderPlayer42[] players;
 }
 [DataContract] public class KaderPlayer42{
  [DataMember] public long uid;
  [DataMember] public string name,positions,status,morale_label,joined,contract_end;
  [DataMember] public int? morale,minutes,starts,subs,leadership,teamwork,adaptability,professionalism;
  [DataMember] public bool senior;
 }
 public partial class Board{
  KaderReport42 kader42;
  string kaderStamp42;
  static KaderReport42 FetchKader42(){
   try{
    string backend=Start.Backend();
    string path=Path.Combine(Start.AppRoot,"kader_atmosphaere42.py");
    var cfg=new ProcessStartInfo(Path.Combine(backend,@"Programm\runtime\python.exe"),
      "-B -X utf8 \""+path+"\" \""+Path.Combine(backend,"Daten")+"\""){
      UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,
      RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8};
    using(var p=Process.Start(cfg)){
     var output=p.StandardOutput.ReadToEndAsync();var err=p.StandardError.ReadToEndAsync();
     if(!p.WaitForExit(6000)){p.Kill();return new KaderReport42{error="Zeitlimit beim lokalen Kaderkatalog."};}
     if(p.ExitCode==0)using(var m=new MemoryStream(Encoding.UTF8.GetBytes(output.Result)))
       return (KaderReport42)new DataContractJsonSerializer(typeof(KaderReport42)).ReadObject(m);
    }
   }catch(IOException){}catch(System.ComponentModel.Win32Exception){}catch(SerializationException){}
   return new KaderReport42{error="Der Kaderkatalog ist nicht erreichbar."};
  }
  void OpenKader42(){
   CheckOfflineSnapshot();string stamp=model.career+"|"+model.revision;
   if(stamp!=kaderStamp42||kader42==null||kader42.error!=null){kader42=FetchKader42();kaderStamp42=stamp;}
   EndEmbedded();home=hub=training=roster=labOpen=false;embeddedPage="dynamics";Build();
  }
  static string KN(int? v)=>v.HasValue?v.Value.ToString("N0",German):"offen";
  static string KMorale(KaderPlayer42 r)=>r.morale_label??(r.morale.HasValue?"Code "+r.morale:"Nicht belegt");
  static KaderPlayer42[] WatchKader(KaderPlayer42[] r){
   var peers=r.Where(x=>x.senior&&x.minutes.HasValue).OrderBy(x=>x.minutes).ToArray();
   if(peers.Length<4)return Array.Empty<KaderPlayer42>();
   double mid=((double)peers[(peers.Length-1)/2].minutes.Value+peers[peers.Length/2].minutes.Value)/2;
   return peers.Where(p=>p.minutes.Value<mid*.65).ToArray();
  }
  UIElement KaderAtmosphaere42(KaderReport42 data,bool full=false){
   var host=Stack();
   host.Children.Add(WolkeText("KADER   /   KABINENBLICK",13,WolkeMint(),true));
   host.Children.Add(WolkeText("Kaderatmosphäre",34,WolkeInk(),true));Gap(host,6);
   if(data==null||data.error!=null){
    Note(host,"DATENQUELLE",data?.error??"Kein lesbarer Kaderstand für diese Karriere.",Gold);
    return ScrollLeo(host);
   }
   var rows=data.players??Array.Empty<KaderPlayer42>();
   var morale=rows.Where(r=>r.morale.HasValue).GroupBy(r=>r.morale.Value).OrderByDescending(g=>g.Key).ToArray();
   var flags=WatchKader(rows);
   host.Children.Add(WolkeText("Kaderkatalog "+data.day+" · Save "+data.save_day+" · "+rows.Length+"/"+data.roster_total+" eindeutig zugeordnete Spieler",13,WolkeDim()));
   host.Children.Add(WolkeText("SPIELERMORAL "+morale.Sum(g=>g.Count())+"/"+rows.Length+"  ·  "+flags.Length+" Spielzeit-Hinweise  ·  FM-Kabinenwerte nicht ausgelesen",13,WolkeMint(),true));
   Gap(host,12);
   var layout=SplitLeo(1.7,-13,1);host.Children.Add(layout);
   var main=Stack();var rail=Stack();
   Add(layout,WolkeCard(main,16),0);Add(layout,rail,0,2);
   var ctl=new WrapPanel();main.Children.Add(ctl);
   var select=DarkSelect(183,new[]{"Alle Spieler","⚑ Spielzeit prüfen","Führung","Moralcode"},0);
   ctl.Children.Add(select);
   var search=new TextBox{Width=150,MinHeight=36,Padding=new Thickness(7,6,7,5),
     Background=Panel,Foreground=Text,BorderBrush=Line,ToolTip="Spieler oder Position suchen",Margin=new Thickness(4,0,5,0)};
   System.Windows.Automation.AutomationProperties.SetName(search,"Spieler oder Position suchen");ctl.Children.Add(search);
   if(!full)ctl.Children.Add(Btn("Vollbild & Anpinnen",false,()=>Max42("Kaderatmosphäre",()=>KaderAtmosphaere42(data,true))));
   ctl.Children.Add(Btn("Kabinenzettel",false,()=>Pin("Kabinenzettel · "+model.club,()=>KabinenzettelPanel42(data))));
   Gap(main,10);
   var table=Stack();main.Children.Add(table);
   var detail=Stack();
   rail.Children.Add(WolkeCard(detail,14));Gap(rail,8);
   Note(rail,"SPIELERMORAL",morale.Length>0?String.Join(" · ",morale.Select(g=>KMorale(g.First())+" "+g.Count()))+
        "\n"+morale.Sum(g=>g.Count())+"/"+rows.Length+" mit Moralcode. Bezeichnungen nach fmsave; keine Teamatmosphäre aus Einzelwerten.":"Keine Moralcodes gespeichert.",Mint);
   Note(rail,"⚑ SPIELZEIT PRÜFEN",flags.Length+" Spieler mit gehobenem Vertrags-Kaderstatus liegen unter 65 % des Medians dieser Gruppe bei Ligaminuten."+
        "\nLEO-Prüfhinweis, keine FM-Beschwerde. Verletzung, Rotation und Verpflichtung im Saisonverlauf können die Minuten erklären.",Gold);
   Note(rail,"FM-KABINENDATEN NICHT BELEGT","Kabinenatmosphäre, Teamzusammenhalt, Trainerunterstützung, Hierarchie, soziale Gruppen, Zufriedenheit und Versprechen sind in dieser Quelle nicht verfügbar."+
        (!data.mentoring?" Mentoring ist ebenfalls nicht lesbar.":""),Lilac);
   void Show(KaderPlayer42 p){
    detail.Children.Clear();
    if(p==null){Note(detail,"SPIELERDETAIL","Kein Spieler in dieser Auswahl.",Gold);return;}
    detail.Children.Add(WolkeText(p.name,24,WolkeInk(),true));Gap(detail,4);
    detail.Children.Add(WolkeText((p.positions??"Position offen")+"  ·  "+(p.status??"Vertrags-Kaderstatus offen"),13,WolkeDim()));
    Note(detail,"MORAL · "+KMorale(p),p.morale.HasValue?"FM-Code "+p.morale+" im Kaderkatalog. Nicht gleichbedeutend mit Zufriedenheit.":"Kein Moralwert belegt.",Mint);
    Note(detail,"LIGA · DIESE SAISON",KN(p.minutes)+" Minuten · "+KN(p.starts)+" Startelf · "+KN(p.subs)+" Einwechslungen",Sky);
    Note(detail,"FÜHRUNG & PROFIL","Führung "+KN(p.leadership)+" · Teamwork "+KN(p.teamwork)+"\nProfessionalität "+KN(p.professionalism)+" · Anpassungsfähigkeit "+KN(p.adaptability)+
         "\nSpielerattribute, keine Aussage über Kabinenrang.",Lilac);
    if(p.joined!=null||p.contract_end!=null)Note(detail,"VERTRAG","Beim Klub seit "+(p.joined??"offen")+" · Laufzeit bis "+(p.contract_end??"offen"),Sky);
   }
   void Row(KaderPlayer42 p){
    var b=Btn("",false,()=>Show(p));b.HorizontalAlignment=HorizontalAlignment.Stretch;b.HorizontalContentAlignment=HorizontalAlignment.Stretch;
    b.Margin=new Thickness(0,0,0,5);
    var line=SplitLeo(1.25,1.05,.95);
    Add(line,WolkeText((flags.Contains(p)?"⚑ ":"")+p.name,14,WolkeInk(),true),0);
    Add(line,WolkeText(KMorale(p),13,p.morale.HasValue?WolkeMint():WolkeDim()),0,1);
    Add(line,WolkeText(KN(p.minutes)+" Min. · "+KN(p.leadership)+" Füh.",12,WolkeDim()),0,2);
    b.Content=line;b.ToolTip=(p.status??"Kaderstatus offen")+" · "+p.positions;b.MinHeight=40;table.Children.Add(b);
   }
   void Render(){
    table.Children.Clear();
    var q=search.Text.Trim();
    var found=rows.Where(r=>q.Length==0||r.name.IndexOf(q,StringComparison.CurrentCultureIgnoreCase)>=0||
                             (r.positions??"").IndexOf(q,StringComparison.CurrentCultureIgnoreCase)>=0);
    switch(select.SelectedIndex){
     case 1:found=found.Where(r=>flags.Contains(r)).OrderBy(r=>r.minutes);break;
     case 2:found=found.Where(r=>r.leadership.HasValue).OrderByDescending(r=>r.leadership);break;
     case 3:found=found.OrderBy(r=>r.morale??99);break;
     default:found=found.OrderBy(r=>r.name);break;
    }
    var pp=found.ToArray();foreach(var p in pp)Row(p);
    if(pp.Length==0)Note(table,"Keine Treffer",select.SelectedIndex==1?"Unter den belegten Daten kein weiterer Spielzeit-Prüfhinweis.":"Suchbegriff ändern.",Gold);
    Show(pp.FirstOrDefault());
   }
   select.SelectionChanged+=(o,e)=>Render();search.TextChanged+=(o,e)=>Render();Render();
   return ScrollLeo(host);
  }
  public void TestKader42(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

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
 [DataContract] public class SynergyReq467 {
  [DataMember] public string revision,mode="duo";
  [DataMember] public int uid_a,uid_b,offset;
  [DataMember] public string sender_pos,receiver_pos,supply_kind;
 }
 public partial class Board {
  static TeamCompassReply46 ReadSynergy467(SynergyReq467 req){
   using(var m=new MemoryStream()){
    new DataContractJsonSerializer(typeof(SynergyReq467)).WriteObject(m,req);
    return Read44<TeamCompassReply46>("synergy_lab467.py",req.mode,m.ToArray(),45000);
   }
  }
  void OpenSynergy467(int? a=null,int? b=null)=>Pin("Synergie-Labor",()=>SynergyPanel467("duo",a,b));
  void OpenComboLab467(){navOpen466["data"]=true;navOpen466["data-off"]=true;CheckOfflineSnapshot();EndEmbedded();home=hub=training=roster=labOpen=false;embeddedPage="combo467";Build();}
  UIElement SynergyPanel467(string kind,int? first=null,int? second=null){
   var root=Stack();root.Children.Add(T(kind=="duo"?"DUO  /  SYNERGIE-LABOR":"CHANCEN  /  KOMBINATIONSLABOR",13,Mint,true));Gap(root,6);
   root.Children.Add(T(kind=="duo"?"Wer passt wirklich zusammen?":"Wer liefert für wen?",30,Text,true));
   root.Children.Add(T("CPU-Fachlogik · Charakter, Rollen, tatsächliche Aktionen und aktuelle Attribute separat. TEST ist keine Erfolgswahrscheinlichkeit.",13,Muted));Gap(root,9);
   var options=new WrapPanel{Margin=new Thickness(0,0,0,8)};root.Children.Add(options);
   var people=(model.club_info?.players??Array.Empty<WolkeClubPlayer>()).Where(v=>v.uid>0).GroupBy(v=>v.uid).Where(v=>v.Count()==1).Select(v=>v.Single()).OrderBy(v=>v.name).ToArray();
   var roster=people.Select(x=>new{uid=x.uid,name=x.name??"?",pos=x.positions??"-"}).Concat(model.xi_uid.Zip(model.xi,(id,name)=>new{uid=id,name=name??"?",pos="-"})).Concat(model.bench_uid.Zip(model.bench,(id,name)=>new{uid=id,name=name??"?",pos="-"})).Where(x=>x.uid>0).GroupBy(x=>x.uid).Select(v=>v.First()).ToArray();
   ComboBox a=null,b=null,sp=null,rp=null,sk=null;int offset=0;if(kind=="duo"){
    if(roster.Length<2){Note(root,"KEIN DUO","Zwei eindeutige Spieler im Kader erforderlich.",Gold);return ScrollLeo(root);}
    var items=roster.Select(v=>v.name+" | "+v.pos).ToArray();int ix=Array.FindIndex(roster,v=>v.uid==first),jx=Array.FindIndex(roster,v=>v.uid==second);
    a=DarkSelect(255,items,ix>=0?ix:0);b=DarkSelect(255,items,jx>=0?jx:(ix==1?0:1));options.Children.Add(a);options.Children.Add(b);
   }else{
    var pos=new[]{"Alle","TW","IV","LV","RV","LFV","RFV","DM","ZM","LM","RM","OM","LA","RA","LS","RS","ST"};sp=DarkSelect(120,pos,0);rp=DarkSelect(120,pos,0);sk=DarkSelect(120,new[]{"Alle","Pass","Flanke"},0);options.Children.Add(T("Geber",12,Muted));options.Children.Add(sp);options.Children.Add(T("Abnehmer",12,Muted));options.Children.Add(rp);options.Children.Add(sk);
   }
   var host=Stack();root.Children.Add(host);string revision=model.revision;int gen=0;
   async void Load(){
    int token=++gen;var q=new SynergyReq467{mode=kind,revision=revision};
    if(kind=="duo"){
     if(a.SelectedIndex<0||b.SelectedIndex<0||a.SelectedIndex==b.SelectedIndex){host.Children.Clear();Note(host,"DUO","Zwei verschiedene Spieler auswählen.",Gold);return;}
     q.uid_a=roster[a.SelectedIndex].uid;q.uid_b=roster[b.SelectedIndex].uid;
    }else{q.sender_pos=sp.SelectedIndex>0?sp.SelectedItem.ToString():null;q.receiver_pos=rp.SelectedIndex>0?rp.SelectedItem.ToString():null;q.supply_kind=sk.SelectedIndex>0?sk.SelectedItem.ToString():null;q.offset=offset;}
    host.Children.Clear();Note(host,"LABOR","Prüfe UIDs, Archiv und belegte Abschlussketten ...",Sky);
    try{
     var r=await Task.Run(()=>ReadSynergy467(q));if(token!=gen)return;host.Children.Clear();
     if(r==null||r.error!=null||r.schema!="leo.compass.ui.v1"||r.revision!=revision||model.revision!=revision){Note(host,"DATENSTAND",r?.error??"Datenstand gewechselt; Panel neu öffnen.",Gold);return;}
     host.Children.Add(T(r.title,24,Text,true));host.Children.Add(T("Attributstand "+r.day,12,Muted));Gap(host,6);Note(host,"LEO-BELEGLOGIK",r.note,Gold);
     foreach(var s in r.sections??Array.Empty<TeamCompassSection46>()){
      var box=Stack();box.Children.Add(T(s.title,17,Mint,true));var info=T(s.note??"",13,Muted);info.TextWrapping=TextWrapping.Wrap;box.Children.Add(info);Gap(box,6);
      var cards=new WrapPanel();foreach(var row in s.rows??Array.Empty<TeamCompassRow46>())cards.Children.Add(TeamCompassCard46(row));box.Children.Add(cards);
      var card=B(box,C("#182436"),12,12);card.Margin=new Thickness(0,0,0,9);host.Children.Add(card);
     }
    }catch(Exception e){if(token==gen){host.Children.Clear();Note(host,"LABOR NICHT VERFÜGBAR",e.Message,Gold);}}
   }
   options.Children.Add(Btn("Berechnen",true,()=>{offset=0;Load();}));if(kind=="combo"){options.Children.Add(Btn("Zurück",false,()=>{offset=Math.Max(0,offset-30);Load();}));options.Children.Add(Btn("Weiter",false,()=>{offset+=30;Load();}));options.Children.Add(Btn("Anpinnen",false,()=>Pin("Kombinationslabor",()=>SynergyPanel467("combo"))));}
   bool loaded=false;root.Loaded+=(o,e)=>{if(!loaded){loaded=true;Load();}};
   return ScrollLeo(root);
  }
  internal void TestSynergy467(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

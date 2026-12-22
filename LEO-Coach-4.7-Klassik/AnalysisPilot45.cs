using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Runtime.Serialization;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 [DataContract] public class KiReviewCard45 {
  [DataMember] public string id,title,reason,action,quality;
  [DataMember] public string[] source_ids;
 }
 [DataContract] public class KiReviewCoverage45 {
  [DataMember] public int? fixtures,with_result,goals_against,goals_with_unique_evidence,goals_with_associated_loss,
   match_window,matches_with_result,matches_with_complete_xg;
 }
 [DataContract] public class KiReview45 {
  [DataMember] public string schema,area,date,revision,origin,highlight,state,model_error;
  [DataMember] public string[] limitations;
  [DataMember] public KiReviewCard45[] cards;
  [DataMember] public KiReviewCoverage45 coverage;
 }
 public partial class Board {
  static KiReview45 ReadKiReview45(string area,bool askModel){
   var req=Encoding.UTF8.GetBytes((Start.ModelAllowed&&askModel)?"{\"model\":true}":"{\"model\":false}");
   return Read44<KiReview45>("app_review_bridge45.py",area,req);
  }
  UIElement KiAnalysisButton45(string area)=>Btn("KI-Analyse öffnen",false,()=>OpenKiAnalysis45(area));
  void DrawKiReview45(StackPanel panel,KiReview45 result,string area){
   if(result?.schema!="leo.review.preview.v1"||result.revision!=model.revision||result.area!=area||
      result.coverage==null||result.cards==null||
      (!(result.origin=="local_model"||result.origin=="evidence_rules"))||
      (result.highlight!=null&&!result.cards.Any(c=>c.id==result.highlight))||
      result.cards.Any(c=>c.source_ids==null||c.source_ids.Length==0))
       throw new IOException("Analyse passt nicht zum aktiven Archivstand.");
   panel.Children.Clear();
   var c=result.coverage;
   var coverage=area=="offensive"?
    DefV44(c.matches_with_result)+" Partien mit Ergebnis · "+DefV44(c.matches_with_complete_xg)+" mit vollständig erfasstem xG.":
    DefV44(c.with_result)+" Partien mit Ergebnis · "+DefV44(c.goals_against)+" Gegentore laut Ergebnis · "+
    DefV44(c.goals_with_unique_evidence)+" eindeutige Szenen · "+DefV44(c.goals_with_associated_loss)+" eindeutig zugeordnete eigene Ballverluste.";
   Note(panel,"DATENSTAND / "+result.date,coverage,Mint);
   if(result.model_error!=null)Note(panel,"REGELPLAN",result.model_error,Gold);
   if(result.cards.Length==0)
    Note(panel,"NICHT VERFÜGBAR","Keine ausreichenden Belege für eine Trainer-Empfehlung.",Gold);
   foreach(var row in result.cards.OrderByDescending(card=>card.id==result.highlight)){
    string head=(row.id==result.highlight?(result.origin=="local_model"?"KI-PRIORITÄT · ":"ZUERST PRÜFEN · "):"")+row.title;
    Note(panel,head,row.quality+" · "+row.reason+"\n"+row.action+"\nBelege: "+String.Join(", ",row.source_ids),row.id==result.highlight?Mint:Sky);
   }
   foreach(var s in result.limitations??Array.Empty<string>()) Note(panel,"GRENZE",s,Gold);
  }
  void OpenKiAnalysis45(string area){
   var w=new Window{Owner=this,Title="LEO KI-Analyse",Width=860,Height=680,WindowStartupLocation=WindowStartupLocation.CenterOwner,
      Background=BG,Foreground=Text};
   var s=Stack();s.Margin=new Thickness(16);
   s.Children.Add(WolkeText(area=="offensive"?"KI-Analyse · Offensive":"KI-Analyse · Defensive",24,WolkeInk(),true));
   var status=T("",12,Muted); var list=Stack();
   bool busy=false,closed=false;
   w.Closed+=(o,e)=>closed=true;
   async void Run(bool ask){
    ask=ask&&Start.ModelAllowed;
    if(busy)return;
    if(ask&&MessageBox.Show(w,"Qwen einmalig lokal starten und einen vorhandenen Befund priorisieren? Keine Daten verlassen LEO.",
       "Lokale KI",MessageBoxButton.YesNo,MessageBoxImage.Question)!=MessageBoxResult.Yes)return;
    busy=true;status.Text=ask?"Lokale KI prüft die belegten Befunde …":"Lese das lokale Spielarchiv …";
    try{
     var r=await Task.Run(()=>ReadKiReview45(area,ask));
     if(closed)return;
     CheckOfflineSnapshot();DrawKiReview45(list,r,area);status.Text=r.origin=="local_model"?"KI-Priorität geprüft. Die Befunde bleiben unverändert.":"Belegbasierte Auswertung.";
    }catch(Exception){if(!closed)status.Text="Keine belastbare KI-Auswertung. Die normale Spielanalyse bleibt verfügbar.";}
    finally{busy=false;}
   }
   if(Start.ModelAllowed)s.Children.Add(Btn("Lokale KI priorisieren lassen",true,()=>Run(true)));s.Children.Add(status);s.Children.Add(list);
   w.Content=ScrollLeo(s);w.Loaded+=(o,e)=>Run(false);w.ShowDialog();
  }
  internal void TestKiReview45(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

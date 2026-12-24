using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
namespace Leo {
 public partial class Board {
  string draftRevision;
  int[] draftOrder;
  void DraftLeo(Grid host){
   if(SkyLive10()){host.Children.Clear();var source=Stack();source.Children.Add(SkySourceBar10());source.Children.Add(SkyLineupCandidate10());Add(host,ScrollLeo(source),0,0);Add(host,SkyInteractivePitch10(),0,2);return;}
   var names=model.xi.Concat(model.bench).ToArray();
   if(draftOrder==null||draftRevision!=model.revision||draftOrder.Length!=names.Length){
    draftOrder=Enumerable.Range(0,names.Length).ToArray();draftRevision=model.revision;
   }
   var order=draftOrder;
   var ids=(model.xi_uid?.Length==model.xi.Length?model.xi_uid:new int[model.xi.Length])
       .Concat(model.bench_uid?.Length==model.bench.Length?model.bench_uid:new int[model.bench.Length]).ToArray();
   string rev=model.revision;
   int? picked=null;
   void Paint(){
    host.Children.Clear();
    void Swap(int a,int b){
     if(!Object.ReferenceEquals(order,draftOrder)||draftRevision!=model.revision)return;
     (order[a],order[b])=(order[b],order[a]);picked=null;Paint();
    }
    void List(int start,int count,int col,string title){
     var s=Stack();if(start==0)s.Children.Add(SkySourceBar10());s.Children.Add(T(title+"   ·   "+count,20,Text,true));Gap(s,6);
      if(start==0)s.Children.Add(T(marked>=0&&marked<model.tactics.Length?"Aktive Taktik: "+model.tactics[marked].name:"Aktive Taktik nicht eindeutig zugeordnet",13,Mint,true));
      else s.Children.Add(T("Kaderpositionen der Ersatzspieler",12,Muted));
      Gap(s,6);
     for(int i=start;i<start+count;i++){
      int j=i, person=order[i];string name=names[person];int uid=ids[person];
      string label=title+" · "+(i-start+1).ToString("00")+(i!=person?" · Entwurf":"");
      var assignment=i<model.xi.Length?ActivePlayerAssignment50(names[i],ids[i]):null;
      var natural=(model.club_info?.players??Array.Empty<WolkeClubPlayer>()).Where(x=>uid>0&&x.uid==uid&&x.name==name).Select(x=>x.positions).FirstOrDefault();
      string brief=assignment??(i<model.xi.Length?"Taktikrolle nicht eindeutig zugeordnet":natural??"Position offen");
      label=title+(i!=person?" · lokaler Entwurf":"")+"\n"+brief;
      var button=Btn((name??"–"),false,
        ()=>{OpenLineupDossier45(name,uid,rev,label);});
      var info=Stack();info.Children.Add(T((name??"–")+(i!=person?" · Entwurf":""),16,Text,true));
      foreach(var line in brief.Split('\n'))info.Children.Add(T(line,12,line.StartsWith("Mit Ball")?Mint:Muted));
      button.Content=info;button.HorizontalContentAlignment=HorizontalAlignment.Stretch;button.Margin=new Thickness(0,0,4,0);button.MinHeight=56;
      button.ToolTip=LineupTip45(name,uid,rev,label);if(marked>=0&&marked<model.tactics.Length&&i<model.xi.Length&&i==person){var t=model.tactics[marked];var slots=(t.mb??Array.Empty<Spot>()).Where(z=>z.starter==name).ToArray();if(slots.Length==1){var mb=slots[0];var obs=(t.ob??Array.Empty<Spot>()).Where(z=>z.identity==mb.identity).ToArray();button.ContextMenu=TacticRoleMenu53(mb,obs.Length==1?obs[0]:null,uid,name,label);}}
      ToolTipService.SetInitialShowDelay(button,330);ToolTipService.SetShowDuration(button,30000);
      button.AllowDrop=true;Point? down=null;
      button.PreviewMouseLeftButtonDown+=(o,e)=>down=e.GetPosition(host);
      button.PreviewMouseMove+=(o,e)=>{
       if(down.HasValue&&e.LeftButton==MouseButtonState.Pressed&&(e.GetPosition(host)-down.Value).Length>7){
        down=null;button.ReleaseMouseCapture();DragDrop.DoDragDrop(button,new DataObject("Leo.Lineup.Local",Tuple.Create(order,j)),DragDropEffects.Move);
       }
      };
      button.Drop+=(o,e)=>{
       var key=e.Data.GetData("Leo.Lineup.Local") as Tuple<int[],int>;
       if(key!=null&&Object.ReferenceEquals(key.Item1,order)&&key.Item2>=0&&key.Item2<order.Length)Swap(key.Item2,j);
      };
      var select=Btn(picked==i?"Gewählt":"Tausch",picked==i,()=>{
       if(picked.HasValue)Swap(picked.Value,j);else {picked=j;Paint();}
      });
      select.Tag="LineupSwap";select.ToolTip="Für einen lokalen Aufstellungstausch vormerken";
      var row=new DockPanel{Margin=new Thickness(0,0,0,5)};
      DockPanel.SetDock(select,Dock.Right);row.Children.Add(select);row.Children.Add(button);s.Children.Add(row);if(marked>=0&&marked<model.tactics.Length&&i<model.xi.Length&&i==person){var current=model.tactics[marked];var mb=SkySaveSlots10(current,"ip").Where(x=>x.uid==uid&&uid>0).ToArray();var ob=SkySaveSlots10(current,"oop").Where(x=>x.uid==uid&&uid>0).ToArray();var options=new WrapPanel();foreach(var slot in mb.Concat(ob)){var phaseSlot=slot;Button rb=null;rb=Btn((phaseSlot.phase=="ip"?"MB ":"OB ")+(SkyLocalRole10(phaseSlot)??phaseSlot.role??"Rolle offen")+" ▾",false,()=>SkyMenuOpen10(rb,SkyRoleMenu10(phaseSlot)));rb.FontSize=10;rb.Padding=new Thickness(3,2,3,2);options.Children.Add(rb);Button ib=null;ib=Btn((phaseSlot.phase=="ip"?"MB":"OB")+" PI ▾",false,()=>SkyMenuOpen10(ib,SkyInstructionMenu10(phaseSlot)));ib.FontSize=10;ib.Padding=new Thickness(3,2,3,2);options.Children.Add(ib);}if(options.Children.Count>0)s.Children.Add(options);}
     }

     if(col==0&&marked>=0&&marked<model.tactics.Length)WideBtn(s,"Taktik mit Spielfeld öffnen",false,()=>RouteLeo(false));
     if(col==2){
      Note(s,"LOKALER ENTWURF","Name anklicken: Spielerkarte. Mit Tausch oder Drag-and-drop umstellen. Der Entwurf gilt bis zum nächsten Save-Wechsel oder Programmende. Das Taktikboard zeigt weiterhin den gespeicherten Stand.",Sky);
      WideBtn(s,"Auf Save zurücksetzen",false,()=>{for(int j=0;j<order.Length;j++)order[j]=j;picked=null;Paint();});
      WideBtn(s,"Entwurf öffnen ↗",false,()=>{var xi=order.Take(model.xi.Length).Select(i=>names[i]).ToArray();Pin("Startelf · Entwurf",()=>ListCard("ENTWURF",xi,"01"));});
     }
     Add(host,B(ScrollLeo(s),Panel),0,col);
    }
    List(0,model.xi.Length,0,"Startelf");List(model.xi.Length,model.bench.Length,2,"Bank");
   }
   Paint();
  }
 }
}

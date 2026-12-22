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
     var s=Stack();s.Children.Add(T(title+"   ·   "+count,20,Text,true));Gap(s,8);
     for(int i=start;i<start+count;i++){
      int j=i, person=order[i];string name=names[person];int uid=ids[person];
      string label=title+" · "+(i-start+1).ToString("00")+(i!=person?" · Entwurf":"");
      var button=Btn((i-start+1).ToString("00")+"    "+(name??"–")+(i!=person?"    · Entwurf":""),false,
        ()=>{OpenLineupDossier45(name,uid,rev,label);});
      button.HorizontalContentAlignment=HorizontalAlignment.Left;button.Margin=new Thickness(0,0,4,0);button.MinHeight=36;
      button.ToolTip=LineupTip45(name,uid,rev,label);
      ToolTipService.SetInitialShowDelay(button,330);ToolTipService.SetShowDuration(button,16000);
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
      DockPanel.SetDock(select,Dock.Right);row.Children.Add(select);row.Children.Add(button);s.Children.Add(row);
     }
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

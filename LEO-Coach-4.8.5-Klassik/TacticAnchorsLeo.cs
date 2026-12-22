using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
namespace Leo {
 public partial class Board {
  bool tacticAnchorView;
  // 24 schematic anchor cells from the observed FM interface topology. Native placement IDs and suitability are not decoded.
  static bool AnchorCell(int row,int col)=>row==0?(col>=1&&col<=3):row==5?col==2:row>=1&&row<=4&&col>=0&&col<=4;
  static readonly double[] AnchorRowY={.16,.30,.46,.59,.73,.90};
  static readonly double[] AnchorColX={.15,.325,.50,.675,.85};
  static int AnchorRow(Spot s)=>Enumerable.Range(0,6).OrderBy(i=>Math.Abs(s.y.Value-AnchorRowY[i])).ThenBy(i=>i).First();
  static int AnchorCol(Spot s,int row)=>Enumerable.Range(0,5).Where(i=>AnchorCell(row,i)).OrderBy(i=>Math.Abs(s.x.Value-AnchorColX[i])).ThenBy(i=>i).First();
  UIElement AnchorPitchLeo(Spot[] spots,string phase){
   var outer=Stack();outer.Children.Add(T(phase+"  /  FORMATIONSANKER",15,Mint,true));outer.Children.Add(T("24 schematische Anker · Save-Positionen · keine native Rollenpassung oder Drag & Drop",11,Gold));Gap(outer,6);
   var grid=new Grid{Background=C("#19392E"),MinHeight=450};for(int i=0;i<6;i++)grid.RowDefinitions.Add(new RowDefinition());for(int i=0;i<5;i++)grid.ColumnDefinitions.Add(new ColumnDefinition());
   var valid=(spots??new Spot[0]).GroupBy(s=>s.identity).Where(g=>g.Count()==1).Select(g=>g.First()).Where(s=>ZoneAnchor(s)&&!s.provisional).ToArray();
   for(int row=0;row<6;row++)for(int col=0;col<5;col++){
    if(!AnchorCell(row,col))continue;int r=row,c=col;
    var slot=valid.Where(s=>AnchorRow(s)==r&&AnchorCol(s,r)==c).OrderBy(s=>s.identity).ToArray();
    var info=Stack();info.Children.Add(T(new[]{"ST","OM","M","DM","DEF","TW"}[r]+" · "+new[]{"L","HL","Z","HR","R"}[c],10,Muted,true));
    foreach(var s in slot){string name=TacticSlotName(s),label="Slot "+s.identity+" · "+(s.pos??"Rolle offen")+" · "+(s.role??"?");int uid=ExactTacticUid(s);var b=Btn(name,false,()=>{if(uid>0)OpenLineupDossier45(name,uid,model.revision,label);});b.FontSize=10;b.Padding=new Thickness(3,3,3,3);b.Margin=new Thickness(0,2,0,0);b.IsEnabled=uid>0;b.ToolTip=uid>0?(object)LineupTip45(name,uid,model.revision,label):label;info.Children.Add(b);}
    var card=B(info,slot.Length==0?C("#24463A"):slot.Length==1?C("#325F50"):C("#765D36"),4,4);card.Margin=new Thickness(2);card.ToolTip=slot.Length>1?"Mehrere gespeicherte Anker nahe derselben Rasterposition; native Spaltenzuordnung nicht belegt.":slot.Length>0?"Gespeicherter Positionsanker, nicht FM-Rolleneignung.":"Schematische Rasterposition; native erlaubte Position nicht geprüft.";Add(grid,card,r,c);
   }
   outer.Children.Add(grid);Gap(outer,6);outer.Children.Add(T(valid.Length+"/"+(spots?.Length??0)+" belegte Positionsanker · Leer = unbesetzt im Modell; Gold = mehrere nahe Slots, nicht Eignungsbewertung",11,Muted));return B(outer,Panel,12,10);
  }
  UIElement TacticAnchorsLeo(){var t=model.tactics[tactic];if(!combined)return AnchorPitchLeo(defending?t.ob:t.mb,defending?"OHNE BALL":"MIT BALL");var grid=SplitLeo(1,-8,1);Add(grid,AnchorPitchLeo(t.mb,"MIT BALL"),0);Add(grid,AnchorPitchLeo(t.ob,"OHNE BALL"),0,2);return grid;}
  static void TestAnchorTopology(){if(Enumerable.Range(0,6).Sum(r=>Enumerable.Range(0,5).Count(c=>AnchorCell(r,c)))!=24)throw new Exception("Anchor count");var g=new Spot{x=.5,y=.9};if(AnchorRow(g)!=5||AnchorCol(g,5)!=2)throw new Exception("GK anchor");}
 }
}
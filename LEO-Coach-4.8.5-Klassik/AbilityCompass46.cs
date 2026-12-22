using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
using System.Runtime.Serialization;

namespace Leo{
 [DataContract] public class AbilityCompassScore46{
  [DataMember] public string key,label,formula;
  [DataMember] public double? value;
  [DataMember] public int coverage;
  [DataMember] public bool complete,applicable;
 }
 public partial class Board{
  UIElement Compass46(Dossier42 d,bool full,bool compact=false){
   var p=Stack();
   p.Children.Add(WolkeText("LEO-ATTRIBUTKOMPASS  /  0–100",compact?10:13,WolkeMint(),true));
   var values=(d.compass??Array.Empty<AbilityCompassScore46>()).Where(x=>x.applicable).ToArray();
   if(values.Length==0){p.Children.Add(WolkeText("Attribute nicht vollständig belegt.",11,WolkeDim()));return p;}
   bool keeper=values.Any(x=>x.key=="gkindex")&&!values.Any(x=>x.key=="index");
   string[] keys=keeper?new[]{"gkindex","keeper","keeper_box","keeper_build"}:new[]{"index","air","ground","offense","defense"};
   if(full)keys=values.Select(x=>x.key).ToArray();
   var cells=new System.Windows.Controls.Primitives.UniformGrid{Columns=compact?3:(full?5:keys.Length)};
   foreach(var key in keys){
    var x=values.FirstOrDefault(v=>v.key==key);if(x==null)continue;
    var panel=Stack();
    var name=compact&&key=="index"?"Index":compact&&key=="gkindex"?"TW-Index":x.label;
    panel.Children.Add(WolkeText(name,compact?9:11,WolkeDim(),true));
    var figure=new Grid{Width=compact?43:67,Height=compact?43:67,HorizontalAlignment=HorizontalAlignment.Center};
    figure.Children.Add(new Ellipse{Stroke=Line,StrokeThickness=4,Margin=new Thickness(4)});
    var color=x.complete?Mint:WolkeDim();
    if(x.value.HasValue && x.value.Value>0){
     double r=compact?17.5:29.5,mid=(compact?43:67)/2.0;
     double angle=Math.Min(359.99,3.6*x.value.Value)*Math.PI/180;
     var geo=new StreamGeometry();
     using(var ctx=geo.Open()){
      ctx.BeginFigure(new Point(mid,mid-r),false,false);
      ctx.ArcTo(new Point(mid+r*Math.Sin(angle),mid-r*Math.Cos(angle)),new Size(r,r),0,angle>Math.PI,SweepDirection.Clockwise,true,false);
     }
     figure.Children.Add(new Path{Data=geo,Stroke=color,StrokeThickness=4,StrokeStartLineCap=PenLineCap.Round,StrokeEndLineCap=PenLineCap.Round});
    }
    var score=WolkeText(x.value.HasValue?x.value.Value.ToString("0")+(x.complete?"":"?"):"–",compact?13:18,WolkeInk(),true);
    score.HorizontalAlignment=HorizontalAlignment.Center;score.VerticalAlignment=VerticalAlignment.Center;
    figure.Children.Add(score);panel.Children.Add(figure);
    if(full)panel.Children.Add(WolkeText(x.coverage+" % Attribute belegt",10,WolkeDim()));
    var tile=WolkeCard(panel,compact?4:8);
    tile.Margin=new Thickness(0,0,4,4);
    tile.ToolTip=x.formula??"Berechnet aus FM-Attributen";
    cells.Children.Add(tile);
   }
   p.Children.Add(cells);
   if(full)p.Children.Add(WolkeText("Berechnete Attributqualität, nicht Saisonleistung, keine CA/PA- oder Match-Engine-Bewertung. ? = teilbelegt; fehlende Werte werden nicht ersetzt.",11,WolkeDim()));
   else if(!compact)p.Children.Add(WolkeText("Attribute · keine tatsächliche Spielleistung. Details im Profil.",11,WolkeDim()));
   return p;
  }
 }
}

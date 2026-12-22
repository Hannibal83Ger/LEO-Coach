using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;

namespace Leo {
 public partial class Board {
  readonly string DragPlayer="LEO.Native.MatchPlayer";
  string MatchKey {get{return Game.day+"|"+Game.name+"|"+Game.gf+"|"+Game.ga;}}
  void ChoosePlayer(int i){
    if(i<0||i>Game.actor_maps.Length)return;
    actorIndex=i;playIndex=0;Build();
  }
  UIElement MapPlayers(){
   var list=Stack();
   list.Children.Add(T("SPIELERFILTER   /   EIGENES TEAM",12,Mint,true));Gap(list,5);
   list.Children.Add(T("Anklicken oder auf das Spielfeld ziehen.",12,Muted));Gap(list,9);
   if(Game.actor_maps.Length==0){list.Children.Add(T("Keine eindeutigen Spieleraktionen für diese Partie.",12,Gold));return list;}
   var scrollBody=Stack();
   for(int i=0;i<=Game.actor_maps.Length;i++){
    int j=i;var cap=i==0?"Gesamtes Team":Game.actor_maps[i-1].name;
    if(i>0)cap+="  ·  "+Game.actor_maps[i-1].view.located+" Aktionen";
    var row=Btn(cap,i==actorIndex,()=>ChoosePlayer(j));
    row.HorizontalContentAlignment=HorizontalAlignment.Left;row.Margin=new Thickness(0,0,0,5);
    row.MinHeight=36;
    Point origin=new Point();
    row.PreviewMouseLeftButtonDown+=(o,e)=>origin=e.GetPosition(row);
    row.PreviewMouseMove+=(o,e)=>{
      if(e.LeftButton!=MouseButtonState.Pressed)return;
      var pos=e.GetPosition(row);
      if(Math.Abs(pos.X-origin.X)+Math.Abs(pos.Y-origin.Y)<8)return;
      var packet=new DataObject();packet.SetData(DragPlayer,MatchKey+"|"+j);
      DragDrop.DoDragDrop(row,packet,DragDropEffects.Link);
    };
    scrollBody.Children.Add(row);
   }
   list.Children.Add(new ScrollViewer{Content=scrollBody,MaxHeight=255,VerticalScrollBarVisibility=ScrollBarVisibility.Auto});
   Gap(list,12);return list;
  }
  int PlayerDrop(IDataObject data){
   if(data==null||!data.GetDataPresent(DragPlayer))return -1;
   var raw=data.GetData(DragPlayer) as string;
   var prefix=MatchKey+"|";int idx;
   if(raw==null||!raw.StartsWith(prefix,StringComparison.Ordinal)||!Int32.TryParse(raw.Substring(prefix.Length),out idx))return -1;
   return idx>=0&&idx<=Game.actor_maps.Length?idx:-1;
  }
  void EnableDrop(FrameworkElement e){
   e.AllowDrop=true;
   e.DragOver+=(x,a)=>{a.Effects=PlayerDrop(a.Data)>=0?DragDropEffects.Link:DragDropEffects.None;a.Handled=true;};
   e.Drop+=(x,a)=>{var i=PlayerDrop(a.Data);if(i>=0)ChoosePlayer(i);a.Handled=true;};
  }
  void Pin(string title,Func<UIElement> builder){CreatePinned(title,builder,true).Show();}
  Window CreatePinned(string title,Func<UIElement> builder,bool own){
   var w=new Window{Title=title,Width=980,Height=690,MinWidth=480,MinHeight=400,Background=BG,Foreground=Text,
       FontFamily=FontFamily,WindowStartupLocation=WindowStartupLocation.CenterOwner,ShowInTaskbar=false};
   if(own)w.Owner=this;
   var g=new Grid{Margin=new Thickness(18)};g.RowDefinitions.Add(Auto());g.RowDefinitions.Add(new RowDefinition());
   var tools=new StackPanel{Orientation=Orientation.Horizontal,Margin=new Thickness(0,0,0,10)};
   var pin=new CheckBox{Content="Festpinnen",Foreground=Text,VerticalAlignment=VerticalAlignment.Center,Margin=new Thickness(0,0,17,0)};
   pin.Checked+=(o,e)=>w.Topmost=true;pin.Unchecked+=(o,e)=>w.Topmost=false;
   tools.Children.Add(pin);
   tools.Children.Add(Btn("Klein",false,()=>{w.WindowState=WindowState.Normal;w.Width=640;w.Height=520;}));
   tools.Children.Add(Btn("Groß",false,()=>{w.WindowState=WindowState.Normal;w.Width=1120;w.Height=800;}));
   tools.Children.Add(Btn("Vollbild",false,()=>w.WindowState=WindowState.Maximized));
   Add(g,tools,0);Add(g,builder(),1);
   w.KeyDown+=(o,e)=>{if(e.Key==Key.Escape&&w.WindowState==WindowState.Maximized)w.WindowState=WindowState.Normal;};
   w.Content=g;return w;
  }
  void TestPinned(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
  void PinHub(){
   var m=Game;var k=mode;var name=Labels[k]+" · "+m.name;
   if(k>=10)Pin(name,()=>DesignBody(m,k));
   else if(k==0)Pin(name,()=>Overview(m));
   else if(k==6)Pin(name,()=>TeamAnalysis(m));
   else if(k==7)Pin(name,()=>PlayerAnalysis(m));
   else if(k==8)Pin(name,()=>DuoLab(m));
   else if(k==9)Pin(name,()=>Fingerprint(m));
   else {var frozen=MapGame;Pin(name,()=>Detail(frozen,k,true));}
  }
 }
}

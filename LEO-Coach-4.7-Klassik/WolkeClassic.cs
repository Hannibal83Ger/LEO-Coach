using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Interop;
using System.Windows.Threading;
using System.Runtime.InteropServices;

namespace Leo{
 internal sealed class WolkeClassicHost:HwndHost{
  readonly string page;
  Process child;IntPtr surface,root;
  DispatcherTimer timer;
  internal WolkeClassicHost(string key){page=key;Focusable=true;}
  [DllImport("user32.dll",CharSet=CharSet.Unicode,SetLastError=true)]
  static extern IntPtr CreateWindowEx(int ex,string klass,string name,int style,int x,int y,int w,int h,IntPtr parent,IntPtr id,IntPtr module,IntPtr init);
  [DllImport("user32.dll")] static extern bool DestroyWindow(IntPtr hwnd);
  [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr window,uint command);
  [DllImport("user32.dll")] static extern IntPtr SetFocus(IntPtr window);
  [DllImport("user32.dll")] static extern bool MoveWindow(IntPtr hwnd,int x,int y,int w,int h,bool repaint);
  [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr hwnd,out NativeRect rect);
  [DllImport("user32.dll")] static extern bool PostMessage(IntPtr hwnd,uint msg,IntPtr p,IntPtr l);
  [StructLayout(LayoutKind.Sequential)] struct NativeRect{public int left,top,right,bottom;}
  internal bool Connected=>root!=IntPtr.Zero&&child!=null&&!child.HasExited;
  protected override HandleRef BuildWindowCore(HandleRef parent){
   surface=CreateWindowEx(0,"STATIC","LEO Modul",unchecked((int)0x56000000),0,0,1,1,parent.Handle,IntPtr.Zero,IntPtr.Zero,IntPtr.Zero);
   if(surface==IntPtr.Zero)throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
   var p=Path.Combine(Start.Backend(),"Programm");
   var info=new ProcessStartInfo(Path.Combine(p,"runtime","pythonw.exe"),
    "-B -X utf8 \""+Path.Combine(p,"embedded_wolke.py")+"\" "+page+" "+surface.ToInt64()){
    UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden,WorkingDirectory=p};
   try{child=Process.Start(info);}
   catch(IOException){DestroyWindow(surface);surface=IntPtr.Zero;throw;}
   timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(120)};
   timer.Tick+=(o,e)=>LayoutChild();timer.Start();
   return new HandleRef(this,surface);
  }
  void LayoutChild(){
   if(surface==IntPtr.Zero)return;
   root=GetWindow(surface,5);
   if(root==IntPtr.Zero)return;
   NativeRect r;if(GetClientRect(surface,out r))MoveWindow(root,0,0,Math.Max(1,r.right-r.left),Math.Max(1,r.bottom-r.top),true);
  }
  protected override void OnWindowPositionChanged(Rect r){base.OnWindowPositionChanged(r);LayoutChild();}
  protected override bool TabIntoCore(System.Windows.Input.TraversalRequest request){
   if(root==IntPtr.Zero)return false;SetFocus(root);return true;
  }
  protected override void DestroyWindowCore(HandleRef handle){
   timer?.Stop();timer=null;
   if(root!=IntPtr.Zero)PostMessage(root,0x10,IntPtr.Zero,IntPtr.Zero);
   if(child!=null){var p=child;child=null;System.Threading.Tasks.Task.Run(()=>{try{if(!p.WaitForExit(3500))p.Kill();}catch(InvalidOperationException){}finally{p.Dispose();}});}
   if(handle.Handle!=IntPtr.Zero)DestroyWindow(handle.Handle);
   surface=root=IntPtr.Zero;
  }
 }
 public partial class Board{
  string embeddedPage;
  WolkeClassicHost embedded;
  void EndEmbedded(){
   embeddedPage=null;
   if(embedded!=null){embedded.Dispose();embedded=null;}
  }
  void OpenWolkeClassic(string key){
   if(!new[]{"standards","scout","mystic","history","data","training"}.Contains(key))return;
   if(embeddedPage==key&&embedded!=null)return;
   EndEmbedded();home=hub=training=roster=labOpen=false;embeddedPage=key;Build();
  }
  UIElement EmbeddedBody(){
   if(embedded==null)embedded=new WolkeClassicHost(embeddedPage);
   var p=new Grid();p.RowDefinitions.Add(Auto());p.RowDefinitions.Add(new RowDefinition());
   var header=Stack();header.Children.Add(WolkeText("LEO COACH   /   "+OldLabels[Array.IndexOf(OldKeys,embeddedPage)].ToUpperInvariant(),14,WolkeMint(),true));
   if(embeddedPage=="scout"){var ki=new WrapPanel();ki.Children.Add(Btn("KI-Einkaufskritiker",false,OpenKiScout45));
    ki.Children.Add(Btn("GEM-Wiedervorlage",false,OpenGemFollow45));header.Children.Add(ki);}
   if(embeddedPage=="training"){header.Children.Add(Btn("Wochenwerkstatt",false,SetTraining));header.Children.Add(Btn("FMF-Bibliothek",false,()=>OpenNative46(false)));} if(embeddedPage=="standards")header.Children.Add(Btn("FMF-Bibliothek / Übergabe",false,()=>OpenNative46(true)));
   Add(p,header,0);
   Add(p,embedded,1);return p;
  }
  bool IsEmbedded(string key)=>embeddedPage==key;
  internal void TestWolkeEmbed(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

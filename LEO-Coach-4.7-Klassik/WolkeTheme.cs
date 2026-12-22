using System;
using System.IO;
using System.Xml;
using System.Text.RegularExpressions;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Media;

namespace Leo{
 internal static class WolkeTheme{
  static readonly Lazy<Dictionary<string,string>> Table=new Lazy<Dictionary<string,string>>(Load);
  static Dictionary<string,string> Load(){
   var d=new Dictionary<string,string>(StringComparer.Ordinal);
   var p=Path.Combine(Start.AppRoot,"Design","Woelkchen-UI.svg");
   try{
    if(!File.Exists(p)||new FileInfo(p).Length>400000)return d;
    var doc=new XmlDocument{XmlResolver=null};
    using(var rd=XmlReader.Create(p,new XmlReaderSettings{DtdProcessing=DtdProcessing.Prohibit,XmlResolver=null}))doc.Load(rd);
    foreach(XmlNode n in doc.GetElementsByTagName("rect")){
     var id=n.Attributes?["id"]?.Value;var value=n.Attributes?["fill"]?.Value;
     if(id!=null&&value!=null&&Regex.IsMatch(id,@"^token-[a-z_]{1,24}$")&&Regex.IsMatch(value,@"^#[0-9A-Fa-f]{6}$"))
      d[id.Substring(6)]=value;
    }
   }catch(IOException){}catch(XmlException){}
   return d;
  }
  internal static string ColorFor(string key,string fallback){string v;return Table.Value.TryGetValue(key,out v)?v:fallback;}
  internal static SolidColorBrush BrushFor(string key,string fallback){
   var b=(SolidColorBrush)new BrushConverter().ConvertFromString(ColorFor(key,fallback));b.Freeze();return b;
  }
  internal static void Apply(Application a){
   a.Resources[SystemColors.ControlBrushKey]=BrushFor("well","#211936");
   a.Resources[SystemColors.ControlTextBrushKey]=BrushFor("text","#F8F6FF");
   a.Resources[SystemColors.WindowBrushKey]=BrushFor("background","#0C0A19");
   a.Resources[SystemColors.WindowTextBrushKey]=BrushFor("text","#F8F6FF");
   a.Resources[SystemColors.HighlightBrushKey]=BrushFor("violet","#BA91FF");
   a.Resources[SystemColors.HighlightTextBrushKey]=BrushFor("background","#0C0A19");
   var check=new Style(typeof(CheckBox));check.Setters.Add(new Setter(Control.ForegroundProperty,BrushFor("text","#F8F6FF")));
   check.Setters.Add(new Setter(Control.FontSizeProperty,13d));a.Resources[typeof(CheckBox)]=check;
   var bar=new Style(typeof(ProgressBar));bar.Setters.Add(new Setter(Control.ForegroundProperty,BrushFor("mint","#43F2D5")));
   bar.Setters.Add(new Setter(Control.BackgroundProperty,BrushFor("edge","#322755")));a.Resources[typeof(ProgressBar)]=bar;
   string mint=ColorFor("mint","#43F2D5"),edge=ColorFor("edge","#322755"),violet=ColorFor("violet","#BA91FF");
   string templates="<Style xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml' TargetType='Slider'>"+
     "<Setter Property='Height' Value='24'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='Slider'>"+
     "<Grid Background='Transparent' MinHeight='24'><Border CornerRadius='3' Height='6' Background='"+edge+"' VerticalAlignment='Center'/>"+
     "<Track x:Name='PART_Track' VerticalAlignment='Center' Height='24'>"+
     "<Track.DecreaseRepeatButton><RepeatButton Command='Slider.DecreaseLarge' Focusable='False'><RepeatButton.Template><ControlTemplate TargetType='RepeatButton'><Border Height='5' CornerRadius='3' Background='"+mint+"'/></ControlTemplate></RepeatButton.Template></RepeatButton></Track.DecreaseRepeatButton>"+
     "<Track.Thumb><Thumb Width='16' Height='16'><Thumb.Template><ControlTemplate TargetType='Thumb'><Ellipse Fill='"+mint+"' Stroke='"+violet+"' StrokeThickness='1.5'/></ControlTemplate></Thumb.Template></Thumb></Track.Thumb>"+
     "<Track.IncreaseRepeatButton><RepeatButton Command='Slider.IncreaseLarge' Focusable='False'><RepeatButton.Template><ControlTemplate TargetType='RepeatButton'><Border Background='Transparent'/></ControlTemplate></RepeatButton.Template></RepeatButton></Track.IncreaseRepeatButton>"+
     "</Track></Grid></ControlTemplate></Setter.Value></Setter></Style>";
   a.Resources[typeof(Slider)]=(Style)System.Windows.Markup.XamlReader.Parse(templates);
  }
 }
}

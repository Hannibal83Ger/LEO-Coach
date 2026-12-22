using System;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 public partial class Board {
  void AddSynergyPanel(StackPanel host,Tactic t) {
   if(t.synergies==null||t.synergies.Length==0)return;
   var list=Stack();
   list.Children.Add(T("Rollenplan, keine historische Spielzuordnung und kein Bonus.",12,Gold));
   foreach(var row in t.synergies)list.Children.Add(T(row,12,Text));
   var e=new Expander{Header="ROLLEN-SYNERGIEN  /  MIT & OHNE BALL",Foreground=Mint,Content=list,Margin=new Thickness(0,8,0,8)};
   host.Children.Add(e);
  }
 }
}

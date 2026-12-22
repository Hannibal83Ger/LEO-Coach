using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows;
using System.Windows.Controls;

namespace Leo {
 public partial class Board {
  static IEnumerable<DependencyObject> AstraChildren(DependencyObject root) {
   yield return root;
   foreach(var child in LogicalTreeHelper.GetChildren(root).OfType<DependencyObject>())
    foreach(var item in AstraChildren(child))yield return item;
  }
  static void AstraClick(Button b){b.RaiseEvent(new RoutedEventArgs(Button.ClickEvent,b));}
  void TestAstraInteractions(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
 }
}

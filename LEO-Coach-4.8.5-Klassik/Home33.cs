namespace Leo {
 public partial class Board {
  bool home=true;
  static readonly string[] OldKeys={"standards","scout","mystic","history","data","training"};
  static readonly string[] OldLabels={"Standards","Scouting & GEM","Mystic Stats","Verlauf","Leo & Daten","FM-Kalender & Bibliothek"};
  void NavHome(){EndEmbedded();labOpen=false;home=true;hub=false;roster=false;training=false;Build();}
 }
}

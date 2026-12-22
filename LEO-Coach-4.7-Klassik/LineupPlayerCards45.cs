using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;


namespace Leo {
 public partial class Board {
  readonly SemaphoreSlim lineupDossierThrottle45=new SemaphoreSlim(2);
  Task<Dossier42> LineupDossier45(int uid,string rev){
   if(uid<1)return Task.FromResult<Dossier42>(null);
   var key=rev+"|"+uid;
   if(dossierCache42.TryGetValue(key,out var existing)&&!(existing.IsCompleted&&
      (existing.IsFaulted||existing.IsCanceled||existing.Result?.error!=null)))return existing;
   if(dossierCache42.Count>=64)dossierCache42.Clear();
   return dossierCache42[key]=Load();
   async Task<Dossier42> Load(){
    await lineupDossierThrottle45.WaitAsync();
    try{return await Task.Run(()=>FetchDossier42(uid));}finally{lineupDossierThrottle45.Release();}
   }
  }
  static DossierSeason42 LineupSeason45(Dossier42 d){
   var rows=(d?.season??Array.Empty<DossierSeason42>()).Where(x=>String.Equals(x.club_name,d.club,StringComparison.Ordinal)).ToArray();
   var league=rows.Where(x=>x.kind=="league").ToArray();
   if(league.Length==1)return league[0];
   var total=rows.Where(x=>x.kind=="overall").ToArray();
   return total.Length==1?total[0]:null;
  }
  static bool PlayerMatches45(Dossier42 d,string name)=>d!=null&&d.error==null&&String.Equals(d.name,name,StringComparison.Ordinal);
  UIElement LineupIdentity45(string name,string label,Dossier42 d,bool big){
   var content=Stack();
   content.Children.Add(WolkeText(label.ToUpperInvariant(),11,WolkeMint(),true));
   content.Children.Add(WolkeText(name??"Unbesetzt",big?35:22,WolkeInk(),true));
   if(d!=null)content.Children.Add(WolkeText((d.club??"Verein offen")+" · "+(String.IsNullOrEmpty(d.positions)?"Position offen":d.positions)+
       (d.age.HasValue?" · "+F42(d.age)+" Jahre":"")+" · Katalog "+d.day,12,WolkeDim()));
   else content.Children.Add(WolkeText("Gespeicherte Aufstellung: "+model.day,12,WolkeDim()));
   var b=WolkeCard(content,big?17:11);b.BorderBrush=WolkeMint();return b;
  }
  UIElement LineupMetrics45(Dossier42 d,bool big){
   var s=Stack();var f=LineupSeason45(d);
   if(f==null){Note(s,"SAISONLEISTUNG","Keine eindeutig zugeordnete Liga- oder Vereinszeile.",Gold);return s;}
   s.Children.Add(WolkeText((f.label??"SAISON")+"   /   KATALOG "+d.day,11,WolkeMint(),true));Gap(s,7);
   var cells=new System.Windows.Controls.Primitives.UniformGrid{Columns=big?6:3};
   void Metric(string title,double? value,Brush color){
    var a=Stack();a.Children.Add(WolkeText(F42(value),big?27:20,color,true));
    a.Children.Add(WolkeText(title,11,WolkeDim()));var b=WolkeCard(a,big?10:7);
    b.Margin=new Thickness(0,0,4,4);cells.Children.Add(b);
   }
   Metric("Ø Note",f.average_rating,Mint);Metric("Tore",f.goals,Text);Metric("Vorlagen",f.assists,Text);
   Metric("Minuten",f.minutes,Sky);Metric("xG",f.expected_goals,Lilac);Metric("xA",f.expected_assists,Lilac);
   if(big){
    Metric("Schlüsselpässe",f.key_passes,Text);Metric("Progressive Pässe",f.progressive_passes,Text);
    Metric("Schüsse",f.shots,Text);Metric("Tacklings gewonnen",f.tackles_completed,Text);
    Metric("Bälle abgefangen",f.interceptions,Text);Metric("Paraden gehalten",f.saves_held,Text);
   }
   s.Children.Add(cells);
   var a=Rate(f.passes_completed,f.passes_attempted);
   if(a.HasValue&&a.Value>=0&&a.Value<=100){
    var rail=Stack();
    rail.Children.Add(WolkeText(F42(a)+" % Passquote · "+F42(f.passes_completed)+"/"+F42(f.passes_attempted),12,WolkeInk(),true));
    var bar=new Grid{Height=5,Margin=new Thickness(0,4,0,3)};
    bar.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(a.Value,GridUnitType.Star)});
    bar.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(100-a.Value,GridUnitType.Star)});
    Add(bar,new Border{Background=Mint,CornerRadius=new CornerRadius(2)},0,0);
    Add(bar,new Border{Background=Moss,CornerRadius=new CornerRadius(2)},0,1);
    rail.Children.Add(bar);s.Children.Add(WolkeCard(rail,7));
   }
   return s;
  }
  ToolTip LineupTip45(string name,int uid,string rev,string label){
   var panel=Stack();panel.Width=368;
   var tip=new ToolTip{Content=panel,Background=BG,Foreground=Text,BorderBrush=Line,Padding=new Thickness(9),
      Placement=System.Windows.Controls.Primitives.PlacementMode.Right};
   panel.Children.Add(LineupIdentity45(name,label,null,false));
   int opening=0;
   tip.Opened+=async (o,e)=>{
    var token=++opening;
    panel.Children.Clear();panel.Children.Add(LineupIdentity45(name,label,null,false));
    if(uid>0)panel.Children.Add(WolkeText("Lade den verknüpften Spielerkatalog …",12,WolkeDim()));
    var d=await LineupDossier45(uid,rev);
    await Dispatcher.InvokeAsync(()=>{
    if(token!=opening)return;
    panel.Children.Clear();
    bool valid=rev==model.revision&&PlayerMatches45(d,name);
    panel.Children.Add(LineupIdentity45(name,label,valid?d:null,false));Gap(panel,7);
    if(valid){
     panel.Children.Add(LineupMetrics45(d,false));
     panel.Children.Add(Compass46(d,false,true));
     if(d.contract_end!=null)panel.Children.Add(WolkeText("Vertrag bis "+d.contract_end,12,WolkeDim()));
    }else panel.Children.Add(WolkeText("Kein eindeutig verknüpftes Spielerprofil.",12,Gold));
    Gap(panel,5);panel.Children.Add(WolkeText("Klick: große Spielerkarte mit Profil und Karriere",11,WolkeMint(),true));
    });
   };
   tip.Closed+=(o,e)=>opening++;
   return tip;
  }
  Window OpenLineupDossier45(string name,int uid,string rev,string label){
   var p=Stack();
   p.Children.Add(LineupIdentity45(name,label,null,true));
   p.Children.Add(WolkeText("Lade das Spielerdossier …",13,WolkeDim()));
   var w=CreatePinned((name??"Spieler")+"  /  Spielerkarte",()=>ScrollLeo(p),true);
   w.Width=1200;w.Height=840;
   w.Loaded+=async (o,e)=>{
    var d=await LineupDossier45(uid,rev);
    await Dispatcher.InvokeAsync(()=>{
    if(!w.IsLoaded)return;
    p.Children.Clear();bool verified=rev==model.revision&&PlayerMatches45(d,name);
    p.Children.Add(LineupIdentity45(name,label,verified?d:null,true));
    if(!verified){Note(p,"SPIELERKARTE","Kein eindeutig verknüpftes Profil für diesen Datenstand.",Gold);return;}
    Gap(p,9);p.Children.Add(LineupMetrics45(d,true));Gap(p,10);
    p.Children.Add(PlayerDevelopmentButton45(uid));p.Children.Add(Btn("Soll-Ist-Kompass",false,()=>OpenSollCompass46(uid)));
    DossierDetails42(p,d,true);
    });
   };
   if(testLineupDossier45){w.ShowInTaskbar=false;w.ShowActivated=false;w.Opacity=0;}
   w.Show();return w;
  }
  bool testLineupDossier45;
  internal void TestLineupCards45(){ throw new System.NotSupportedException("Private acceptance fixture is not distributed with the public source preview."); }
  static void PumpUntil(Func<bool> ready){
   var end=DateTime.UtcNow.AddSeconds(12);
   var frame=new System.Windows.Threading.DispatcherFrame();
   var t=new System.Windows.Threading.DispatcherTimer{Interval=TimeSpan.FromMilliseconds(50)};
   bool good=false;
   t.Tick+=(o,e)=>{if((good=ready())||DateTime.UtcNow>=end)frame.Continue=false;};
   t.Start();try{System.Windows.Threading.Dispatcher.PushFrame(frame);}finally{t.Stop();}
   if(!good)throw new IOException("Spielerkarte nicht aufgebaut.");
  }
 }
}

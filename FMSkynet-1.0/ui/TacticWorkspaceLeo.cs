using System;
using System.Linq;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
namespace Leo {
 public partial class Board {
  bool tacticZoneOverlay, tacticTeamInstructions;
  // Geometric model only. Source coordinates are the existing slot anchors, not tracking data.
  static bool ZoneAnchor(Spot s) => s!=null && s.x.HasValue && s.y.HasValue && !double.IsNaN(s.x.Value) && !double.IsNaN(s.y.Value) && s.x.Value>=0 && s.x.Value<=1 && s.y.Value>=0 && s.y.Value<=1;
  static Spot[] ZoneSlots(Spot[] spots,int col,int row){
   // Five lanes/five depth bands; one slot counted at most once per cell. Provisional anchors excluded.
   double cx=(col+.5)/5d,cy=(row+.5)/5d;
   return (spots??new Spot[0]).Where(s=>ZoneAnchor(s)&&!s.provisional).GroupBy(s=>s.identity).Where(g=>g.Count()==1).Select(g=>g.First())
    .Where(s=>Math.Abs(s.x.Value-cx)<=.15 && Math.Abs(s.y.Value-cy)<=.15)
    .OrderBy(s=>Math.Pow(s.x.Value-cx,2)+Math.Pow(s.y.Value-cy,2)).ThenBy(s=>s.identity).ToArray();
  }
  string TacticSlotName(Spot s)=>marked==tactic&&!String.IsNullOrWhiteSpace(s.starter)?s.starter:(s.pos??"Position offen");
  static string PhaseLabel50(Spot s)=>s==null?"Nicht zugeordnet":(s.pos??"Position offen")+" / "+(s.role??"Rolle offen")+(s.provisional?" (unbestätigt)":"");
  string ActivePlayerAssignment50(string name,int uid=0){
   if(model.tactics==null||marked<0||marked>=model.tactics.Length||String.IsNullOrWhiteSpace(name))return null;
   if(uid>0&&(model.xi_uid==null||model.xi==null||model.xi_uid.Length!=model.xi.Length||Enumerable.Range(0,model.xi.Length).Count(i=>model.xi_uid[i]==uid&&model.xi[i]==name)!=1))return null;
   var t=model.tactics[marked];var slots=(t.mb??Array.Empty<Spot>()).Where(s=>s.starter==name).ToArray();
   if(slots.Length!=1)return null;var m=slots[0];var obs=(t.ob??Array.Empty<Spot>()).Where(s=>s.identity==m.identity).ToArray();
   return "Mit Ball: "+PhaseLabel50(m)+"\nOhne Ball: "+PhaseLabel50(obs.Length==1?obs[0]:null);
  }
  int ExactTacticUid(Spot s){
   if(marked!=tactic||s==null||String.IsNullOrEmpty(s.starter)||model.xi==null||model.xi_uid==null||model.xi.Length!=model.xi_uid.Length)return 0;
   // Reject ambiguous names. No cross-career resolution or guessing by position.
   var hits=Enumerable.Range(0,model.xi.Length).Where(i=>String.Equals(model.xi[i],s.starter,StringComparison.Ordinal)).ToArray();
   return hits.Length==1?model.xi_uid[hits[0]]:0;
  }
  UIElement ZoneGridPitch(Spot[] spots,string phase){
   var source=spots??new Spot[0]; if(tacticRoleZones)spots=RoleZoneAnchors(source,phase=="OHNE BALL"?"ob":"mb"); var outer=Stack();outer.Children.Add(T(phase+(tacticRoleZones?"  /  ROLLEN-ZONENMODELL":"  /  LEO-ZONENMODELL"),15,Mint,true));
   outer.Children.Add(T("Rechnerische Positionsnähe, keine Laufwege",11,Muted));Gap(outer,8);
   if(tacticRoleZones)outer.Children.Add(T(DebugUiEnabled()?"Rollenrichtung ± eine halbe Gitterzelle; "+spots.Length+"/"+source.Length+" belegte Rollenanker. Nicht die FM-Vorschau.":"Schematische Rollenrichtung; keine tatsächlichen Laufwege.",11,Muted)); var grid=new Grid{Background=C("#173C32"),MinHeight=450};
   for(int i=0;i<5;i++){grid.RowDefinitions.Add(new RowDefinition());grid.ColumnDefinitions.Add(new ColumnDefinition());}
   for(int y=0;y<5;y++)for(int x=0;x<5;x++){
    var slots=ZoneSlots(spots,x,y);var items=Stack();items.Children.Add(T(slots.Length+" SLOT"+(slots.Length==1?"":"S"),10,Muted,true));
    foreach(var s in slots.Take(3)){
     var uid=ExactTacticUid(s);var name=TacticSlotName(s);var detail=phase+": "+PhaseLabel50(s)+(DebugUiEnabled()?" / Slot "+s.identity:"");
     var chip=Btn(name,false,()=>{if(uid>0)OpenLineupDossier45(name,uid,model.revision,detail);});chip.Padding=new Thickness(3,2,3,2);chip.FontSize=10;chip.Margin=new Thickness(0,2,0,0);chip.IsEnabled=uid>0;
     chip.ToolTip=uid>0?(object)LineupTip45(name,uid,model.revision,detail):detail;items.Children.Add(chip);
    }
    if(slots.Length>3)items.Children.Add(T("+"+(slots.Length-3)+" weitere",10,Muted));
    var cell=B(items,C(slots.Length==0?"#704438":slots.Length==1?"#71603A":slots.Length==2?"#365C49":"#27684E"),3,5);
    cell.BorderBrush=C("#88A89C");cell.Margin=new Thickness(1);cell.ToolTip=phase+" · Zone "+(y+1)+"/"+(x+1)+"\n"+String.Join("\n",slots.Select(s=>TacticSlotName(s)+" · "+(s.role??"Rolle offen")))+"\nKeine Aussage zu realen Laufwegen oder Deckung.";
    Add(grid,cell,y,x);
   }
   outer.Children.Add(grid);Gap(outer,6);
   int missing=tacticRoleZones?source.Length-spots.Length:(spots??new Spot[0]).Count(s=>!ZoneAnchor(s)||s.provisional);
   outer.Children.Add(T("Orange 0 · Gold 1 · Grün 2+ nahe Slots. "+(missing>0?missing+" ungesicherte Anker nicht berechnet.":"Alle Anker verwendbar."),11,Muted));
   return BetaCard50(outer);
  }
  UIElement TacticFormationLeo(){
   if(SkyLive10())return SkyInteractivePitch10();if(tacticAnchorView)return TacticAnchorsLeo();if(!tacticZoneOverlay)return SkyInteractivePitch10();
   var current=model.tactics[tactic];
   if(!combined)return ZoneGridPitch(defending?current.ob:current.mb,defending?"OHNE BALL":"MIT BALL");
   var duo=SplitLeo(1,-8,1);Add(duo,ZoneGridPitch(current.mb,"MIT BALL"),0);Add(duo,ZoneGridPitch(current.ob,"OHNE BALL"),0,2);return duo;
  }
  UIElement TacticRosterLeo(){
   var right=Stack();right.Children.Add(T("TAKTIK · AUFSTELLUNG",14,Mint,true));Gap(right,5);
   var t=model.tactics[tactic];
   for(int i=0;i<model.tactics.Length;i++){int j=i;WideBtn(right,model.tactics[i].name,i==tactic,()=>{tactic=j;Build();});}
   right.Children.Add(T("Mentalität: "+(t.mentality??"Nicht bestätigt"),12,Muted));Gap(right,7);
   if(marked!=tactic)right.Children.Add(T("Taktik nicht aktiv markiert: Spielerzuordnung nicht angezeigt.",11,Gold));
   foreach(var slot in (t.mb??new Spot[0]).OrderBy(s=>s.identity)){
    var obRows=(t.ob??new Spot[0]).Where(s=>s.identity==slot.identity).ToArray();var ob=obRows.Length==1?obRows[0]:null;var name=TacticSlotName(slot);int uid=ExactTacticUid(slot);
    string label="Mit Ball: "+PhaseLabel50(slot)+"\nOhne Ball: "+PhaseLabel50(ob);
    var row=new DockPanel{Margin=new Thickness(0,0,0,3)};
    var b=Btn(name,false,()=>{if(uid>0)OpenLineupDossier45(name,uid,model.revision,label);});b.Padding=new Thickness(6,3,6,3);b.HorizontalContentAlignment=HorizontalAlignment.Stretch;b.IsEnabled=uid>0;
    var info=Stack();info.Children.Add(T(name,15,Text,true));info.Children.Add(T("MB: "+PhaseLabel50(slot)+RoleDraftLabel53(slot,"mb"),12,Mint));info.Children.Add(T("OB: "+PhaseLabel50(ob)+RoleDraftLabel53(ob,"ob"),12,Muted));b.Content=info;
    b.ToolTip=uid>0?(object)LineupTip45(name,uid,model.revision,label):label;b.ContextMenu=TacticRoleMenu53(slot,ob,uid,name,label);row.Children.Add(b);right.Children.Add(row);
   }
   Gap(right,8);right.Children.Add(T("ERSATZBANK",12,Mint,true));
   for(int i=0;i<(model.bench?.Length??0);i++){var name=model.bench[i];int uid=model.bench_uid!=null&&model.bench_uid.Length==model.bench.Length?model.bench_uid[i]:0;var b=Btn(name,false,()=>{if(uid>0)OpenLineupDossier45(name,uid,model.revision,"Ersatzbank");});b.Padding=new Thickness(6,3,6,3);b.IsEnabled=uid>0;b.HorizontalContentAlignment=HorizontalAlignment.Left;b.ToolTip=uid>0?(object)LineupTip45(name,uid,model.revision,"Ersatzbank"):"Spielerprofil nicht zugeordnet";right.Children.Add(b);}
   Gap(right,7);WideBtn(right,"Alle Taktikdetails / Aktiv markieren",false,()=>Pin("Taktikdetails",Sidebar));
   return B(ScrollLeo(right),Panel,12,10);
  }
  UIElement TacticWorkspaceLeo(){
   var outer=new Grid();outer.RowDefinitions.Add(Auto());outer.RowDefinitions.Add(Auto());outer.RowDefinitions.Add(new RowDefinition());Add(outer,SkySourceBar10(),0);
   var nav=new WrapPanel();nav.Children.Add(Btn("Formationen / Rollen",!tacticTeamInstructions,()=>{tacticTeamInstructions=false;Build();}));nav.Children.Add(Btn("Teamanweisungen",tacticTeamInstructions,()=>{tacticTeamInstructions=true;Build();}));
   if(!tacticTeamInstructions&&!SkyLive10())nav.Children.Add(Btn("Zonen-Overlay",tacticZoneOverlay&&!tacticRoleZones&&!tacticAnchorView,()=>{tacticZoneOverlay=!tacticZoneOverlay||tacticRoleZones||tacticAnchorView;tacticRoleZones=false;tacticAnchorView=false;if(tacticZoneOverlay&&combined)averaged=false;Build();}));
   if(!tacticTeamInstructions&&!SkyLive10())nav.Children.Add(Btn("Rollen-Zonenmodell",tacticZoneOverlay&&tacticRoleZones&&!tacticAnchorView,()=>{tacticZoneOverlay=!tacticRoleZones||!tacticZoneOverlay||tacticAnchorView;tacticRoleZones=tacticZoneOverlay;tacticAnchorView=false;if(tacticZoneOverlay&&combined)averaged=false;Build();}));
   if(!tacticTeamInstructions&&!SkyLive10())nav.Children.Add(Btn("24 Formationsanker",tacticAnchorView,()=>{tacticAnchorView=!tacticAnchorView;tacticZoneOverlay=false;tacticRoleZones=false;if(tacticAnchorView&&combined)averaged=false;Build();}));
   if(tacticZoneOverlay||tacticAnchorView)nav.Children.Add(Btn("Interaktive Formation",false,()=>{tacticZoneOverlay=tacticAnchorView=tacticRoleZones=false;Build();}));
   if(!SkyLive10())nav.Children.Add(Btn("Taktik wählen / lokal aktiv markieren",false,()=>Pin("Taktikdetails (nur Save-Puffer)",Sidebar)));Add(outer,nav,1);var content=SplitLeo(3,-12,1);
   Add(content,tacticTeamInstructions?ScrollLeo(SkyTeamPanel10(true)):TacticFormationLeo(),0);
   var side=Stack();if(!tacticTeamInstructions){var team=new Expander{Header="Teamtaktik · Mit / Ohne Ball",IsExpanded=true,Foreground=Mint,Content=SkyTeamPanel10()};side.Children.Add(team);Gap(side,7);}
   var rosterExp=new Expander{Header=SkyLive10()?"RAM-Aufstellungskandidaten":"Save-Aufstellung / gespeicherte Taktiken",IsExpanded=tacticTeamInstructions,Foreground=Mint,Content=SkyLive10()?SkyLineupCandidate10():TacticRosterLeo()};side.Children.Add(rosterExp);Add(content,ScrollLeo(side),0,2);Add(outer,content,2);return outer;
  }
  public static void SelfTestTacticZones(){ TestRoleZoneAnchors();TestAnchorTopology();
   var a=new Spot{identity=1,x=.1,y=.1};var b=new Spot{identity=2,x=.2,y=.1};var c=new Spot{identity=3,x=.1,y=.1,provisional=true};var d=new Spot{identity=4,x=null,y=.1};
   if(ZoneSlots(new[]{a,b,c,d},0,0).Select(s=>s.identity).SequenceEqual(new[]{1,2})==false)throw new Exception("Zonen-Zuordnung");
   if(ZoneSlots(new[]{a,a},0,0).Length!=0||ZoneSlots(new[]{a,b,c,d},4,4).Length!=0)throw new Exception("Zonen-Isolation");
  }
 }
}

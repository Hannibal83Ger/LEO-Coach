using System;
using System.Linq;
using System.Collections.Generic;
namespace Leo {
 public partial class Board {
  bool tacticRoleZones;
  // Exact phase/name labels from Rollen-DE.json. Trait groups follow role_synergy41.py;
  // directions are illustrative LEO hypotheses, not FM-preview coordinates or measured runs.
  static readonly HashSet<string> KnownZoneRoles=new HashSet<string>(StringComparer.Ordinal){
   "mb|Ballspielender Torwart",
   "mb|Torwart",
   "mb|Kompromissloser Torwart",
   "ob|Torwart",
   "ob|Linientorwart",
   "ob|Libero-Torwart",
   "mb|Aufrückender Innenverteidiger",
   "mb|Spielaufbauender Innenverteidiger",
   "mb|Innenverteidiger",
   "mb|Kompromissloser Innenverteidiger",
   "mb|Hinterlaufender Halbraumverteidiger",
   "mb|Halbraumverteidiger",
   "mb|Außenverteidiger",
   "mb|Inverser Außenverteidiger",
   "mb|Inverser Flügelverteidiger",
   "mb|Spielmachender Flügelverteidiger",
   "mb|Flügelverteidiger",
   "mb|Vorgeschobener Flügelverteidiger",
   "ob|Innenverteidiger",
   "ob|Absichernder Innenverteidiger",
   "ob|Absichernder Halbraumverteidiger",
   "ob|Stoppender Innenverteidiger",
   "ob|Stoppender Halbraumverteidiger",
   "ob|Halbraumverteidiger",
   "ob|Außenverteidiger",
   "ob|Abwartender Außenverteidiger",
   "ob|Pressender Außenverteidiger",
   "ob|Abwartender Flügelverteidiger",
   "ob|Pressender Flügelverteidiger",
   "ob|Flügelverteidiger",
   "mb|Box-to-Box-Spieler",
   "mb|Box-to-Box-Spielmacher",
   "mb|Tiefer Spielmacher",
   "mb|Defensiver Mittelfeldspieler",
   "mb|Abkippender Sechser",
   "mb|Vorgeschobener Spielmacher",
   "mb|Offensiver Mittelfeldspieler",
   "mb|Zentraler Mittelfeldspieler",
   "mb|Halbraumspieler",
   "mb|Spielmacher",
   "mb|Weiter Achter",
   "mb|Halbraumflügel",
   "mb|Äußerer Spielmacher",
   "mb|Äußerer Mittelfeldspieler",
   "mb|Flügelspieler",
   "ob|Defensiver Mittelfeldspieler",
   "ob|Halbverteidiger",
   "ob|Pressender Sechser",
   "ob|Abschirmender Sechser",
   "ob|Flügelsichernder Sechser",
   "ob|Zentraler Mittelfeldspieler",
   "ob|Pressender Achter",
   "ob|Abschirmender Achter",
   "ob|Flügelsichernder Achter",
   "ob|Mitarbeitender Außenspieler",
   "ob|Äußerer Mittelfeldspieler",
   "ob|Äußerer Umschaltspieler",
   "mb|Freigeist",
   "mb|Zweiter Stürmer",
   "mb|Inverser Außenstürmer",
   "mb|Außenstürmer",
   "mb|Mittelstürmer",
   "mb|Halbraumstürmer",
   "mb|Hängende Spitze",
   "mb|Falsche Neun",
   "mb|Knipser",
   "mb|Zielspieler",
   "ob|Offensiver Mittelfeldspieler",
   "ob|Zentraler Umschaltzehner",
   "ob|Ausweichender Umschaltzehner",
   "ob|Mitarbeitender Zehner",
   "ob|Inverser Umschaltflügel",
   "ob|Mitarbeitender Flügelspieler",
   "ob|Umschaltflügel",
   "ob|Flügelspieler",
   "ob|Zentraler Umschaltstürmer",
   "ob|Mittelstürmer",
   "ob|Ausweichender Umschaltstürmer",
   "ob|Mitarbeitender Mittelstürmer",
  };
  static readonly HashSet<string> InwardRoleZones=new HashSet<string>{"mb|Inverser Außenstürmer","mb|Halbraumflügel","mb|Äußerer Spielmacher","mb|Außenstürmer","mb|Inverser Außenverteidiger","mb|Inverser Flügelverteidiger","mb|Spielmachender Flügelverteidiger","ob|Inverser Umschaltflügel"};
  static readonly HashSet<string> WideRoleZones=new HashSet<string>{"mb|Flügelspieler","mb|Äußerer Mittelfeldspieler","mb|Weiter Achter","ob|Flügelsichernder Sechser","ob|Flügelsichernder Achter","ob|Umschaltflügel","ob|Äußerer Umschaltspieler","ob|Flügelspieler","ob|Äußerer Mittelfeldspieler","mb|Hinterlaufender Halbraumverteidiger","mb|Flügelverteidiger","mb|Vorgeschobener Flügelverteidiger"};
  static readonly HashSet<string> AdvanceRoleZones=new HashSet<string>{"mb|Aufrückender Innenverteidiger","mb|Hinterlaufender Halbraumverteidiger","mb|Flügelverteidiger","mb|Vorgeschobener Flügelverteidiger","mb|Halbraumspieler","mb|Zweiter Stürmer","mb|Halbraumstürmer","mb|Box-to-Box-Spieler","mb|Box-to-Box-Spielmacher","ob|Stoppender Innenverteidiger","ob|Stoppender Halbraumverteidiger","ob|Pressender Außenverteidiger","ob|Pressender Flügelverteidiger","ob|Pressender Sechser","ob|Pressender Achter","mb|Knipser","mb|Außenstürmer"};
  static readonly HashSet<string> RetreatRoleZones=new HashSet<string>{"mb|Abkippender Sechser","mb|Hängende Spitze","mb|Falsche Neun","ob|Halbverteidiger","ob|Absichernder Innenverteidiger","ob|Absichernder Halbraumverteidiger","ob|Abwartender Außenverteidiger","ob|Abwartender Flügelverteidiger","ob|Mitarbeitender Flügelspieler","ob|Mitarbeitender Außenspieler","ob|Mitarbeitender Mittelstürmer","ob|Mitarbeitender Zehner"};
  static Spot RoleZoneAnchor(Spot s,string phase){
   if(!ZoneAnchor(s)||s.provisional||String.IsNullOrWhiteSpace(s.role)||s.role.Contains("?"))return null;
   string role=phase+"|"+s.role;
   if(!KnownZoneRoles.Contains(role))return null;
   double x=s.x.Value,y=s.y.Value;
   // One half grid cell is a fixed visual convention, never an engine calibration.
   const double delta=.10;
   if(InwardRoleZones.Contains(role)&&Math.Abs(x-.5)>.15)x+=(x<.5?1:-1)*delta;
   if(WideRoleZones.Contains(role)&&Math.Abs(x-.5)>.15)x+=(x<.5?-1:1)*delta;
   if(AdvanceRoleZones.Contains(role))y-=delta;
   if(RetreatRoleZones.Contains(role))y+=delta;
   x=Math.Max(0,Math.Min(1,x));y=Math.Max(0,Math.Min(1,y));
   return new Spot{slot=s.slot,identity=s.identity,x=x,y=y,starter=s.starter,pos=s.pos,role=s.role,role_note=s.role_note,candidates=s.candidates};
  }
  static Spot[] RoleZoneAnchors(Spot[] spots,string phase)=> (spots??new Spot[0]).GroupBy(s=>s.identity).Where(g=>g.Count()==1).Select(g=>RoleZoneAnchor(g.First(),phase)).Where(s=>s!=null).ToArray();
  static void TestRoleZoneAnchors(){
   var s=new Spot{identity=5,x=.1,y=.3,role="Inverser Au\u00dfenst\u00fcrmer"};
   var a=RoleZoneAnchor(s,"mb"); if(a==null||Math.Abs(a.x.Value-.2)>.0001||s.x!=.1)throw new Exception("Role inside / original changed");
   s.role="Fl\u00fcgelspieler";a=RoleZoneAnchor(s,"mb");if(a==null||a.x!=0)throw new Exception("Role width");
   s.provisional=true;if(RoleZoneAnchor(s,"mb")!=null)throw new Exception("Provisional anchor accepted");
   s.provisional=false;s.role="Fl\u00fcgelspieler ?";if(RoleZoneAnchor(s,"mb")!=null)throw new Exception("Provisional role accepted");
   s.role="Fl\u00fcgelspieler";if(RoleZoneAnchors(new[]{s,s},"mb").Length!=0)throw new Exception("Duplicate identity accepted");
  }
 }
}
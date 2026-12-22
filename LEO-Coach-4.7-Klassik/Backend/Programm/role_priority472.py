"""LEO role priority hypotheses, FM27, 22 Dec 2026.
Selection: native role key/preferred attributes + task-specific coaching priorities.
Community tests are positional, not role-specific causal coefficients.
https://www.footballmanager.com/the-dugout/tactical-effectiveness-understanding-fm27s-key-new-feature
https://www.fmdelicious.com/forum/topic/12480/fm27-player-attributes-ranked-by-position-full-attribute-index
https://community.sports-interactive.com/forums/topic/612941-zaz-fm27/
5 = defining skill, 4 = very important, 3 = important. These are LEO estimates.
"""
CORE_ROLES={}
def add(phase,keys,spec):
 weights={k:int(v) for k,v in (x.split(":") for x in spec.split())}
 for k in keys.split():
  assert (phase,k) not in CORE_ROLES
  CORE_ROLES[phase,k]=weights.copy()

# Goalkeepers: positioning, saving and distribution are distinct tasks.
add("ip","GK-IP NGK","reflexes:5 handling:5 agility:5 positioning:4 concentration:4 aerialreach:3")
add("ip","BGK","reflexes:5 agility:4 handling:4 passing:5 kicking:5 decisions:4 composure:3")
add("oop","GK-OOP LHK","reflexes:5 handling:5 agility:5 positioning:5 concentration:4 oneonones:3")
add("oop","SK","rushingout:5 oneonones:5 agility:5 anticipation:4 decisions:4 acceleration:3 reflexes:4")

# Centre-backs: aerial safety, defensive reading, speed and build-up according to role.
add("ip","CB-IP NCB","jumpingreach:5 positioning:5 marking:5 tackling:5 anticipation:4 strength:4 concentration:4")
add("ip","BCB","passing:5 composure:5 decisions:4 jumpingreach:5 positioning:4 tackling:4 anticipation:4")
add("ip","ACB","passing:5 technique:4 decisions:5 positioning:4 tackling:4 jumpingreach:4 anticipation:4")
add("ip","OCB","acceleration:5 pace:5 stamina:4 crossing:5 tackling:4 anticipation:4 jumpingreach:3")
add("ip","WCB-IP","jumpingreach:5 tackling:5 positioning:4 anticipation:4 acceleration:4 pace:4 marking:4")
add("oop","CB-OOP","jumpingreach:5 positioning:5 marking:5 tackling:5 anticipation:4 strength:4 concentration:4")
add("oop","CCB CWD","pace:5 acceleration:5 anticipation:5 positioning:5 concentration:4 tackling:4 jumpingreach:4")
add("oop","SCB SWD","tackling:5 strength:5 jumpingreach:5 anticipation:4 aggression:3 bravery:4 positioning:4")
add("oop","WCB-OOP","marking:5 positioning:5 tackling:5 acceleration:4 pace:4 jumpingreach:4 anticipation:4")

# Full-backs/wing-backs: pace and recovery vs crossing or interior distribution.
add("ip","FB-IP","tackling:5 marking:4 positioning:4 acceleration:5 pace:4 crossing:3 stamina:3")
add("ip","IFB","positioning:5 tackling:5 marking:4 anticipation:4 strength:4 jumpingreach:3 decisions:4")
add("ip","IWB","passing:5 decisions:5 firsttouch:4 anticipation:4 tackling:4 positioning:4 acceleration:3")
add("ip","PWB-IP","passing:5 vision:5 decisions:5 firsttouch:4 technique:4 acceleration:4 tackling:3")
add("ip","WB-IP","crossing:5 acceleration:5 pace:5 stamina:5 workrate:4 tackling:3")
add("ip","AWB","crossing:5 acceleration:5 pace:5 dribbling:4 stamina:4 offtheball:4")
add("oop","FB-OOP","tackling:5 marking:5 positioning:5 acceleration:5 pace:4 anticipation:4")
add("oop","HFB HWB","positioning:5 marking:5 tackling:5 anticipation:5 concentration:4 decisions:4 acceleration:3")
add("oop","PFB PWB-OOP","acceleration:5 stamina:5 workrate:5 tackling:5 anticipation:4 aggression:3")
add("oop","WB-OOP","acceleration:5 pace:5 stamina:4 tackling:5 marking:4 positioning:4 teamwork:3")

# Central midfield: protect, win, distribute and move according to assigned job.
add("ip","BBM","stamina:5 workrate:5 acceleration:4 tackling:4 passing:4 offtheball:4")
add("ip","BBP","passing:5 vision:5 decisions:5 stamina:4 workrate:4 firsttouch:4")
add("ip","DLP","passing:5 vision:5 decisions:5 composure:4 firsttouch:4 technique:4 anticipation:3")
add("ip","DM-IP","tackling:5 positioning:5 anticipation:5 concentration:4 teamwork:4 strength:3")
add("ip","HB","positioning:5 jumpingreach:5 marking:4 tackling:5 anticipation:4 concentration:4 strength:4")
add("ip","AP MPM","vision:5 passing:5 decisions:5 firsttouch:4 technique:4 composure:4 flair:3")
add("ip","AM-IP","offtheball:5 firsttouch:4 passing:4 technique:4 flair:4 longshots:3 decisions:4")
add("ip","CM-IP","passing:5 decisions:5 firsttouch:4 tackling:4 teamwork:4 anticipation:3")
add("ip","CHM","acceleration:5 pace:4 offtheball:5 passing:4 crossing:4 workrate:4 firsttouch:3")
add("ip","WCM-IP","passing:5 decisions:4 firsttouch:4 tackling:4 stamina:4 acceleration:3 crossing:3")
add("oop","DM-OOP SCM SDM","positioning:5 tackling:5 anticipation:5 concentration:4 decisions:4 marking:4")
add("oop","DDM","positioning:5 marking:5 jumpingreach:5 anticipation:4 tackling:4 strength:4 concentration:4")
add("oop","PDM PCM","workrate:5 stamina:5 acceleration:5 anticipation:4 tackling:5 decisions:4 teamwork:3")
add("oop","WDM WCM-OOP","acceleration:5 pace:4 agility:4 stamina:4 positioning:4 tackling:5 teamwork:4")
add("oop","CM-OOP","tackling:5 teamwork:4 workrate:4 decisions:4 stamina:4 anticipation:4")

# Wingers: separation and output; creative or inside roles are not generic sprinters.
add("ip","W-IP","acceleration:5 pace:5 dribbling:5 crossing:5 agility:4 technique:4")
add("ip","IW","dribbling:5 acceleration:5 agility:4 firsttouch:4 technique:4 pace:4 decisions:3")
add("ip","PW","passing:5 vision:5 decisions:5 acceleration:4 crossing:4 dribbling:4 firsttouch:4")
add("ip","WM","crossing:5 passing:4 pace:4 stamina:5 workrate:4 decisions:4")
add("ip","IF","acceleration:5 pace:5 dribbling:5 finishing:4 offtheball:4 composure:4")
add("ip","WFD","acceleration:5 pace:5 dribbling:5 offtheball:5 finishing:4 firsttouch:4")
add("oop","TWM TW","workrate:5 stamina:5 acceleration:5 teamwork:4 anticipation:4 tackling:3")
add("oop","WMF W-OOP","acceleration:5 pace:4 workrate:4 teamwork:4 decisions:4 anticipation:3")
add("oop","OWM WOW","pace:5 acceleration:5 offtheball:5 anticipation:4 decisions:4 firsttouch:3")
add("oop","IOW","acceleration:5 offtheball:5 anticipation:4 balance:4 firsttouch:4 decisions:4")

# Attacking midfield / forwards: clinical, link, aerial, channel and outlet.
add("ip","FR","vision:5 dribbling:5 passing:5 flair:4 firsttouch:4 decisions:4 technique:4")
add("ip","SS","finishing:5 offtheball:5 acceleration:5 anticipation:4 composure:4 pace:4")
add("ip","CFD-IP","finishing:5 acceleration:5 pace:5 offtheball:4 composure:4 strength:4 heading:3")
add("ip","CHF","pace:5 acceleration:5 offtheball:5 dribbling:4 finishing:4 workrate:4")
add("ip","DLF","firsttouch:5 passing:5 strength:4 composure:4 decisions:4 finishing:4 vision:3")
add("ip","F9","passing:5 vision:5 firsttouch:5 decisions:5 dribbling:4 technique:4 offtheball:4")
add("ip","P","finishing:5 acceleration:5 anticipation:5 offtheball:5 composure:4 pace:4")
add("ip","TF","jumpingreach:5 heading:5 strength:5 balance:4 finishing:4 bravery:3")
add("oop","AM-OOP CFD-OOP","workrate:5 anticipation:5 decisions:4 stamina:4 teamwork:4")
add("oop","OAM OCF","offtheball:5 anticipation:5 firsttouch:4 strength:4 balance:4 decisions:4")
add("oop","SAM SCF","pace:5 acceleration:5 offtheball:5 anticipation:4 decisions:4")
add("oop","TAM TCF","workrate:5 stamina:5 teamwork:5 anticipation:4 acceleration:4 aggression:3")

def floors(phase,key):
 return {a:12 if v>=4 else 11 for a,v in CORE_ROLES[phase,key].items()}

def weights(phase,key):
 return CORE_ROLES[phase,key].copy()

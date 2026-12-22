using System.Runtime.Serialization;

namespace Leo {
 [DataContract] public class Evidence42 {
  [DataMember] public int schema;
  [DataMember] public string source,frame;
  [DataMember] public EvidenceSide42 own,other;
 }
 [DataContract] public class EvidenceSide42 {
  [DataMember] public ActionRow[] actions;
  [DataMember] public Sequence42[] sequences;
  [DataMember] public Coverage42 coverage;
 }
 [DataContract] public class Sequence42 {
  [DataMember] public string kind;
  [DataMember] public int? minute;
  [DataMember] public ActionRow shot,assist,recovery,loss;
  [DataMember] public ActionRow[] chain;
 }
 [DataContract] public class Coverage42 {
  [DataMember] public int? passes,crosses,shots,actions,goals,goal_total,located_shots,shots_xg,known_goal_body,known_pass_height,goal_sequences,verified_assists;
 }
}
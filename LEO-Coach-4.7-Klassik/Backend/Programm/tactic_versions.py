"""Non-destructive history, scoped to the precise save/club/formation draft."""
import json
from datetime import datetime,timezone

SCHEMA="""create table if not exists leo_tactic_versions (
  id integer primary key,draft_key text not null, title text not null,
  created text not null, changes text not null
)"""

class History:
    def __init__(self,draft):
        self.items=[dict(draft)]
        self.index=0
    def add(self,draft):
        doc=dict(draft)
        if self.items[self.index]==doc:return
        self.items[self.index+1:]=[doc]
        self.items=self.items[-36:]
        self.index=len(self.items)-1
    def move(self,delta):
        index=self.index+delta
        if not 0<=index<len(self.items):return None
        self.index=index
        return dict(self.items[index])

def save(db,key,title,draft):
    title=title.strip()
    if not title or len(title)>80:raise ValueError("Versionsname: 1 bis 80 Zeichen.")
    with db:
        db.execute(SCHEMA)
        db.execute("insert into leo_tactic_versions(draft_key,title,created,changes) values (?,?,?,?)",
                   (key,title,datetime.now(timezone.utc).isoformat(timespec="seconds"),json.dumps(draft,ensure_ascii=False)))

def versions(db,key):
    db.execute(SCHEMA)
    return list(db.execute("select id,title,created,changes from leo_tactic_versions where draft_key=? order by id desc limit 60",(key,)))

def diff(current,variant):
    return [(k,current.get(k),variant.get(k)) for k in sorted(current.keys()|variant.keys()) if current.get(k)!=variant.get(k)]

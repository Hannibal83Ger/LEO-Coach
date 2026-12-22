"""Reuse the existing offline collector and archive for the accepted save only."""
from pathlib import Path
from hashlib import sha256
from contextlib import closing
import json,sqlite3,sys,uuid
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from source_plan341 import team_archive_context
import save_source as src
import analysis_data
import post_match_archive as a

def sync(root):
    doc,path,scope=team_archive_context(root)
    team=doc["team"]["team_id"]
    signature=tuple(doc["source"]["signature"])
    if not path.is_file() or src.sig(path)!=signature:
        raise ValueError("Der Save-Puffer ist älter als die FM-Datei. Neueren Stand erst unter Leo & Daten übernehmen.")
    loc=src.info_key(root,path)
    key="fm27:"+sha256((loc+str(signature)).encode()).hexdigest()
    data=analysis_data.collect(root,key,team,path)
    if not data or not data.get("games"):
        raise ValueError("Keine auslesbaren abgeschlossenen Partien in dieser Save-Revision.")
    return a.import_after_save(root,data,path,team,uuid.uuid4().hex,expected_sig=signature,
                               reader_version="fmsave:0.20.0",schema_version="studio-analysis:8")

if __name__=="__main__":
    try:out=dict(state="ok",**sync(Path(sys.argv[1])))
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error) as e:
        out=dict(state="blocked",message=str(e)[:280])
    print(json.dumps(out,ensure_ascii=True,allow_nan=False))

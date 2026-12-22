"""Storage policy for FM27: latest associated save, one committed shadow.

No discovery of generic quicksave/backup filenames across careers; provenance
metadata stays even after an old binary copy has been retired.
"""
from pathlib import Path
import re,os,json
VERSION_SUFFIX=re.compile(r"\s+\(v\d{2,3}\)$",re.I)
SAVE_SUFFIX=re.compile(r"(?:\s+[-–]\s+|\s+\()\s*(?:quick\s?save|auto\s?save|schnellspeicher(?:n|stand)?|automatischer spielstand)(?:\))?$",re.I)
def family(path):
    stem=Path(path).stem
    return SAVE_SUFFIX.sub("",VERSION_SUFFIX.sub("",stem)).strip().casefold()
def is_quick(path):
    return SAVE_SUFFIX.search(VERSION_SUFFIX.sub("",Path(path).stem)) is not None
def same_family(path,anchor):
    return Path(path).parent==Path(anchor).parent and family(path)==family(anchor)

def sort_candidates(pairs):
    return [p for _,p in sorted(pairs,key=lambda row:(-row[0],not is_quick(row[1]),row[1].name.casefold()))]

def prune_plan(base,bucket,anchor,final,state,read_json):
    """Only proven older binaries within the exact managed career bucket."""
    base=Path(base).resolve(strict=True); bucket=Path(bucket)
    if bucket.is_symlink() or bucket.resolve(strict=True).parent!=base:return []
    bucket=bucket.resolve(strict=True); final=Path(final).resolve(strict=True)
    if final.parent!=bucket:return []
    keep={final}
    for entry in state.get("careers",{}).values():
        candidate=entry.get("working")
        if candidate:keep.add(Path(candidate).resolve())
    found=[]
    for q in bucket.glob("*.origin.json"):
        try:
            if q.is_symlink() or q.resolve().parent!=bucket:continue
            f=q.with_suffix("").with_suffix(".fm")
            if not f.is_file() or f.is_symlink() or f.resolve().parent!=bucket or f.resolve() in keep:continue
            if getattr(f.stat(),"st_file_attributes",0)&0x400:continue
            if not re.fullmatch(r"[a-f0-9]{24}-\d+\.fm",f.name):continue
            obj=read_json(q,{})
            digest=obj.get("digest")
            if obj.get("anchor")!=str(anchor) or not isinstance(digest,str) or not re.fullmatch("[a-f0-9]{64}",digest) or not f.name.startswith(digest[:24]+"-"):continue
            found.append(f)
        except (OSError,ValueError,TypeError):continue
    return found

def prune_completed(root,base,bucket,anchor,final,state,result,read_json):
    """Call only after scouting, tactics and archive returned success; recheck current references."""
    if result.get("state")!="ok" or result.get("tactics")!="ok" or "archive_error" in result or not isinstance(result.get("archive"),dict):return []
    from module_sync import committed
    from source_plan341 import accepted
    current=committed(root)
    if not current or current[0]!=result.get("source") or Path(current[1]).resolve()!=Path(final).resolve():return []
    if Path(accepted(root)["source"]["file"]).resolve()!=Path(final).resolve():return []
    removed=[]
    for f in prune_plan(base,bucket,anchor,final,state,read_json):
        try:
            size=f.stat().st_size
            f.unlink()
            removed.append({"name":f.name,"bytes":size})
        except OSError:continue
    return removed

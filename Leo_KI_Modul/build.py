"""Build the standalone pilot without bundling private data or runtime."""
from pathlib import Path
import hashlib
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
SOURCES = ("leo_ki.py", "model_choices.py", "leo_read44.py", "training_rules44.py", "review_ki.py", "scout_ki.py")
ENTRY = b"from leo_ki import main\nraise SystemExit(main())\n"

def main():
    dist = ROOT / ("dist-phase3" if "--phase3" in sys.argv else "dist-phase2" if "--phase2" in sys.argv else "dist")
    dist.mkdir(exist_ok=True)
    artifact = dist / "Leo_KI_Modul.pyz"
    stage = artifact.with_suffix(".tmp")
    with zipfile.ZipFile(stage, "w", compression=zipfile.ZIP_DEFLATED) as z:
        def add(n, b):
            info = zipfile.ZipInfo(n, (2026, 12, 21, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, b)
        add("__main__.py", ENTRY)
        for name in SOURCES:
            add(name, (ROOT / name).read_bytes())
    stage.replace(artifact)
    launcher = (r"""@echo off
setlocal
set "PY=%~dp0..\..\Programm\runtime\a1d3e40128a814dc\runtime\python.exe"
if not exist "%PY%" (
  echo Lokale LEO-Python-Laufzeit nicht gefunden.
  exit /b 2
)
"%PY%" -B -X utf8 "%~dp0Leo_KI_Modul.pyz" %*
exit /b %errorlevel%
""")
    (dist / "Start-Leo-KI.cmd").write_text(launcher, encoding="ascii", newline="\r\n")
    h=hashlib.sha256(artifact.read_bytes()).hexdigest()
    (dist / "SHA256SUMS.txt").write_text(f"{h}  {artifact.name}\n", encoding="ascii")
    print(h, artifact.name)

if __name__ == "__main__":
    main()

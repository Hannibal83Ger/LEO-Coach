# Developer setup (source preview)

- Windows for the WPF desktop UI; Python 3.12 or newer for backend logic and tests. The original build script uses PowerShell 7 and Roslyn with .NET Framework WPF references.
- Install external packages into an isolated environment, e.g. `python -m pip install fmsave==0.22.0`. See the dependency's documentation; do not copy private game data.
- Supply your own permitted local save/export and create the expected local data folder through the source adapters. The development snapshots and some verification-only external catalogs are not part of this repository. Empty placeholder catalogs explicitly represent no data. Do not treat them as real FM settings.
- Optional KI: install the official llama.cpp runtime for your hardware, add a compatible GGUF model only if wanted, and configure local runtime/model paths. A public first-run setup wizard is planned. Do not add tokens, model files or game data to Git.

### Synthetic CPU checks

From a normal Python interpreter with the project's available dependencies, change into `LEO-Coach-4.8.5-Klassik/Backend/Programm` and run the public tests listed in `docs/VERIFICATION.md`. They test computation, filters and missing-data behavior, not a real save or model accuracy. The native private acceptance methods are disabled in this public preview and will need new synthetic fixtures.

Native build source: `LEO-Coach-4.8.5-Klassik/Build-Astra-Offline.ps1`; launch the build only after local data/runtime setup. No installer is released by this source preview.

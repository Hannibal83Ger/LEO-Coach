# FM27 Reader 2.0 and LEO Coach 4.8.5

This is a public **source milestone**, not a production installer. The independent [FM27-Reader](https://github.com/Hannibal83Ger/FM27-Reader) is the upstream companion for native read-only data and archive ingestion.

## Data path
- Save projection: accepted local game save and SQLite snapshot; career, revision, date, club/team, competition and player identity stay bound.
- Normal-menu reader: pinned Game Pass build 27.2.1+2536568; roster, contracts, role/position masks and selected lineup have been observed. Live role labels, individual training, instructions, medical details and other unverified fields remain TEST / COMMUNITY or unavailable.
- MatchLens: optional official MIT-licensed plugin collects match data locally; match identities and native/player/save identifiers are separate. No write operation to FM. Preserve raw events including unknown codes, verify archive frame structure/CRC, SHA-256 and exact source file, deduplicate finished recordings.
- Data watch: local loopback API startup triggers deep comparison, new accepted save refreshes projections, and a validated game-day witness triggers a deep recheck after seven game days; stale sources are explicitly flagged. File watcher debounce and polling fallback. Never replace a known value with an unverified/missing source.
- Fresh-save import during ongoing play still needs endurance testing; no claim of complete live game extraction.

## Setup
Clone [FM27-Reader](https://github.com/Hannibal83Ger/FM27-Reader) alongside the Coach source tree under this repository as FM27-Reader, or set LEO_READER_ROOT to a separate checkout. Set LEO_MATCH_SOURCE explicitly to the upstream plugin's local data/matches directory before enabling collection. Configure LEO_MATCH_ARCHIVE to a private local archive directory; the default is Daten/MatchLens-Archiv. Use the Reader's documented upstream MatchLens installation, not an unknown DLL. requirements.txt pins fmsave 0.22.0. Supply your own permitted local save/import data; nothing from the development career is shipped.

A separate private local checkpoint is immutable; its real acceptance files, saves, databases, logs, model weights, API credentials and plugin binaries are not published here. Public source keeps private native self-tests explicitly unavailable.

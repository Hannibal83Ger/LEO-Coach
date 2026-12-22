# LEO Coach — Football Intelligence, locally on your PC

**Public source preview · Classic 4.8.5 milestone / internal beta / AI 2.0 experimental.**

LEO Coach is an unofficial Football Manager companion. Its goal is to take the raw facts already available in a local save and turn them into useful, understandable scouting and coaching decisions. It is not a game replacement, official editor or live-memory cheat. The coach remains the decision-maker.

## What makes LEO different?

- **Classic engine first:** analysis, role and attribute evaluation, league-relative scouting, training, set pieces, player profiles, lineups, synergy and data-center views are deterministic and work without a language model.
- **GEM scouting:** hard position/role-specific attributes and league comparisons, practical performance signals, multi-profile filtering, own-squad comparison, age-specific talent percentiles, costs and data coverage, a shortlist of up to 26. An age percentile is not a probability that a career will succeed.
- **AI 2.0 (optional):** a small local model chooses read-only football tools, investigates independently, challenges the trainer, formulates explanations and hypotheses, and proposes drafts; it does not execute arbitrary scripts or write to the game. CPU logic calculates; the model interprets; data validation and provenance remain explicit.
- **Knowledge graph and experience:** 59 conceptual football modules, scoped memory, source-linked research, self-critique and reviewed feedback. Community evidence is patch/protocol-dependent; it cannot establish a causal rule on its own.
- **Privacy:** every analysis is tied to a career, revision, date, and where applicable team, competition, fixture and player identities. Never mix club and national-team data or infer an event when the source has none. Local models and datasets stay on the user's own computer.

## FM27 read-only Reader 2.0

The standalone [FM27-Reader](https://github.com/Hannibal83Ger/FM27-Reader) provides the version-pinned Windows Game Pass reader, separate save/menu/match identity scopes, experimental training-calendar decoding, and lossless MatchLens recording ingestion. MatchLens is a separate optional MIT-licensed project, installed from its official release; no game code or binaries are redistributed. The current Coach data watch refreshes accepted save revisions, checks on API startup and after seven in-game days when a validated live date is available, and never silently mixes data across careers or dates. The fresh-save watcher still needs multi-match endurance testing.

See [Reader integration and scope](docs/READER-2.0.md).

## Repository layout

| Directory | Contents |
| --- | --- |
| `LEO-Coach-4.8.5-Klassik/` | Windows WPF native interface, Python backend, role/scouting, data watch, club/squad/tactic UI, reader projections |
| `Leo_KI_Modul/` | local rule-based coach, validated proposals, decision memory and legacy bridges |
| `LEO_KI_2.0/` | experimental tool-using agent, RAG, knowledge graph, research and model orchestration |
| `docs/` | architecture, development roadmap, data requirements, attribution and verification |

## Installation and development status

This repository is a **source preview**, not yet a reproducible one-click installer. The development version has used a Windows .NET/WPF native frontend and a Python embedded environment. A normal Python 3.12+ installation, the external `fmsave` dependency and an available FM27 save/export are required. The model backend uses optional llama.cpp (Vulkan when available), with GGUF models acquired separately under their own licenses. The reference local model is Qwen3.5 9B; choosing the final model remains an experiment, not a feature guarantee. No runtime, EXE, model weights, game binaries, saves, original database, private memories, third-party raw research corpus, or captured acceptance cases are distributed. A few local catalogs are empty, explicitly unavailable placeholders pending a reproducible import workflow. The private development self-tests are deliberately disabled, not marked as passed.

Read [setup and public checks](docs/SETUP.md), [architecture](docs/ARCHITECTURE.md), [roadmap](docs/ROADMAP.md) and [third-party notices](THIRD_PARTY_NOTICES.md). The classic app is a beta and the agent is in experimental alpha.

## License

GNU General Public License, version 3 (GPL-3.0-only), for the project's own source code and compatible derived role catalog. External dependencies remain under their respective licenses. See `LICENSE` and `THIRD_PARTY_NOTICES.md`.

This is an independent fan project, not affiliated with or endorsed by Sports Interactive or SEGA. Football Manager and related marks belong to their owners. No game assets are redistributed.

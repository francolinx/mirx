# Base decision: adopt a third-party base, or keep our adapters?

`python scripts/fetch_vendor.py` cloned the seven primary projects into `vendor/` (git-ignored) on 17 December 2026. Licences were read from each checkout. Nothing from `vendor/` was executed, and no third-party code was copied into `src/`.

| Project | Licence found | Stack | What we took |
| --- | --- | --- | --- |
| Freefall | MIT | Swift Mac app + Python brain; OpenAI-compatible provider via env | Patterns only (one command per line streamed, planner + fast decider, gate, instant grammar) |
| DeskDive | MIT + Apache-2.0 (dual) | Rust runtime, Linux/Windows/macOS | Patterns only (confirm gates, kill switch, change-gated frames) |
| Opensky | MIT | macOS/Windows/Linux packaging | Patterns only (local commands that skip the model) |
| localdive | Apache-2.0 | Python/Rust? cross-platform | Patterns only (element-reference clicking) |
| NanoSkydive | MIT | ~900 readable Python lines, OpenAI-compatible `NANOSKYDIVE_BASE_URL` | Studied as the clearest reference loop |
| dota2bot-OpenHyperAI | MIT | TypeScript/TSTL Lua bot script | Studied for the strategist Lua stub layout |
| Dota-OpenHyperAI-Agent | MIT | Fork of OpenHyperAI calling an external LLM endpoint | Studied for the bridge contract (HTTP call from the bot script) |

## Decision per platform

**macOS (Mac Mini M4): keep our adapter (`agents/mac.py`) behind our `Agent` interface.**
Freefall is the strongest candidate and accepts an OpenAI-compatible provider, but its brain and gate live in its own Swift/Python app with its own model config; pointing it at Nexus `auto` would leave its planner/decider outside `fleetdive.router.Router` and its ledger, which breaks the "every model call goes through one router with served model and cost logged" claim that the submission is built on. Our adapter is small, uses the same policy file and ledger as every other machine, and was unit-tested on the tree conversion. Revisit adopting Freefall's Swift accessibility code (MIT) if our `act()` proves slow to finish.

**Windows laptop: keep our adapter (`agents/windows.py`).**
It is already tested end to end on this laptop (Notepad save inside `runs/`, Calculator 17+25=42, Paint launch, foreign-window refusal). DeskDive's Windows build is a Rust binary with its own runtime; adopting it would add a second planner/ledger path for no measured gain.

**Linux / DGX Spark (ARM64): keep our adapter (`agents/linux.py`), build AT-SPI actuation on it.**
DeskDive has no confirmed ARM64 build and would need Rust cross-compilation on the Spark; its OpenAI-compatible endpoint would again bypass the router. Our AT-SPI adapter is pure Python (pip wheels work on ARM64) and shares the allow-list design.

**Dota bot script (local lobby only): use OpenHyperAI as the scripted layer, unchanged, with our Lua stub.**
The bot script does mechanics at game speed; our `strategy_bridge.lua` calls the Fleetdive bridge over HTTP. No bot script code was copied.

**Cockpit: our own single page.** Skydive-Mobile's QR pairing was not cloned (secondary list); the cockpit uses a token in the URL, which is simpler and needs no external service.

## Why no code was adapted

Every primary project is MIT or Apache-2.0, so adapting is allowed with credit. We found no piece that beat ours by enough to justify the integration risk in an unattended build: the element-numbering and command-line ideas were already implemented in `commands.py`, `executor.py` and the browser/Windows adapters, and the parts we did not take (voice, local pointer models, realtime providers) are deliberately out of scope for the Nexus-only main path. See `docs/THIRD_PARTY.md`.

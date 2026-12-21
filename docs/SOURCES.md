# Sources to study and splice from

Every project the authors collected, with what to take from it. Checked on 17 December 2026 unless marked. Confirm each licence yourself in the checkout before adapting any code; record what you take in `docs/THIRD_PARTY.md`.

**Re-checked on 18 December 2026.** The whole list at https://openskydive.ai/ecosystem/ was read that evening: 72 checkouts, licences read from each, nothing executed. Every project has a row in `docs/ECOSYSTEM.md`; the parts Mirx would take, and where each would live, are in `docs/ARCHITECTURE.md`. The tables below were corrected where that reading found them wrong, and the new sources are in "Added on 18 December".

Clone them with `python scripts/fetch_vendor.py` (into `vendor/`, git-ignored). Never run their actuation on this machine.

## Primary: read these first

| Project | Link | Licence | Platforms | Take from it |
| --- | --- | --- | --- | --- |
| Freefall | https://github.com/walidboulanouar/freefall | MIT | macOS; Windows and Linux previews | One command per line streamed; planner plus fast decider; accessibility-first actuation with re-check; instant grammar; safety gate; background mode. Accepts an OpenAI-compatible provider. Candidate base for the Mac |
| DeskDive | https://github.com/lymvista/DeskDive | MIT or Apache-2.0 | Linux, Windows, macOS | Small native runtime, confirm gates, emergency stop, MCP. Candidate base for the Spark and Windows |
| Opensky | https://github.com/saadkamal/opensky | MIT | macOS, Windows, Linux | Cross-platform packaging, local commands that skip the model, action review |
| localdive | https://github.com/EschatiaLabs/localdive | Apache-2.0 (confirmed in the checkout, 18 Dec) | macOS, Windows, Linux | Scoring candidate actions; clicker that combines screen and accessibility tree |
| NanoSkydive | https://github.com/TianyuCodings/NanoSkydive | MIT | macOS, Linux | About 900 readable lines: the clearest reference loop |

## Secondary: specific ideas

| Project | Link | Take from it |
| --- | --- | --- |
| Benson | https://github.com/kenveroworks/benson | App exclusion, secret redaction, multiple kill switches, local voice |
| OpenDive | https://github.com/sahilmahendrakar/opendive | Acting before speech ends; trigger model plus action picker |
| Earlybird-29M | https://huggingface.co/sahilmahendrakar/Earlybird-29M | Early-word speech-to-text on CPU (MIT, English only) |
| iCode Dive | https://github.com/icodehq/icode-dive | Voice layer for coding agents. As of 18 Dec it is realtime-only (Qwen-Omni-Realtime or Gemini Live), which would bypass Nexus: ideas only |
| Open Skydive (Valen) | https://github.com/Valen-Team/open-skydive | Per-click approval, local OCR, annotation overlay |
| OpenSkydive (Steelman) | https://github.com/Steelman-Labs/open-skydive | Planner plus small pointer model (Dexter-1). Not in our main path; the reference wiring for the optional motor lane (part F6 in `docs/ARCHITECTURE.md`) |
| open-skydive (Anil) | https://github.com/Anil-matcha/open-skydive | Mac agent using a signed-in CLI |
| openskydive (wr-web) | https://github.com/wr-web/openskydive | Two-tier safety; Windows focus; Windows screen capture with `dxcam`, `mss` as the fallback (part D4) |
| opendive (BOT-HARI-01) | https://github.com/BOT-HARI-01/opendive | TypeScript and Electron cross-platform shell |
| open-skydive (Rikinshah787) | https://github.com/Rikinshah787/open-skydive | Rust agent with skills and MCP; the computer's live screen on the phone over Tailscale (`docs/phone.md`, part I1) |
| airglide | https://github.com/castor639/airglide | Menu-bar design, parallel assistants |
| TipTour | https://github.com/milind-soni/tiptour-macos | Simple voice pointer |
| Skydive-Mobile | https://github.com/kisara115522/Skydive-Mobile | Phone pairing: QR, one-time codes, Tailscale |
| Pocketdive | https://github.com/Samraaj/Pocketdive | Found on 18 Dec: GPL-3.0, and it steers the closed Skydive. Do not use; the pairing idea (QR code, then six digits typed on the computer) is the only thing of interest |
| skydive-mac-cli | https://github.com/PallavAg/skydive-mac-cli | Do not use: drives the closed Skydive |

## Added on 18 December: parts for the open gaps

Licences are from each checkout or model card. "Part" is the ID in `docs/ARCHITECTURE.md`.

| Project | Link | Licence | Take from it | Part |
| --- | --- | --- | --- | --- |
| spacedive (terencela) | https://github.com/terencela/spacedive | MIT | Python on the Mac. Read-only work done during speech and reused only if the final sentence and the screen match (`spacedive/prep.py`); instant voice keys and a game mode (`spacedive/fast/`); hardware-level input posting (`spacedive/act/synth.py`) | B1, F3, F1 |
| Doppio | https://github.com/bigai-nlco/Doppio | MIT | A time limit on each decision, then a fallback; late answers discarded; newest waiting frame only (`docs/backend.md`) | C1, B1 |
| Deixis | https://github.com/EschatiaLabs/Deixis | Apache-2.0 (code and weights) | Pointing output: click, box, drag or "not found" as one JSON object on a 0 to 1,000 grid; the 0.8B model as an optional local helper | D1, D5 |
| OpenSkydive (Mars-CRM-Agent) | https://github.com/Mars-CRM-Agent/OpenSkydive | MIT | One call carries a plan with waits checked on the machine; act on streamed coordinates; press timing for a streamed phone | G1, D1, F1 |
| Wingmate | https://github.com/Aadhihub/wingmate | Apache-2.0 | Locate a click target twice independently and cancel on a mismatch | D2 |
| Linger-Skydive | https://github.com/simplexai-labs/linger-skydive | MIT | Pause the moment the person touches the mouse or keyboard; a closer second look at small targets | E1, D3 |
| Oxidive | https://github.com/nhtera/oxidive | Apache-2.0 | iPhone Mirroring needs real input; Home, App Switcher and Spotlight shortcuts (`core/src/engine/prompt.rs`) | F1, F2 |
| Cua | https://github.com/trycua/cua | MIT (Driver) | Its click code makes iPhone Mirroring active before clicking; Cua Driver as a fallback for phone taps. Do not install its perception extension (AGPL-3.0) | F1 |
| Dexter-1 | https://github.com/Steelman-Labs/dexter | Apache-2.0 | A small model that moves the pointer in a closed loop from a step given in words; client wheels for Mac, Windows x64, Linux x86_64 and aarch64 | F6 |
| SGLive | https://github.com/sgl-project/sglang-omni (`examples/sglive`) | Apache-2.0 | A text-only first hop before any picture; a published end-of-speech clock to compare with | A1 |
| MiniSkydive | https://github.com/MiG-NJU/MiniSkydive | Apache-2.0 | The closest project to Mirx's position: a streaming loop on any OpenAI-compatible endpoint. Reference only | - |
| Paraglide | https://github.com/priyanshusaini105/paraglide | MIT or Apache-2.0 | Local transcription while speaking, with the rest of the work 300 ms after the person stops | A2 |
| Dive Makeup | https://github.com/web-casa/divemakeup | Apache-2.0 | Read-only by default; a journal of actions with undo | E3 |
| Worky | https://github.com/JuzerSaify/worky | MIT | Windows agent on the same model family; adds words to a running task without restarting it | Later |
| OpenSkydive-9B | https://github.com/approximatelabs/OpenSkydive | Apache-2.0 code; weights separate | The clearest written planner-and-motor split (`docs/PROTOCOL.md`). Needs an RTX-class x86_64 machine: reference only | - |
| Lumine-2 | https://github.com/LumineResearch/Lumine2 | Apache-2.0 | A general game-playing model. No Dota in it; needs an RTX-class x86_64 machine: reference only | - |

## Do not use

- **Anything that drives or re-routes OpenAI's closed Skydive:** skydive-mac-cli, https://github.com/nullarch/skydive-mcp, https://github.com/OpenGCUA/SkyBridge, https://github.com/colonelpanic8/freefall, https://github.com/OttoOps/opendyv, https://github.com/fundotinc/joyride, Pocketdive, and the token-based proof of concept in https://github.com/TKasperczyk/jarvis-arc.
- **Code we cannot license for a public repository:** https://github.com/kareem-g/swooplet and https://github.com/starixs/SeedDive (PolyForm Noncommercial), Pocketdive (GPL-3.0), https://github.com/AZERDSQ131/Open-Skydive (no licence file), Cua's perception extension (AGPL-3.0).
- **Local models that would decide instead of Nexus:** Kinglet (in OpenDive), https://github.com/gogoymh/self-improving-computer-use, Valen-Decision-1.5, https://github.com/NandhaKishorM/vegaml.
- **Realtime voice-and-video services** (Gemini Live, Qwen Omni Realtime) and the shells built only on them.

## Indexes

- https://github.com/manuelpaulo/awesome-skydive-alternatives
- https://github.com/sleep2agi/Awesome-SkyDive
- https://openskydive.ai/ecosystem/ (read in full on 18 Dec; see `docs/ECOSYSTEM.md`), with https://openskydive.ai/how-it-works/ , https://openskydive.ai/benchmarks/ and https://openskydive.ai/research/
- https://github.com/Wanli-Lee/awesome-skydive (MIT): community cases of the real product, including failures and `REALTIME.md`
- https://github.com/LambdaHumanoid/Awesome-skydive-robotics (CC0): the product driving robot control panels

## Orchestration

- Paperclip: https://github.com/paperclipai/paperclip (MIT). Not used this weekend; note its `http` adapter as the future integration point.

## Dota 2

| Project | Link | Take from it |
| --- | --- | --- |
| Open Hyper AI bot script | https://github.com/forest0xia/dota2bot-OpenHyperAI | Scripted bot layer the strategist would advise |
| LLM advisor fork | https://github.com/Maxxoto/Dota-OpenHyperAI-Agent | How a bot script calls an outside model endpoint |
| d2ai | https://github.com/2aius/d2ai | Measured latency of bot-to-process HTTP calls |
| dota2bot reference | https://github.com/dragonghy/dota2bot | Bot scripting file layout |
| OpenDota API | https://docs.opendota.com/ | Public match data by match id, for match review |

## Reference

- OpenAI Skydive announcement: https://openai.com/index/meet-skydive/
- Nexus Auto setup: https://docs.fireworks.ai/nexus/firerouter/setup
- Buildathon rules: https://ultra-fast-buildathon.fireworks.ai/rules
- Buildathon schedule: https://ultra-fast-buildathon.fireworks.ai/ shows its times in UTC. Read on 18 Dec, the submission deadline is Monday 21 December 04:59 UTC, which is **Sunday 20 December 11:59 PM US Eastern**, not Pacific. Confirm on the dashboard
- Steam Subscriber Agreement: https://store.steampowered.com/subscriber_agreement/

## Not verified

Star counts, latency figures and benchmark claims in these projects are their authors' own. Licences marked "reported" came from third-party pages. Nemotron 3.5 Decision 8B was not independently checked. Holo-3.1 and OmniParser were read from their listing only. None of the components added on 18 December has been installed or run on any development machine; `docs/ECOSYSTEM.md` section 4 lists what is unverified. If a link is dead, note it in `PROGRESS.md` and move on.

## OpenDota (19 December 2026)

| Source | Link | Used for |
| --- | --- | --- |
| OpenDota API | https://api.opendota.com/api (docs: https://docs.opendota.com/) | Public match JSON (`samples/match_9149377385.json`, refetched and stripped by `scripts/fetch_match.py`), hero and item name tables. Public data only; no code copied. |

## dota-gsi (added 19 December 2026, P7)

- **dota-gsi crate 0.5.0** (Rust; read for the game's own GSI field names and test payloads only, no code copied): https://docs.rs/crate/dota-gsi/0.5.0/source/src/components/items.rs and `heroes.rs` beside it. Used for: `hero` holds `xpos`, `ypos`, `respawn_seconds`, `buyback_cost`, `buyback_cooldown`, `max_mana`; `items` has `slot0`..`slot8`, `stash0`..`stash5`, `teleport0`, `neutral0`; an empty slot is `empty`; the teleport scroll is `item_tpscroll`; `player.team_name`. Not yet seen from the real game on the Spark.

# Sources to study and splice from

Every project Franco collected, with what to take from it. Checked on 17 December 2026 unless marked. Confirm each licence yourself in the checkout before adapting any code; record what you take in `docs/THIRD_PARTY.md`.

Clone them with `python scripts/fetch_vendor.py` (into `vendor/`, git-ignored). Never run their actuation on this machine.

## Primary: read these first

| Project | Link | Licence | Platforms | Take from it |
| --- | --- | --- | --- | --- |
| Freefall | https://github.com/walidboulanouar/freefall | MIT | macOS; Windows and Linux previews | One command per line streamed; planner plus fast decider; accessibility-first actuation with re-check; instant grammar; safety gate; background mode. Accepts an OpenAI-compatible provider. Candidate base for the Mac |
| DeskDive | https://github.com/lymvista/DeskDive | MIT or Apache-2.0 | Linux, Windows, macOS | Small native runtime, confirm gates, emergency stop, MCP. Candidate base for the Spark and Windows |
| Opensky | https://github.com/saadkamal/opensky | MIT | macOS, Windows, Linux | Cross-platform packaging, local commands that skip the model, action review |
| localdive | https://github.com/EschatiaLabs/localdive | Apache-2.0 (reported) | macOS, Windows, Linux | Scoring candidate actions; clicker that combines screen and accessibility tree |
| NanoSkydive | https://github.com/TianyuCodings/NanoSkydive | MIT | macOS, Linux | About 900 readable lines: the clearest reference loop |

## Secondary: specific ideas

| Project | Link | Take from it |
| --- | --- | --- |
| Benson | https://github.com/kenveroworks/benson | App exclusion, secret redaction, multiple kill switches, local voice |
| OpenDive | https://github.com/sahilmahendrakar/opendive | Acting before speech ends; trigger model plus action picker |
| Earlybird-29M | https://huggingface.co/sahilmahendrakar/Earlybird-29M | Early-word speech-to-text on CPU (MIT, English only) |
| iCode Dive | https://github.com/icodehq/icode-dive | Voice layer for coding agents; explicit OpenAI-compatible endpoint support |
| Open Skydive (Valen) | https://github.com/Valen-Team/open-skydive | Per-click approval, local OCR, annotation overlay |
| OpenSkydive (Steelman) | https://github.com/Steelman-Labs/open-skydive | Planner plus small pointer model (not in our main path) |
| open-skydive (Anil) | https://github.com/Anil-matcha/open-skydive | Mac agent using a signed-in CLI |
| openskydive (wr-web) | https://github.com/wr-web/openskydive | Two-tier safety; Windows focus |
| opendive (BOT-HARI-01) | https://github.com/BOT-HARI-01/opendive | TypeScript and Electron cross-platform shell |
| open-skydive (Rikinshah787) | https://github.com/Rikinshah787/open-skydive | Rust agent with skills and MCP |
| airglide | https://github.com/castor639/airglide | Menu-bar design, parallel assistants |
| TipTour | https://github.com/milind-soni/tiptour-macos | Simple voice pointer |
| Skydive-Mobile | https://github.com/kisara115522/Skydive-Mobile | Phone pairing: QR, one-time codes, Tailscale |
| Pocketdive | https://pocketdive.ai | Phone relay idea (repository not found) |
| skydive-mac-cli | https://github.com/PallavAg/skydive-mac-cli | Do not use: drives the closed Skydive |

## Indexes

- https://github.com/manuelpaulo/awesome-skydive-alternatives
- https://github.com/sleep2agi/Awesome-SkyDive
- https://openskydive.ai/ecosystem/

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
- Steam Subscriber Agreement: https://store.steampowered.com/subscriber_agreement/

## Not verified

Star counts, latency figures and benchmark claims in these projects are their authors' own. Licences marked "reported" came from third-party pages. Holo-3.1, OmniParser and Nemotron 3.5 Decision 8B were not independently checked. If a link is dead, note it in `PROGRESS.md` and move on.

# Third-party code and credits

## Code adapted into `src/`

None. No source file from a third-party repository was copied or modified into this project during the buildathon. The reference projects in `vendor/` were read for design patterns only (see `docs/PATTERNS.md` and `docs/BASE_DECISION.md`); `vendor/` is git-ignored and is not part of the submission.

## Design patterns studied (no code taken)

- **Freefall** (https://github.com/walidboulanouar/freefall, MIT): one command per line executed as it streams; planner plus fast decider; accessibility-first actuation with re-check; instant grammar; hard safety gate; app exclusion and secret redaction.
- **DeskDive** (https://github.com/lymvista/DeskDive, MIT / Apache-2.0): confirm gates, emergency stop, change-gated screen frames.
- **Opensky** (https://github.com/saadkamal/opensky, MIT): local commands that skip the model.
- **localdive** (https://github.com/EschatiaLabs/localdive, Apache-2.0): element-reference clicking.
- **NanoSkydive** (https://github.com/TianyuCodings/NanoSkydive, MIT): compact reference agent loop.
- **dota2bot-OpenHyperAI** (https://github.com/forest0xia/dota2bot-OpenHyperAI, MIT) and **Dota-OpenHyperAI-Agent** (https://github.com/Maxxoto/Dota-OpenHyperAI-Agent, MIT): bot script layout and the idea of a bot calling an external strategy endpoint over HTTP.
- **Skydive-Mobile** (https://github.com/kisara115522/Skydive-Mobile): phone pairing idea (not cloned, not used).

### Studied on 18 December 2026 (no code taken)

The whole list at https://openskydive.ai/ecosystem/ was read: 72 checkouts in a scratch folder outside this repository, nothing executed. `docs/ECOSYSTEM.md` has a row for each. These are the ones whose ideas appear in `docs/PATTERNS.md` and `docs/ARCHITECTURE.md`. If a builder implements one of these patterns, add the file it lives in to this list.

- **spacedive** (https://github.com/terencela/spacedive, MIT): preparing the first step during speech and reusing it only on an exact match; voice-to-keys game mode; hardware-level input posting in Python.
- **Doppio** (https://github.com/bigai-nlco/Doppio, MIT): a time limit on each decision with a fallback; discarding late answers.
- **OpenDive** (https://github.com/sahilmahendrakar/opendive, MIT): the rule for committing early words; two recognisers; a bonus for known names.
- **Deixis** (https://github.com/EschatiaLabs/Deixis, Apache-2.0): the four pointing answers, including "not found".
- **OpenSkydive by Mars-CRM-Agent** (https://github.com/Mars-CRM-Agent/OpenSkydive, MIT): waits checked on the machine; acting on streamed coordinates; press timing for a streamed phone.
- **Wingmate** (https://github.com/Aadhihub/wingmate, Apache-2.0): two independent locates that must agree.
- **Linger-Skydive** (https://github.com/simplexai-labs/linger-skydive, MIT): yielding to the person's own mouse or keyboard; a closer second look.
- **Oxidive** (https://github.com/nhtera/oxidive, Apache-2.0): how to work iPhone Mirroring (real input; Home, App Switcher and Spotlight shortcuts).
- **Cua** (https://github.com/trycua/cua, MIT): making iPhone Mirroring active before a click.
- **open-skydive by Rikinshah787** (https://github.com/Rikinshah787/open-skydive, MIT or Apache-2.0): the computer's live screen on the phone.
- **openskydive by wr-web** (https://github.com/wr-web/openskydive, Apache-2.0): Windows screen capture libraries.
- **SGLive** (https://github.com/sgl-project/sglang-omni, Apache-2.0): a text-only first hop.
- **Open Skydive by Valen** (https://github.com/Valen-Team/open-skydive, Apache-2.0) and **Dive Makeup** (https://github.com/web-casa/divemakeup, Apache-2.0): one approval for a run of typing; an action journal with undo.
- **Dexter-1** (https://github.com/Steelman-Labs/dexter, Apache-2.0) and **OpenSkydive-9B** (https://github.com/approximatelabs/OpenSkydive, Apache-2.0 code): the planner-and-motor split.

- **Echo** (https://github.com/deegolol/echo, MIT; built on Freefall above; read 20 December 2026 at commit `7efeb0e`, nothing run, no code copied): early speech to text in the pause at the end of a request and an end-of-speech wait that follows the words (`voice_local.EarlyStt`, `end_ms_for`; `MIRX_STT_EARLY=0` turns it off); a wider instant grammar (scroll counts, pages, zoom, find, a spoken key or chord) and a named control clicked from the accessibility table with no model call (`grammar._plus`, `grammar.instant_click`; `MIRX_INSTANT_PLUS=0` turns it off). Review and the list of what was not taken: `docs/ECHO_REVIEW.md`. Its model **Echo Vision 1** (https://huggingface.co/deegoo/echo-vision-1) is NOT used: its weights are marked research and non-commercial, and in Mirx every model decision goes through Nexus `auto`.

## Optional outside components (under evaluation; none installed, none in this repository)

If any of these is used, it runs as a separate, declared helper. It never makes a decision; every decision stays with Nexus Auto. The README must name it.

| Component | Licence | What it would do | Note |
| --- | --- | --- | --- |
| Earlybird-29M (https://huggingface.co/sahilmahendrakar/Earlybird-29M) | MIT | Early words from the microphone | English only |
| Deixis-0.8B (https://huggingface.co/eschatialabs/Deixis-0.8B) | Apache-2.0 | Says where a named target is on a picture | Its benchmark is CC BY 4.0 |
| Dexter-1 client and server (https://github.com/Steelman-Labs/dexter) | Apache-2.0 | Moves the pointer in a closed loop from a step given in words | The server needs an NVIDIA card |
| Cua Driver (https://github.com/trycua/cua) | MIT | Fallback hands for taps in iPhone Mirroring | Do not install its perception extension: AGPL-3.0 |
| `dxcam` and `mss` (Python packages) | `dxcam` not added; `mss` MIT (10.2.0) | Screen capture on Windows | **`mss` 10.2.0 added** to the `frames` extra on 19 December 2026 after reading the installed package's metadata (`importlib.metadata`: `License: MIT License`, `License :: OSI Approved :: MIT License`). Used only in `src/mirx/agents/windows_capture.py` (part D4) to capture one owned window's screen rectangle; no code copied. `dxcam` is not installed or used. |

## Not usable

- Projects that drive or re-route OpenAI's closed Skydive: skydive-mac-cli, skydive-mcp, SkyBridge, colonelpanic8/freefall, opendyv, Joyride, Pocketdive, and the token-based proof of concept in jarvis-arc.
- Swooplet and SeedDive (PolyForm Noncommercial), Pocketdive (GPL-3.0), AZERDSQ131/Open-Skydive (no licence file).
- Weights whose terms have not been read: Kinglet, LFM3-VL-2B-ComputerUse, OmniParser v2.0, OpenSkydive-9B.

## Data

- Public match data, hero names and item names: **OpenDota API** (https://docs.opendota.com/), saved under `samples/` on 17 December 2026. Match 9149377385. `samples/match_9149377385.json` is the public OpenDota match JSON with the 10 players' `personaname` and `account_id` fields stripped (see the OpenDota note below); the other public samples under `samples/` (`heroes.json`, `items.json`) hold no player data.
- Fireworks Nexus Auto pricing source consulted: https://fireworks.ai/pricing (no per-model price table could be extracted; see `DECISIONS.md`).
- Skydive price caps cited in the cost comparison: https://openai.com/index/meet-skydive/

## Local speech to text and numeric extras

- **faster-whisper** (https://github.com/SYSTRAN/faster-whisper, MIT): local transcription only, optional `voice` extra (`src/mirx/voice_local.py`); it never makes a decision.
- **CTranslate2** (https://github.com/OpenNMT/CTranslate2, MIT): the inference engine faster-whisper runs on.
- **Whisper `base.en` weights** (https://huggingface.co/Systran/faster-whisper-base.en, MIT, OpenAI): downloaded from Hugging Face into the local cache on first use; `MIRX_STT_MODEL` selects another model.
- **numpy** (BSD-3-Clause): array maths, installed by the `frames` and `linux` extras.

## AI assistance disclosure

This project was built during the buildathon by an AI coding agent (Claude Code, connected to Fireworks Nexus) working unattended from Franco's written handoff, under his operating instructions (`AGENTS.md`). The starter kit in this repository was prepared for the buildathon with AI assistance as well. Franco wrote the requirements and the handoff and will record the demo in his own voice. Product text-to-speech is off; no AI-generated voiceover or demo video was produced.

## OpenDota (added 19 December 2026)

- **OpenDota API** — https://api.opendota.com/api (interface description https://docs.opendota.com/; the 2018 changes note https://blog.opendota.com/2018/04/17/changes-to-the-api). Used for public match data only: `samples/match_9149377385.json` (fetched with `scripts/fetch_match.py`, players' `personaname` and `account_id` stripped) and hero/item name tables. No OpenDota code is copied. The Dota demo plan (`docs/DOTA_DEMO_PLAN.md`) cites the GSI wiki (MrBean355, Library Guide), python-opendota-sdk's rate-limit table and public news coverage of Valve's anti-overlay bans as sources to read only; no code from them is in this repository.
- **Pillow** (HPND licence) writes the time-lapse films as animated WebP (`scripts/paint_timelapse.py`) and the story-card stamp window uses Python's standard-library tkinter; no ffmpeg or other video encoder is installed or used.
- **S-P9 recording/clips encoders (Spark, 19 Dec; answered request spark #10):** `scripts/linux/match_record.py` and `scripts/linux/dota_clips.py` call external tools only, no code copied: **GStreamer** core + plugins-base/plugins-good (LGPL-2.1-or-later; Ubuntu packages `gstreamer1.0-plugins-*` already installed on the Spark), **libvpx** VP8/VP9 codec (BSD-3-Clause), the WebM/Matroska mux/demux from GStreamer (LGPL-2.1-or-later), and **Pillow** (HPND) for the title frames. If Franco installs ffmpeg for MP4 clips: **ffmpeg** (LGPL-2.1-or-later or GPL depending on the build) and **libx264** (GPL-2.0-or-later) if that build includes it; neither is installed on the laptop or the Spark.
- **dota-gsi crate docs (P7 point 1, field names read only):** https://docs.rs/crate/dota-gsi/0.5.0/source/src/components/items.rs and `heroes.rs` beside it — read for the game's field names, no code copied.

## Eyes and motors (added 21 December 2026, S-94; used after the buildathon, Apache-2.0)

- **llama.cpp** (https://github.com/ggml-org/llama.cpp, MIT): local inference runner for the grounding model; built with CUDA in `~/mirx/third_party/llama.cpp`, commit `927f2a29acedd486d0fdd1c8802d012ae5078389` (not committed to this repo).
- **Deixis-0.8B GGUF** (https://huggingface.co/eschatialabs/Deixis-0.8B-GGUF, Apache-2.0, Eschatia Labs): `Deixis-0.8B-Q8_0.gguf` + `mmproj-Deixis-0.8B-F16.gguf` in `~/mirx/models/Deixis-0.8B/` (not committed); the grounding server behind `scripts/linux/aim_server.sh` and `src/mirx/aim_client.py`.
- **Deixis-4B GGUF** (https://huggingface.co/eschatialabs/Deixis-4B-GGUF, Apache-2.0, Eschatia Labs): `Deixis-4B-Q4_K_M.gguf` + `mmproj-Deixis-4B-F16.gguf` in `~/mirx/models/Deixis-4B/` (not committed); benched in `docs/fleet/status/spark/AIM_BENCH.md`.
- **Dexter-1 0.8B** (https://huggingface.co/SteelmanLabs/Dexter-1-0.8B, Apache-2.0, Steelman Labs) and its server **Steelman-Labs/dexter** (https://github.com/Steelman-Labs/dexter, Apache-2.0, commit `12c36012eb2ea81563d4bdb9543193995ed29bfb`): weights in `~/mirx/models/Dexter-1-0.8B/`, code in `~/mirx/third_party/dexter/` (not committed); measured in `docs/fleet/status/spark/MOTOR.md`.
- **Lumine-2 9B** (https://huggingface.co/LumineResearch/Lumine2, Apache-2.0, LumineResearch) and its server **LumineResearch/Lumine2** (https://github.com/LumineResearch/Lumine2, Apache-2.0, commit `9dcc7191967d2e84f044a34733f1bb1203b5b4d6`): weights in `~/mirx/models/Lumine2/`, code in `~/mirx/third_party/Lumine2/` (not committed); measured in `docs/fleet/status/spark/MOTOR.md`.
- **OpenSkydive suite_720p bench images and manifest** (https://openskydive.ai/assets/bench/suite_720p/manifest.json, read only for the 19-target motor measurement): copied to `~/mirx/models/bench_suite_720p/` (not committed).

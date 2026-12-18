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

## Data

- Public match data, hero names and item names: **OpenDota API** (https://docs.opendota.com/), saved under `samples/` on 17 December 2026. Match 9149377385. `samples/match_9149377385.json` is the public OpenDota match JSON and still holds the 10 players' `personaname` and `account_id` fields from that public match; it is not displayed in the demo or the review output. Before the repository is made public, consider stripping those fields (recorded under Needs Franco in `PROGRESS.md`).
- Fireworks Nexus Auto pricing source consulted: https://fireworks.ai/pricing (no per-model price table could be extracted; see `DECISIONS.md`).
- Skydive price caps cited in the cost comparison: https://openai.com/index/meet-skydive/

## AI assistance disclosure

This project was built during the buildathon by an AI coding agent (Claude Code, connected to Fireworks Nexus) working unattended from Franco's written handoff, under his operating instructions (`AGENTS.md`). The starter kit in this repository was prepared for the buildathon with AI assistance as well. Franco wrote the requirements and the handoff and will record the demo in his own voice. Product text-to-speech is off; no AI-generated voiceover or demo video was produced.

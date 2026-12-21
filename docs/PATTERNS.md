# Patterns taken from the open-source Skydive alternatives

Mirx reuses the best ideas from the projects that appeared after OpenAI Skydive launched on 14 December 2026. This file says which idea comes from where, where it lives here, and what is new.

Sources were checked on 17 December 2026. Star counts and speed claims in those projects are their authors' own and are not repeated here.

The whole ecosystem list was read again on 18 December 2026 (`docs/ECOSYSTEM.md`). The patterns found that day are in their own table below; **several are now built** (D1-D3, E1, F1, F2 and I1; see `docs/ARCHITECTURE.md` and `docs/ECHO_REVIEW.md`), and the rest are not yet. `docs/ARCHITECTURE.md` says where each sits in the pipeline.

## Borrowed patterns

| Pattern | Seen in | Where it lives here | State |
| --- | --- | --- | --- |
| One command per line, executed as each line arrives | Freefall, Opensky | `commands.py`, `router.Router.stream_lines`, `executor.py` | Built, tested |
| Act on accessibility elements by reference, re-check before acting | Freefall, localdive | `agents/base.py` (`observe` returns `#N` elements), replay re-validation in `executor.py` | Interface built; real adapters in WP06, WP07, WP18 |
| Instant commands with no model call | Freefall, Opensky, Benson | `grammar.py` | Built, tested |
| Fast decision call for bounded questions (for me, done, risky, stale) beside a planner | Freefall, localdive | `decide.py` | WP02 |
| Hard safety gate: confirm before send, delete, pay; kill switch; dry-run default | Freefall, Benson, DeskDive | `policy.py`, `executor.py` (`dry_run=True` by default) | Built, tested |
| App exclusion and secret redaction | Benson, Freefall | `policy.py` (`forbidden_apps`, built-in secret patterns) | Built, tested |
| Change-gated screen frames (send only when the screen changed) | Freefall, DeskDive | `agents/frames.py` (`ChangeGate`, `NewestOnly`, `LiveStream`) | Built; live mode is on by default during tasks (see `docs/RESULTS.md`) |
| Local speech-to-text, including early-word prediction | Benson, OpenDive (Earlybird-29M) | Cockpit push-to-talk and meeting mode | Stretch |
| Expose the agent to other agents (MCP) | Freefall, DeskDive | Not tonight | Later |
| Phone as a remote for the desktop agent | Pocketdive, Skydive-Mobile | `cockpit/` | WP09 |
| Fully local option | localdive | Not in scope: the entry must show Nexus Auto doing the work | Out |

## Patterns found on 18 December (not built)

"Part" is the ID in `docs/ARCHITECTURE.md`. No code from these projects has been copied.

| Pattern | Seen in | Where it would live here | Part |
| --- | --- | --- | --- |
| Eager start: during speech, on a stable partial sentence, do the read-only work (route, observe, first decision). Execute nothing. Reuse it only if the final sentence is the same text and the screen is unchanged | terencela/spacedive (`spacedive/prep.py`), Doppio (intent prefetch) | `cockpit/index.html` (send the partial), `server/dispatcher.py`, `agent_runner.py`, `executor.py` | B1 |
| Early words that are never taken back: emit a word only when it has been stable for several steps, or a later word has arrived, or its confidence is high | OpenDive (`fastcu/live/voice.py`) | A local recogniser helper, if one is added | A2 |
| Two recognisers: a fast one for the trigger, an accurate one for the final sentence | Benson, OpenDive | The same helper | A2 |
| A time limit on every decision, then a named fallback; a late answer is thrown away | Doppio | `router.py`, `executor.py` | C1 |
| Pointing as one call with four possible answers: click, box, drag, or "not found", on a 0 to 1,000 grid | Deixis | `agents/screenshot.py` | D1 |
| Move as soon as streamed coordinates arrive | Mars-CRM-Agent/OpenSkydive | `agents/screenshot.py`, `router.Router.stream_lines` | D1 |
| Locate twice independently; cancel if the two answers differ | Wingmate | `agents/screenshot.py`, `policy.py` | D2 |
| A second, closer look at small targets | Linger-Skydive | `agents/screenshot.py` | D3 |
| Stop the moment the person touches the mouse or keyboard | Dexter-1, DeskDive, Linger-Skydive, SGLive, terencela/spacedive | `agents/guards.py` and each desktop agent | E1 |
| One approval covers a run of consecutive typing | Valen open-skydive | `policy.py`, `cockpit/` | E2 |
| A journal of actions with undo | Dive Makeup | `executor.py`, `ledger.py` | E3 |
| Real, hardware-level input for windows that ignore events posted to their process; the release event built after the hold | Cua, Oxidive, Dexter-1, terencela/spacedive, Mars-CRM-Agent/OpenSkydive | `agents/mac_ax.py`, `agents/mac_iphone.py` | F1 |
| Phone keyboard shortcuts instead of pictures: Home, App Switcher, and Spotlight to open an app by name | Oxidive | `grammar.py`, `agents/mac_iphone.py` | F2 |
| Voice to keys with no model: each spoken command word presses its key once, from the partial transcript, using a per-app word list | terencela/spacedive (`spacedive/fast/`) | `grammar.py`, `cockpit/`, a new key map in `config/` | F3 |
| Waits checked on the machine: "until this text appears", "until the frame stops changing" | Mars-CRM-Agent/OpenSkydive, Oxidive | `commands.py`, `executor.py`, `agents/frames.py` | G1 |
| The computer's live screen on the phone: frames only when the screen changed, a tap on the picture is a click | Rikinshah787/open-skydive | `server/dispatcher.py`, `cockpit/` | I1 |
| Planner in words, a small local model moving the pointer in a closed loop | Dexter-1, Steelman open-skydive, OpenSkydive-9B | A new optional agent wrapper; declared in the README | F6 |

## Deliberately not borrowed

- **Realtime voice-and-video services** (Skydive itself, and the shells built on Gemini Live or Qwen Omni Realtime). They would bypass Nexus Auto. *Changed on 18 December by the maintainer's priority note:* sending changed screen frames to Nexus is now Mirx's live mode and its main path; cost is logged, not limited.
- **A local model that decides** (Kinglet, WSP Computer-Use, Valen-Decision and similar). The entry must show Nexus Auto making the decisions.
- **A separate local pointer or motor model in the main path** (Dexter-1, Deixis and similar). *Reviewed on 18 December:* such a model does not choose what to do, only where the target is or how the pointer gets there. It stays out of the main path, and may be added as an optional lane only if the README declares it as a non-Nexus component (parts D5 and F6).
- **Code under non-commercial, GPL or missing licences** (Swooplet, SeedDive, Pocketdive, AZERDSQ131/Open-Skydive) and Cua's AGPL perception extension.
- **Driving the real Skydive** (skydive-mac-cli, Pocketdive). It depends on a closed product and its terms.

## New in Mirx

1. **Every model decision through one router** (`router.py`), with the served model, tokens and cost logged per step (`ledger.py`).
2. **A fleet:** one dispatcher, many machines on different operating systems, tasks in parallel (WP03, WP04).
3. **A phone cockpit** that picks the machine, shows each step with its served model and cost, and holds the approval queue (WP09).
4. **Skill replay:** a solved task reruns with zero model calls, re-validated against the live screen (`replay.py`, `executor.py`).
5. **Never-do rules as code,** one policy file enforced on every machine (`policy.py`, `config/policy.toml`).
6. **A cost comparison** against Skydive's published hour caps and against frontier-only routing (WP12).
7. **Meeting trigger** that turns spoken commitments into drafts for approval (WP17).
8. **Dota strategist bridge** using Valve's bot interface in a local lobby, with Nexus Auto choosing team intents (WP13 to WP16), plus a live coach and match review that reject any fact not in the game data.

Checked against the whole ecosystem list on 18 December, so the README does not overclaim:

- Item 1 holds. No checkout of the 72 mentions Nexus or FireRouter; Fireworks appears in four as an ordinary provider preset.
- Item 2 has a neighbour: Cua Spaces gives agents desktops across the computers a person owns. Mirx's fleet differs in being one policy and one ledger across three operating systems, driven by voice.
- Item 3 has a neighbour: Rikinshah787/open-skydive shows one Mac's live screen on a phone. Mirx's cockpit shows steps, served model and cost for several machines, but not yet their screens.
- Items 4 to 8 were not checked for uniqueness. Several projects have skills or routines of some kind.

## Where each cost saving comes from

| Lever | How | Confidence |
| --- | --- | --- |
| Instant commands and replay | No model call at all | High |
| Screen as text | A short element list replaces image or video tokens | High for normal apps; poor for games, canvases and mirrored phones |
| Routing | Nexus Auto sends easy steps to small fast models | Measured per step in the ledger |
| Local speech-to-text | Listening is free; Skydive meters it | High |

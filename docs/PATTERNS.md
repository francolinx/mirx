# Patterns taken from the open-source Skydive alternatives

Fleetdive reuses the best ideas from the projects that appeared after OpenAI Skydive launched on 14 December 2026. This file says which idea comes from where, where it lives here, and what is new.

Sources were checked on 17 December 2026. Star counts and speed claims in those projects are their authors' own and are not repeated here.

## Borrowed patterns

| Pattern | Seen in | Where it lives here | State |
| --- | --- | --- | --- |
| One command per line, executed as each line arrives | Freefall, Opensky | `commands.py`, `router.Router.stream_lines`, `executor.py` | Built, tested |
| Act on accessibility elements by reference, re-check before acting | Freefall, localdive | `agents/base.py` (`observe` returns `#N` elements), replay re-validation in `executor.py` | Interface built; real adapters in WP06, WP07, WP18 |
| Instant commands with no model call | Freefall, Opensky, Benson | `grammar.py` | Built, tested |
| Fast decision call for bounded questions (for me, done, risky, stale) beside a planner | Freefall, localdive | `decide.py` | WP02 |
| Hard safety gate: confirm before send, delete, pay; kill switch; dry-run default | Freefall, Benson, DeskDive | `policy.py`, `executor.py` (`dry_run=True` by default) | Built, tested |
| App exclusion and secret redaction | Benson, Freefall | `policy.py` (`forbidden_apps`, built-in secret patterns) | Built, tested |
| Change-gated screen frames (send only when the screen changed) | Freefall, DeskDive | Real adapters: observe only on change | WP06, WP07 |
| Local speech-to-text, including early-word prediction | Benson, OpenDive (Earlybird-29M) | Cockpit push-to-talk and meeting mode | Stretch |
| Expose the agent to other agents (MCP) | Freefall, DeskDive | Not tonight | Later |
| Phone as a remote for the desktop agent | Pocketdive, Skydive-Mobile | `cockpit/` | WP09 |
| Fully local option | localdive | Not in scope: the entry must show Nexus Auto doing the work | Out |

## Deliberately not borrowed

- **Live video or realtime voice sent to a model** (Skydive itself, and the Live modes in several clones). It is the expensive part, and those services would bypass Nexus Auto.
- **A separate local pointer model** (Dexter-1 and similar). It would make decisions outside the router. If added later, it must be disclosed as a non-Nexus component.
- **Driving the real Skydive** (skydive-mac-cli, Pocketdive). It depends on a closed product and its terms.

## New in Fleetdive

1. **Every model decision through one router** (`router.py`), with the served model, tokens and cost logged per step (`ledger.py`).
2. **A fleet:** one dispatcher, many machines on different operating systems, tasks in parallel (WP03, WP04).
3. **A phone cockpit** that picks the machine, shows each step with its served model and cost, and holds the approval queue (WP09).
4. **Skill replay:** a solved task reruns with zero model calls, re-validated against the live screen (`replay.py`, `executor.py`).
5. **Never-do rules as code,** one policy file enforced on every machine (`policy.py`, `config/policy.toml`).
6. **A cost comparison** against Skydive's published hour caps and against frontier-only routing (WP12).
7. **Meeting trigger** that turns spoken commitments into drafts for approval (WP17).
8. **Dota strategist bridge** using Valve's bot interface in a local lobby, with Nexus Auto choosing team intents (WP13 to WP16), plus a live coach and match review that reject any fact not in the game data.

## Where each cost saving comes from

| Lever | How | Confidence |
| --- | --- | --- |
| Instant commands and replay | No model call at all | High |
| Screen as text | A short element list replaces image or video tokens | High for normal apps; poor for games, canvases and mirrored phones |
| Routing | Nexus Auto sends easy steps to small fast models | Measured per step in the ledger |
| Local speech-to-text | Listening is free; Skydive meters it | High |

# Fleetdive

One phone, several computers, each doing desktop work at once, with Fireworks Nexus Auto making every model decision and a ledger showing what each step cost.

"Fleetdive" is a working name.

## Status

Starter kit. What runs today, offline, with 32 tests:

- A command language the planner writes one line at a time.
- A policy gate with never-do rules enforced in code.
- Instant commands that need no model.
- Skill replay: a solved task reruns with no model call.
- A cost ledger and a router client that always requests model `auto` and logs the served model.
- A task executor and a mock desktop.

Not built yet: the dispatcher, the phone cockpit, real-machine adapters, the meeting trigger and the Dota bridge. Nothing has been run against the live API or a real desktop. See `PROGRESS.md`.

## Run the tests

```
python -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"      # Windows: .venv\Scripts\python.exe
.venv/bin/python -m pytest -q
```

## Layout

```
AGENTS.md            operating rules for the coding agent
MASTER_PROMPT.md     the prompt that starts the unattended build
config/policy.toml   never-do rules
docs/HANDOFF.md      mission, requirements, architecture, rules, what is verified
docs/PATTERNS.md     what was borrowed from which open project, and what is new
docs/BUILD_PLAN.md   work packages and the hardening loop
docs/SOURCES.md      every reference project and what to take from it
docs/RUBRIC.md       judging criteria and self-scoring
docs/DOTA_COACH.md   strategist, live coach and match review
docs/DEMO_TASKS.md   tasks for the recorded demo
scripts/             vendor fetcher and overnight restart loop
src/fleetdive/       commands, policy, grammar, replay, ledger, router, executor, agents
tests/               offline tests
```

## Credits

Design patterns were studied from open projects including Freefall and DeskDive; see `docs/PATTERNS.md`. No third-party code is included in this starter kit.

## Limits

Research and productivity use on the owner's own machines. Dota 2 work uses Valve's bot interface in local or private lobbies only.

# Decisions

One line per choice made without asking: date and time, what, why.

- 2026-12-17 handoff: every model call uses model id `auto` through one router. Why: the entry must show Nexus Auto making every decision.
- 2026-12-17 handoff: the screen is read as text first; images only when text is not enough. Why: cost, and image support on `auto` is unconfirmed.
- 2026-12-17 handoff: never-do rules are code in the gate. Why: a prompt can be argued with; code cannot.
- 2026-12-17 handoff: unattended agents act for real only inside a sandbox they launch themselves (local practice pages in a fresh browser profile; Notepad, Calculator, Paint). Why: real testing without touching anything of Franco's while nobody is watching.
- 2026-12-17 handoff: no Paperclip this weekend. Why: a small dispatcher is faster to build and shows per-step routing.
- 2026-12-17 04:00 WP01: image turns on `auto` work (5/5 read the drawn button correctly) when the token cap is high enough (600) and `reasoning_effort=low`; with an 80-token cap the served model spent everything on reasoning and returned empty text. Default to 600+ tokens on all calls. Why: measured in docs/RESULTS.md.
- 2026-12-17 04:00 WP01: no `config/prices.toml`. Fireworks' pricing page is JS-rendered and only publishes "From $0.05 / 1M input tokens"; per-model prices for the served model were not retrievable, so cost stays "not measured" and only measured tokens are reported. Why: never guess a price.
- 2026-12-17 06:15 LOOP11: browser runner resets its page to the Practice Office home page at the start of each task, so skills are keyed by a stable starting screen (replay stays deterministic). Why: the demo rehearsal showed a skill saved from one screen missing when the next task started elsewhere.
- FIX01/FIX02 (Day 2): save-path guard and Calculator identification touch the same module, committed together as FIX01; relative file names in dialogs are refused because the dialog's folder is not known reliably.

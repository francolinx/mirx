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
- FIX04 (Day 2): long-task parallel runs use runner names pl-a/pl-b/pl-win with fresh skill files so replay cannot short-circuit the timing and Franco's demo fleet skills (skills_laptop-*.json) are untouched; every run is appended to RESULTS.md, not only the best.
- FIX04: runner round budget raised 14 -> 30 (steps 40 -> 80): long multi-app tasks need 20+ stepwise replans. Loop guards now also run for stepwise planners (they were skipped before); stepwise repeats get a hint at 3 and stop at 5; navigation back-and-forth gets a hint at 4 and stops at 6.
- FIX05 (Day 2): served id deepseek-v4p1-flash-1214-ultrafast is priced as the listed 'DeepSeek V4.1 Flash' Standard and glm-5p3-flash as 'GLM 5.3 Flash' Standard (fireworks.ai/pricing, read 2026-12-17); no exact listing exists for the ultrafast id, so dollar figures are list-price estimates and labelled so.
- FIX06 (Day 2): speech input uses the browser's built-in SpeechRecognition (in Chrome this may send audio to the browser vendor's recognizer; it is the browser's feature, not a Fleetdive provider). It only fills the task box; it never submits. Hidden when the browser has no recognizer; 'not allowed' falls back to typing with a toast.
- LOOP23: suite Practice Office moved to port 8790 and refuses a busy port (8770 belongs to the demo fleet).
- LOOP37: glm-5p3 priced as the listed 'GLM 5.3' (Standard). LOOP24 dollar figures withdrawn (partial sums over priced calls only).
- 2026-12-18 06:30 H00: hub session, stop time Friday 18 December 20:00 Eastern. Nexus check via `~/.local/bin/nexus.cmd claude status`: connection on, provider Fireworks, model auto. Port 8765 has no pid file and nothing listening; no leftover Notepad/Calculator processes, so nothing was stopped. Offline tests: 133 passed.

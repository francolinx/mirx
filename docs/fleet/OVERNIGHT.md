# Overnight orders for all three machines

Friday 18 December 2026, about 11:45 PM, to **Saturday 19 December, 8:00 AM Eastern**.

These orders come from Franco. They override `AGENTS.md`, the plan files and every earlier stop time or "loop ended" note wherever they conflict. Every safety rule in `AGENTS.md` sections 5 and 6, the policy gate and honest numbers stay exactly as they are.

Read this file, then your own: `OVERNIGHT_HUB.md`, `OVERNIGHT_MAC.md` or `OVERNIGHT_SPARK.md`. The map behind the work is `docs/ARCHITECTURE.md` (part IDs such as B1 and F5 come from there) and `docs/ECOSYSTEM.md`.

## 1. Time

- **Stop time: Saturday 19 December 2026, 08:00 Eastern.** Write it in your status file now.
- The deadline in `AGENTS.md` is wrong. The buildathon page gives its times in UTC: submissions close Monday 21 December 04:59 UTC, which is **Sunday 20 December, 11:59 PM Eastern**. Feature freeze stays Saturday 8:00 PM Eastern.
- A launcher (`scripts/night.ps1` or `scripts/night.sh`) starts you again whenever you exit. Each start is a fresh session. Your status file and the git log are your memory: read the Resume note in your status file first, and keep it current.
- First thing in every session: the Nexus check in `AGENTS.md` section 7. If it fails, write why under Needs Franco and exit; the launcher tries again in two minutes.

## 2. No idling

Franco's words: no shell sitting open doing nothing.

1. **Never wait longer than 60 seconds for anything.** No hourly re-checks. No "waiting for the hub". No sleeping until a time.
2. **Blocked means next.** If a package needs Franco, a permission, hardware you do not have, or another machine's change that is not on main yet: write one line under Blockers or Needs Franco and start the next package at once. After each finished package, fetch and look at the blocked ones again.
3. **The list does not end.** When your packages are done or blocked, run the "After the list" loop in your file until the stop time.
4. **Heartbeat.** At least every 30 minutes append one line to `docs/fleet/status/<role>/HEARTBEAT.md` (the hub uses `docs/fleet/status/hub/HEARTBEAT.md`): local time, package, what changed, offline test count. Commit and push it with your work. Franco reads these from his phone.
5. **Real work only.** A cycle that changes no code, no test and no measured table may not happen twice in a row. Re-running something that is already green and committing a log line is not work.
6. Commit after every package and at least every 45 minutes of work. Push after every commit that leaves the offline tests green. Machines push their own branch; only the hub pushes `main`.
7. Never end a turn with a question, an offer or "done". Nobody is awake to answer.

## 3. What Franco decided for tonight

He is asleep. These are the readings taken for him; do not revisit them.

- Cost is not a limit. Every decision goes through Nexus `auto`.
- **No outside model or helper is installed tonight.** No Dexter, Deixis, Earlybird, Lumine or Cua Driver, and no code from any outside repository is run. Pointing goes through Nexus.
- **Dota:** build the captain, the voice captain, the coach and the game memory. Voice-to-keys is built against a test window only and is not pointed at Dota. Builders never start Steam or Dota, never send input to them, and never write into the game folder. Franco runs the install script himself.
- **Phone:** built for Franco's own iPhone through iPhone Mirroring, and run only with him present and the typed phrase. The phone lane may type an app's name through `open "<name>"` and nothing else. `type` stays refused there. Banking, wallet, password and payment apps stay refused.
- **Real apps:** the fixed list stays the default. An "any app in front of me" switch may be built; it ships off. Nobody runs `--real` tonight.
- Nothing is made public tonight.

## 4. Rules that do not change

`AGENTS.md` is the authority. The ones that matter most tonight:

- Act only on windows you launched yourself, in your sandbox. Never Franco's browser, mail, files, accounts, Steam or Dota.
- Never print, log or commit a key or token. `FLEET_TOKEN` moves by hand only.
- Never force-push. Never rebase. Only the hub pushes `main`.
- Never drive OpenAI's Skydive or anything that rides it.
- **Input watching (part E1) records only that a physical event happened and when. Never which key, never the text, never where.**
- No number goes into a document without its command, date, machine, run count and success rate.

## 5. Shared interfaces

The hub lands these first (package N01). Machines build against them.

| Where | Interface |
| --- | --- |
| `commands.py` | New verbs `drag <from> <to>` and `hold <key> <ms>`. `open "<name>"` and `press <key>` exist already |
| `agents/guards.py` | `chord_allowed(keys, "iphone")` allows exactly `cmd+1`, `cmd+2`, `cmd+3` and `return` |
| `agents/guards.py` | `TakeoverWatch` with `start()`, `stop()`, `touched() -> bool`, `clear()`. `executor.py` asks it before every action and pauses the task with state `paused_by_user` |
| `agents/screenshot.py` | `locate(router, png, target, *, task_id=None, deadline_s=6.0) -> dict`, returning exactly one of `{"x": int, "y": int}`, `{"box": [x1, y1, x2, y2]}`, `{"start": {"x","y"}, "end": {"x","y"}}`, `{"not_found": True}`, on a 0 to 1000 grid |
| `router.py` | `deadline_s` on `chat` and `stream_lines`; a call that misses it is cancelled and logged as `deadline_missed` |

If an interface is not on main when you need it, build against this table behind a small shim of your own and switch when it lands. Do not wait for it.

## 6. Third-party

Patterns only: the table "Patterns found on 18 December" in `docs/PATTERNS.md`. No code is copied from `vendor/` or from any outside project. When you build one of those patterns, the hub adds the file to `docs/THIRD_PARTY.md`; machines ask for that line in their `REQUESTS.md`.

## 7. What "done" means for a package

Refusal tests written first. Offline tests green. Speed measured wherever speed is claimed, with the table in your `RESULTS.md`. Docs and status file updated. Committed and pushed.

## 8. Saturday

`docs/fleet/SATURDAY.md` lists the checkpoints with Franco. Your last hour before the stop time goes to its kit for your machine: the script he runs, the ten-minute checklist, and what "pass" looks like. By 08:00 your status file's Needs Franco section must be exact enough that he can do each item without asking anyone.

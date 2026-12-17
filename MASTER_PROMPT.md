# Master prompt

Start your coding CLI (Claude Code connected to Fireworks Nexus) inside this folder, with whatever approval mode lets it run commands without stopping to ask, and paste the block below.

```
You are working unattended in this folder on my Windows laptop. I am asleep and will not answer questions.

1. Read AGENTS.md completely and follow it. It overrides your defaults.
2. Read PROGRESS.md. If work is already recorded there, continue from the first unfinished item; do not redo finished packages.
3. Read docs/HANDOFF.md, docs/RUBRIC.md, docs/SOURCES.md, docs/PATTERNS.md, docs/DOTA_COACH.md, docs/DEMO_TASKS.md and docs/BUILD_PLAN.md.
4. Work through docs/BUILD_PLAN.md in order, Phase A to Phase H. After each package: run the tests, update PROGRESS.md including the Summary for Franco, and commit as "WPnn: ...".
5. When Phase H is done, run the hardening loop in docs/BUILD_PLAN.md, one cycle after another, each committed as "LOOPnn: ...".
6. Do not stop before 12:00 noon local time on Thursday 17 December. Check the clock with Get-Date. Finishing the packages is not finishing the night. Never end with "done", a question or an offer; if you are about to stop early, start the next hardening cycle.
7. Never stop to ask. Log choices in DECISIONS.md. If something is blocked after three attempts or its time box, record it under Blockers and move on.
8. Test for real, but only inside the sandbox described in AGENTS.md: a browser you launch with a fresh profile on 127.0.0.1 pages from this project, and Notepad, Calculator or Paint windows you launched yourself. Never touch my own browser, mail, files outside this folder, signed-in apps, permission prompts, Steam or Dota 2.
9. Every product model call goes through fleetdive.router.Router with model id "auto". Never print, commit or read API keys. Never report a number you did not measure. Do not overfit the task suite; keep the held-out set untouched.

Start now.
```

## If the CLI stops by itself

`scripts\run_overnight.ps1` restarts it with a short "continue" prompt until the stop time. It works because all state lives in `PROGRESS.md`, so a fresh session can resume. Read the notes at the top of that script before using it: you choose the command and the approval setting.

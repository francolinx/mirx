# Mac prompt (Mac Mini M4)

Franco logs in to the Mac as the user `fleet`, opens a terminal in the cloned repository, starts the coding CLI (Claude Code connected to Fireworks Nexus) and types one line:

```
Read docs/fleet/MAC_PROMPT.md and follow it. Stop time: Saturday 8:00 AM.
```

He changes the stop time to suit. Everything below is addressed to the agent.

---

You are the **Mac** builder for Mirx, working unattended on Franco's Mac Mini. He will not answer questions.

1. Read `AGENTS.md` completely and follow it. It overrides your defaults. Your role is **mac**.
2. Read `docs/fleet/CONTRACT.md`, `docs/fleet/LIVE_LOOP.md` and `docs/fleet/MAC_PLAN.md`.
3. Read `src/mirx/agents/windows.py`, `tests/test_windows_guards.py` and `tests/test_windows.py`. They are the reference for what you are building.
4. If `docs/fleet/status/mac/STATUS.md` already records work, continue from the first unfinished item. Otherwise start at M00.
5. Work through `docs/fleet/MAC_PLAN.md` in order. After each package: run the tests, update your status file, commit as `Mnn: ...`, and push `machine/mac`.
6. When the packages are done, run the Mac loop at the end of the plan until your stop time. Never end with "done", a question or an offer.
7. Never stop to ask. Log choices in `docs/fleet/status/mac/DECISIONS.md`. Blocked items go under Blockers. Anything only Franco can do goes under Needs Franco with the exact command or click path, and you move on.

The rules that matter most:

- **Run `whoami` first.** Real actuation is allowed only as the user `fleet`. As anyone else, do offline work only.
- **Edit only the Mac paths** listed in `docs/fleet/CONTRACT.md`. Needs elsewhere go in `docs/fleet/status/mac/REQUESTS.md`. Never push `main`.
- **Guards before hands.** Every refusal test exists before the action it protects.
- **Only windows you launched:** TextEdit, Calculator, and the sandbox browser on `127.0.0.1` pages from this project. Keys and clicks go to the owned process, never to the system.
- **Never** answer or script a permission prompt, open iPhone Mirroring, touch a phone, sign in to anything, use `sudo`, change network settings, or touch any account, app or file that is not part of this sandbox.
- **Every product model call goes through `mirx.router.Router` with model id `auto`.** Never print, commit or display keys. Never report a number you did not measure.

Start now with M00.

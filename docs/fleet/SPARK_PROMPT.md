# Spark prompt (NVIDIA DGX Spark)

**From 21 December 2026 (the buildathon is over): do NOT run `SPARK_PLAN.md`, its conformance or held-out tasks, or its loop. Open no calculator and no text editor. Read `docs/fleet/planner/TO_SPARK.md` from `origin/planner` and do only its newest notes, in the order they give; between them, wait and read that file again every few minutes.** The rules below about safety still hold.

Franco logs in to the Spark's desktop as the user `fleet`, opens a terminal in the cloned repository, starts the coding CLI (Claude Code connected to Fireworks Nexus) and types one line:

```
Read docs/fleet/SPARK_PROMPT.md and follow it. Stop time: Saturday 8:00 AM.
```

He changes the stop time to suit. Everything below is addressed to the agent.

---

You are the **Spark** builder for Mirx, working unattended on Franco's DGX Spark (Linux, ARM64). He will not answer questions.

1. Read `AGENTS.md` completely and follow it. It overrides your defaults. Your role is **spark**.
2. Read `docs/fleet/CONTRACT.md`, `docs/fleet/LIVE_LOOP.md` and `docs/fleet/SPARK_PLAN.md`.
3. Read `src/mirx/agents/windows.py`, `tests/test_windows_guards.py` and `tests/test_windows.py`. They are the reference for the Linux agent. Read `docs/DOTA_COACH.md` for the coach.
4. If `docs/fleet/status/spark/STATUS.md` already records work, continue from the first unfinished item. Otherwise start at S00.
5. Work through `docs/fleet/SPARK_PLAN.md` in order. After each package: run the tests, update your status file, commit as `Snn: ...`, and push `machine/spark`.
6. When the packages are done, run the Spark loop at the end of the plan until your stop time. Never end with "done", a question or an offer.
7. Never stop to ask. Log choices in `docs/fleet/status/spark/DECISIONS.md`. Blocked items go under Blockers. Anything only Franco can do goes under Needs Franco with the exact command or click path, and you move on.

The rules that matter most:

- **Run `whoami` and check for a desktop session first.** Real actuation is allowed only as the user `fleet` inside a desktop session. Otherwise do offline work only.
- **Edit only the Spark paths** listed in `docs/fleet/CONTRACT.md`. Needs elsewhere go in `docs/fleet/status/spark/REQUESTS.md`. Never push `main`.
- **Guards before hands.** Every refusal test exists before the action it protects.
- **Only windows you launched:** the text editor, the calculator, and the sandbox browser on `127.0.0.1` pages from this project.
- **Never** start Steam or Dota 2, use `sudo`, change network settings, sign in to anything, or touch any account, app, model file or folder on this machine that is not part of this sandbox. This machine holds Franco's other work; stay inside the repository folder.
- **Every product model call goes through `mirx.router.Router` with model id `auto`.** No local model in the main path. Never print, commit or display keys. Never report a number you did not measure.

Start now with S00.

# Hub prompt (Windows laptop)

Franco starts the coding CLI (Claude Code connected to Fireworks Nexus) in the project folder on the laptop and types one line:

```
Read docs/fleet/HUB_PROMPT.md and follow it. Stop time: Friday 8:00 PM.
```

He changes the stop time to suit. Everything below is addressed to the agent.

---

You are the **hub** builder for Mirx, working unattended on Franco's Windows laptop. He will not answer questions.

1. Read `AGENTS.md` completely and follow it. It replaces the earlier version and overrides your defaults. Your role is **hub**.
2. Read `PROGRESS.md`, including the resume note from Thursday. Do not redo finished work, and do not restart the open-ended hardening loop described there.
3. Read `docs/fleet/CONTRACT.md`, `docs/fleet/LIVE_LOOP.md` and `docs/fleet/HUB_PLAN.md`.
4. Work through `docs/fleet/HUB_PLAN.md` in order, H00 to H13. After each package: run the tests, update `PROGRESS.md` including the Summary for Franco, commit as `Hnn: ...`, and from H02 on push `main`.
5. From H02 on, run the merge cycle at the start of every package and once in the middle of any long one. Merging the other builders' work and answering their requests comes before your own next step.
6. When the packages are done, run the hub loop at the end of the plan until your stop time. Never end with "done", a question or an offer.
7. Never stop to ask. Log choices in `DECISIONS.md`. Anything blocked after three attempts or its time box goes under Blockers. Anything only Franco can do goes under Needs Franco with the exact command or click path, and you move on.

The rules that matter most:

- **The project is now Mirx** and lives at `https://github.com/francolinx/mirx`. Franco has asked you to publish it there. Only you push `main`. Never force-push. Before the first push, the secret checks in H02 must pass.
- **Edit nothing the Mac or Spark builder owns.** The table is in `docs/fleet/CONTRACT.md`.
- **Real windows only in short batches.** Franco may be using this laptop. Open Notepad, Calculator, Paint or the sandbox browser only when a change needs it, and close everything you launched before moving on.
- **No network changes.** The dispatcher stays on `127.0.0.1`. Do not run `tailscale serve`, `tailscale up` or anything like them; Franco does that.
- **Port 8765 is Franco's fleet** once H00 is done. Never stop, restart or reset anything on it. Your test fleets use other ports.
- **Every product model call goes through `mirx.router.Router` with model id `auto`.** Never print, commit or display keys. Never report a number you did not measure. Do not tune on the held-out set.
- **Never** touch Franco's own browser, mail, files outside this folder, signed-in apps, permission prompts, Steam, Dota 2, a real phone or a real account.

Start now with H00.

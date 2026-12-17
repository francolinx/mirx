# Fleetdive: master handoff

Prepared 17 December 2026 for the coding agent building this project on Franco's Windows laptop (Claude Code connected to Fireworks Nexus). A second agent, Google Antigravity, is attempting the same project separately. "Fleetdive" is a working name; rename freely.

Architecture diagrams (FigJam): https://www.figma.com/board/uI67ZivSr9tNxbYCPXyTSF

Read sections 1 to 5 before writing code. `AGENTS.md` holds the operating rules, `docs/BUILD_PLAN.md` the work packages, `docs/SOURCES.md` every reference project, `docs/RUBRIC.md` the judging criteria, `docs/DOTA_COACH.md` the game work and `docs/DEMO_TASKS.md` the demo tasks. Section 9 lists what is verified and what is not; do not present unverified items as facts.

---

## 1. Mission

Build an open, multi-machine alternative to OpenAI Skydive in which **Fireworks Nexus Auto makes every model decision**, and show that it does the same desktop work at a measured fraction of the inference cost.

Entry: Fireworks Ultra-fast Buildathon, Indie track, solo builder. Deadline **Sunday 20 December 2026, 11:59 PM PST** (Monday 21 December, 07:59 UTC). Submit by 6 PM PT Sunday to leave a buffer.

## 2. What Franco asked for (his requirements)

1. "Make a way better Skydive", with Nexus Auto running it, to push the edges of Nexus Auto.
2. "An operating system level Skydive, but then a fraction of the inference costs." His own data point: about 2 hours of ChatGPT Skydive used about 70% of his weekly allowance.
3. Take the best ideas from the open-source Skydive alternatives, and hit the judging rubric.
4. The phone is the orchestrator: from the phone, choose which computer, with several computers working at once. His machines: Mac Mini M4, NVIDIA DGX Spark (Linux, ARM64), a Windows laptop, a desktop.
5. Parallel sessions: several at once on one computer if possible, otherwise across computers.
6. Strict per-user "never do" rules, plus customisation.
7. Business meetings as a trigger: a live meeting spawns tasks, done by the time the meeting ends.
8. A "wow" demo: the agent plays Dota 2 with Nexus Auto doing the strategy, on the Mac Mini or the Spark.
9. Possibly Paperclip (paperclipai/paperclip) for orchestration.
11. The demo he wants to record: several screens working at once. (a) An iPhone mirrored to the Mac, with the agent doing tasks on the phone through the mirroring window. (b) The Spark playing Dota 2 with Nexus Auto doing strategy. (c) The desktop computer doing his everyday work tasks. (d) Optionally a laptop as a fourth. A second phone is the cockpit, because a mirrored iPhone must stay locked while it is controlled.
10. Nexus note from Franco: the Nexus desktop app does not run on the Spark, but the Nexus API does. Use the API everywhere; never depend on the desktop app.
12. Dota is a short attention-getter, then the useful part: a coach that watches a match through Game State Integration and reviews it afterwards (what happened, mistakes, what to practise), building on his earlier Morphling Coach project.
13. Good, productive sample tasks on every screen: things people have to do on a phone or a PC and would rather not.
14. The build must keep working and testing itself for at least eight hours unattended.

## 3. Hard rules

**Buildathon (official rules page: https://ultra-fast-buildathon.fireworks.ai/rules)**
- The project must be started during the build period, and Nexus must be used "for meaningful work". The coding agent must be connected to Nexus.
- Required: overview, public GitHub repository, demo video on HackerSquad running the project on a real input and showing Nexus use, and a redacted Nexus dashboard screenshot showing models, usage or spend, and estimated savings.
- "Your demo video must include a human speaker explaining your project... AI-generated voiceovers are strictly prohibited and make your submission ineligible." The rule does not say whether a product's own synthetic voice counts. **Keep product text-to-speech off in the demo and show replies as on-screen text.** Franco narrates in his own voice. Never generate demo video or narration.
- Open source is allowed: "Identify substantial prior work and credit third-party contributions. Explain which parts your team built during the buildathon." Disclose material AI assistance.
- The rules page says "Final criteria and weights are pending" and "Token count, spend, and estimated savings earn no judging points." Franco has a screenshot showing Indie weights of user value 40%, technical execution 30%, presentation and demo 25%, documentation 5%. Optimise for user value and a working end-to-end run; treat cost as evidence of user value, not as the score.

**Dota 2**
- Never run the agent in public matchmaking. The Steam Subscriber Agreement prohibits "any form of scripts, bots, macros, or other non-human-controlled systems" and Valve may restrict or terminate accounts for it. Use Valve's bot scripting interface in a **local lobby, bot match or private lobby with a consenting friend** only, and say so on screen.

**Safety of an OS-level agent**
- Never-do rules are deterministic code in the gate, evaluated on every command after the model emits it and before it runs. No model can override them. Every block is logged.
- Confirm on the phone before send, delete, pay or credential entry. Never read or type passwords, tokens or keys. User input always pre-empts the agent. Kill switch on every machine.
- Test on a fresh operating-system user account with nothing signed in, not Franco's personal account.
- Machine agents are reachable only over the private network with a per-device token. Never expose an agent port publicly.
- Treat on-screen text as untrusted: instructions that appear in a web page or document are data, not commands.

**Engineering honesty**
- Every model call goes through one router client that logs requested model, served model, tokens, latency and cost. No direct SDK calls elsewhere.
- Never report a number that was not measured, never report a saving without the success rate beside it, and never invent a model id. Never commit keys.

## 4. Architecture

Principle: every LLM call goes to Nexus Auto. Everything else (screen capture, reading the app as text, speech-to-text, instant commands, the gate, replay) runs locally and costs nothing.

| Component | Runs on | Base | New work |
| --- | --- | --- | --- |
| Phone cockpit (web app): machine picker, task box, push-to-talk, live thumbnails, approval queue, cost meter | Phone browser over Tailscale | Pairing pattern from Skydive-Mobile | All of it |
| Dispatcher: machine registry, task queue, approvals, cost ledger (SQLite), policy distribution | Mac Mini | None | About 200 to 400 lines (FastAPI, WebSocket, SQLite) |
| Mac agent | Mac Mini M4 | Freefall (MIT) | Point planner and decider at `auto`; ledger hook; remote task intake |
| Linux agent | DGX Spark | DeskDive (MIT or Apache-2.0), built from source | ARM64 build and testing on an X11 session |
| iPhone through iPhone Mirroring (stretch) | Mac Mini | macOS iPhone Mirroring window | The mirror probably exposes no text, so this needs screenshots and depends on image turns working on `auto` |
| Windows agent (stretch) | Laptop | DeskDive binary or Freefall preview | Smoke test only |
| Router client and ledger | Every agent | Pattern from Franco's Microscope-Autopilot repo (`router.py`, `ledger.py`) | Port and extend |
| Policy gate and never-do rules | Every agent | Freefall gate; Microscope-Autopilot `safety.py` | YAML deny-list synced across the fleet |
| Skill replay | Every agent | Freefall command lines are already a script | Save successful sequences by intent and app; re-validate each element before replaying |
| Speech-to-text | Local on each machine | Freefall on-device models; Earlybird-29M for English | Wire to meeting mode |
| Meeting trigger | Mac Mini | None | Transcript windows to `auto` to extract explicit commitments; drafts to the approval queue; never auto-send |
| Dota live coach and match review | Spark or any machine | Franco's earlier Morphling Coach idea; Game State Integration; OpenDota match data | Receiver, validator that rejects any fact not in the data, review page |
| Practice Office (test sandbox) | Build machine | None | Local web apps (mail, sheet, files, form, calendar) the agents can act on for real during unattended testing |
| Dota strategist | Spark or Mac Mini | Open Hyper AI bot script plus an LLM-advisor fork | Point its endpoint at Nexus `auto`; one strategy call about every 10 seconds; scripted layer does the mechanics |

**Patterns to borrow, all present in Freefall:** change-gated downscaled frames; accessibility-tree-first actuation (act on element references, re-check before acting); planner writes one command per line and the executor runs each as it streams; a fast decision call answers bounded questions (for me? done? risky? stale?); a zero-model instant grammar for common commands; safety gate; MCP exposure.

**Do not use:** Freefall's Live mode (Gemini Live or OpenAI Realtime) or OpenAI Decisions as the decider, because they bypass Nexus and break the "every decision through Nexus Auto" claim. Leave the Dexter-1 pointer model off in the main demo for the same reason, or disclose it as a local non-Nexus model.

**Paperclip:** not for this weekend. Its strengths (org charts, monthly budgets) do not show in a three-minute demo and it adds a service to debug. Mention compatibility through its `http` adapter as future work.

## 5. Nexus Auto: how to call it

- OpenAI-compatible base URL: `https://api.fireworks.ai/inference/v1`, model id `auto`, Fireworks API key from the environment. Works from any machine, including the Spark. Docs: https://docs.fireworks.ai/nexus/firerouter/setup
- The response `model` field names the model that served the turn. Log it with `usage` on every call; this is the cost ledger.
- With only a Fireworks key, `auto` routes among Fireworks open models. Franco's account returned a 403 when pinning individual open models, so use `auto` only.
- `reasoning_effort` is accepted by Fireworks; whether it changes Auto's routing is undocumented. In Franco's Microscope-Autopilot run, reasoning models spent token caps on thinking until roles used a 16384-token cap with `reasoning_effort` low.
- **Biggest unknown:** whether `auto` sends image-bearing turns to a vision-capable model. Franco's earlier run recorded that image input worked on `auto` once; that is one observation, not a guarantee. Design text-first and use images only to verify.
- Ultra-fast is a time-limited tier during the buildathon. Do not depend on it; report measured latency.

## 6. Build order with acceptance checks

**Step 0, before anything else (2 to 3 hours)**
1. Call `auto` with a text prompt, then with a screenshot. Record which model served each and whether the image was understood.
2. Run Freefall in dry-run with the OpenAI-compatible provider pointed at `auto`. Confirm commands stream line by line.
3. Launch Dota 2 on the Mac and on the Spark (Steam on ARM64 runs it through x86 emulation).
4. Confirm on the Fireworks Discord: final rubric, whether a product's own synthetic voice is allowed, whether one person may submit two projects.

**Friday, must-have**
- Mac agent with planner and decider on `auto`, acting through the accessibility layer. *Accept: three office tasks complete end to end.*
- Cost ledger. *Accept: every call has timestamp, task, machine, step type, served model, tokens, cost.*
- Never-do gate with three demo rules. *Accept: a forbidden action is blocked and logged; a send pauses for approval.*
- Dispatcher and phone cockpit. *Accept: a task sent from the phone runs on the Mac and its steps and cost appear on the phone.*
- Cut line: if image turns misroute, go text-only and use frames only for verification snapshots.

**Saturday, should-have**
- Spark agent registered with the dispatcher. *Accept: two tasks run at once on two machines from the phone.*
- Skill replay. *Accept: the second run of a solved task uses zero tokens.*
- Meeting trigger. *Accept: a spoken commitment becomes a draft in the approval queue within seconds.*
- Dota strategist in a local lobby. *Accept: visible strategy calls from Nexus Auto in the game.*
- Cut lines, in order: Windows machine; Dota if no visible strategy calls by Saturday 6 PM PT; meeting mode falls back to a recorded audio file.

**Sunday, ship**
- Run the task suite, build the cost table, take Nexus Analytics and Savings screenshots.
- README with architecture diagram, disclosure of prior work and AI assistance, and limits.
- Franco records the demo in his own voice. Submit by 6 PM PT.

## 7. Cost method

1. Fixed suite of 10 office tasks, each with a pass or fail check.
2. For each run, sum cost from the ledger and wall-clock time. Report success rate and **cost per successful task**, then again with replay on.
3. Baseline A, Skydive price-equivalent: OpenAI's published caps (5 hours a week on Pro 100, 10 on Pro 200, 25 on Pro 500 Default) work out to roughly $4.6 per Skydive-hour if the whole allowance goes to Skydive. Franco's own figure implies about $8 an hour. Label this as the user's price, not OpenAI's cost. Source: https://openai.com/index/meet-skydive/
4. Baseline B: the Nexus Savings dashboard's closed-model comparison for the same window.
5. Report as "median cost per successful task = X% of Skydive-equivalent (n = 10, success Y of 10)".

## 8. Demo script (about 3 minutes, Franco's voice, product voice off)

1. The problem: OpenAI's hour caps and Franco's own usage screen.
2. The cockpit phone picks the desktop, a spoken work task runs; each step shows its served model and cost.
3. More tasks go out at once: the Spark starts its Dota match, and the Mac drives the mirrored iPhone. All screens visible side by side.
4. A never-do rule blocks an action; a send waits for phone approval.
5. A spoken commitment in a meeting becomes a draft.
6. Dota cameo in a local lobby, labelled as Valve's bot interface.
7. Nexus Analytics and Savings screenshots, the cost table, a replayed task at zero tokens.
8. One sentence on limits.

## 9. Verified, and not verified

**Verified by research on 17 December 2026**
- Skydive: macOS only, Pro and Business Premium, live video and voice into the model, weekly hour caps, no public API.
- Freefall (https://github.com/walidboulanouar/freefall): MIT, Python brain plus Swift Mac app, accepts an OpenAI-compatible provider, Windows and Linux x86 builds in preview, no ARM64 Linux build.
- DeskDive (https://github.com/lymvista/DeskDive): Rust, MIT or Apache-2.0, Linux, Windows, macOS, OpenAI-compatible endpoints, days old; ARM64 not confirmed.
- No project ships a Linux ARM64 build; the Spark agent must be compiled from source.
- Nexus Auto can be called directly from a custom app.
- Dota 2 runs on Apple silicon Macs through Rosetta and on the DGX Spark through x86 emulation, not natively. Bot scripts can call an external process over HTTP.
- Paperclip is MIT with `http` and `process` adapters and budget stops.

**Not verified**
- That `auto` reliably routes image turns to a vision model.
- Whether one person may submit two projects, and whether a product's synthetic voice breaks the voice rule.
- Final judging weights.
- A Pocketdive GitHub repository (the website exists).
- Star counts and latency claims in the earlier Grok handoff; they are vendor or README claims.
- Reddit and Hacker News sentiment, seen only through aggregators.

**From Franco's own recordings, not from the web**
- Two buildathon demos overlap this idea: a phone agent that dispatches desktop coding tasks through Nexus Auto, and a local voice assistant over an engineering task board. The research found neither online. Neither showed parallel machines, cost per finished task, or zero-cost replay.

## 10. What appears unclaimed

No project was found combining: one phone picking among machines on different operating systems; every planner and decision call through one router with the served model and cost shown live; a cost ledger compared against Skydive's published caps; and deterministic never-do rules enforced across the fleet. The search was not exhaustive, so say "we found no project combining these".

## 11. What is not feasible by Sunday

A live-video model loop like Skydive's; reliable parallel GUI sessions on one desktop across all three systems; Dota against humans in public matchmaking; a production Paperclip integration. Ship the subset with its limits stated.

## 12. Open risks

- Vision routing on `auto`. The mirrored iPhone and any game screen depend on it.
- Buildathon rule: the coding agent must be connected to Nexus. Code written by a coding agent that is not on Nexus (for example Antigravity) may not qualify as the submission; treat that branch as a comparison, and disclose any code carried over as AI assistance. Confirm with the organisers.
- Time to first token and app response time dominate; pitch cost and fleet, not raw speed.
- ARM64 builds and X11 versus Wayland on the Spark.
- macOS permission prompts for a freshly built agent: grant them on a stable build well before recording.
- Outdated Dota bot interface documentation.
- Prompt injection from on-screen content; replayed scripts acting on a changed screen.

# The fast loop: what Mirx takes from it and what it leaves

> **Updated priorities from Franco (Friday 18 December, morning; override the rest of this file and AGENTS.md where they conflict; every safety rule, the policy gate and honest numbers stay):**
>
> 1. **Cost is not a limit.** Nexus is unlimited for the buildathon. Keep logging tokens and cost, but never cut frames, calls or retries to save money.
> 2. **Speed and the demo come first.** Target: **first action under 1 second from the end of speech**, measured and shown on screen.
> 3. **Live mode is the main path**, replacing picture mode as a side option. While a task runs, stream changed screen frames to Nexus continuously, newest frame only, on by default during tasks, with the **cost per minute shown in the cockpit**. Use text from the screen where it exists and frames where it doesn't.
> 4. **Voice:** stream speech while Franco is still talking and act on the first safe command as soon as it is clear. Keep the correction rule ("Click A. No, wait, click B" must click only B). A local speech-to-text helper is allowed for transcription only; every decision still goes through Nexus `auto`. Say so in the README.
> 5. **Real-app mode (H11) is the product:** Franco's real apps, by voice, from the phone; it runs only with him present and the typed confirmation.
> 6. **Machines:** Mac - after its current package, live mode and first-action speed on the Mac, then iPhone Mirroring prepared. Spark - after its current package, make the Dota bridge the priority (Nexus picks the strategy, bots play through Valve's bot interface in a local lobby Franco starts; tested on the simulator first).

Shared reading for all three builders. The hub owns this file.

## The claim

Since OpenAI's Skydive launched on 14 December 2026, several public teardowns have argued that its speed comes from the loop around the model, not from the model. The recipe they describe has five steps:

1. A service sends the screen automatically and keeps only the frames that changed.
2. Speech is turned into text when the model cannot take audio.
3. The newest frame and the newest words are sent to the model on a loop.
4. The model is fast, does no long reasoning, hits its cache, and is reached over one connection that stays open.
5. The reply is streamed as short commands, and each command runs the moment it is written.

Skydive itself goes further: it streams the whole desktop and the microphone all the time. The same teardowns point out the price. Listening and watching are metered even when nothing happens. Franco's own account used about 70 percent of a week's allowance in two hours.

The teardowns disagree with each other on basic measurements, and OpenAI has not published how the model is fed. Treat them as a design hint. **Never quote their numbers in this repository as ours or as fact.**

## Where Mirx stands

| Step | Mirx on 18 December (after the morning priority change) | State |
| --- | --- | --- |
| 5. Commands streamed and run one by one | `Router.stream_lines`, `executor.py` | Built and tested |
| 2. Speech to text before the model | Browser recognizer in the cockpit; live voice streams interim speech and runs only early-safe instant phrases before the final transcript; a local speech-to-text helper is allowed for transcription only | Built; tested with a scripted recognizer |
| No model call for simple or repeated work | `grammar.py`, `replay.py` | Built and measured (instant 171 ms, replay 194 ms to first action) |
| 4. Fast model, cache, open connection | One client per `Router`; cached tokens are logged; keep-alive after 30 s idle; observe early while idle; short first step; runner polls every 0.1 s | Measured: 1497 -> 950 ms median to first action, 20/20 each |
| 1 and 3. Changed frames, newest frame, on a loop | **Live mode (now the main path):** while a task runs, changed screen frames stream to Nexus continuously, newest frame only, on by default during tasks, with cost per minute in the cockpit; text is used where the screen has it, frames where it does not | Built in the hub loop |
| Real-app mode | `--real` on the runner: Franco's real apps, by voice from the phone, typed confirmation at the keyboard, approvals always asked | Built; run only by Franco |

What Mirx does not have is a number for **time to first action**. A planned task takes about 4 to 5 seconds end to end and a replayed one about 1.1 seconds, but nobody has measured how long the user waits before the first thing moves.

## The position

**Priority change (18 Dec):** Mirx now streams the screen to Nexus **while a task runs** (live mode: changed frames only, newest frame only, cost per minute shown on the phone) and streams speech while Franco is still talking (acting only on the first safe command). It still spends nothing on the screen while it waits, and cost is no longer a reason to cut frames, calls or retries: Nexus is unlimited for the buildathon. Tokens and cost stay logged for honesty and for the cockpit meter.

Mirx **does** take the cheap half of the recipe. Three pieces of work follow from it.

## Work 1: time to first action (hub, H05)

**Target (Franco, 18 Dec):** first action under 1 second from the end of speech, measured and shown on screen (the cockpit shows each task's measured first-action time).

**Definition.** For one task on one machine:

- `t_submit`: the dispatcher accepts the task.
- `t_observed`: the runner has its observation.
- `t_first_token`: the first streamed chunk arrives.
- `t_first_line`: the first complete command line is parsed.
- `t_first_action`: the agent has carried out the first command.

Time to first action is `t_first_action - t_submit`.

**Protocol.** Twenty runs per condition on Practice Office tasks whose first step is a click or a typed value, with live `auto`. Report the median and the 90th percentile, the served models, and the success rate. Conditions, each added to the one before:

1. As the code stands today.
2. Warm connection: one shared client for the life of the runner, and a tiny keep-alive request if the last call was more than 30 seconds ago.
3. Observe early: capture the observation when the user starts typing or speaking, not when they press send. Re-check it is still current before acting.
4. Cache-friendly prompt: everything that never changes first, the observation and the task last. Confirm with the logged cached tokens.
5. Short first step: low reasoning effort and a small token cap for the first planner call only.

Keep a change only if the tuning set and the held-out set do not get worse. Instant commands and replay are reported separately; they are already fast.

## Work 2: screens with no text -> now live mode (hub, then mac and spark)

A mirrored phone, a game and a canvas have no accessibility tree. For those, and only those, Mirx uses pictures.

- **Capture provider:** a small interface, `capture() -> bytes | None`, that returns a PNG of one owned window or page. The browser agent's page screenshot is the first provider. The Mac adds one for an owned window.
- **Change gate:** downscale to a small greyscale grid and compare with the last frame sent. Below the threshold, send nothing.
- **Settle:** after each action, wait until two captures in a row match, or 800 ms, before observing. This is the "quiet period" the teardowns describe.
- **Newest only:** never queue frames. If a newer one exists, the older one is dropped.
- **One model call per changed frame at most,** through `mirx.agents.screenshot.observe_image`, which already goes through the router.
- Frames are written only under `runs/` and are never committed.

The hub builds a **Practice Phone**: a page that draws a phone-like screen on a canvas (a home grid, a settings list with switches, a message list), served on `127.0.0.1` with a state checker. It gives every machine a safe target for picture mode and a fallback for the demo if the real mirrored iPhone is not ready.

Report picture mode beside text mode on the same kind of task: success, tokens, cost and time. It will cost more. Say so.

## Work 3: a rule for voice (hub, H06)

A reported test of Skydive: say "Click A. No, wait, click B." and it clicks A first, every time, because it acts before the sentence ends. Mirx does better by rule.

- The default stays as it is: speech fills the task box and nothing is sent until the user sends it.
- **Live voice** is a switch in the cockpit, off by default.
- With live voice on, the cockpit may tell the runner to observe as soon as speech starts.
- Before the final transcript, only commands on the **early-safe list** may run, and only from the instant grammar: `scroll down`, `scroll up`, `page down`, `page up`. They change nothing and leave nothing.
- Everything else waits for the final transcript. A correction ("no", "wait", "instead", "actually", "cancel") discards what came before it in the same utterance.
- `send`, `delete` and `pay` still wait for approval on the phone, as always.

The test that must pass, with a scripted recognizer: "Click A. No, wait, click B." produces exactly one click, on B.

## How to talk about it

Say what was measured on Mirx, on which machine, with which served models. Say that the screen is read as text when it can be and as changed pictures when it cannot. Do not claim to match or beat any other product's reaction time unless a number in `docs/RESULTS.md` shows it under the same conditions.

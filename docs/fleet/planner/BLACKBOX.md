# The black box: one trace for everything Mirx does

Franco, Saturday 10:11 PM: "there should be a black box of all the things and traces that was done for traceability and observability ... especially things it does on the phone, I need traces and observability." He asked whether it is in the build, and said to have Nexus build it if not. The Mac and Spark sessions run through Nexus, so they build it. This file is the shape both follow, so the two lanes' traces can be read by one viewer after the merge.

## What exists, and what is missing (checked at 10:13 PM)

Exists:

- `src/mirx/ledger.py` writes one row per step: every model call with the model Nexus served, its tokens and its ms, and every gate verdict.
- Phone pictures are saved in `runs/phone_watch/`, named by time.
- Dota writes `samples.jsonl` for each match.
- The watch logs in Git hold one line per attempt.

Missing:

- Nothing records the acts themselves: a tap, a key, a swipe, a burst. `src/mirx/agents/mac_iphone.py` writes no record of what it sends.
- Nothing ties one command to its looks, its acts, its model calls, its pictures and its result.
- There is no way to replay a run or to compare runs over time, other than reading the watch log.

## The rule

Nothing Mirx does to a phone, a desktop or a game happens without a line in the box.

## Where it lives

`runs/blackbox/<yyyymmdd>/<hhmmss>_<run_id>/` holds `trace.jsonl`, `pictures/` and `summary.json`. `runs/blackbox/index.jsonl` gets one line per run. None of it is ever committed.

One run is one command: a sentence from Franco, one rung test, or, for the Dota hands and the scout, one match (`runs/dota/<match>/blackbox/`, same files).

## The line

One JSON object per line, appended, never rewritten:

`seq`, `t_ms` (clock time in ms), `ms` (since the run began), `run_id`, `machine`, `kind`, the fields for that kind, and `prev` (the SHA-256 of the line before it, empty on the first line). The chain lets anyone check that a trace was not edited afterwards.

| kind | fields |
| --- | --- |
| `command` | `text`, `source` (script, cockpit, phone, coach), `target` (phone, dota, desktop) |
| `plan` | `steps` (short strings), `by` (model, saved, instant) |
| `model` | `purpose`, `requested_model`, `served_model`, `latency_ms`, `ttft_ms`, `prompt_tokens`, `completion_tokens`, `outcome` (ok, timeout, empty, error). Feed it from the ledger's `on_row` so the two always agree. |
| `look` | `want` (what it was looking for), `how` (local_text, nexus_picture, cache, accessibility, game_state), `found`, `box` or `point`, `latency_ms`, `picture` (file name) |
| `gate` | `action`, `verdict` (allow, refuse, confirm), `rule` |
| `act` | `what` (tap, key, type, swipe, menu, burst), `where` (window coordinates) or `keys`, `why` (the step it serves), `front_ok`, `sent` (events sent), `before` and `after` picture names when taken. For Dota also `trigger`, `ms_to_sent`, `ms_to_seen`. |
| `wait` | `for`, `ms` |
| `result` | `ok`, `reason`, `total_ms`, `first_action_ms`, counts: `model_calls`, `looks`, `acts`, `refused` |
| `error` | `where`, `text` |
| `video` | `file`, `started_t_ms` (clock time of the first frame), `fps`. One per run. It ties the recording to every other line's `t_ms`. |

## Rules

1. Every sender of input goes through one function. It writes the `act` line, then sends, then writes the outcome. An act with no open run opens a run named `untracked` and is still recorded. Test this: patch the sender, send one event, and assert the line is there.
2. Typed text is recorded only when it comes from an allowed list (app names, the listed places, Dota item and skill names). Anything else is recorded as its length. Never a key, a token, a password or a code. Never the words of a banner or a message preview. A `look` records the label it matched, not everything on the screen.
3. Pictures stay in `runs/`. The trace holds the file name.
4. Recording must not slow the hands. Lines go through a queue to a writer thread. Pictures are saved off the action path. A Dota burst takes no picture.
5. Every run ends with `summary.json` and one line in `runs/blackbox/index.jsonl`: time, command, ok, `total_ms`, `first_action_ms`, `model_calls`, and the slowest step.
6. Every watch-log line names the run id of its attempt.

## Reading it

- `scripts/blackbox_view.py <run folder>` writes a self-contained `trace.html` in that folder: the timeline with ms on the left, the picture for each step on the right, refusals marked. It also rewrites `runs/blackbox/index.html`: a table of runs, newest first, with the median total time per command, so improvement shows over the evening.
- `python -m mirx.blackbox verify <run folder>` recomputes the hash chain and says whether it holds.
- Local files only. Nothing is uploaded.

## Who builds what

- The Mac builds `src/mirx/blackbox.py`, the phone's choke point, the ledger feed, then the viewer (note M-03).
- The Spark writes the hands' and the scout's lines in this shape from the start (note S-06). It takes the Mac's module and viewer after the merge.

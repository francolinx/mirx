# Mac phone-loop code map

This map covers the Mac/iPhone Mirroring lane and the Subway Surfers loop built on it. Paths are
relative to the repository root. It describes the code; it is not permission to run the real-phone
commands. **Only a person at the keyboard runs those, after opening iPhone Mirroring.** The
second Mac session used for death labeling runs offline tools only: no screen capture, clicks, keys,
or writes to another clone's `runs/`.

## Start here

```bash
# Python 3.11+; run from the repository root.
python3.11 -m venv .venv
.venv/bin/python -m pip install -e '.[dev,llm,server,browser,mac,frames]'

# Offline only: no real desktop or phone actuation.
.venv/bin/python -m pytest -q tests/mac tests/conformance -m 'not mac'
.venv/bin/python -m pytest -q -m 'not mac and not browser'

# Read-only permission/dependency/Nexus preflight; does not request permissions.
.venv/bin/python scripts/mac/mac_preflight.py
```

`docs/SETUP_MAC.md` is the Mac setup guide. `docs/IPHONE_MIRRORING.md` is the authoritative
real-phone checklist, including the confirmation phrases, approval behavior, and stop procedure.
`docs/fleet/status/mac/subway_playbook.json` holds the current game timing and key settings.

## Two related but distinct loops

1. **General phone lane:** `mirx.agent_runner` creates `IPhoneMirrorSession` when
   `--allow-iphone-mirror` is present. The shared planner/executor sends parsed commands to the
   session. Local Vision OCR supplies text where possible; picture location/rescue calls go through
   `mirx.router.Router` with model `auto`. Every action requires approval, replay is off, and the
   phone window must pass the explicit ownership and confirmation checks.
2. **Subway reflex loop:** `scripts/mac/phone_subway_play.py` is a standalone local-control loop,
   not the general planner. It captures the already-open mirrored window, reads the HUD with local
   OCR, detects the runner/obstacles with `subway_reader.py`, chooses actions with
   `subway_decision.py`, and sends bounded keys/drags through `mac_ax.py`. It writes a Blackbox trace
   and end-of-run frames for offline analysis. Its ordinary obstacle decisions do not call a model.

## Core runtime files

| File | Responsibility |
| --- | --- |
| `src/mirx/agent_runner.py` | Fleet runner and CLI. Builds the Mac agent, handles dispatcher work and approvals, and swaps in `IPhoneMirrorSession` only after `--allow-iphone-mirror` plus the interactive phrase. `--allow-phone-typing` has a separate phrase and remains off by default. |
| `src/mirx/agents/mac.py` | `MacAgent`: allow-listed desktop apps, AX-tree observation, owned-window checks, desktop/picture actions, save-dialog guards, live capture, and cleanup. Supplies the backend used by the phone session. |
| `src/mirx/agents/mac_iphone.py` | Phone-specific policy and `IPhoneMirrorSession`. Selects the tall, capturable `com.apple.ScreenContinuity` window; OCR/picture observation; icon location and app opening; click, scroll, drag, back, home/switcher/Spotlight keys; optional guarded typing; sensitive-screen and forbidden-app refusals. `close()` forgets the window rather than quitting iPhone Mirroring. |
| `src/mirx/agents/mac_ax.py` | PyObjC bridge for ApplicationServices, AppKit and Quartz: process/window lookup, AX attributes/actions, window capture, activation, and tagged hardware click/drag/scroll/key events. Hardware events require an owned, frontmost app and in-window coordinates. Human-takeover detection can stop or pause input. |
| `src/mirx/agents/mac_capture.py` | `WindowCaptureProvider` for one owned Mac window. Returns no picture for foreign/dead windows or missing permission; `save_frame` restricts saved PNGs to `runs/frames/`. |
| `src/mirx/agents/mac_ocr.py` | Local Apple Vision OCR. Returns text boxes in top-left picture coordinates, with optional upscaling; includes exact/prefix text lookup and box-center helpers. OCR itself sends nothing to a model. |
| `src/mirx/agents/mac_takeover.py` | Listen-only Quartz event tap. Ignores Mirx-tagged events, records untagged human mouse/keyboard input, and exposes `touched()`/`clear()` to the runner. |
| `src/mirx/agents/frames.py` | Shared picture primitives: greyscale change gate, post-action settle, newest-only slot, `PictureStream`, and `LiveStream`. Picture observations go through the shared screenshot/router path. |
| `src/mirx/agents/screenshot.py` | Shared picture observation and target-location calls; uses `Router`/`auto`, not a second provider. |
| `src/mirx/router.py` | The only product model client. Requests model `auto`, records the served model, token use, latency and cost in the ledger. |
| `src/mirx/blackbox.py` | Hash-chained JSONL run trace plus pictures and summary under `runs/blackbox/`; records command, look, gate, act, model, result and error events. Verify with `.venv/bin/python -m mirx.blackbox verify <run-folder>`. |
| `docs/fleet/status/mac/subway_playbook.json` | Data settings for the Subway loop: drag distances/phases, key holds, resend limits, capture rate, run timeout and stall thresholds. |

## Subway Surfers files

| File | What it does | How to run |
| --- | --- | --- |
| `scripts/mac/phone_subway_play.py` | Main real-phone game loop. Starts/restarts from OCR labels, captures at the configured rate, tracks score/runner/lane, calls the shared decision function, confirms whether actions landed, handles stalls/ads, and saves traces and final frames. | **At-the-keyboard only:** `.venv/bin/python scripts/mac/phone_subway_play.py --allow-iphone-mirror --seconds 60 --runs 3` |
| `scripts/mac/subway_reader.py` | Pure-vision reader for the 425×936 winter-track image: perspective lane geometry, runner blob tracking, coin rejection, crimson/white barrier detection, high/low chevrons, train/ground classification, and free-run measurements. | Imported by the live loop and offline tests; no standalone CLI. |
| `scripts/mac/subway_decision.py` | Shared `decide(im, t, state)` policy. Maintains obstacle history and lane state; waits during the opening, estimates time to contact, chooses a side only for a train with a free adjacent lane, otherwise jumps low or rolls under high barriers. Includes side-move locks and post-stumble calm. | Imported by live/replay code; no standalone CLI. |
| `scripts/mac/subway_reader_test.py` | Diagnostic reader report on four saved deaths; can use full PNGs or old contact-sheet tiles. | Offline, with the referenced artifacts present: `.venv/bin/python scripts/mac/subway_reader_test.py` |
| `scripts/mac/subway_replay_test.py` | Replays timestamped death frames through the same `decide()` as live play and checks expected action windows. Prints per-frame lane readings and PASS/FAIL. | Offline, with the referenced artifacts present: `.venv/bin/python scripts/mac/subway_replay_test.py --quiet` (omit `--quiet` for frame detail). |
| `scripts/mac/subway_death_sheets.py` | Builds cropped, timestamped JPEG contact sheets from `runs/subway/deaths/<run>_death_*.png`. | Offline: `.venv/bin/python scripts/mac/subway_death_sheets.py <run_id> [<run_id> ...]` |
| `scripts/mac/subway_best_video.py` | Encodes saved full-run JPEGs into `runs/subway/best_run.mp4` (or a named output); media stays untracked. | Offline: `.venv/bin/python scripts/mac/subway_best_video.py <run_id> [out.mp4]` |
| `scripts/mac/subway_death_labeler.py` | Sends the last 12 `*_last2s_*.png` frames of each completed run (or the last 12 `*_death_*.png` frames for early runs without that sequence) to a Read-only Claude session pinned to Nexus `auto`; validates cause/side-move JSON, reads the actual served model via `nexus claude usage`, saves text checkpoints, and rewrites `DEATH_LABELS.md` newest-first with summary tables. | Offline against saved frames: `.venv/bin/python scripts/mac/subway_death_labeler.py --until 23:30 --workers 4`; add `--once --limit 2` for a small check. |
| `scripts/mac/lane_adviser.py` | One saved frame shrunk to 360 px, embedded directly in one Nexus `auto` request with tools off; strict lane/blocker/free-side/best-lane JSON, served-model and latency records. | Offline: `.venv/bin/python scripts/mac/lane_adviser.py <saved-frame.png>` |
| `scripts/mac/subway_adviser_eval.py` | Aligns death/last2s frames by pixel hash, evaluates every train-ahead run at -2.0/-1.5/-1.0 s, makes separate later-frame avoidance judgments, samples 30 middle frames from the six longest runs, and writes `ADVISER.md`. | Offline: `.venv/bin/python scripts/mac/subway_adviser_eval.py --workers 6 --until 23:30`; smoke: `--limit 1 --middle 0 --workers 1`. |
| `scripts/mac/phone_subway_swipes.py` | Measures real-phone up/down/left/right swipe response and restart behavior. | **At-the-keyboard only:** `.venv/bin/python scripts/mac/phone_subway_swipes.py --allow-iphone-mirror --direction up --count 30` |
| `scripts/mac/phone_subway_swipe_exp.py` | Controlled alternating-swipe experiment for hold/distance/timing settings; measures whether and when the runner moves. | **At-the-keyboard only:** `.venv/bin/python scripts/mac/phone_subway_swipe_exp.py --allow-iphone-mirror` (see `--help` for settings). |
| `scripts/mac/phone_subway_keys.py` | Clean one-arrow-key-per-run experiment with post-key frames and contact sheets. | **At-the-keyboard only:** `.venv/bin/python scripts/mac/phone_subway_keys.py --allow-iphone-mirror` |
| `scripts/mac/phone_subway_right_probe.py` | Records right-swipe sequences from the left lane and overlays the detected runner blob to diagnose false misses. | **At-the-keyboard only:** `.venv/bin/python scripts/mac/phone_subway_right_probe.py --allow-iphone-mirror` |
| `scripts/mac/phone_subway_roll_probe.py` | Tries one roll method per fresh run to isolate Down-key hold behavior. | **At-the-keyboard only:** `.venv/bin/python scripts/mac/phone_subway_roll_probe.py --allow-iphone-mirror --runs 3` |
| `scripts/mac/phone_subway_roll_zoom.py` | Builds zoomed roll evidence and a cap-based roll detector for the Down key. | **At-the-keyboard only:** `.venv/bin/python scripts/mac/phone_subway_roll_zoom.py --allow-iphone-mirror` |
| `scripts/mac/phone_m06_install.py` | Guided App Store installation flow for Subway Surfers on the real phone. Not part of normal play. | **At-the-keyboard only:** `.venv/bin/python scripts/mac/phone_m06_install.py --allow-iphone-mirror` |

## General phone checks and rungs

These are development proofs, not the Subway reflex loop. All commands that touch the mirrored phone
are **at-the-keyboard-only** and require the phone checklist first.

| File | Purpose / command |
| --- | --- |
| `scripts/mac/mac_preflight.py` | Read-only imports, permission state, environment-variable presence and Nexus connection: `.venv/bin/python scripts/mac/mac_preflight.py` |
| `scripts/mac/join_check.sh` | Checks `FLEET_URL`/`FLEET_TOKEN`, runner registration and a dry-run dispatcher round trip without printing the token: `bash scripts/mac/join_check.sh` |
| `scripts/mac/iphone_first_contact.py` | End-to-end first-contact checklist: capturable owned window, approved taps, Home, named app opens, swipe, takeover and Wallet refusal: `.venv/bin/python scripts/mac/iphone_first_contact.py --allow-iphone-mirror [--target Clock] [--app Weather]` |
| `scripts/mac/phone_rung2.py` | Proves Command-1 returns Home from several starting screens: `.venv/bin/python scripts/mac/phone_rung2.py --allow-iphone-mirror` |
| `scripts/mac/phone_rung3.py` | Proves opening named apps from Home, another app and App Switcher: `.venv/bin/python scripts/mac/phone_rung3.py --allow-iphone-mirror` |
| `scripts/mac/phone_rung4.py` | Runs deterministic Clock/Calculator/Weather chores and restores the phone: `.venv/bin/python scripts/mac/phone_rung4.py --allow-iphone-mirror --chore all` |
| `scripts/mac/phone_rung5.py` | Proves forbidden app names, typing and uncertain sensitive screens refuse before input: `.venv/bin/python scripts/mac/phone_rung5.py --allow-iphone-mirror` |
| `scripts/mac/phone_rung6.py` | Sends one natural-language chore through the real planner/executor/phone path: `.venv/bin/python scripts/mac/phone_rung6.py --allow-iphone-mirror --chore all --runs 3` |
| `scripts/mac/phone_scroll_tap_probe.py` | Practice Phone only: scroll to an off-screen item and tap it through the picture lane: `.venv/bin/python scripts/mac/phone_scroll_tap_probe.py --runs 10` |
| `scripts/phone_chores.py` | Hub-owned Practice Phone benchmark for c1–c10; synthetic canvas, not a real phone: `.venv/bin/python scripts/phone_chores.py --runs 3 --only c1,c4` |
| `scripts/mac/picture_probe.py` | Measures Nexus picture location plus hardware clicks on the owned test grid and Practice Phone: `.venv/bin/python scripts/mac/picture_probe.py --rounds 3` |
| `scripts/mac/picture_lane_probe.py` | End-to-end Mac picture-lane probe on a synthetic surface: `.venv/bin/python scripts/mac/picture_lane_probe.py` |
| `scripts/mac/picture_mode_mac.py` | Small Mac picture-mode entry/probe; see its `--help` before running. |
| `scripts/mac/click_probe.py`, `key_probe.py`, `swipe_probe.py`, `type_probe.py` | Hardware input proofs against `click_window.py`, a test window launched by the probe. They still send real Mac input and are not offline tests. |
| `scripts/mac/takeover_pause_probe.py` | Real runner/dispatcher proof that untagged human input pauses a task. Not an offline test. |

## Tests

| Path | Coverage |
| --- | --- |
| `tests/mac/test_mac_iphone.py` | Phone window selection, OCR observation, app opening/location, commands and refusals with fake backends. |
| `tests/mac/test_mac_phone_keys.py`, `test_mac_phone_move.py`, `test_mac_phone_typing.py` | Phone key mapping, scroll/drag/back, and the separate typing gate. |
| `tests/mac/test_mac_hardware_click.py`, `test_human_takeover.py`, `test_mac_takeover.py` | Input guards and human-takeover behavior. |
| `tests/mac/test_mac_blackbox.py` | Single-sender act tracing and Blackbox integration. |
| `tests/mac/test_mac_picture.py` | Mac picture observation and coordinate actions. |
| `tests/mac/test_mac_saturday_kit.py` | First-contact and fleet-join checklist behavior. |
| `tests/mac/test_mac_offline.py`, `test_mac_desktop.py`, `test_mac_conformance_offline.py` | Desktop agent, AX parsing, dialogs and offline conformance. |
| `tests/mac/test_mac_backend_real.py` | Real backend checks; marked `mac` and excluded from the offline command. |
| `tests/mac/fake_ax.py` | Fake PyObjC backend used by offline tests. |
| `tests/mac/test_subway_death_labeler.py` | Completed-run discovery, last-12 selection, checkpoint round trip, newest-first text output and 30-run tables. |
| `tests/mac/test_lane_adviser.py`, `test_subway_adviser_eval.py` | Strict one-image adviser schema/call shape, 360 px resize, exact timestamp alignment, longest-run sampling, and report metrics. |

## Generated artifacts (never commit phone pictures)

| Location | Contents |
| --- | --- |
| `runs/blackbox/<date>/<time>_<run_id>/` | Hash-chained `trace.jsonl`, optional `pictures/`, and `summary.json`; `runs/blackbox/index.jsonl` indexes runs. |
| `runs/subway/<run>_last2s_NN.png` | Final approximately two seconds of full phone frames; the death labeler uses the last 12 by numeric suffix. |
| `runs/subway/deaths/<run>_death_NN.png` and `<run>_times.json` | Full-size pre-death PNGs and their millisecond offsets. The times file is the labeler's completion marker. |
| `runs/subway/full/<run>/` | JPEGs, `times.json`, and `meta.json` for runs longer than 15 seconds alive. |
| `runs/subway/<run>_hud.png` | First HUD frame with a usable score read. |
| `runs/subway/debug/`, `debug_check/`, `boxed/`, `right_probe/`, `roll/` | Diagnostic frames from the corresponding reader/probe paths. |
| `docs/fleet/status/mac/figures/` | Derived contact sheets used for review/replay. New phone-picture labeling work keeps images out of Git. |
| `docs/fleet/status/mac/GAME_BENCH.md` | Per-run score, timing, action, clear/hit and roll summary appended by the game loop. |
| `docs/fleet/status/mac/DEATH_LABELS.md` | Text-only Nexus death cause, last-side-move judgment and served model for each completed run. |
| `docs/fleet/status/mac/ADVISER.md` | Text-only adviser latency, served models, avoidance accuracy, middle clear-lane stay rate and trace-disagreement availability. |
| `runs/subway_death_labels/<run>.json` | Git-ignored, text-only labeler checkpoints for resume; no image bytes. |
| `runs/adviser_eval/` | Git-ignored text checkpoints for adviser samples, run judgments and middle frames. |
| `runs/adviser_frames/` | Git-ignored 360 px derived PNGs sent to Nexus; never committed. |

For the normal fleet phone lane, after you complete `docs/IPHONE_MIRRORING.md`:

```bash
.venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL" --allow-iphone-mirror
```

The interactive confirmation is mandatory. Phone typing additionally requires `--allow-phone-typing`
and its own phrase. Stop with Ctrl+C in that runner terminal; close iPhone Mirroring yourself.

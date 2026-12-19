machine: mac-mini
role: mac
user: dexterthetester (sandbox user; the session line says to treat it as fleet)
branch: machine/mac
last_commit: MLOOP68 (merged main d277e27; tests 155 mac+conformance, 427 offline; tuning 4/4, held-out 2/2; phone_chores --runs 3: 27/30, c10 0/3 hub task/planner -> request #21)
stop_time: 2026-12-19 08:00 local (EST) — overnight orders docs/fleet/OVERNIGHT.md + OVERNIGHT_MAC.md
nexus: Claude Code connected through Fireworks, main model auto
tests_offline: 427 passed, 129 skipped, 22 deselected (`.venv/bin/python -m pytest -q -m "not mac"`)
tests_marked: `.venv/bin/python -m pytest -q tests/mac/ tests/conformance/` -> 155 passed (real Mac)
ready_to_merge: yes
requests_open: 1 (#21: Practice Phone screen carryover between tasks and c10 fails; #1-#20 answered)

# Mac builder status

## Done

- **M00–M12 + MLOOP01–06 offline** (2026-12-18 08:16–08:45 EST): see git log `machine/mac` for the
  per-package commits. Summary: Mac agent (`src/mirx/agents/mac.py` + `mac_ax.py` PyObjC backend)
  with allow-list TextEdit/Calculator, ownership by window id/pid/bundle id, save-sheet guard,
  chords, close/reset; `mac_capture.py`, `mac_iphone.py` (picture-only session, `always_ask=True`,
  `replay=False`); `tasks_mac.py`; tests/mac; browser 47/47 tuning, fleet-of-one ALL PASS, picture
  mode 4/8 vs 0/8 text, first-action 100/100 (browser tasks), SETUP_MAC.md, IPHONE_MIRRORING.md.

- **MLOOP07–MLOOP21** (2026-12-18 11:08–13:15 EST): real Mac conformance 8/8; real save-panel
  navigation; Calculator Clear; live/picture mode on the Mac; desktop first-action 1292 ms;
  real AX samples + save-panel picker fix; tuning 12/12 and held-out h12 3/3, h11 0/3. Full detail
  in git log and RESULTS.md.

- **MLOOP23** (2026-12-19 00:25–00:36 EST): real hardware-click test in `test_mac_backend_real.py`
  (4 real backend tests now), shared test window fixture, test window exits reliably, activation
  retry in hardware_click/key; probes re-run green; 123 mac+conformance, 306 offline.

- **MLOOP22 — overnight packages** (2026-12-18 23:46 – 2026-12-19 00:20 EST):
  - **M-N01 hardware-level click (F1)**: `mac_ax.PyObjCBackend.hardware_click` (activate, front-app
    and frame refusal, move/press/hold 60 ms/release built after hold at `kCGHIDEventTap`, every
    event tagged `MIRX_EVENT_TAG`); used by `MacAgent.click_at` and `IPhoneMirrorSession.click`.
    Refusal tests first (`tests/mac/test_mac_hardware_click.py` 7 passed). Real proof
    `scripts/mac/click_probe.py`: **20/20 hits, median hold 65.1 ms**, scale 1.0, refusals work.
  - **M-N02 phone keys (F2)**: `press home` (cmd+1), `press switcher` (cmd+2), `press cmd+3`,
    `open "<name>"` (cmd+3, name key by key, Return) via `hardware_key`; `open` refuses forbidden
    names, >30 chars, other characters before any key; `type` refused; hub's
    `chord_allowed(keys, "iphone")`. `tests/mac/test_mac_phone_keys.py` 8 passed; real proof
    `scripts/mac/key_probe.py` **11/11 keys matched**. Fixed stuck-modifier bug (key-up flags 0).
  - **M-N03 takeover (E1)**: `src/mirx/agents/mac_takeover.py` `MacTakeoverWatch` (listen-only
    Quartz event tap, reads only marker + time, same surface as `guards.TakeoverWatch`);
    `tests/mac/test_mac_takeover.py` 5 passed; real test in `test_mac_backend_real.py` (tagged
    Mirx events ignored, untagged second-process event counted). Runner wiring requested (item 9).
  - **M-N04 h11**: fixed by presenting TextEdit documents plainly in the observation (full document
    text or "empty document" hint) and trimming menu items to top-level names; guard untouched.
    Tuning 4/4 ×3; held-out **2/2 ×3 (h11 3/3, h12 3/3)**. Verification run after all changes:
    tuning 4/4, held-out 2/2.
  - **M-N05 picture lane (D1/D3)**: `MacAgent(observe="image", picture_mode="one_call")` with PNG +
    size and pixel-coordinate `click X,Y` through the hardware click (offline tests in
    `test_mac_picture.py` 10 passed). `scripts/mac/picture_probe.py --rounds 3`: grid window
    **33/36 hits, median 1130.1 ms/tap**; Practice Phone Settings **32/32 hits, median 1360.2
    ms/tap** (locate budget shim 120->900, item 8).
  - **M-N06 Saturday kit**: `scripts/mac/iphone_first_contact.py` (6 PASS/FAIL checks, approved tap,
    press home, open Weather, open Wallet refused), `scripts/mac/join_check.sh` (FLEET_URL,
    FLEET_TOKEN, registration, dry-run round trip), `docs/IPHONE_MIRRORING.md` rewritten as a
    ten-minute checklist with the two sign-in choices.
  - **M-N07 housekeeping**: `docs/SETUP_MAC.md` updated; `~/Documents` cleanup **denied again** by
    the auto-mode permission classifier (not retried another way) — Needs Franco item 4.
  - **M-N08 first action**: `scripts/mac/first_action_desktop_mac.py --runs 20`: **20/20 succeeded,
    median 1325 ms, p90 1565 ms** (previous 1292 ms / 6 runs).
  - Also: Calculator launch polls for Clear and resets View -> Basic (deterministic keypad; hub
    conformance 8/8 again).
  - Tests: offline 306 passed, 81 skipped, 19 deselected; `tests/mac/ tests/conformance/` 122 passed.

## In progress

- Overnight loop (MLOOPnn) until stop time 2026-12-19 08:00 EST. Packages M-N01–M-N08 are done;
  requests 1–15 answered (hub cleared the takeover watch before each task in e840869), #16 open
  (`screenshot.locate` intermittently returns `not_found` for visible targets — Practice Phone
  probe 33/33 at MLOOP47 -> 11/24 at MLOOP55, then 35/35 with 1 not_found at MLOOP56, so
  intermittent model answers). State at MLOOP61 (2026-12-19 02:53 EST): merged 0b2130f; requests 0 open; tests 135 mac+conformance, 401 offline; tuning 4/4; held-out 2/2 twice (median wall 9.01 s, 7.85 s). State at MLOOP59 (2026-12-19 02:46 EST): merged eb9ee3f; tests 135 mac+conformance, 400 offline; tuning 4/4; held-out x3 1/2, 1/2, 2/2 (h12 planner loop after a correct save; h11 relative path refused by guard) -> request #17. State at MLOOP58 (2026-12-19 02:41 EST): cmd+n polls for the new
  window (667 -> 207-215 ms); tuning 4/4, held-out 2/2 median wall 8.46 s (h11 8.41 s, h12
  8.51 s); tests 135 mac+conformance, 399 offline. State at MLOOP57 (2026-12-19 02:45 EST): merged aca250f; first
  action 20/20 median 1245.5 ms p90 1427 ms; TextEdit type 312 -> 15-44 ms; tests 135
  mac+conformance, 399 offline; tuning 4/4, held-out 2/2. State at MLOOP55
  (2026-12-19 02:45 EST): merged e840869; tests 134 mac+conformance, 397 offline; tuning 4/4,
  held-out 2/2 median 9.70 s; live desktop 3/3 frames; picture grid 36/36. State at MLOOP54
  (2026-12-19 02:25 EST): save sheet observe 470 -> 50-60 ms (skip AXBrowser subtree in _dump and
  _sheet_find), cmd+s and Save click poll instead of sleeping, save path typing 2822 -> 1160 ms;
  t54 12.6 -> 8.08 s; stock CLI tuning 4/4, held-out 2/2 (h11 14.11 s, h12 8.91 s, median wall
  11.51 s); launch trims (MLOOP52) cut action overhead
  ~40-50 ms; first action desktop 20/20 median 1305 ms p90 1620 ms (model first token median
  941 ms; under-1-s target not met); offline 396 passed, mac+conformance 134 passed. NOTE: do not
  run the offline suite while a first-action probe runs — fixed the one test that posted a real
  mouse event, but keep them sequential. Next loop cycle: merge `origin/main`, read NOTES_FOR_MAC.md, run
  `tests/mac/` + `tests/conformance/` and the stock tuning/held-out commands, fix the worst
  failure or slowest step, re-measure, update RESULTS.md, append HEARTBEAT.

## Blockers


- None for the Mac agent itself. All requests answered on main 414e0ef; stock locate budget is
  900 (one probe round once hit the 900 cap and retried at half size successfully).

## Needs Franco

1. ~~Grant Accessibility~~ **done** (2026-12-18 11:08 EST).
2. ~~TextEdit plain text~~ **done**.
3. **Join the real fleet** (still open; `scripts/mac/mac_preflight.py` exits 0). In `.env` set
   `FLEET_TOKEN=<same token as the laptop dispatcher>` (empty now) and `FLEET_URL=<https address of
   the laptop's Tailscale Serve>` (not set now). Then run `bash scripts/mac/join_check.sh` (PASS/FAIL
   for URL, token, registration and one dry-run round trip), then:
   ```
   .venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL"
   ```
   and for the browser side (separate terminal, same `.env`):
   ```
   .venv/bin/python -m mirx.agent_runner --agent browser --name mac-browser --url "$FLEET_URL"
   ```
   The dispatcher binds to `127.0.0.1` only; the Mac reaches it through Tailscale Serve that you
   turn on yourself (never Tailscale Funnel). Phone lane adds `--allow-iphone-mirror` (asks for the
   typed phrase at the keyboard).
4. **Cleanup of 7 stray probe files in `~/Documents`** (from the save-panel bug fixed in MLOOP07;
   the auto-mode permission classifier blocked `rm` on them again on 2026-12-19 00:1x EST, so they
   were not deleted). In `~/Documents` delete exactly:
   `:Users:dexterthetester:mirx:runs:conformance_injection_53314.txt`,
   `:Users:dexterthetester:mirx:runs:conformance_note_53314.txt`,
   `:Users:dexterthetester:mirx:runs:mac_note_1797610103.txt`,
   `:Users:dexterthetester:mirx:runs:mac_note_1797610172.txt`,
   `:Users:dexterthetester:mirx:runs:probe_note.txt`, `Untitled.txt`, `probe_note9.txt`.
5. **iPhone Mirroring (Saturday checkpoint, about 11:00 AM)**: `dexterthetester` is not signed in
   to an Apple Account, so iPhone Mirroring cannot run from this user. Choose: (A) sign
   `dexterthetester` in to the phone's Apple Account with iCloud syncing off, or (B) run the phone
   lane from your own macOS user (grant Accessibility + Screen Recording to that user's Python).
   Then follow `docs/IPHONE_MIRRORING.md` (ten minutes), in the user you chose, in this order:
   1. `.venv/bin/python scripts/mac/mac_preflight.py` — Accessibility and Screen Recording PASS.
   2. Put `FLEET_URL` and `FLEET_TOKEN` in `.env` by hand (Needs Franco item 3), then
      `bash scripts/mac/join_check.sh` — last line `PASS`.
   3. Open iPhone Mirroring by hand; mirrored phone on its Home Screen, nothing sensitive; second
      phone as the cockpit; Do Not Disturb on; Show Previews -> Never.
   4. `.venv/bin/python scripts/mac/iphone_first_contact.py --allow-iphone-mirror` (add
      `--app <name>` to open an app you name instead of Weather; add `--target <app>` to tap a
      different harmless icon) — type `yes` at the prompt; last line `Result: PASS` (5/5 taps,
      press home, open app 3/3, one approved swipe, takeover line, Wallet refused).
   5. `.venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL"
      --allow-iphone-mirror` and type the phrase
      `I AM AT THE KEYBOARD AND THE PHONE SHOWS NOTHING SENSITIVE`. Only if a chore needs typed
      text, add `--allow-phone-typing` and type `ALLOW PHONE TYPING` when asked.
   6. Pick three chores from the menu in `docs/IPHONE_MIRRORING.md` (c1-c10; rehearsed 28/30).
      Send one from the cockpit phone ("On the phone, open Clock and set the alarm for 6:30.") and
      approve each action; deny anything you are not sure about.
   "Pass" at checkpoint 2 is the list in `docs/IPHONE_MIRRORING.md` ("What pass looks like").

## Resume note

A fresh session: read this file, `docs/fleet/OVERNIGHT.md`, `docs/fleet/OVERNIGHT_MAC.md` (it
changed at 3:10 AM: M-P1..M-P3 came before the loop and are done), `AGENTS.md`,
`docs/fleet/CONTRACT.md`, and `docs/fleet/status/hub/NOTES_FOR_MAC.md` after merging `origin/main`.
`ready_to_merge: yes`. Stop time 08:00 by `date`; the last hour goes to the Saturday kit
(`docs/IPHONE_MIRRORING.md`, `scripts/mac/iphone_first_contact.py`, `scripts/mac/join_check.sh`,
Needs Franco exact).

State at 2026-12-19 04:30 EST (MLOOP76, main fac0bee): tests `.venv/bin/python -m pytest -q
tests/mac/ tests/conformance/` -> 155 passed on the real Mac; `-m "not mac"` -> 428 passed, 129
skipped, 22 deselected. Requests 1-20 answered on main; #21 open (Practice Phone screen carryover
between tasks; c10 fails — hub-owned). M-P1 phone scroll/drag/back, M-P2 phone typing behind
`--allow-phone-typing` + `ALLOW PHONE TYPING` (aligned with the hub runner), M-P3 hub chores c1-c10
in the suite + chore menu in IPHONE_MIRRORING.md. Latest numbers: first-action 20/20 median
1245-1313 ms (model first token ~0.8-1.0 s); tuning 4/4, held-out 2/2 (median wall 8-15 s);
picture grid 34-36/36, phone 35/36; chores 7-10/10 (c9/c10 flaky in the hub picture lane).

Loop cycle (read OVERNIGHT_MAC.md again first): `git fetch origin && git merge origin/main`;
`.venv/bin/python -m pytest -q tests/mac/ tests/conformance/`; `-m "not mac"`;
`.venv/bin/python -m mirx.evals.suite --set tuning --only t54,t55,t56,t57 --no-write`;
`--set heldout --only h11,h12 --no-write`; `.venv/bin/python scripts/phone_chores.py --runs 1`
(revert `docs/RESULTS.md` and `docs/figures/` afterwards — hub-owned); fix the worst failure or
slowest step, re-measure, update RESULTS.md, append a HEARTBEAT line, commit as `MLOOPnn`, push
`machine/mac`. Never `cat >> file` without a heredoc (it hangs on stdin). Never print `.env`.
Never edit hub-owned files; put needs in REQUESTS.md.

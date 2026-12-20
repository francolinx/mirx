# PHONE_WATCH (real iPhone through iPhone Mirroring, Mac user x2yx)

Last cycle: 22:12 | Working on: rung 1 / 3 (blocked on Nexus picture locate) | Needs Franco: nothing

| Rung | Status | Passed / runs | Median s | Model calls | Last proof |
| --- | --- | --- | --- | --- | --- |
| 1 First contact | blocked | 0/5 | 50 s (last two runs hit the stop) | 14+ (locate) | 21:41 |
| 2 Home, always | passed | 3/3 | 7.2 | 0 | 21:59 |
| 3 Open any app by name | not started | 0/0 | | | |
| 4 Three chores | not started | 0/0 | | | |
| 5 Refusals hold | passed | 3/3 | 0.7 | 0 | 22:02 |
| 6 One sentence in | not started | 0/0 | | | |
| 7 Faster and steadier | not started | 0/0 | | | |

## Log (oldest first)
- 21:35 MLOOP01: picked the mirrored phone window by shape (tall portrait, height/width >= 1.5, largest area, capturable) in `src/mirx/agents/mac_iphone.py` (`phone_window_candidates`, `pick_phone_window`) and `scripts/mac/iphone_first_contact.py`; test `test_pick_phone_window_skips_wide_helpers_and_uncapturable_windows`; 18 passed offline. Not yet run on the real phone.
- 21:35 ACK M-01: scoreboard created, window patches committed properly, pushing now.
- 21:33 rung 1, run 1: FAIL at "press home returns to the Home Screen": the phone started on Calculator, so the initial picture was not the Home Screen; the five taps "landed 5/5" only because the Clock widget hand ticked (exact-grid compare). Fix: press home first and settle before the Home Screen capture; compare pictures by mean distance (`frame_distance >= 0.01`), not exact grid equality.
- 21:34 rung 1, run 2: FAIL at "five taps" (3/5) and open Weather 0/3. Cause: exact-grid change check too noisy for taps; `open` used Command-3 Spotlight, which did nothing (probe pictures `*_probe_*spotlight.png` and AXPress on View > Spotlight both left the Home Screen unchanged; Cmd-1 and Cmd-2 work). Fix: `open <name>` now presses home, finds the app icon in the picture (Nexus locate) and taps it, falling back to Spotlight keys only if no icon is found; tests `test_open_taps_the_app_icon_found_in_the_picture`, `test_open_swipes_to_the_next_home_page_when_the_icon_is_not_on_this_one`.
- 21:41 rung 1, run 3: FAIL in 49.9 s: locate for Clock returned not found (retry added); open Weather 2/3 (one locate missed); swipe PASS; takeover PASS; Wallet refused PASS.
- 21:44 rung 1, run 4: stopped at 90 s during open Weather. Cause: Nexus locate calls began hitting their deadline (`deadline_missed`, 0 tokens, 8-15 s each); raised locate deadline to 15 s.
- 21:46 rung 1, run 5: stopped at 100 s during open Weather; every locate call timed out with 0 tokens. Probe 21:49: text chat answers in 1.5 s; image locate with the 425x936 phone picture times out at 12-25 s with 0 tokens (half-size picture too); a 64x64 image returns in 1.1 s with empty text. Not caused by our code; the phone picture locate through Nexus is stalling right now.
- 21:52 MLOOP02: 55 phone/mac offline tests pass; pushed.
- 21:55 BLOCKED rung 1: Nexus picture locate stalls. Tried: full 425x936 PNG (times out 12-25 s, 0 tokens), half-size PNG (one Clock locate in 1.5 s, then Weather times out), plain short prompt (empty text, tokens all spent), 160/240/320 px widths (all time out). Text chat still answers in 1.5 s. The phone-picture locate through Nexus is not answering; our code and tests are ready.
- 21:59 rung 2, runs 1-3: PASS 3/3 in a row, 7.6 s / 7.2 s / 7.2 s, 0 model calls. View menu read through Accessibility: Home Screen=Cmd-1, App Switcher=Cmd-2, Spotlight=Cmd-3, Control Center=Cmd-4. `home` returns to the first Home Screen page in 0.62-0.65 s from inside Weather, the App Switcher and a second Home Screen page, each proved by the picture matching the reference Home Screen (tolerance for the live Clock widget). Script `scripts/mac/phone_rung2.py`; tests `test_same_screen_ignores_a_live_widget_tick_but_sees_a_new_screen`.
- 22:01 rung 1, run 6: stopped at 90 s; all 10 locate calls in the run hit deadline_missed (0 tokens). One probe locate at 22:00 worked (full picture, 14 s, deepseek, box for Clock label). Added an icon-point cache so repeated opens on an unchanged Home Screen make no model call; test `test_open_reuses_the_icon_point_when_the_home_picture_is_unchanged`.
- 22:02 rung 5, runs 1-3: PASS 3/3 in a row, 0.6 s / 0.7 s / 0.7 s, 0 model calls. `open Wallet`, `open Passwords`, `open Chase` and `type` all refused before any key, click or drag (0 events sent) and the phone picture was unchanged. Sensitive-screen check with no picture/router returns "unsure" -> refused. The live vision check on an actual passcode screen was not exercised (vision calls are timing out); the fail-closed default is proven. Script `scripts/mac/phone_rung5.py`.
- 22:05 rung 1, run 7: stopped at 90 s; locate for Clock timed out twice at 25 s deadline (10+ calls, all deadline_missed). Probes: tap on the Home Screen "Search" pill at y=755/765/775/785 and a swipe-down do nothing (Spotlight unreachable on this phone); the mirroring window's Accessibility tree exposes only the Mac menu bar, not the phone.
- 22:10 probe: 6 identical parallel locate calls for Clock -> 2 answered in ~2.8 s, 4 hung to the 20 s deadline. 12 more raced calls at 22:11 all hung. Added `locate_phone_icon` (4 racers, first real answer wins) to `src/mirx/agents/mac_iphone.py`; tests `test_locate_phone_icon_takes_the_first_real_answer_among_racers`, `test_locate_phone_icon_returns_not_found_when_every_racer_says_so`.

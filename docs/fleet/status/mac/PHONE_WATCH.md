# PHONE_WATCH (real iPhone through iPhone Mirroring, Mac user x2yx)

Last cycle: 21:52 | Working on: rung 1 | Needs Franco: nothing

| Rung | Status | Passed / runs | Median s | Model calls | Last proof |
| --- | --- | --- | --- | --- | --- |
| 1 First contact | failing | 0/2 | 50 s (last run hit the 90 s stop) | 14+ (locate) | 21:41 |
| 2 Home, always | not started | 0/0 | | | |
| 3 Open any app by name | not started | 0/0 | | | |
| 4 Three chores | not started | 0/0 | | | |
| 5 Refusals hold | not started | 0/0 | | | |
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

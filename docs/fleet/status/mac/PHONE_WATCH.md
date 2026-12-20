# PHONE_WATCH (real iPhone through iPhone Mirroring, Mac user x2yx)

Last cycle: 21:35 | Working on: rung 1 | Needs Franco: nothing

| Rung | Status | Passed / runs | Median s | Model calls | Last proof |
| --- | --- | --- | --- | --- | --- |
| 1 First contact | not started | 0/0 | | | |
| 2 Home, always | not started | 0/0 | | | |
| 3 Open any app by name | not started | 0/0 | | | |
| 4 Three chores | not started | 0/0 | | | |
| 5 Refusals hold | not started | 0/0 | | | |
| 6 One sentence in | not started | 0/0 | | | |
| 7 Faster and steadier | not started | 0/0 | | | |

## Log (oldest first)
- 21:35 MLOOP01: picked the mirrored phone window by shape (tall portrait, height/width >= 1.5, largest area, capturable) in `src/mirx/agents/mac_iphone.py` (`phone_window_candidates`, `pick_phone_window`) and `scripts/mac/iphone_first_contact.py`; test `test_pick_phone_window_skips_wide_helpers_and_uncapturable_windows`; 18 passed offline. Not yet run on the real phone.
- 21:35 ACK M-01: scoreboard created, window patches committed properly, pushing now.

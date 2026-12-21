Time: 19:57
Doing: M-57 follow-up: the blocked-branch fallback now stays when early_side was consulted and said stay (own_block >= 400). Replay 10/11: the remaining 07b67133a1 case sends RIGHT at -2610 only because the replay's lane state is 1 there (runner blob None -> keeps the last lane); at lane 1 own_block is None (the barrier is not a solid blocker) and the blocked read fires with side_state right open (near 61%, row 362). In the real frames at -2610 (lane 0) own_block is 460 and early_side says stay (right blocker row 366 too near). Same for fc05511982 -2161 (lane 0: clear; replay lane 1) and d342e36367 -1930 (replay lane 1)
On screen: Subway Surfers (menu)
Last result: replay 10/11; M-57 three-run comparison reported (e744129583 matches; the other three differ only through the replay's lane state when the blob is missing)
Stuck: no; next: 12 live runs on this version (M-55 wired), report median, bumps, per-run death line
Need: nothing
